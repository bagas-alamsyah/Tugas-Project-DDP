import os
from pathlib import Path

from utils.getter import get_db_config

REMOTE_DB_SCHEMES = ("libsql://", "https://", "http://", "wss://", "ws://")
_TURSO_SECRET_SECTIONS = ("turso", "db", "database")


def _clean_str(value) -> str:
    """Return a stripped string representation, or empty string for None."""
    return str(value).strip() if value is not None else ""


def _read_secrets(secrets) -> dict:
    """Materialize a Streamlit-like secrets mapping into a plain dict, or {} if unavailable."""
    if secrets is None:
        return {}
    try:
        return {k: secrets[k] for k in secrets}
    except Exception:
        return {}


def _resolve_local_path(raw_path: str, base_dir: Path | str | None) -> str:
    """Resolve a relative local SQLite path against base_dir when provided."""
    if not base_dir or raw_path.startswith("file:") or raw_path.startswith(REMOTE_DB_SCHEMES):
        return raw_path
    path = Path(raw_path)
    return str(Path(base_dir) / path) if not path.is_absolute() else raw_path


def extract_turso_config(secrets=None, environ=None) -> dict | None:
    """Extract Turso URL, auth token, and optional replica path from secrets or env."""
    sec = _read_secrets(secrets)
    env = os.environ if environ is None else environ
    env_token = _clean_str(env.get("TURSO_AUTH_TOKEN")) or None

    for section_name in _TURSO_SECRET_SECTIONS:
        section = sec.get(section_name)
        if not hasattr(section, "get"):
            continue

        raw_url = _clean_str(section.get("url") or section.get("database_url"))
        if not raw_url:
            raw_sec_path = _clean_str(section.get("path"))
            if raw_sec_path.startswith(REMOTE_DB_SCHEMES):
                raw_url = raw_sec_path

        if raw_url and not raw_url.startswith("file:"):
            turso_cfg = {"url": raw_url}
            token = _clean_str(section.get("auth_token")) or env_token
            if token:
                turso_cfg["auth_token"] = token
            if section_name in ("db", "database"):
                replica_path = _clean_str(section.get("path"))
                if replica_path and not replica_path.startswith(REMOTE_DB_SCHEMES):
                    turso_cfg["path"] = replica_path
            return turso_cfg

    url = _clean_str(sec.get("TURSO_DATABASE_URL") or env.get("TURSO_DATABASE_URL"))
    if url and not url.startswith("file:"):
        turso_cfg = {"url": url}
        token = _clean_str(sec.get("TURSO_AUTH_TOKEN")) or env_token
        if token:
            turso_cfg["auth_token"] = token
        return turso_cfg

    return None


def resolve_app_db_config(
    cfg: dict | None = None,
    secrets=None,
    environ=None,
    base_dir: Path | str | None = None,
) -> dict:
    """Default to local DB config from settings.toml, switching to Turso if configured."""
    turso_cfg = extract_turso_config(secrets=secrets, environ=environ)
    if turso_cfg:
        # Drop settings.toml's default local path unless secrets explicitly set a replica path.
        resolved = {"url": turso_cfg["url"]}
        if turso_cfg.get("auth_token"):
            resolved["auth_token"] = turso_cfg["auth_token"]
        if turso_cfg.get("path"):
            resolved["path"] = _resolve_local_path(turso_cfg["path"], base_dir)
        return {"db": resolved}

    db_section = dict(get_db_config(cfg or {}))
    sec = _read_secrets(secrets)
    for section_name in ("db", "database"):
        secret_db = sec.get(section_name)
        if hasattr(secret_db, "get"):
            secret_dict = dict(secret_db)
            if secret_dict.get("url") and not secret_dict.get("path"):
                db_section.pop("path", None)
            db_section.update(secret_dict)
            break

    url = _clean_str(db_section.get("url"))
    raw_path = _clean_str(db_section.get("path"))
    if not url and raw_path.startswith(REMOTE_DB_SCHEMES):
        url = raw_path
        raw_path = ""
        db_section.pop("path", None)

    if url:
        db_section["url"] = url
        if raw_path:
            db_section["path"] = _resolve_local_path(raw_path, base_dir)
    else:
        db_section["path"] = _resolve_local_path(raw_path or "app.db", base_dir)

    return {"db": db_section}


def resolve_db_connection(db_cfg: dict) -> dict:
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

# --------------------------------------------------------------------------
# libsql adapters
# libsql returns plain tuples (no sqlite3.Row). These thin wrappers turn rows
# into dicts so every subclass keeps using r["col"] and dict(r) unchanged.
# --------------------------------------------------------------------------
def _fetchone(cur):
    """Next row of a raw libsql cursor as a dict, or None."""
    row = cur.fetchone()
    if row is None:
        return None
    return dict(zip([c[0] for c in cur.description], row))


def _fetchall(cur):
    """All remaining rows of a raw libsql cursor as a list of dicts."""
    names = [c[0] for c in cur.description] if cur.description else []
    return [dict(zip(names, r)) for r in cur.fetchall()]


class CursorAdapter:
    def __init__(self, raw):
        self._raw = raw

    def fetchone(self):
        return _fetchone(self._raw)

    def fetchall(self):
        return _fetchall(self._raw)

    def __iter__(self):
        return iter(self.fetchall())

    @property
    def lastrowid(self):
        return self._raw.lastrowid

    @property
    def rowcount(self):
        return self._raw.rowcount


class ConnectionAdapter:
    _READ_VERBS = ("SELECT", "PRAGMA", "EXPLAIN")

    def __init__(self, raw):
        self._raw = raw
        self.wrote = False          # True once anything other than a read ran

    def execute(self, sql, params=()):
        verb = sql.lstrip().split(None, 1)[0].upper() if sql.strip() else ""
        if verb not in self._READ_VERBS:
            self.wrote = True
        return CursorAdapter(self._raw.execute(sql, params))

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