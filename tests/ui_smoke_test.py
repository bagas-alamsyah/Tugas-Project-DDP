import logging
from pathlib import Path

import streamlit as st

from services.data_bridge import (
    create_team,
    ensure_app_columns,
    load_competitions,
    load_user_profile,
    save_user_profile,
    seed_competitions_if_empty,
)
from ui.constants import BG_PHOTOS
from ui.pages.auth import render_login, render_signup
from ui.pages.competitions import render_competitions
from ui.pages.landing import render_landing
from ui.pages.profile import render_profile
from ui.pages.recommendations import render_recommendations
from ui.pages.teams import render_teams
from ui.styles import inject_styles


def test_no_python_files_contain_utf8_bom():
    root = Path(__file__).resolve().parents[1]
    targets = [root / "app.py", root / "matching.py", *(root / "src").rglob("*.py")]
    with_bom = [str(p.relative_to(root)) for p in targets if p.read_bytes().startswith(b"\xef\xbb\xbf")]
    assert with_bom == []


class _AttrState(dict):
    def __getattr__(self, key):
        try:
            return self[key]
        except KeyError as exc:
            raise AttributeError(key) from exc

    def __setattr__(self, key, value):
        self[key] = value


def test_all_ui_pages_render_without_error(dbs, monkeypatch):
    for name in (
        "streamlit",
        "streamlit.runtime.scriptrunner_utils.script_run_context",
        "streamlit.runtime.state.session_state_proxy",
    ):
        logging.getLogger(name).setLevel(logging.ERROR)

    ensure_app_columns(dbs)
    seed_competitions_if_empty(dbs)

    uid = dbs["users"].register(
        "smoke@ui.ac.id",
        "secret123",
        display_name="Smoke Tester",
        affiliation="Universitas Indonesia",
    )
    prof = load_user_profile(dbs, uid)
    prof["skills"] = ["Python", "UI/UX"]
    prof["skill_levels"] = {"Python": "Mahir", "UI/UX": "Menengah"}
    prof["availability_slots"] = ["Senin–Jumat Malam (18:00–22:00)"]
    prof["contact"] = "wa.me/628123456789"
    prof = save_user_profile(dbs, uid, prof)

    fake_state = _AttrState({
        "view": "landing",
        "current_user_id": uid,
        "current_account": "smoke@ui.ac.id",
        "active_page": "Profil",
        "selected_comp": "Semua Kompetisi",
        "team_target_comp": "",
        "user_profile": prof,
    })
    monkeypatch.setattr(st, "session_state", fake_state, raising=False)

    inject_styles(False, BG_PHOTOS["auth"])
    render_landing()
    render_login(dbs)
    render_signup(dbs)

    inject_styles(True, BG_PHOTOS["Profil"])
    render_profile(dbs, prof)
    render_competitions(dbs)
    render_recommendations(dbs, prof)

    # Render teams page both when empty and when populated with an active team
    render_teams(dbs, prof)
    comps = load_competitions(dbs)
    create_team(
        dbs,
        name="Tim Smoke UI",
        competition_id=comps[0]["id"],
        max_size=3,
        roles_needed=["Backend Developer"],
        contact="wa.me/628123456789",
        creator_user_id=uid,
        initial_member_ids=[uid],
    )
    render_teams(dbs, prof)
