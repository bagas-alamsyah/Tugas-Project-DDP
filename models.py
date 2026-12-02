import os
import re
from contextlib import contextmanager
from datetime import date
from enum import IntEnum
from pathlib import Path

import bcrypt

try:                                   # official package name
    import libsql
except ImportError:                    # older releases shipped as libsql_experimental
    import libsql_experimental as libsql


# libsql surfaces SQLite constraint / RAISE(ABORT, ...) failures as
# libsql.IntegrityError, libsql.Error, or ValueError depending on binding version.
DB_CONSTRAINT_ERRORS = tuple(
    t for t in (
        getattr(libsql, "IntegrityError", None),
        getattr(libsql, "Error", None),
        ValueError,
    )
    if isinstance(t, type)
)


def _is_constraint_error(exc: BaseException) -> bool:
    """Return True if exc represents a SQLite/libsql constraint or trigger failure."""
    integrity_err = getattr(libsql, "IntegrityError", None)
    if isinstance(integrity_err, type) and isinstance(exc, integrity_err):
        return True
    if not isinstance(exc, DB_CONSTRAINT_ERRORS):
        return False
    msg = str(exc).lower()
    return any(
        token in msg
        for token in (
            "constraint",
            "unique",
            "foreign key",
            "check",
            "not null",
            "abort",
            "overlaps",
        )
    )


def _try_get_db_config(cfg) -> dict:
    accepted_acronyms = ['db', 'database']

    for section, v in cfg.items():
        if section in accepted_acronyms:
            return v
        elif isinstance(v, dict):
            result = _try_get_db_config(v)
            if result:
                return result

    return {}


def _resolve_connection(db_cfg: dict) -> dict:
    """
    Turn the [database] config into connection settings.

    Accepted keys (all optional, but at least one of url / path is required):
        url         : "libsql://<db>.turso.io" (remote), or "file:data/dev.db" (local)
        auth_token  : Turso token. Falls back to env TURSO_AUTH_TOKEN.
        path        : local file. Alone -> plain local database (legacy behaviour).
                      Together with a remote url -> embedded replica that syncs to Turso.

    Returns {"target", "sync_url", "auth_token", "is_replica", "is_local"}.
    """
    url = (db_cfg.get("url") or "").strip()
    path = (db_cfg.get("path") or "").strip()
    token = db_cfg.get("auth_token") or os.environ.get("TURSO_AUTH_TOKEN")

    if url.startswith("file:"):                      # local file, no Turso involved
        return {"target": url[len("file:"):], "sync_url": None,
                "auth_token": None, "is_replica": False, "is_local": True}
    if url and path:                                 # embedded replica
        return {"target": path, "sync_url": url,
                "auth_token": token, "is_replica": True, "is_local": True}
    if url:                                          # remote only
        return {"target": url, "sync_url": None,
                "auth_token": token, "is_replica": False, "is_local": False}
    if path:                                         # local only
        return {"target": path, "sync_url": None,
                "auth_token": None, "is_replica": False, "is_local": True}
    raise AssertionError(
        "Database config needs 'url' (Turso or file:...) and/or 'path'.")


class ColumnExistError(Exception):
    pass

# --------------------------------------------------------------------------
# Weekday class | Time utils
# --------------------------------------------------------------------------
class Weekday(IntEnum):
    # Monday-first, same as date.weekday(). 
    # NOT the Sunday-first numbering; use from_sunday_zero() for those.
    MONDAY = 0
    TUESDAY = 1
    WEDNESDAY = 2
    THURSDAY = 3
    FRIDAY = 4
    SATURDAY = 5
    SUNDAY = 6
 
    @classmethod
    def from_sunday_zero(cls, n: int) -> "Weekday":
        if isinstance(n, bool) or not isinstance(n, int) or not 0 <= n <= 6:
            raise ValueError(
                f"Sunday-indexed weekday must be an int 0..6, got {n!r}")
        return cls((n - 1) % 7)
 
    @classmethod
    def from_date(cls, d: date) -> "Weekday":
        return cls(d.weekday())
 
 
# [0-9] instead of \d (which matches non-ASCII digits); fullmatch rejects "\n".
_TIME_RE = re.compile(r"(?:[01][0-9]|2[0-3]):[0-5][0-9]")
END_OF_DAY = "24:00"

def _coerce_weekday(value) -> Weekday:
    """Return a Weekday; raise ValueError for non-int, bool, or out-of-range values."""
    if isinstance(value, Weekday):
        return value
    if isinstance(value, bool) or not isinstance(value, int):
        raise TypeError(
            f"weekday must be a Weekday or int 0 (Monday)..6 (Sunday), "
            f"got {type(value).__name__}: {value!r}")
    try:
        return Weekday(value)
    except ValueError:
        raise ValueError(
            f"weekday must be 0 (Monday)..6 (Sunday), got {value!r}. "
            f"For strftime('%w') / getDay() values use Weekday.from_sunday_zero()."
        ) from None
    
def _validate_time(value: str, field: str) -> str:
    """Check a zero-padded 'HH:MM' string; '24:00' is allowed only as end_time."""
    if not isinstance(value, str):
        raise ValueError(
            f"{field} must be a zero-padded 'HH:MM' string, "
            f"got {type(value).__name__}: {value!r}")
    if value == END_OF_DAY:
        if field != "end_time":
            raise ValueError(f"{field} cannot be '24:00' (only valid as end_time)")
        return value
    if not _TIME_RE.fullmatch(value):
        raise ValueError(
            f"{field} must be 'HH:MM' from '00:00' to '23:59' "
            f"(or '24:00' for end_time), got {value!r}")
    return value
 
 
def _validate_slot(start_time: str, end_time: str) -> tuple[str, str]:
    """Validate both times and that end is after start. Returns (start, end)."""
    start = _validate_time(start_time, "start_time")
    end = _validate_time(end_time, "end_time")
    if end == "00:00":
        raise ValueError("end_time '00:00' is ambiguous; use '24:00' for end-of-day")
    if end <= start:
        raise ValueError(
            f"end_time ({end}) must be later than start_time ({start}); "
            f"slots cannot cross midnight, split them across two weekdays")
    return start, end
 
 
def _merge_intervals(intervals):
    """Merge overlapping or touching (start, end) pairs into sorted, disjoint ones."""
    merged = []
    for start, end in sorted(intervals):
        if merged and start <= merged[-1][1]:
            if end > merged[-1][1]:
                merged[-1] = (merged[-1][0], end)
        else:
            merged.append((start, end))
    return merged
 
 
def _intersect(a, b):
    out = []
    i = j = 0
    while i < len(a) and j < len(b):
        start = max(a[i][0], b[j][0])
        end = min(a[i][1], b[j][1])
        if start < end:
            out.append((start, end))
        if a[i][1] < b[j][1]:
            i += 1
        else:
            j += 1
    return out

# --------------------------------------------------------------------------
# libsql adapters
# libsql returns plain tuples (no sqlite3.Row). These thin wrappers turn rows
# into dicts so every subclass keeps using r["col"] and dict(r) unchanged.
# --------------------------------------------------------------------------
class _Cursor:
    def __init__(self, raw):
        self._raw = raw

    def fetchone(self):
        return Database._fetchone(self._raw)

    def fetchall(self):
        return Database._fetchall(self._raw)

    def __iter__(self):
        return iter(self.fetchall())

    @property
    def lastrowid(self):
        return self._raw.lastrowid

    @property
    def rowcount(self):
        return self._raw.rowcount


class _Connection:
    _READ_VERBS = ("SELECT", "PRAGMA", "EXPLAIN")

    def __init__(self, raw):
        self._raw = raw
        self.wrote = False          # True once anything other than a read ran

    def execute(self, sql, params=()):
        verb = sql.lstrip().split(None, 1)[0].upper() if sql.strip() else ""
        if verb not in self._READ_VERBS:
            self.wrote = True
        return _Cursor(self._raw.execute(sql, params))

    def executescript(self, script):
        self.wrote = True
        self._raw.executescript(script)

    def commit(self):
        self._raw.commit()

    def rollback(self):
        self._raw.rollback()

    def sync(self):
        self._raw.sync()

    def close(self):
        close = getattr(self._raw, "close", None)
        if close:
            close()


# --------------------------------------------------------------------------
# Base class
# --------------------------------------------------------------------------
class Database:
    """
    One subclass = one table.

    Subclasses define:
        table_name       : str
        schema           : the body of CREATE TABLE (columns + constraints)
        triggers         : tuple of CREATE TRIGGER statements for this table
        required_columns : {name: (type, constraints)} added later with
                           ALTER TABLE. Use for columns added AFTER release.
                           (ALTER cannot add UNIQUE or non-constant defaults.)

    Construction:
        UserDB(cfg)                    creates its own table (handy in tests)
        UserDB(cfg, auto_init=False)   skips DDL; init_all() creates every
                                       table in one batch instead.
    """
    table_name = None
    schema = "id INTEGER PRIMARY KEY AUTOINCREMENT"
    triggers = ()
    required_columns = {}

    def __init__(self, cfg, auto_init: bool = True):
        self.cfg = _try_get_db_config(cfg)
        assert self.cfg, "Cannot find database configuration."
        self._conn_cfg = _resolve_connection(self.cfg)
        self.path = self._conn_cfg["target"]          # kept for compatibility

        if not (self.table_name and self.table_name.isidentifier()):
            raise ValueError(f"Invalid table name: {self.table_name}")

        self.columns = []
        if self._conn_cfg["is_local"]:
            Path(self.path).parent.mkdir(parents=True, exist_ok=True)
        if auto_init:
            self._init_db()
            self._sync_columns()

    # ---- row helpers -----------------------------------------------------
    @staticmethod
    def _fetchone(cur):
        """Next row of a raw libsql cursor as a dict, or None."""
        row = cur.fetchone()
        if row is None:
            return None
        return dict(zip([c[0] for c in cur.description], row))

    @staticmethod
    def _fetchall(cur):
        """All remaining rows of a raw libsql cursor as a list of dicts."""
        names = [c[0] for c in cur.description] if cur.description else []
        return [dict(zip(names, r)) for r in cur.fetchall()]

    # ---- connection ------------------------------------------------------
    def _open_raw(self):
        c = self._conn_cfg
        kwargs = {}
        if c["auth_token"]:
            kwargs["auth_token"] = c["auth_token"]
        if c["sync_url"]:
            kwargs["sync_url"] = c["sync_url"]
        return libsql.connect(c["target"], **kwargs)

    @contextmanager
    def _connect(self):
        conn = _Connection(self._open_raw())
        try:
            conn.execute("PRAGMA foreign_keys = ON")
            yield conn
            conn.commit()
            # Embedded replica: push local writes to Turso after they commit.
            if self._conn_cfg["is_replica"] and conn.wrote:
                conn.sync()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    # ---- schema ----------------------------------------------------------
    @classmethod
    def ddl_statements(cls):
        """CREATE TABLE plus this table's triggers, ready to run."""
        return [f"CREATE TABLE IF NOT EXISTS {cls.table_name} ({cls.schema})",
                *cls.triggers]

    def _init_db(self):
        # No journal_mode pragma: WAL is a local-file concept and has no
        # meaning for Turso.
        with self._connect() as conn:
            for stmt in self.ddl_statements():
                conn.execute(stmt)

    def _get_columns(self):
        with self._connect() as conn:
            rows = conn.execute(
                f"PRAGMA table_info({self.table_name})").fetchall()
        self.columns = [r["name"] for r in rows]
        return self.columns

    def new_column(self, column_name, data_type, constraints=""):
        if not column_name.isidentifier():
            raise ValueError(f"Invalid column name: {column_name}")
        if column_name in self._get_columns():
            raise ColumnExistError(
                f"Failed to append new column: duplicate column '{column_name}'")

        with self._connect() as conn:
            conn.execute(
                f"ALTER TABLE {self.table_name} "
                f"ADD COLUMN {column_name} {data_type} {constraints}"
            )
        self._get_columns()

    def _sync_columns(self):
        existing = set(self._get_columns())
        for name, (typ, cons) in self.required_columns.items():
            if name not in existing:
                self.new_column(name, typ, cons)

    def _check_columns(self, names):
        if not self.columns:            # lazy: filled on first use after init_all
            self._get_columns()
        bad = set(names) - set(self.columns)
        if bad:
            raise ValueError(f"Unknown columns for {self.table_name}: {bad}")

    # ---- shared CRUD -----------------------------------------------------
    def get(self, id):
        try:
            id = int(id)
        except (TypeError, ValueError):
            return None
        with self._connect() as conn:
            row = conn.execute(
                f"SELECT * FROM {self.table_name} WHERE id = ?", (id,)
            ).fetchone()
        return dict(row) if row else None

    def all(self):
        with self._connect() as conn:
            rows = conn.execute(
                f"SELECT * FROM {self.table_name} ORDER BY id").fetchall()
        return [dict(r) for r in rows]

    def find(self, **conditions):
        """find(user_id=3, is_active=1) -> list of dicts (AND-ed equality)."""
        if not conditions:
            return self.all()
        self._check_columns(conditions)
        where = " AND ".join(f"{k} = ?" for k in conditions)
        with self._connect() as conn:
            rows = conn.execute(
                f"SELECT * FROM {self.table_name} WHERE {where} ORDER BY id",
                tuple(conditions.values()),
            ).fetchall()
        return [dict(r) for r in rows]

    def find_one(self, **conditions):
        rows = self.find(**conditions)
        return rows[0] if rows else None

    def insert(self, **fields):
        self._check_columns(fields)
        cols = ", ".join(fields)
        marks = ", ".join("?" * len(fields))
        with self._connect() as conn:
            cur = conn.execute(
                f"INSERT INTO {self.table_name} ({cols}) VALUES ({marks})",
                tuple(fields.values()),
            )
            return cur.lastrowid

    def update(self, id, **fields):
        if not fields:
            return False
        self._check_columns(fields)
        if "id" in fields:
            raise ValueError("Cannot update id")
        sets = ", ".join(f"{k} = ?" for k in fields)
        with self._connect() as conn:
            cur = conn.execute(
                f"UPDATE {self.table_name} SET {sets} WHERE id = ?",
                (*fields.values(), id),
            )
            return cur.rowcount > 0

    def set(self, id, column_name, value):
        return self.update(id, **{column_name: value})

    def delete(self, id):
        with self._connect() as conn:
            cur = conn.execute(
                f"DELETE FROM {self.table_name} WHERE id = ?", (id,))
            return cur.rowcount > 0


# --------------------------------------------------------------------------
# users
# --------------------------------------------------------------------------
class UserDB(Database):
    table_name = "users"
    schema = """
        id                   INTEGER PRIMARY KEY AUTOINCREMENT,
        email                TEXT NOT NULL UNIQUE,
        username             TEXT UNIQUE,
        password_hash        TEXT NOT NULL,
        display_name         TEXT NOT NULL DEFAULT '',
        affiliation          TEXT,
        major                TEXT,
        year                 INTEGER NOT NULL DEFAULT 2026,
        role                 TEXT,
        experience_level     TEXT NOT NULL DEFAULT 'Menengah',
        availability_summary TEXT,
        contact              TEXT,
        whatsapp             TEXT UNIQUE,
        portfolio            TEXT,
        photo                TEXT,
        is_active            INTEGER NOT NULL DEFAULT 1,
        is_admin             INTEGER NOT NULL DEFAULT 0,
        created_at           TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
    """

    @staticmethod
    def hash_password(plain_password: str) -> str:
        """Hash a password with bcrypt after validating non-empty and <= 72 UTF-8 bytes."""
        if not isinstance(plain_password, str) or not plain_password:
            raise ValueError("Password cannot be empty")
        pw_bytes = plain_password.encode("utf-8")
        if len(pw_bytes) > 72:
            raise ValueError("Password cannot exceed 72 UTF-8 bytes")
        return bcrypt.hashpw(pw_bytes, bcrypt.gensalt()).decode("utf-8")

    def register(self, email: str, password: str, display_name: str = "",
                 affiliation: str | None = None, username: str | None = None,
                 **profile_fields):
        """Normalize email, hash password with bcrypt, and insert user + profile atomically."""
        norm_email = (email or "").strip().lower()
        if not norm_email or "@" not in norm_email:
            raise ValueError(f"Invalid email address: {email!r}")

        norm_username = (username or "").strip() or norm_email.split("@", 1)[0]
        password_hash = self.hash_password(password)

        # Store NULL, not '', for optional UNIQUE / nullable profile columns.
        fields = {
            "email": norm_email,
            "username": norm_username,
            "password_hash": password_hash,
            "display_name": (display_name or "").strip() or norm_username,
            "affiliation": (affiliation or "").strip() or None,
        }
        for key, value in profile_fields.items():
            if isinstance(value, str):
                cleaned = value.strip()
                fields[key] = cleaned if cleaned else None
            else:
                fields[key] = value

        return self.insert(**fields)

    def get_by_email(self, email: str):
        norm = (email or "").strip().lower()
        return self.find_one(email=norm) if norm else None

    def get_by_username(self, username: str):
        clean = (username or "").strip()
        return self.find_one(username=clean) if clean else None

    def verify_password(self, email: str, plain_password: str) -> dict | None:
        """Return user dict if email exists and password matches, else None."""
        if not isinstance(plain_password, str) or not plain_password:
            return None
        pw_bytes = plain_password.encode("utf-8")
        if len(pw_bytes) > 72:
            return None
        user = self.get_by_email(email)
        if not user:
            return None
        stored_hash = user.get("password_hash") or ""
        if not stored_hash:
            return None
        if bcrypt.checkpw(pw_bytes, stored_hash.encode("utf-8")):
            return user
        return None

    def deactivate(self, user_id):
        return self.set(user_id, "is_active", 0)


# --------------------------------------------------------------------------
# competitions
# --------------------------------------------------------------------------
class CompetitionDB(Database):
    table_name = "competitions"
    schema = """
        id                    INTEGER PRIMARY KEY AUTOINCREMENT,
        title                 TEXT NOT NULL UNIQUE,
        category              TEXT NOT NULL,
        organizer             TEXT NOT NULL DEFAULT 'Penyelenggara Nasional',
        description           TEXT NOT NULL DEFAULT '',
        created_by            INTEGER REFERENCES users(id) ON DELETE SET NULL,
        created_at            TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
        registration_deadline TEXT NOT NULL,
        is_open               INTEGER NOT NULL DEFAULT 1,
        min_team_size         INTEGER NOT NULL DEFAULT 2
                              CHECK (min_team_size >= 2),
        team_size_range       INTEGER NOT NULL DEFAULT 0
                              CHECK (team_size_range >= 0)
    """

    @staticmethod
    def normalize_deadline(deadline) -> str:
        """Normalize 'YYYY-MM-DD' or date to 'YYYY-MM-DD 23:59:59' UTC string."""
        if isinstance(deadline, date):
            return f"{deadline.isoformat()} 23:59:59"
        if not isinstance(deadline, str):
            raise ValueError(f"Invalid registration_deadline: {deadline!r}")
        clean = deadline.strip()
        if re.fullmatch(r"\d{4}-\d{2}-\d{2}", clean):
            return f"{clean} 23:59:59"
        if re.fullmatch(r"\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}", clean):
            return clean
        raise ValueError(
            f"registration_deadline must be 'YYYY-MM-DD' or "
            f"'YYYY-MM-DD HH:MM:SS', got {deadline!r}"
        )

    def create(self, title: str, category: str, registration_deadline,
               organizer: str = "Penyelenggara Nasional",
               description: str = "", created_by=None,
               is_open: int = 1, min_team_size: int = 2,
               team_size_range: int = 0):
        """Create a competition after normalizing registration_deadline."""
        return self.insert(
            title=title.strip(),
            category=category.strip(),
            organizer=(organizer or "Penyelenggara Nasional").strip(),
            description=(description or "").strip(),
            created_by=created_by,
            registration_deadline=self.normalize_deadline(registration_deadline),
            is_open=int(bool(is_open)),
            min_team_size=int(min_team_size),
            team_size_range=int(team_size_range),
        )

    @staticmethod
    def max_team_size(comp) -> int:
        """
        Return the largest allowed team size for a competition.

        A competition stores a minimum size and a range on top of it, so
        max = min_team_size + team_size_range.

        Args:
            comp (dict): a competition row, e.g. from CompetitionDB.get().
                Must contain "min_team_size" and "team_size_range".

        Returns:
            int: maximum number of members per team.

        Example:
            min_team_size=3, team_size_range=2  ->  5  (teams of 3 to 5)
        """
        return comp["min_team_size"] + comp["team_size_range"]

    def get_open_competition(self):
        """Open and before the deadline (both stored as UTC 'YYYY-MM-DD HH:MM:SS')."""
        with self._connect() as conn:
            rows = conn.execute("""
                SELECT * FROM competitions
                WHERE is_open = 1 AND registration_deadline > CURRENT_TIMESTAMP
                ORDER BY registration_deadline
            """).fetchall()
        return [dict(r) for r in rows]

    def can_register(self, competition_id):
        with self._connect() as conn:
            row = conn.execute("""
                SELECT 1 FROM competitions
                WHERE id = ? AND is_open = 1
                  AND registration_deadline > CURRENT_TIMESTAMP
            """, (competition_id,)).fetchone()
        return row is not None

    def close(self, competition_id):
        return self.set(competition_id, "is_open", 0)


# --------------------------------------------------------------------------
# competition_roles & competition_skills  (normalized child tables)
# --------------------------------------------------------------------------
class CompetitionRoleDB(Database):
    table_name = "competition_roles"
    schema = """
        id             INTEGER PRIMARY KEY AUTOINCREMENT,
        competition_id INTEGER NOT NULL
                       REFERENCES competitions(id) ON DELETE CASCADE,
        role_name      TEXT NOT NULL,
        UNIQUE (competition_id, role_name)
    """

    def add_role(self, competition_id, role_name: str):
        clean = role_name.strip()
        if not clean:
            raise ValueError("role_name cannot be empty")
        return self.insert(competition_id=competition_id, role_name=clean)

    def list_for_competition(self, competition_id):
        return self.find(competition_id=competition_id)

    def remove_role(self, competition_id, role_name: str):
        with self._connect() as conn:
            cur = conn.execute(
                "DELETE FROM competition_roles "
                "WHERE competition_id = ? AND role_name = ?",
                (competition_id, role_name.strip()),
            )
            return cur.rowcount > 0


class CompetitionSkillDB(Database):
    table_name = "competition_skills"
    schema = """
        id              INTEGER PRIMARY KEY AUTOINCREMENT,
        competition_id  INTEGER NOT NULL
                        REFERENCES competitions(id) ON DELETE CASCADE,
        skill_name      TEXT NOT NULL COLLATE NOCASE,
        min_proficiency INTEGER NOT NULL DEFAULT 1
                        CHECK (min_proficiency BETWEEN 1 AND 4),
        UNIQUE (competition_id, skill_name)
    """

    def set_skill(self, competition_id, skill_name: str, min_proficiency: int = 1):
        clean = skill_name.strip()
        if not clean:
            raise ValueError("skill_name cannot be empty")
        with self._connect() as conn:
            conn.execute("""
                INSERT INTO competition_skills (competition_id, skill_name, min_proficiency)
                VALUES (?, ?, ?)
                ON CONFLICT(competition_id, skill_name) DO UPDATE SET
                    min_proficiency = excluded.min_proficiency
            """, (competition_id, clean, int(min_proficiency)))

    def list_for_competition(self, competition_id):
        return self.find(competition_id=competition_id)

    def remove_skill(self, competition_id, skill_name: str):
        with self._connect() as conn:
            cur = conn.execute(
                "DELETE FROM competition_skills "
                "WHERE competition_id = ? AND skill_name = ?",
                (competition_id, skill_name.strip()),
            )
            return cur.rowcount > 0


# --------------------------------------------------------------------------
# participants  (link: user <-> competition)
# --------------------------------------------------------------------------
class ParticipantDB(Database):
    table_name = "participants"
    schema = """
        id             INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id        INTEGER NOT NULL
                       REFERENCES users(id) ON DELETE CASCADE,
        competition_id INTEGER NOT NULL
                       REFERENCES competitions(id) ON DELETE CASCADE,
        is_in_team     INTEGER NOT NULL DEFAULT 0,
        created_at     TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
        UNIQUE (user_id, competition_id)
    """

    def join(self, user_id, competition_id):
        """Raises a DB_CONSTRAINT_ERRORS exception if already joined."""
        return self.insert(user_id=user_id, competition_id=competition_id)

    def leave(self, user_id, competition_id):
        with self._connect() as conn:
            cur = conn.execute(
                "DELETE FROM participants WHERE user_id = ? AND competition_id = ?",
                (user_id, competition_id),
            )
            return cur.rowcount > 0

    def is_joined(self, user_id, competition_id):
        return self.find_one(user_id=user_id,
                             competition_id=competition_id) is not None

    def list_for_competition(self, competition_id, only_unteamed=False):
        """Participants joined with user info."""
        query = """
            SELECT p.id AS participant_id, p.user_id, p.is_in_team,
                   u.username, u.display_name, u.affiliation
            FROM participants p
            JOIN users u ON u.id = p.user_id
            WHERE p.competition_id = ?
        """
        if only_unteamed:
            query += " AND p.is_in_team = 0"
        with self._connect() as conn:
            rows = conn.execute(query + " ORDER BY p.id",
                                (competition_id,)).fetchall()
        return [dict(r) for r in rows]

    def competitions_of_user(self, user_id):
        with self._connect() as conn:
            rows = conn.execute("""
                SELECT c.* FROM competitions c
                JOIN participants p ON p.competition_id = c.id
                WHERE p.user_id = ?
                ORDER BY c.registration_deadline
            """, (user_id,)).fetchall()
        return [dict(r) for r in rows]


# --------------------------------------------------------------------------
# skills  (what each user can do, 1-4)
# --------------------------------------------------------------------------
class SkillDB(Database):
    table_name = "skills"
    LEVEL_LABELS = {
        1: "Pemula",
        2: "Menengah",
        3: "Mahir",
        4: "Expert",
    }
    LABEL_TO_LEVEL = {label.lower(): level for level, label in LEVEL_LABELS.items()}

    schema = """
        id          INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id     INTEGER NOT NULL
                    REFERENCES users(id) ON DELETE CASCADE,
        skill_name  TEXT NOT NULL COLLATE NOCASE,
        proficiency INTEGER NOT NULL DEFAULT 1
                    CHECK (proficiency BETWEEN 1 AND 4),
        UNIQUE (user_id, skill_name)
    """

    @classmethod
    def level_to_label(cls, level: int) -> str:
        """Convert proficiency integer (1..4) to its Indonesian label."""
        if isinstance(level, bool) or not isinstance(level, int) or level not in cls.LEVEL_LABELS:
            raise ValueError(f"Proficiency level must be 1..4, got {level!r}")
        return cls.LEVEL_LABELS[level]

    @classmethod
    def label_to_level(cls, value) -> int:
        """Convert proficiency label or integer (1..4) to an integer 1..4."""
        if isinstance(value, int) and not isinstance(value, bool):
            if value in cls.LEVEL_LABELS:
                return value
            raise ValueError(f"Proficiency level must be 1..4, got {value!r}")
        if isinstance(value, str):
            key = value.strip().lower()
            if key in cls.LABEL_TO_LEVEL:
                return cls.LABEL_TO_LEVEL[key]
            if key.isdigit() and int(key) in cls.LEVEL_LABELS:
                return int(key)
        raise ValueError(f"Unknown proficiency level or label: {value!r}")

    def set_skill(self, user_id, skill_name, proficiency):
        """Add the skill, or update its level (1..4 or label) if it exists."""
        level = self.label_to_level(proficiency)
        with self._connect() as conn:
            conn.execute("""
                INSERT INTO skills (user_id, skill_name, proficiency)
                VALUES (?, ?, ?)
                ON CONFLICT(user_id, skill_name)
                DO UPDATE SET proficiency = excluded.proficiency
            """, (user_id, skill_name.strip(), level))

    def for_user(self, user_id):
        """
        Return all skills belonging to one user.

        Shortcut for self.find(user_id=user_id).

        Args:
            user_id (int): id of the user in the users table.

        Returns:
            list[dict]: one dict per skill row, ordered by id, e.g.
                [{"id": 1, "user_id": 3, "skill_name": "python", "proficiency": 3}]
                Empty list if the user has no skills.
        """
        return self.find(user_id=user_id)

    def remove_skill(self, user_id, skill_name):
        with self._connect() as conn:
            cur = conn.execute(
                "DELETE FROM skills WHERE user_id = ? AND skill_name = ?",
                (user_id, skill_name.strip()),
            )
            return cur.rowcount > 0

    def users_with_skill(self, skill_name, min_level=1):
        with self._connect() as conn:
            rows = conn.execute("""
                SELECT s.user_id, u.username, s.proficiency
                FROM skills s JOIN users u ON u.id = s.user_id
                WHERE s.skill_name = ? AND s.proficiency >= ?
                ORDER BY s.proficiency DESC
            """, (skill_name.strip(), min_level)).fetchall()
        return [dict(r) for r in rows]


# --------------------------------------------------------------------------
# availability  (weekly recurring slots)
# TODO(hariszidan-ui): Extensive testing on this class interaction
# --------------------------------------------------------------------------
class TimeAvailabilityDB(Database):
    table_name = "availabilities"
    schema = """
        id         INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id    INTEGER NOT NULL
                   REFERENCES users(id) ON DELETE CASCADE,
        weekday    INTEGER NOT NULL
                   CHECK (typeof(weekday) = 'integer' AND weekday BETWEEN 0 AND 6),
        start_time TEXT NOT NULL
                   CHECK (start_time GLOB '[01][0-9]:[0-5][0-9]'
                          OR start_time GLOB '2[0-3]:[0-5][0-9]'),
        end_time   TEXT NOT NULL
                   CHECK (end_time GLOB '[01][0-9]:[0-5][0-9]'
                          OR end_time GLOB '2[0-3]:[0-5][0-9]'
                          OR end_time = '24:00'),
        CHECK (end_time > start_time),
        UNIQUE (user_id, weekday, start_time)
    """
 
    # Reject rows that overlap or touch another row of the same (user, weekday).
    # add_slot() deletes those rows first, so it never trips this.
    triggers = (
        """
        CREATE TRIGGER IF NOT EXISTS availabilities_no_overlap_ins
        BEFORE INSERT ON availabilities
        WHEN EXISTS (
            SELECT 1 FROM availabilities
            WHERE user_id = NEW.user_id AND weekday = NEW.weekday
              AND start_time <= NEW.end_time AND end_time >= NEW.start_time
        )
        BEGIN
            SELECT RAISE(ABORT, 'availability overlaps or touches an existing slot');
        END
        """,
        """
        CREATE TRIGGER IF NOT EXISTS availabilities_no_overlap_upd
        BEFORE UPDATE OF user_id, weekday, start_time, end_time ON availabilities
        WHEN EXISTS (
            SELECT 1 FROM availabilities
            WHERE id != NEW.id
              AND user_id = NEW.user_id AND weekday = NEW.weekday
              AND start_time <= NEW.end_time AND end_time >= NEW.start_time
        )
        BEGIN
            SELECT RAISE(ABORT, 'availability overlaps or touches an existing slot');
        END
        """,
    )
 
    def _merge_and_insert_slot(self, user_id, day: int, start: str, end: str):
        with self._connect() as conn:
            touching = conn.execute("""
                SELECT id, start_time, end_time FROM availabilities
                WHERE user_id = ? AND weekday = ?
                  AND start_time <= ? AND end_time >= ?
            """, (user_id, day, end, start)).fetchall()

            if touching:
                start = min([start] + [r["start_time"] for r in touching])
                end = max([end] + [r["end_time"] for r in touching])
                marks = ",".join("?" * len(touching))
                conn.execute(
                    f"DELETE FROM availabilities WHERE id IN ({marks})",
                    [r["id"] for r in touching],
                )

            cur = conn.execute(
                "INSERT INTO availabilities "
                "(user_id, weekday, start_time, end_time) VALUES (?, ?, ?, ?)",
                (user_id, day, start, end),
            )
            return {"id": cur.lastrowid, "user_id": user_id, "weekday": day,
                    "start_time": start, "end_time": end}

    # Use add_slot() instead of insert() when dealing with AvailabilityDB
    def add_slot(self, user_id, weekday, start_time, end_time):
        """
        Insert a weekly slot, merging touching/overlapping slots.
        Retries once on DB_CONSTRAINT_ERRORS if a concurrent insert trips the
        overlap trigger between the read and insert.
        """
        day = int(_coerce_weekday(weekday))
        start, end = _validate_slot(start_time, end_time)

        try:
            return self._merge_and_insert_slot(user_id, day, start, end)
        except DB_CONSTRAINT_ERRORS as exc:
            if not _is_constraint_error(exc):
                raise
            return self._merge_and_insert_slot(user_id, day, start, end)
 
    def clear_user(self, user_id):
        with self._connect() as conn:
            cur = conn.execute(
                "DELETE FROM availabilities WHERE user_id = ?", (user_id,))
            return cur.rowcount
 
    def for_user(self, user_id):
        with self._connect() as conn:
            rows = conn.execute("""
                SELECT * FROM availabilities
                WHERE user_id = ? ORDER BY weekday, start_time
            """, (user_id,)).fetchall()
        return [dict(r) for r in rows]
 
    def _load_windows(self, user_ids):
        # {user_id: {weekday: [(start, end), ...]}}; re-merged in memory so rows
        # written before the triggers existed still give correct results.
        marks = ",".join("?" * len(user_ids))
        with self._connect() as conn:
            rows = conn.execute(
                f"SELECT user_id, weekday, start_time, end_time "
                f"FROM availabilities WHERE user_id IN ({marks})",
                list(user_ids),
            ).fetchall()
 
        raw = {uid: {} for uid in user_ids}
        for r in rows:
            raw[r["user_id"]].setdefault(r["weekday"], []).append(
                (r["start_time"], r["end_time"]))
        return {
            uid: {day: _merge_intervals(ivs) for day, ivs in days.items()}
            for uid, days in raw.items()
        }
 
    def common_overlap(self, user_ids):
        """
        Windows where ALL users are free: [(Weekday, 'HH:MM', 'HH:MM'), ...],
        sorted, with no duplicates. Duplicate ids are ignored, and windows that
        only touch at an endpoint don't count. Raises TypeError if user_ids is a str.
        """
        if isinstance(user_ids, (str, bytes)):
            raise TypeError("user_ids must be an iterable of user ids, not a string")
        ids = list(dict.fromkeys(user_ids))   # dedupe, keep order
        if not ids:
            return []
 
        windows = self._load_windows(ids)
        shared = windows[ids[0]]
        for uid in ids[1:]:
            other = windows[uid]
            shared = {
                day: common
                for day in shared.keys() & other.keys()
                if (common := _intersect(shared[day], other[day]))
            }
            if not shared:
                return []
 
        return [(Weekday(day), start, end)
                for day in sorted(shared)
                for start, end in shared[day]]
 
    def overlap(self, user_a, user_b):
        return self.common_overlap([user_a, user_b])
 


# --------------------------------------------------------------------------
# teams
# --------------------------------------------------------------------------
class TeamDB(Database):
    table_name = "teams"
    schema = """
        id                INTEGER PRIMARY KEY AUTOINCREMENT,
        competition_id    INTEGER NOT NULL
                          REFERENCES competitions(id) ON DELETE CASCADE,
        name              TEXT NOT NULL,
        created_by        INTEGER REFERENCES users(id) ON DELETE SET NULL,
        contact           TEXT,
        max_size_override INTEGER,
        created_at        TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
        UNIQUE (competition_id, name)
    """

    def create(self, competition_id, name, created_by=None,
               contact=None, max_size_override=None):
        return self.insert(
            competition_id=competition_id,
            name=name.strip(),
            created_by=created_by,
            contact=(contact or "").strip() or None,
            max_size_override=max_size_override,
        )

    def for_competition(self, competition_id):
        return self.find(competition_id=competition_id)


# --------------------------------------------------------------------------
# team_roles_needed  (open roles per team)
# --------------------------------------------------------------------------
class TeamRoleDB(Database):
    table_name = "team_roles_needed"
    schema = """
        id        INTEGER PRIMARY KEY AUTOINCREMENT,
        team_id   INTEGER NOT NULL
                  REFERENCES teams(id) ON DELETE CASCADE,
        role_name TEXT NOT NULL,
        is_filled INTEGER NOT NULL DEFAULT 0,
        UNIQUE (team_id, role_name)
    """

    def add_role(self, team_id, role_name: str):
        clean = role_name.strip()
        if not clean:
            raise ValueError("role_name cannot be empty")
        return self.insert(team_id=team_id, role_name=clean)

    def mark_filled(self, team_id, role_name: str, is_filled: bool = True):
        with self._connect() as conn:
            cur = conn.execute(
                "UPDATE team_roles_needed SET is_filled = ? "
                "WHERE team_id = ? AND role_name = ?",
                (1 if is_filled else 0, team_id, role_name.strip()),
            )
            return cur.rowcount > 0

    def list_for_team(self, team_id, only_open: bool = False):
        if only_open:
            return self.find(team_id=team_id, is_filled=0)
        return self.find(team_id=team_id)

    def remove_role(self, team_id, role_name: str):
        with self._connect() as conn:
            cur = conn.execute(
                "DELETE FROM team_roles_needed "
                "WHERE team_id = ? AND role_name = ?",
                (team_id, role_name.strip()),
            )
            return cur.rowcount > 0


# --------------------------------------------------------------------------
# team members  (link: participant <-> team)
# --------------------------------------------------------------------------
class TeamMemberDB(Database):
    table_name = "team_members"
    schema = """
        id             INTEGER PRIMARY KEY AUTOINCREMENT,
        team_id        INTEGER NOT NULL
                       REFERENCES teams(id) ON DELETE CASCADE,
        participant_id INTEGER NOT NULL UNIQUE
                       REFERENCES participants(id) ON DELETE CASCADE,
        role           TEXT NOT NULL DEFAULT 'member',
        joined_at      TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
    """
    # participant_id is UNIQUE: a participant (user in ONE competition)
    # can only be in one team.

    @staticmethod
    def _fetch_team_and_check_cap(conn, team_id):
        team = conn.execute("""
            SELECT t.competition_id, t.max_size_override,
                   c.min_team_size, c.team_size_range
            FROM teams t JOIN competitions c ON c.id = t.competition_id
            WHERE t.id = ?
        """, (team_id,)).fetchone()
        if team is None:
            raise ValueError("Team not found")

        cap = (
            team["max_size_override"]
            if team["max_size_override"] is not None
            else team["min_team_size"] + team["team_size_range"]
        )
        size = conn.execute(
            "SELECT COUNT(*) AS n FROM team_members WHERE team_id = ?",
            (team_id,),
        ).fetchone()["n"]
        if size >= cap:
            raise ValueError("Team is full")
        return team

    @staticmethod
    def _insert_member_row(conn, team_id, participant_id, role):
        conn.execute(
            "INSERT INTO team_members (team_id, participant_id, role) "
            "VALUES (?, ?, ?)", (team_id, participant_id, role))
        conn.execute(
            "UPDATE participants SET is_in_team = 1 WHERE id = ?",
            (participant_id,))

    def add_member(self, team_id, participant_id, role="member"):
        """
        Adds the member and flags participants.is_in_team in ONE transaction.
        Enforces teams.max_size_override or competition max_team_size.
        Raises ValueError if the team is full or the competitions differ.
        """
        with self._connect() as conn:
            team = self._fetch_team_and_check_cap(conn, team_id)

            part = conn.execute(
                "SELECT competition_id FROM participants WHERE id = ?",
                (participant_id,),
            ).fetchone()
            if part is None or part["competition_id"] != team["competition_id"]:
                raise ValueError("Participant is not in this team's competition")

            self._insert_member_row(conn, team_id, participant_id, role)

    def add_user(self, team_id, user_id, role="member"):
        """
        Atomically ensure a participants row exists (INSERT OR IGNORE),
        enforce team capacity, add to team_members, and set is_in_team = 1.
        """
        with self._connect() as conn:
            team = self._fetch_team_and_check_cap(conn, team_id)
            comp_id = team["competition_id"]

            conn.execute(
                "INSERT OR IGNORE INTO participants (user_id, competition_id) "
                "VALUES (?, ?)", (user_id, comp_id))
            part = conn.execute(
                "SELECT id FROM participants WHERE user_id = ? AND competition_id = ?",
                (user_id, comp_id),
            ).fetchone()
            self._insert_member_row(conn, team_id, part["id"], role)
            return part["id"]

    def remove_member(self, participant_id):
        with self._connect() as conn:
            cur = conn.execute(
                "DELETE FROM team_members WHERE participant_id = ?",
                (participant_id,))
            conn.execute(
                "UPDATE participants SET is_in_team = 0 WHERE id = ?",
                (participant_id,))
            return cur.rowcount > 0

    def members(self, team_id):
        with self._connect() as conn:
            rows = conn.execute("""
                SELECT tm.participant_id, tm.role, p.user_id,
                       u.username, u.display_name
                FROM team_members tm
                JOIN participants p ON p.id = tm.participant_id
                JOIN users u ON u.id = p.user_id
                WHERE tm.team_id = ?
                ORDER BY tm.id
            """, (team_id,)).fetchall()
        return [dict(r) for r in rows]

    def is_complete(self, team_id):
        """True once the team has at least min_team_size members."""
        with self._connect() as conn:
            row = conn.execute("""
                SELECT (SELECT COUNT(*) FROM team_members WHERE team_id = t.id)
                       >= c.min_team_size AS ok
                FROM teams t JOIN competitions c ON c.id = t.competition_id
                WHERE t.id = ?
            """, (team_id,)).fetchone()
        return bool(row["ok"]) if row else False


# --------------------------------------------------------------------------
# Create everything in dependency order
# --------------------------------------------------------------------------
def init_all(cfg) -> dict:
    """
    Parents first, children after (foreign keys point at the parents).
    Builds every table object without touching the database, then creates all
    tables and triggers in ONE connection / ONE script.

        @st.cache_resource
        def get_dbs():
            return init_all(load_settings())
    """
    dbs = {
        "users":              UserDB(cfg, auto_init=False),
        "competitions":       CompetitionDB(cfg, auto_init=False),
        "competition_roles":  CompetitionRoleDB(cfg, auto_init=False),
        "competition_skills": CompetitionSkillDB(cfg, auto_init=False),
        "participants":       ParticipantDB(cfg, auto_init=False),
        "skills":             SkillDB(cfg, auto_init=False),
        "availability":       TimeAvailabilityDB(cfg, auto_init=False),
        "teams":              TeamDB(cfg, auto_init=False),
        "team_roles":         TeamRoleDB(cfg, auto_init=False),
        "team_members":       TeamMemberDB(cfg, auto_init=False),
    }

    statements = [stmt for db in dbs.values() for stmt in db.ddl_statements()]
    script = ";\n".join(s.strip().rstrip(";") for s in statements) + ";"

    first = next(iter(dbs.values()))
    with first._connect() as conn:          # one batch; sync() runs once on exit
        conn.executescript(script)

    for db in dbs.values():                 # no-op unless required_columns is set
        if db.required_columns:
            db._sync_columns()
    return dbs


def reset_all(cfg, allow_reset: bool = False) -> dict:
    """
    DEV/TEST ONLY: drop every table, then rebuild with init_all().
    Refuses to run unless allow_reset=True, so it can't wipe data by accident.
    """
    if not allow_reset:
        raise RuntimeError(
            "reset_all() drops all tables; pass allow_reset=True to confirm.")
    dbs = init_all(cfg)
    first = next(iter(dbs.values()))
    with first._connect() as conn:
        for db in reversed(list(dbs.values())):      # children before parents
            conn.execute(f"DROP TABLE IF EXISTS {db.table_name}")
    return init_all(cfg)


# TODO(@hariszidan-ui): build the data
# TODO(@hariszidan-ui): run test
if __name__ == "__main__":
    # Quick smoke test using a throwaway database
    demo_cfg = {"database": {"path": "data/demo_test.db"}}
    dbs = init_all(demo_cfg)

    uid = dbs["users"].register(
        "ada@example.com", "secret123", display_name="Ada", username="ada"
    )
    cid = dbs["competitions"].insert(
        title="Hack Night",
        category="Hackathon",
        registration_deadline="2099-01-01 00:00:00",
    )
    pid = dbs["participants"].join(uid, cid)
    dbs["skills"].set_skill(uid, "python", 3)
    dbs["availability"].add_slot(uid, 0, "18:00", "21:00")
    tid = dbs["teams"].create(cid, "Team A")
    dbs["team_members"].add_member(tid, pid)

    print(dbs["team_members"].members(tid))
    print(dbs["competitions"].get_open_competition())