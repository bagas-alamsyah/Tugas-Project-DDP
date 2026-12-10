from pathlib import Path

import pytest

from db import ColumnExistError, reset_all
from db.connection import (
    extract_turso_config,
    resolve_app_db_config,
    resolve_db_connection as _resolve_connection,
)
from utils.getter import get_db_config as _try_get_db_config


class TestConfigAndInit:
    def test_try_get_db_config_variants(self):
        assert _try_get_db_config({"db": {"path": "a.db"}}) == {"path": "a.db"}
        assert _try_get_db_config({"database": {"path": "b.db"}}) == {"path": "b.db"}
        assert _try_get_db_config({"app": {"database": {"path": "c.db"}}}) == {"path": "c.db"}
        assert _try_get_db_config({"other": {"x": 1}}) == {}

    def test_resolve_connection_modes(self):
        local = _resolve_connection({"path": "local.db"})
        assert local == {
            "target": "local.db",
            "sync_url": None,
            "auth_token": None,
            "is_replica": False,
            "is_local": True,
        }

        file_url = _resolve_connection({"url": "file:data/dev.db"})
        assert file_url["target"] == "data/dev.db"
        assert file_url["is_local"] is True
        assert file_url["is_replica"] is False

        replica = _resolve_connection(
            {"url": "libsql://example.turso.io", "path": "rep.db", "auth_token": "tok"}
        )
        assert replica["is_replica"] is True
        assert replica["is_local"] is True
        assert replica["sync_url"] == "libsql://example.turso.io"
        assert replica["auth_token"] == "tok"

        remote = _resolve_connection({"url": "libsql://example.turso.io", "auth_token": "tok"})
        assert remote["is_local"] is False
        assert remote["is_replica"] is False

        with pytest.raises(AssertionError):
            _resolve_connection({})

    def test_extract_turso_config_variants(self):
        assert extract_turso_config({}, {}) is None
        assert extract_turso_config({"db": {"path": "local.db"}}, {}) is None
        assert extract_turso_config({"db": {"url": "file:local.db"}}, {}) is None

        from_turso_section = extract_turso_config(
            {"turso": {"database_url": "libsql://t.turso.io", "auth_token": "tok"}},
            {},
        )
        assert from_turso_section == {"url": "libsql://t.turso.io", "auth_token": "tok"}

        from_top_secrets = extract_turso_config(
            {"TURSO_DATABASE_URL": "libsql://top.turso.io", "TURSO_AUTH_TOKEN": "top-tok"},
            {},
        )
        assert from_top_secrets == {"url": "libsql://top.turso.io", "auth_token": "top-tok"}

        from_env = extract_turso_config(
            {},
            {"TURSO_DATABASE_URL": "libsql://env.turso.io", "TURSO_AUTH_TOKEN": "env-tok"},
        )
        assert from_env == {"url": "libsql://env.turso.io", "auth_token": "env-tok"}

    def test_resolve_app_db_config_local_first_then_turso(self):
        base_dir = Path("/project")
        local_cfg = {"db": {"path": "app.db"}}

        resolved_local = resolve_app_db_config(
            local_cfg, secrets={}, environ={}, base_dir=base_dir
        )
        assert resolved_local == {"db": {"path": "/project/app.db"}}
        assert _resolve_connection(resolved_local["db"])["is_local"] is True

        class BrokenSecrets:
            def __iter__(self):
                raise FileNotFoundError("no secrets.toml")

        resolved_no_file = resolve_app_db_config(
            local_cfg, secrets=BrokenSecrets(), environ={}, base_dir=base_dir
        )
        assert resolved_no_file == {"db": {"path": "/project/app.db"}}

        resolved_local_override = resolve_app_db_config(
            local_cfg, secrets={"db": {"path": "custom.db"}}, environ={}, base_dir=base_dir
        )
        assert resolved_local_override == {"db": {"path": "/project/custom.db"}}

        resolved_turso_top = resolve_app_db_config(
            local_cfg,
            secrets={"TURSO_DATABASE_URL": "libsql://app.turso.io", "TURSO_AUTH_TOKEN": "tok"},
            environ={},
            base_dir=base_dir,
        )
        assert resolved_turso_top == {
            "db": {"url": "libsql://app.turso.io", "auth_token": "tok"}
        }
        conn_turso = _resolve_connection(resolved_turso_top["db"])
        assert conn_turso["is_local"] is False
        assert conn_turso["is_replica"] is False
        assert conn_turso["target"] == "libsql://app.turso.io"
        assert conn_turso["auth_token"] == "tok"

        resolved_replica = resolve_app_db_config(
            local_cfg,
            secrets={
                "db": {
                    "url": "libsql://rep.turso.io",
                    "path": "rep.db",
                    "auth_token": "rep-tok",
                }
            },
            environ={},
            base_dir=base_dir,
        )
        assert resolved_replica == {
            "db": {
                "url": "libsql://rep.turso.io",
                "auth_token": "rep-tok",
                "path": "/project/rep.db",
            }
        }
        assert _resolve_connection(resolved_replica["db"])["is_replica"] is True

    def test_init_all_and_reset_all(self, db_cfg):
        dbs = reset_all(db_cfg, allow_reset=True)
        expected_keys = {
            "users",
            "competitions",
            "competition_roles",
            "competition_skills",
            "participants",
            "skills",
            "availability",
            "teams",
            "team_roles",
            "team_members",
        }
        assert set(dbs.keys()) == expected_keys

        uid = dbs["users"].register("ada@example.com", "secret123")
        assert dbs["users"].get(uid) is not None

        with pytest.raises(RuntimeError):
            reset_all(db_cfg)

        dbs_after = reset_all(db_cfg, allow_reset=True)
        assert dbs_after["users"].all() == []


class TestDatabaseBase:
    def test_crud_operations(self, dbs):
        users = dbs["users"]
        uid = users.insert(
            email="base@example.com",
            username="baseuser",
            password_hash="hash",
            display_name="Base User",
        )
        assert isinstance(uid, int)
        assert users.get(uid)["username"] == "baseuser"
        assert users.get("not-an-int") is None
        assert users.get(99999) is None

        assert len(users.all()) == 1
        assert len(users.find()) == 1
        assert users.find_one(username="baseuser")["id"] == uid
        assert users.find_one(username="missing") is None

        with pytest.raises(ValueError):
            users.find(nonexistent_col="x")

        assert users.update(uid) is False
        with pytest.raises(ValueError):
            users.update(uid, nonexistent_col="x")

        assert users.update(uid, display_name="Updated") is True
        assert users.get(uid)["display_name"] == "Updated"

        assert users.set(uid, "major", "Ilmu Komputer") is True
        assert users.get(uid)["major"] == "Ilmu Komputer"

        assert users.delete(uid) is True
        assert users.delete(uid) is False
        assert users.get(uid) is None

    def test_new_column_and_validation(self, dbs):
        users = dbs["users"]
        users.new_column("bio", "TEXT", "DEFAULT ''")
        assert "bio" in users.columns

        with pytest.raises(ColumnExistError):
            users.new_column("bio", "TEXT")

        with pytest.raises(ValueError):
            users.new_column("bad-col-name", "TEXT")

    def test_remote_hrana_rollback_and_transient_retry_resilience(self, dbs, monkeypatch):
        users = dbs["users"]
        real_open = users._open_raw

        class _NoActiveTxWrapper:
            def __init__(self, inner):
                self._inner = inner

            def __getattr__(self, name):
                return getattr(self._inner, name)

            def rollback(self):
                raise ValueError(
                    'Hrana: stream error: Error { message: "SQLite error: cannot rollback - no transaction is active" }'
                )

        monkeypatch.setattr(users, "_open_raw", lambda: _NoActiveTxWrapper(real_open()))

        # Original exception ('Team is full') must never be masked by Hrana rollback errors
        with pytest.raises(ValueError, match="Team is full"):
            with users._connect():
                raise ValueError("Team is full")

        # Transient Hrana SQLITE_BUSY / stream-not-found errors retry automatically
        calls = {"n": 0}

        def _flaky_op():
            calls["n"] += 1
            if calls["n"] == 1:
                raise ValueError(
                    'Hrana: stream error: Error { message: "SQLite error: interactive transaction was rolled back; retry the transaction", code: "SQLITE_BUSY" }'
                )
            if calls["n"] == 2:
                raise ValueError('Hrana: api error: status=404 Not Found, body={"error":"stream not found"}')
            return "recovered"

        assert users._run_with_retry(_flaky_op) == "recovered"
        assert calls["n"] == 3
