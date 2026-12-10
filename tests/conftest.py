import sys
from pathlib import Path

import pytest

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from db import extract_turso_config, init_all, reset_all


def _resolve_turso_db_config() -> dict:
    """Resolve Turso connection config from Streamlit secrets or environment variables."""
    import streamlit as st

    turso_cfg = extract_turso_config(st.secrets)
    if turso_cfg:
        return {
            "database": {
                "url": turso_cfg["url"],
                "auth_token": turso_cfg.get("auth_token"),
            }
        }

    raise KeyError(
        "Turso configuration not found. Set [turso] (database_url/auth_token), "
        "[db]/[database] (url/auth_token), or TURSO_DATABASE_URL/TURSO_AUTH_TOKEN "
        "in .streamlit/secrets.toml or environment variables."
    )


def pytest_addoption(parser):
    """Add --turso CLI option to run database tests against live Turso."""
    parser.addoption(
        "--turso",
        action="store_true",
        default=False,
        help="Run database tests against Turso from st.secrets or env instead of local temp SQLite.",
    )


def pytest_configure(config):
    """Register custom markers."""
    config.addinivalue_line("markers", "turso: mark test as targeting Turso")


@pytest.fixture
def db_cfg(request, tmp_path):
    """Return an isolated local SQLite config by default, or Turso config when --turso is passed."""
    if request.config.getoption("--turso"):
        return _resolve_turso_db_config()
    return {"database": {"path": str(tmp_path / "test.db")}}


@pytest.fixture
def dbs(request, db_cfg):
    """Initialize all tables and triggers for a test (resetting when targeting Turso)."""
    if request.config.getoption("--turso"):
        return reset_all(db_cfg, allow_reset=True)
    return init_all(db_cfg)


@pytest.fixture
def sample_users(dbs):
    """Create two sample users and return their IDs."""
    u1 = dbs["users"].register(
        "alice@ui.ac.id", "password123", display_name="Alice", affiliation="UI"
    )
    u2 = dbs["users"].register(
        "bob@ui.ac.id", "password456", display_name="Bob", affiliation="ITB"
    )
    return u1, u2


@pytest.fixture
def open_comp(dbs):
    """Create an open competition with a far-future deadline."""
    return dbs["competitions"].create(
        title="GEMASTIK XIX",
        category="Hackathon",
        registration_deadline="2099-12-31",
        min_team_size=2,
        team_size_range=1,
    )
