from io import BytesIO
import logging
from pathlib import Path

from PIL import Image
import pytest
import streamlit as st

from services.data_bridge import (
    create_team,
    ensure_app_columns,
    load_competitions,
    load_teams,
    load_user_profile,
    save_user_profile,
    seed_competitions_if_empty,
)
from ui.constants import BG_PHOTOS, auto_detect_comp_specs, classify_competition_match
from ui.pages.auth import (
    authenticate_email_login,
    render_login,
    render_signup,
    validate_signup_inputs,
)
from ui.pages.competitions import render_competitions
from ui.pages.landing import render_landing
from ui.pages.profile import render_profile
from ui.pages.recommendations import render_recommendations, resolve_recommendation_candidates
from ui.pages.teams import render_teams
from ui.styles import avatar, inject_styles, process_profile_photo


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


def test_profile_photo_compression_validation_and_team_propagation(dbs):
    # Rectangular 1200x800 PNG -> compressed square 256x256 WebP data URI
    raw_buf = BytesIO()
    Image.new("RGBA", (1200, 800), (140, 95, 60, 255)).save(raw_buf, format="PNG")
    data_uri = process_profile_photo(raw_buf.getvalue())
    assert data_uri.startswith("data:image/webp;base64,")
    assert len(data_uri) < 30_000

    # Invalid / non-image / oversized payloads are rejected
    with pytest.raises(ValueError):
        process_profile_photo(b"")
    with pytest.raises(ValueError):
        process_profile_photo(b"<svg onload='alert(1)'></svg>")
    with pytest.raises(ValueError):
        process_profile_photo(b"x" * 1024, max_upload_bytes=512)

    # avatar() allows safe raster data URIs, blocks svg data URIs
    assert "<img " in avatar("Farraj Bagas", photo_url=data_uri)
    svg_avatar = avatar("Farraj Bagas", photo_url="data:image/svg+xml;base64,PHN2Zz48L3N2Zz4=")
    assert "<img " not in svg_avatar
    assert "FB" in svg_avatar

    # Profile photo propagates to load_teams() member_photos
    ensure_app_columns(dbs)
    seed_competitions_if_empty(dbs)
    uid = dbs["users"].register("photo@ui.ac.id", "secret123", display_name="Photo User")
    prof = load_user_profile(dbs, uid)
    prof["skills"] = ["Python"]
    prof["photo"] = data_uri
    save_user_profile(dbs, uid, prof)

    comp_id = load_competitions(dbs)[0]["id"]
    create_team(
        dbs,
        name="Tim Bergambar",
        competition_id=comp_id,
        max_size=3,
        roles_needed=[],
        contact="",
        creator_user_id=uid,
        initial_member_ids=[uid],
    )
    teams = load_teams(dbs)
    assert teams[0]["member_photos"] == [data_uri]


def test_demo_candidates_disappear_once_real_candidate_exists(dbs):
    ensure_app_columns(dbs)
    u1 = dbs["users"].register("u1@ui.ac.id", "secret123", display_name="User Satu")
    p1 = load_user_profile(dbs, u1)
    p1["skills"] = ["Python"]
    save_user_profile(dbs, u1, p1)

    # Only u1 exists -> fallback demo candidates are shown to u1
    cands_before, using_demo_before = resolve_recommendation_candidates(dbs, u1, "User Satu")
    assert using_demo_before is True
    assert len(cands_before) == 6

    # Once u2 registers and fills at least 1 skill -> demo candidates disappear completely
    u2 = dbs["users"].register("u2@ui.ac.id", "secret123", display_name="User Dua")
    p2 = load_user_profile(dbs, u2)
    p2["skills"] = ["UI/UX"]
    save_user_profile(dbs, u2, p2)

    cands_after, using_demo_after = resolve_recommendation_candidates(dbs, u1, "User Satu")
    assert using_demo_after is False
    assert [c["name"] for c in cands_after] == ["User Dua"]


def test_email_only_login_and_signup_password_confirmation(dbs):
    users = dbs["users"]
    u1 = users.register("demo@ui.ac.id", "secret123", display_name="Demo UI")
    u2 = users.register("demo@gmail.com", "secret123", display_name="Demo Gmail")
    assert u1 != u2

    # Username-based login is rejected so two accounts sharing the 'demo' prefix never collide
    user_by_name, err_name = authenticate_email_login(users, "demo", "secret123")
    assert user_by_name is None
    assert err_name is not None and "email" in err_name.lower()

    # Each account logs in unambiguously via its own email
    v1, e1 = authenticate_email_login(users, "DEMO@ui.ac.id", "secret123")
    v2, e2 = authenticate_email_login(users, "demo@gmail.com", "secret123")
    assert e1 is None and v1["id"] == u1
    assert e2 is None and v2["id"] == u2

    # Sign Up password confirmation catches mismatches and missing confirmation
    assert validate_signup_inputs(users, "Haris", "haris@ui.ac.id", "secret123", "") is not None
    err_mismatch = validate_signup_inputs(users, "Haris", "haris@ui.ac.id", "secret123", "secret124")
    assert err_mismatch == "Konfirmasi kata sandi tidak cocok."
    assert validate_signup_inputs(users, "Haris", "haris@ui.ac.id", "secret123", "secret123") is None


def test_competition_match_classification_and_keyword_boundaries():
    sample_comps = [
        {"title": "ICAIC"},
        {"title": "GEMASTIK XIX — Pengembangan Perangkat Lunak"},
    ]
    # Exact match blocks duplicate creation
    matched_exact, is_exact = classify_competition_match("  icaic ", sample_comps)
    assert matched_exact["title"] == "ICAIC"
    assert is_exact is True

    # Similar / multi-track branch matches as suggestion ONLY (is_exact is False so form stays open)
    matched_sim, is_exact_sim = classify_competition_match("ICAIC 2027 — Business Case", sample_comps)
    assert matched_sim["title"] == "ICAIC"
    assert is_exact_sim is False

    matched_gema, is_exact_gema = classify_competition_match("gemastik", sample_comps)
    assert matched_gema["title"].startswith("GEMASTIK")
    assert is_exact_gema is False

    # Word-boundary short acronym detection prevents 'ai' inside 'Desain' or 'ICAIC' from misfiring
    assert auto_detect_comp_specs("Lomba Desain Produk Nasional")[0] == "UI/UX Design"
    assert auto_detect_comp_specs("ICAIC")[0] == "Hackathon"
    assert auto_detect_comp_specs("Garuda AI Datathon")[0] == "Data Science"
    assert auto_detect_comp_specs("Hology CTF Nasional")[0] == "Competitive Programming"
