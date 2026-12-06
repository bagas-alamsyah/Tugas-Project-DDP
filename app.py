import base64
from html import escape as esc
import inspect
from pathlib import Path
import sys
import tomllib
import streamlit as st

BASE_DIR = Path(__file__).parent
SRC_DIR = BASE_DIR / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from db import init_all
from matching import compute_match_breakdown, compute_match_score
from services.data_bridge import ensure_app_columns, seed_competitions_if_empty
from ui.constants import (
    AVATAR_PORTRAITS,
    BG_PHOTOS,
    CAT_OPTS,
    DEFAULT_USER_PROFILE,
    LEVEL_OPTS,
    LEVEL_WEIGHTS,
    PAGES,
    ROLE_OPTS,
    SEED_COMPETITIONS,
    SKILL_OPTS,
    TIME_SLOT_OPTS,
    VIBE_COMP_OPTS,
    VIBE_USER_OPTS,
    auto_detect_comp_specs,
    find_existing_competition,
    load_initial_competitions,
)
from ui.styles import (
    avatar,
    badges,
    html,
    initials_of,
    inject_styles,
    safe_url,
    set_view,
    skill_level_badges,
    vibe_badge,
)
from ui.pages.auth import render_login, render_signup
from ui.pages.competitions import render_competitions
from ui.pages.landing import render_landing
from ui.pages.profile import render_profile
from ui.pages.recommendations import render_recommendations
from ui.pages.teams import render_teams

with open(BASE_DIR / "settings.toml", "rb") as f:
    cfg = tomllib.load(f)

st.set_page_config(
    page_title=cfg["title"],
    page_icon=cfg["icon"],
    layout="wide",
    initial_sidebar_state="expanded",
)

_REMOTE_DB_SCHEMES = ("libsql://", "https://", "http://", "wss://", "ws://")


@st.cache_resource(show_spinner=False)
def get_dbs() -> dict:
    """Initialize and cache DB table handlers using st.secrets with settings.toml fallback."""
    db_section = dict(cfg.get("db") or cfg.get("database") or {})

    try:
        secret_db = st.secrets.get("db") or st.secrets.get("database")
        if secret_db:
            db_section.update(dict(secret_db))
        elif "TURSO_DATABASE_URL" in st.secrets:
            db_section["path"] = st.secrets["TURSO_DATABASE_URL"]
            if "TURSO_AUTH_TOKEN" in st.secrets:
                db_section["auth_token"] = st.secrets["TURSO_AUTH_TOKEN"]
    except Exception:
        pass

    if "path" not in db_section and "url" in db_section:
        db_section["path"] = db_section["url"]

    raw_path = str(db_section.get("path") or "app.db").strip()
    if not raw_path.startswith(_REMOTE_DB_SCHEMES):
        p = Path(raw_path)
        if not p.is_absolute():
            raw_path = str(BASE_DIR / p)
    db_section["path"] = raw_path

    return init_all({"db": db_section})


dbs = get_dbs()
if not st.session_state.get("_db_bootstrapped"):
    ensure_app_columns(dbs)
    seed_competitions_if_empty(dbs)
    st.session_state._db_bootstrapped = True

# 1. State Initialization
st.session_state.setdefault("view", "landing")  # "landing" | "login" | "signup" | "app"
st.session_state.setdefault("accounts", {})
st.session_state.setdefault("current_user_id", None)
st.session_state.setdefault("current_account", "")
st.session_state.setdefault("active_page", "Profil")
st.session_state.setdefault("selected_comp", "Semua Kompetisi")
st.session_state.setdefault("team_target_comp", "")
st.session_state.setdefault("user_profile", dict(DEFAULT_USER_PROFILE))
st.session_state.setdefault("competitions", load_initial_competitions())
st.session_state.setdefault("candidates", [])
st.session_state.setdefault("teams", [])

# 2. Architectural CSS + Scroll-Driven Animations
curr_view = st.session_state.view
is_app = curr_view == "app"
curr_page = st.session_state.active_page if st.session_state.active_page in PAGES else "Profil"
active_bg_url = BG_PHOTOS[curr_page] if is_app else BG_PHOTOS["auth"]
inject_styles(is_app, active_bg_url)


# ==============================================================================
# STAGE 1 & 2: LANDING, LOG IN, SIGN UP
# ==============================================================================
if curr_view == "landing":
    render_landing()
elif curr_view == "login":
    render_login(dbs)
elif curr_view == "signup":
    render_signup(dbs)

# ==============================================================================
# STAGE 3: MAIN WEBSITE
# ==============================================================================
else:
    prof = st.session_state.user_profile
    page = curr_page
    st.session_state.active_page = page

    with st.sidebar:
        u_label = esc(prof["name"] or "Mahasiswa")
        u_camp = esc(prof["campus"] or "Fasilkom UI")
        side_avatar = avatar(prof["name"], size=36, photo_url=prof.get("photo", ""))
        html(f"""
            <div style="display:flex;align-items:center;gap:11px;padding-bottom:14px;margin-bottom:14px;border-bottom:1px solid var(--border);">
                {side_avatar}
                <div style="min-width:0;">
                    <div style="font-size:13px;font-weight:800;letter-spacing:-0.02em;color:#fff;line-height:1.15;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;">CARI TEMAN LOMBA</div>
                    <div style="font-size:11px;color:var(--brown-light);margin-top:2px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;">{u_label} · {u_camp}</div>
                </div>
            </div>
            <div style="font-size:10px;font-weight:700;letter-spacing:.12em;text-transform:uppercase;color:var(--muted);margin-bottom:8px;padding-left:4px;">Navigasi Halaman</div>
        """)
        for p_name in PAGES:
            if st.button(p_name, key=f"dock_{p_name}", width="stretch", type="primary" if page == p_name else "secondary"):
                st.session_state.active_page = p_name
                st.rerun()

        html('<div style="height:1px;background:var(--border);margin:14px 0;"></div>')
        if st.button("Keluar dari Akun", key="dock_logout", width="stretch", type="secondary"):
            st.session_state.current_user_id = None
            st.session_state.current_account = ""
            st.session_state.user_profile = dict(DEFAULT_USER_PROFILE)
            set_view("landing")

    # --------------------------------------------------------------------------
    # HALAMAN 1: PROFIL (Workspace Header + Unified Identity Card + Glass Editor)
    # --------------------------------------------------------------------------
    if page == "Profil":
        render_profile(dbs, prof)

    # --------------------------------------------------------------------------
    # HALAMAN 2: KOMPETISI (Workspace Header + Integrated Glass Cards + Auto-Detect)
    # --------------------------------------------------------------------------
    elif page == "Kompetisi":
        render_competitions(dbs)


    # --------------------------------------------------------------------------
    # HALAMAN 3: REKOMENDASI (Circular Avatar Cards + 50-30-20 Breakdown per Card)
    # --------------------------------------------------------------------------
    elif page == "Rekomendasi":
        render_recommendations(dbs, prof)
    else:
        render_teams(dbs, prof)
