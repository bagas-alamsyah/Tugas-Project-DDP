import os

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