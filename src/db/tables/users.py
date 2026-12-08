import random
import time
import bcrypt

from db.base import Database
from db.errors import (
    DB_CONSTRAINT_ERRORS,
    is_db_constraint_error,
    is_transient_db_error,
)

from utils.time import (
    Weekday,
    coerce_weekday,
    validate_time
)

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

    def _next_available_username(self, base_username: str, norm_email: str) -> str:
        """Pick `base_username` or `<base_username><n>` when another email already owns it."""
        candidate = base_username
        suffix = 2
        while True:
            existing = self.get_by_username(candidate)
            if existing is None or existing.get("email") == norm_email:
                return candidate
            candidate = f"{base_username}{suffix}"
            suffix += 1

    def register(self, email: str, password: str, display_name: str = "",
                 affiliation: str | None = None, username: str | None = None,
                 **profile_fields):
        """Normalize email, hash password with bcrypt, and insert user + profile atomically."""
        norm_email = (email or "").strip().lower()
        if not norm_email or "@" not in norm_email:
            raise ValueError(f"Invalid email address: {email!r}")

        explicit_username = (username or "").strip()
        base_username = explicit_username or norm_email.split("@", 1)[0]
        norm_username = (
            explicit_username
            if explicit_username
            else self._next_available_username(base_username, norm_email)
        )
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

        for attempt in range(5):
            try:
                return self.insert(**fields)
            except DB_CONSTRAINT_ERRORS as exc:
                if (
                    explicit_username
                    or attempt == 4
                    or not is_db_constraint_error(exc)
                    or self.get_by_email(norm_email) is not None
                ):
                    raise
                fields["username"] = self._next_available_username(base_username, norm_email)
                if not (display_name or "").strip():
                    fields["display_name"] = fields["username"]

    def get_by_email(self, email: str):
        norm = (email or "").strip().lower()
        return self.find_one(email=norm) if norm else None

    def get_by_username(self, username: str):
        clean = (username or "").strip()
        if not clean:
            return None

        def _op():
            with self._connect() as conn:
                row = conn.execute(
                    "SELECT * FROM users WHERE LOWER(username) = LOWER(?) ORDER BY id LIMIT 1",
                    (clean,),
                ).fetchone()
            return dict(row) if row else None

        return self._run_with_retry(_op)

    def verify_password(self, email: str, plain_password: str) -> dict | None:
        """Return user dict if email exists and password matches, else None."""
        if not isinstance(plain_password, str) or not plain_password:
            return None
        pw_bytes = plain_password.encode("utf-8")
        if len(pw_bytes) > 72:
            return None
        user = self.get_by_email(email)
        if not user or not user.get("is_active", 1):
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
        clean = skill_name.strip()

        def _op():
            with self._connect() as conn:
                conn.execute("""
                    INSERT INTO skills (user_id, skill_name, proficiency)
                    VALUES (?, ?, ?)
                    ON CONFLICT(user_id, skill_name)
                    DO UPDATE SET proficiency = excluded.proficiency
                """, (user_id, clean, level))

        self._run_with_retry(_op)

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
        clean = skill_name.strip()

        def _op():
            with self._connect() as conn:
                cur = conn.execute(
                    "DELETE FROM skills WHERE user_id = ? AND skill_name = ?",
                    (user_id, clean),
                )
                return cur.rowcount > 0

        return self._run_with_retry(_op)

    def users_with_skill(self, skill_name, min_level=1):
        clean = skill_name.strip()

        def _op():
            with self._connect() as conn:
                rows = conn.execute("""
                    SELECT s.user_id, u.username, s.proficiency
                    FROM skills s JOIN users u ON u.id = s.user_id
                    WHERE s.skill_name = ? AND s.proficiency >= ?
                    ORDER BY s.proficiency DESC
                """, (clean, min_level)).fetchall()
            return [dict(r) for r in rows]

        return self._run_with_retry(_op)


# --------------------------------------------------------------------------
# availability  (weekly recurring slots)
# --------------------------------------------------------------------------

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

def _validate_slot(start_time: str, end_time: str) -> tuple[str, str]:
    """Validate both times and that end is after start. Returns (start, end)."""
    start = validate_time(start_time, "start_time")
    end = validate_time(end_time, "end_time")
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
        Retries with jittered backoff when concurrent inserts collide on the
        overlap trigger or encounter transient remote Turso contention.
        """
        day = int(coerce_weekday(weekday))
        start, end = _validate_slot(start_time, end_time)

        max_attempts = 14
        for attempt in range(max_attempts):
            try:
                return self._merge_and_insert_slot(user_id, day, start, end)
            except Exception as exc:
                retryable = is_db_constraint_error(exc) or is_transient_db_error(exc)
                if attempt >= max_attempts - 1 or not retryable:
                    raise
                time.sleep(random.uniform(0.01, 0.035) * min(attempt + 1, 6))
 
    def clear_user(self, user_id):
        def _op():
            with self._connect() as conn:
                cur = conn.execute(
                    "DELETE FROM availabilities WHERE user_id = ?", (user_id,))
                return cur.rowcount

        return self._run_with_retry(_op)
 
    def for_user(self, user_id):
        def _op():
            with self._connect() as conn:
                rows = conn.execute("""
                    SELECT * FROM availabilities
                    WHERE user_id = ? ORDER BY weekday, start_time
                """, (user_id,)).fetchall()
            return [dict(r) for r in rows]

        return self._run_with_retry(_op)
 
    def _load_windows(self, user_ids):
        # {user_id: {weekday: [(start, end), ...]}}; re-merged in memory so rows
        # written before the triggers existed still give correct results.
        marks = ",".join("?" * len(user_ids))
        ids_list = list(user_ids)

        def _op():
            with self._connect() as conn:
                return conn.execute(
                    f"SELECT user_id, weekday, start_time, end_time "
                    f"FROM availabilities WHERE user_id IN ({marks})",
                    ids_list,
                ).fetchall()

        rows = self._run_with_retry(_op)
 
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