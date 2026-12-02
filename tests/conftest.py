import sys
from pathlib import Path

import pytest

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from models import init_all, reset_all


def pytest_addoption(parser):
    """Add --turso CLI option to run database tests against live Turso."""
    parser.addoption(
        "--turso",
        action="store_true",
        default=False,
        help="Run database tests against Turso from st.secrets['turso'] instead of local temp SQLite.",
    )


def pytest_configure(config):
    """Register custom markers."""
    config.addinivalue_line("markers", "turso: mark test as targeting Turso")


@pytest.fixture
def db_cfg(request, tmp_path):
    """Return an isolated local SQLite config by default, or Turso config when --turso is passed."""
    if request.config.getoption("--turso"):
        import streamlit as st

        return {
            "database": {
                "url": st.secrets["turso"]["database_url"],
                "auth_token": st.secrets["turso"]["auth_token"],
            }
        }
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
