from pathlib import Path
from contextlib import contextmanager, nullcontext
import random
import threading
import time

try:                                   # official package name
    import libsql
except ImportError:                    # older releases shipped as libsql_experimental
    import libsql_experimental as libsql

from utils.getter import get_db_config

from db.connection import (
    ConnectionAdapter,
    _fetchall,
    _fetchone,
    resolve_db_connection,
)

from db.errors import ColumnExistError, is_transient_db_error

_LOCAL_DB_LOCKS: dict[str, threading.RLock] = {}
_LOCAL_DB_LOCKS_GUARD = threading.Lock()


def _get_local_db_lock(db_path: str) -> threading.RLock:
    """Return a re-entrant lock per resolved local SQLite path to avoid libsql GIL busy-wait deadlocks."""
    key = str(Path(db_path).resolve())
    with _LOCAL_DB_LOCKS_GUARD:
        lock = _LOCAL_DB_LOCKS.get(key)
        if lock is None:
            lock = threading.RLock()
            _LOCAL_DB_LOCKS[key] = lock
        return lock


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
        self.cfg = get_db_config(cfg)
        assert self.cfg, "Cannot find database configuration."
        self._conn_cfg = resolve_db_connection(self.cfg)
        self.path = self._conn_cfg["target"]          # kept for compatibility

        if not (self.table_name and self.table_name.isidentifier()):
            raise ValueError(f"Invalid table name: {self.table_name}")

        self.columns = []
        self._columns_lock = threading.Lock()
        if self._conn_cfg["is_local"]:
            Path(self.path).parent.mkdir(parents=True, exist_ok=True)
        if auto_init:
            self._init_db()
            self._sync_columns()

    # ---- row helpers -----------------------------------------------------
    _fetchone = staticmethod(_fetchone)
    _fetchall = staticmethod(_fetchall)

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
        guard = _get_local_db_lock(self.path) if self._conn_cfg["is_local"] else nullcontext()
        with guard:
            conn = ConnectionAdapter(self._open_raw())
            try:
                conn.execute("PRAGMA foreign_keys = ON")
                yield conn
                if conn.wrote:
                    conn.commit()
                # Embedded replica: push local writes to Turso after they commit.
                if self._conn_cfg["is_replica"] and conn.wrote:
                    conn.sync()
            except Exception:
                # Over remote Hrana/Turso, read-only or server-aborted streams
                # have no active transaction; never let rollback mask the real error.
                try:
                    conn.rollback()
                except Exception:
                    pass
                raise
            finally:
                try:
                    conn.close()
                except Exception:
                    pass

    def _run_with_retry(self, fn, retries: int = 6):
        """Execute fn(), retrying transient SQLite busy / remote Turso stream errors."""
        for attempt in range(retries):
            try:
                return fn()
            except Exception as exc:
                if attempt >= retries - 1 or not is_transient_db_error(exc):
                    raise
                delay = min(0.6, 0.03 * (2 ** attempt)) + random.uniform(0.005, 0.035)
                time.sleep(delay)

    # ---- schema ----------------------------------------------------------
    @classmethod
    def ddl_statements(cls):
        """CREATE TABLE plus this table's triggers, ready to run."""
        return [f"CREATE TABLE IF NOT EXISTS {cls.table_name} ({cls.schema})",
                *cls.triggers]

    def _init_db(self):
        # No journal_mode pragma: WAL is a local-file concept and has no
        # meaning for Turso.
        def _op():
            with self._connect() as conn:
                for stmt in self.ddl_statements():
                    conn.execute(stmt)

        self._run_with_retry(_op)

    def _get_columns(self):
        def _op():
            with self._connect() as conn:
                rows = conn.execute(
                    f"PRAGMA table_info({self.table_name})").fetchall()
            return [r["name"] for r in rows]

        self.columns = self._run_with_retry(_op)
        return self.columns

    def new_column(self, column_name, data_type, constraints=""):
        if not column_name.isidentifier():
            raise ValueError(f"Invalid column name: {column_name}")
        if column_name in self._get_columns():
            raise ColumnExistError(
                f"Failed to append new column: duplicate column '{column_name}'")

        def _op():
            with self._connect() as conn:
                conn.execute(
                    f"ALTER TABLE {self.table_name} "
                    f"ADD COLUMN {column_name} {data_type} {constraints}"
                )

        self._run_with_retry(_op)
        self._get_columns()

    def _sync_columns(self):
        existing = set(self._get_columns())
        for name, (typ, cons) in self.required_columns.items():
            if name not in existing:
                self.new_column(name, typ, cons)

    def _check_columns(self, names):
        if not self.columns:            # lazy: filled once on first use after init_all
            with self._columns_lock:
                if not self.columns:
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

        def _op():
            with self._connect() as conn:
                row = conn.execute(
                    f"SELECT * FROM {self.table_name} WHERE id = ?", (id,)
                ).fetchone()
            return dict(row) if row else None

        return self._run_with_retry(_op)

    def all(self):
        def _op():
            with self._connect() as conn:
                rows = conn.execute(
                    f"SELECT * FROM {self.table_name} ORDER BY id").fetchall()
            return [dict(r) for r in rows]

        return self._run_with_retry(_op)

    def find(self, **conditions):
        """find(user_id=3, is_active=1) -> list of dicts (AND-ed equality)."""
        if not conditions:
            return self.all()
        self._check_columns(conditions)
        where = " AND ".join(f"{k} = ?" for k in conditions)
        vals = tuple(conditions.values())

        def _op():
            with self._connect() as conn:
                rows = conn.execute(
                    f"SELECT * FROM {self.table_name} WHERE {where} ORDER BY id",
                    vals,
                ).fetchall()
            return [dict(r) for r in rows]

        return self._run_with_retry(_op)

    def find_one(self, **conditions):
        rows = self.find(**conditions)
        return rows[0] if rows else None

    def insert(self, **fields):
        self._check_columns(fields)
        cols = ", ".join(fields)
        marks = ", ".join("?" * len(fields))
        vals = tuple(fields.values())

        def _op():
            with self._connect() as conn:
                cur = conn.execute(
                    f"INSERT INTO {self.table_name} ({cols}) VALUES ({marks})",
                    vals,
                )
                return cur.lastrowid

        return self._run_with_retry(_op)

    def update(self, id, **fields):
        if not fields:
            return False
        self._check_columns(fields)
        if "id" in fields:
            raise ValueError("Cannot update id")
        sets = ", ".join(f"{k} = ?" for k in fields)
        vals = (*fields.values(), id)

        def _op():
            with self._connect() as conn:
                cur = conn.execute(
                    f"UPDATE {self.table_name} SET {sets} WHERE id = ?",
                    vals,
                )
                return cur.rowcount > 0

        return self._run_with_retry(_op)

    def set(self, id, column_name, value):
        return self.update(id, **{column_name: value})

    def delete(self, id):
        def _op():
            with self._connect() as conn:
                cur = conn.execute(
                    f"DELETE FROM {self.table_name} WHERE id = ?", (id,))
                return cur.rowcount > 0

        return self._run_with_retry(_op)