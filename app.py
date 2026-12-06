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
        collaborator_pool = [
            {
                "name": "Nadia Putri Rahmadani",
                "campus": "Universitas Indonesia",
                "major": "Ilmu Komputer",
                "role": "Data / ML Engineer",
                "skills": ["Python", "Machine Learning", "Backend"],
                "skill_levels": {"Python": "Mahir", "Machine Learning": "Mahir", "Backend": "Menengah"},
                "level": "Mahir",
                "vibe_pref": "Boleh Vibe Coding (AI-Assisted)",
                "availability": "Senin–Jumat Malam (18:00–22:00), Sabtu–Minggu Sore–Malam (15:00–22:00)",
                "availability_slots": ["Senin–Jumat Malam (18:00–22:00)", "Sabtu–Minggu Sore–Malam (15:00–22:00)"],
                "contact": "https://wa.me/628121000001",
                "photo": AVATAR_PORTRAITS[0],
            },
            {
                "name": "Rafi Althaf Pratama",
                "campus": "Universitas Indonesia",
                "major": "Sistem Informasi",
                "role": "UI/UX Designer",
                "skills": ["UI/UX", "Frontend/Web", "Pitching"],
                "skill_levels": {"UI/UX": "Mahir", "Frontend/Web": "Menengah", "Pitching": "Mahir"},
                "level": "Mahir",
                "vibe_pref": "Fleksibel",
                "availability": "Fleksibel Setiap Hari",
                "availability_slots": ["Fleksibel Setiap Hari"],
                "contact": "https://wa.me/628121000002",
                "photo": AVATAR_PORTRAITS[1],
            },
            {
                "name": "Alya Zahra Nabila",
                "campus": "Universitas Indonesia",
                "major": "Manajemen",
                "role": "Business Analyst",
                "skills": ["Business Analysis", "Finance", "Public Speaking", "Pitching"],
                "skill_levels": {"Business Analysis": "Mahir", "Finance": "Mahir", "Public Speaking": "Menengah", "Pitching": "Mahir"},
                "level": "Mahir",
                "vibe_pref": "No-AI / Coding Manual",
                "availability": "Sabtu–Minggu Pagi–Siang (09:00–15:00), Sabtu–Minggu Sore–Malam (15:00–22:00)",
                "availability_slots": ["Sabtu–Minggu Pagi–Siang (09:00–15:00)", "Sabtu–Minggu Sore–Malam (15:00–22:00)"],
                "contact": "https://wa.me/628121000003",
                "photo": AVATAR_PORTRAITS[2],
            },
            {
                "name": "Kevin Danuarta",
                "campus": "Institut Teknologi Bandung",
                "major": "Teknik Informatika",
                "role": "Backend Developer",
                "skills": ["Python", "Backend", "Cyber Security"],
                "skill_levels": {"Python": "Mahir", "Backend": "Mahir", "Cyber Security": "Menengah"},
                "level": "Menengah",
                "vibe_pref": "No-AI / Coding Manual",
                "availability": "Senin–Jumat Malam (18:00–22:00)",
                "availability_slots": ["Senin–Jumat Malam (18:00–22:00)"],
                "contact": "https://wa.me/628121000004",
                "photo": AVATAR_PORTRAITS[3],
            },
            {
                "name": "Farhan Rizky Maulana",
                "campus": "Universitas Indonesia",
                "major": "Ilmu Komputer",
                "role": "Frontend Developer",
                "skills": ["Frontend/Web", "UI/UX", "Python"],
                "skill_levels": {"Frontend/Web": "Mahir", "UI/UX": "Menengah", "Python": "Pemula"},
                "level": "Menengah",
                "vibe_pref": "Boleh Vibe Coding (AI-Assisted)",
                "availability": "Senin–Jumat Sore (15:00–18:00), Senin–Jumat Malam (18:00–22:00)",
                "availability_slots": ["Senin–Jumat Sore (15:00–18:00)", "Senin–Jumat Malam (18:00–22:00)"],
                "contact": "https://wa.me/628121000005",
                "photo": AVATAR_PORTRAITS[4],
            },
            {
                "name": "Clarissa Aurelia",
                "campus": "Universitas Gadjah Mada",
                "major": "Sistem Informasi",
                "role": "Product & Pitcher",
                "skills": ["Business Analysis", "Public Speaking", "Pitching", "UI/UX"],
                "skill_levels": {"Business Analysis": "Menengah", "Public Speaking": "Mahir", "Pitching": "Mahir", "UI/UX": "Menengah"},
                "level": "Mahir",
                "vibe_pref": "Fleksibel",
                "availability": "Senin–Jumat Malam (18:00–22:00), Sabtu–Minggu Pagi–Siang (09:00–15:00)",
                "availability_slots": ["Senin–Jumat Malam (18:00–22:00)", "Sabtu–Minggu Pagi–Siang (09:00–15:00)"],
                "contact": "https://wa.me/628121000006",
                "photo": AVATAR_PORTRAITS[5],
            },
        ]
        curr_acc = st.session_state.get("current_account", "")
        account_candidates = [
            acc["profile"]
            for k, acc in st.session_state.accounts.items()
            if k != curr_acc and acc.get("profile") and acc["profile"].get("name") and acc["profile"].get("skills")
        ]
        seen_names = {prof.get("name"), *[ac.get("name") for ac in account_candidates]}
        candidates = account_candidates + [
            c for c in collaborator_pool if c["name"] not in seen_names
        ]
        comps = st.session_state.competitions
        comp_titles = ["Semua Kompetisi", *[c["title"] for c in comps]]
        if st.session_state.selected_comp not in comp_titles:
            st.session_state.selected_comp = "Semua Kompetisi"

        html(f"""
            <div class="sec-head" style="margin-bottom:22px;">
                <div class="sec-eyebrow">ALGORITMA PENCOCOKAN TIM &nbsp;·&nbsp; {len(candidates)} KANDIDAT TERSEDIA</div>
                <div class="sec-title" style="font-size:clamp(34px, 4.6vw, 56px);">Rekomendasi Rekan Kolaborasi.</div>
                <div class="sec-desc">Peringkat kandidat diurutkan otomatis dari skor tertinggi menggunakan rumus 50% Skill Overlap + 30% Role Fit + 20% Time Overlap.</div>
            </div>
        """)

        c1, c2, c3, c4 = st.columns([1.7, 1.1, 0.95, 1.05], gap="small")
        q_cand = c1.text_input("Cari Kandidat", placeholder="Cari nama, universitas, atau keahlian rekan...", label_visibility="collapsed").strip().lower()
        sel_title = c2.selectbox("Target Kompetisi", comp_titles, index=comp_titles.index(st.session_state.selected_comp), label_visibility="collapsed")
        st.session_state.selected_comp = sel_title
        role_filter = c3.selectbox("Filter Peran", ["Semua Peran", *ROLE_OPTS], label_visibility="collapsed")
        vibe_cand_filter = c4.selectbox("Filter Vibe Coding", ["Semua Gaya Kerja", *VIBE_USER_OPTS], label_visibility="collapsed")

        active_comp = next((c for c in comps if c["title"] == sel_title), None)
        user_circ_avatar = avatar(prof.get("name", ""), size=36, photo_url=prof.get("photo", ""))
        html(f"""
            <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:12px;padding:12px 18px;margin-top:8px;margin-bottom:16px;background:rgba(18,14,12,0.78);backdrop-filter:blur(22px);border:1px solid var(--border);border-radius:12px;">
                <div style="display:flex;align-items:center;gap:12px;flex-wrap:wrap;">
                    {user_circ_avatar}
                    <div style="font-size:13px;color:var(--ink);">
                        Target: <b style="color:#fff">{esc(sel_title)}</b> &nbsp;·&nbsp; Peranmu: <b style="color:var(--brown-light)">{esc(prof.get('role', 'Belum diatur'))}</b>
                    </div>
                    {vibe_badge(prof.get('vibe_pref', 'Fleksibel'))}
                </div>
                <div style="font-size:11.5px;font-weight:700;color:var(--brown-light);background:var(--brown-soft);border:1px solid var(--border-strong);padding:5px 12px;border-radius:6px;">
                    Rumus: 0.50 × Skill + 0.30 × Role + 0.20 × Time
                </div>
            </div>
        """)

        scored_list = []
        for c in candidates:
            if role_filter != "Semua Peran" and c.get("role") and c.get("role") != role_filter:
                continue
            if vibe_cand_filter != "Semua Gaya Kerja" and c.get("vibe_pref", "Fleksibel") != vibe_cand_filter:
                continue
            haystack = f"{c['name']} {c['campus']} {c['major']} {' '.join(c['skills'])} {c.get('vibe_pref', '')}".lower()
            if q_cand and q_cand not in haystack:
                continue
            breakdown = compute_match_breakdown(prof, c, active_comp)
            scored_list.append((c, breakdown))
        scored_list.sort(key=lambda item: item[1][0], reverse=True)

        if not scored_list:
            empty_avatar = avatar(prof.get("name", ""), size=78, photo_url=prof.get("photo", ""))
            html(f"""
                <div class="spec-box" style="text-align:center;padding:42px 28px;margin-top:10px;">
                    <div style="margin-bottom:14px;">{empty_avatar}</div>
                    <div style="font-size:11px;font-weight:700;letter-spacing:.16em;color:var(--brown-light);margin-bottom:8px;">FILTER PENCARIAN</div>
                    <div style="font-size:23px;font-weight:800;letter-spacing:-0.03em;color:#fff;margin-bottom:8px;">Tidak Ada Rekan dengan Kriteria Tersebut</div>
                    <div style="font-size:13.5px;color:var(--muted);max-width:520px;margin:0 auto;line-height:1.6;">
                        Coba ubah kata kunci pencarian atau pilih <b>Semua Peran</b> untuk melihat seluruh rekomendasi rekan yang cocok dengan profilmu.
                    </div>
                </div>
            """)
        else:
            for row_start in range(0, len(scored_list), 2):
                cols = st.columns(2, gap="medium")
                for col_idx, (c, (score, s_pct, r_pct, t_pct)) in enumerate(scored_list[row_start:row_start + 2]):
                    i = row_start + col_idx
                    avail_txt = c.get("availability") or c.get("avail", "Fleksibel")
                    c_role = c.get("role", "Kolaborator")
                    c_level = c.get("level", "Menengah")
                    fit_reason = "Peran Komplementer" if c_role != prof.get("role") else "Keahlian Sejenis"
                    cand_avatar = avatar(c["name"], size=62, photo_url=c.get("photo", ""))
                    c_skills_html = skill_level_badges(c["skills"], c.get("skill_levels"), c_level)
                    with cols[col_idx]:
                        html(f"""
                            <div class="spec-box" style="height:278px;padding:22px 24px;margin-bottom:10px;display:flex;flex-direction:column;justify-content:space-between;box-sizing:border-box;">
                                <div style="display:flex;justify-content:space-between;align-items:center;gap:14px;">
                                    <div style="display:flex;align-items:center;gap:14px;min-width:0;flex:1;">
                                        {cand_avatar}
                                        <div style="min-width:0;flex:1;">
                                            <div style="display:flex;align-items:center;gap:6px;margin-bottom:5px;flex-wrap:nowrap;overflow:hidden;">
                                                <span class="rect-tag" style="margin:0;white-space:nowrap;">{esc(c_role)}</span>
                                                {vibe_badge(c.get('vibe_pref', 'Fleksibel'))}
                                            </div>
                                            <div style="font-size:20px;font-weight:800;letter-spacing:-0.025em;color:#fff;line-height:1.2;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;">{esc(c['name'])}</div>
                                            <div style="font-size:12.5px;color:var(--muted);margin-top:3px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;">{esc(c.get('major') or 'Mahasiswa')} · {esc(c.get('campus') or 'Universitas')}</div>
                                        </div>
                                    </div>
                                    <div style="text-align:right;flex:none;padding-left:8px;">
                                        <div style="font-size:34px;font-weight:900;letter-spacing:-0.04em;color:var(--brown-light);line-height:1;">{score}%</div>
                                        <div style="font-size:10px;font-weight:800;letter-spacing:.12em;text-transform:uppercase;color:var(--muted);margin-top:4px;">MATCH</div>
                                    </div>
                                </div>
                                <div>
                                    <div class="bar-track" style="margin:0 0 10px 0;">
                                        <div class="bar-fill" style="width:{score}%;"></div>
                                    </div>
                                    <div style="display:grid;grid-template-columns:repeat(3,1fr);gap:8px;margin-bottom:8px;">
                                        <div style="background:rgba(255,255,255,0.03);border:1px solid var(--border);border-radius:6px;padding:5px 8px;font-size:11px;">
                                            <span style="color:var(--muted);">Skill (50%):</span> <b style="color:var(--brown-light)">{s_pct}%</b>
                                        </div>
                                        <div style="background:rgba(255,255,255,0.03);border:1px solid var(--border);border-radius:6px;padding:5px 8px;font-size:11px;">
                                            <span style="color:var(--muted);">Role (30%):</span> <b style="color:var(--brown-light)">{r_pct}%</b>
                                        </div>
                                        <div style="background:rgba(255,255,255,0.03);border:1px solid var(--border);border-radius:6px;padding:5px 8px;font-size:11px;">
                                            <span style="color:var(--muted);">Time (20%):</span> <b style="color:var(--brown-light)">{t_pct}%</b>
                                        </div>
                                    </div>
                                    <div style="font-size:11.5px;color:var(--muted);white-space:nowrap;overflow:hidden;text-overflow:ellipsis;">
                                        Jadwal: <b style="color:var(--ink)">{esc(avail_txt)}</b>
                                    </div>
                                </div>
                                <div>
                                    <div style="font-size:10px;font-weight:700;text-transform:uppercase;letter-spacing:.1em;color:var(--brown-light);margin-bottom:5px;">Keahlian &amp; Tingkat Kemahiran</div>
                                    <div style="white-space:nowrap;overflow:hidden;text-overflow:ellipsis;">{c_skills_html}</div>
                                </div>
                            </div>
                        """)
                        act1, act2 = st.columns(2, gap="small")
                        with act1:
                            if st.button(f"+ Ajak {c['name'].split()[0]} ke Tim", key=f"invite_cand_{i}", width="stretch", type="primary"):
                                target_comp = sel_title if sel_title != "Semua Kompetisi" else (comps[0]["title"] if comps else "Kompetisi Umum")
                                leader = prof.get("name") or "Ketua Tim"
                                existing_team = next((t for t in st.session_state.teams if t["competition"] == target_comp), None)
                                if existing_team:
                                    if c["name"] in existing_team["members"]:
                                        st.toast(f"{c['name']} sudah berada di {existing_team['name']}.")
                                    elif len(existing_team["members"]) >= existing_team["max_size"]:
                                        st.toast(f"{existing_team['name']} sudah penuh.")
                                    else:
                                        existing_team["members"].append(c["name"])
                                        st.toast(f"{c['name']} berhasil direkrut ke {existing_team['name']}!")
                                else:
                                    st.session_state.teams.append({
                                        "name": f"Tim {leader.split()[0]}",
                                        "competition": target_comp,
                                        "max_size": 3,
                                        "members": [leader, c["name"]],
                                        "roles_needed": [r for r in ROLE_OPTS if r not in {prof.get("role"), c_role}][:2],
                                        "contact": prof.get("contact", ""),
                                    })
                                    st.toast(f"Tim baru dibentuk bersama {c['name']}! Cek di halaman Tim Saya.")
                        with act2:
                            if c.get("contact"):
                                html(f'<a class="action-link secondary" style="width:100%" href="{esc(safe_url(c["contact"]))}" target="_blank">Hubungi {esc(c["name"].split()[0])} ↗</a>')
                st.write("")

    # --------------------------------------------------------------------------
    # HALAMAN 4: TIM SAYA (Editorial Stage Header + Aligned Team Showcase Cards)
    # --------------------------------------------------------------------------
    else:
        teams = st.session_state.teams
        comps = st.session_state.competitions
        comp_choices = [c["title"] for c in comps] or ["Kompetisi Umum"]

        html(f"""
            <div class="sec-head" style="margin-bottom:28px;">
                <div class="sec-eyebrow">MANAJEMEN KOLABORASI &nbsp;·&nbsp; {len(teams)} TIM TERBUKA</div>
                <div class="sec-title" style="font-size:clamp(34px, 4.6vw, 56px);">Rekrutmen &amp; Manajemen Tim.</div>
                <div class="sec-desc">Bentuk tim baru untuk kompetisi incaranmu, kelola anggota yang direkrut dari halaman Rekomendasi, atau bergabung ke tim terbuka.</div>
            </div>
        """)

        with st.form("create_team_form", clear_on_submit=True):
            st.markdown("#### Bentuk Tim Baru")
            tc1, tc2 = st.columns(2, gap="medium")
            with tc1:
                t_name = st.text_input("Nama Tim *", placeholder="Contoh: Garuda UI Team")
                pre_comp = st.session_state.get("team_target_comp", "")
                comp_idx = comp_choices.index(pre_comp) if pre_comp in comp_choices else 0
                t_comp = st.selectbox("Target Kompetisi", comp_choices, index=comp_idx)
                t_max = st.number_input("Kapasitas Maksimal Anggota", 2, 6, 3)
            with tc2:
                t_roles = st.multiselect("Peran Anggota yang Dicari", ROLE_OPTS, default=[ROLE_OPTS[3], ROLE_OPTS[6]])
                t_contact = st.text_input("Tautan Grup WhatsApp / Kontak Tim", value=prof.get("contact", ""), placeholder="wa.me/628...")

            if st.form_submit_button("Bentuk Tim Sekarang", width="stretch", type="primary"):
                if not t_name.strip():
                    st.error("Nama tim wajib diisi.")
                else:
                    leader = prof["name"] or "Ketua Tim"
                    teams.append({
                        "name": t_name.strip(),
                        "competition": t_comp,
                        "max_size": t_max,
                        "members": [leader],
                        "roles_needed": t_roles,
                        "contact": t_contact.strip(),
                    })
                    st.toast("Tim berhasil dibentuk.")
                    st.rerun()

        st.write("")
        if not teams:
            empty_team_avatar = avatar(prof.get("name", ""), size=78, photo_url=prof.get("photo", ""))
            html(f"""
                <div class="spec-box" style="text-align:center;padding:42px 28px;margin-top:6px;margin-bottom:14px;">
                    <div style="margin-bottom:14px;">{empty_team_avatar}</div>
                    <div style="font-size:11px;font-weight:700;letter-spacing:.16em;color:var(--brown-light);margin-bottom:8px;">BELUM ADA TIM AKTIF</div>
                    <div style="font-size:24px;font-weight:800;letter-spacing:-0.03em;color:#fff;margin-bottom:8px;">Belum Ada Tim yang Terbentuk</div>
                    <div style="font-size:13.5px;color:var(--muted);max-width:520px;margin:0 auto;line-height:1.6;">
                        Isi formulir <b>Bentuk Tim Baru</b> di atas atau rekrut rekan langsung melalui tombol <b>+ Ajak ke Tim</b> pada halaman <b>Rekomendasi</b>.
                    </div>
                </div>
            """)
            if st.button("Cari & Rekrut Rekan di Halaman Rekomendasi →", key="goto_rec_from_team", width="stretch", type="secondary"):
                st.session_state.active_page = "Rekomendasi"
                st.rerun()
        else:
            for row_start in range(0, len(teams), 2):
                cols = st.columns(2, gap="medium")
                for col_idx, tm in enumerate(teams[row_start:row_start + 2]):
                    idx = row_start + col_idx
                    cur_members = tm["members"]
                    is_full = len(cur_members) >= tm["max_size"]
                    user_label = prof["name"] or "Anda"
                    already_in = user_label in cur_members
                    fill_pct = min(100, round(len(cur_members) / max(tm["max_size"], 1) * 100))
                    status_tag = "Tim Penuh" if is_full else "Rekrutmen Terbuka"
                    roles_html = badges(tm["roles_needed"], muted=True) if tm["roles_needed"] else '<span class="rect-tag subtle">Terbuka untuk semua peran</span>'
                    avatars_row = "".join(
                        f'<span style="display:inline-flex;margin-right:6px;">{avatar(m, size=32)}</span>'
                        for m in cur_members[:4]
                    )

                    with cols[col_idx]:
                        html(f"""
                            <div class="spec-box" style="height:256px;padding:22px 24px;margin-bottom:10px;display:flex;flex-direction:column;justify-content:space-between;box-sizing:border-box;">
                                <div style="display:flex;justify-content:space-between;align-items:flex-start;gap:14px;">
                                    <div style="min-width:0;flex:1;">
                                        <div style="display:flex;align-items:center;gap:6px;margin-bottom:6px;flex-wrap:nowrap;overflow:hidden;">
                                            <span class="rect-tag" style="margin:0;white-space:nowrap;">{esc(tm['competition'])}</span>
                                            <span class="rect-tag subtle" style="margin:0;white-space:nowrap;">{esc(status_tag)}</span>
                                        </div>
                                        <div style="font-size:21px;font-weight:800;letter-spacing:-0.025em;color:#fff;line-height:1.2;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;">{esc(tm['name'])}</div>
                                    </div>
                                    <div style="text-align:right;flex:none;padding-left:8px;">
                                        <div style="font-size:32px;font-weight:900;letter-spacing:-0.04em;color:var(--brown-light);line-height:1;">{len(cur_members)}/{tm['max_size']}</div>
                                        <div style="font-size:10px;font-weight:800;letter-spacing:.12em;text-transform:uppercase;color:var(--muted);margin-top:4px;">ANGGOTA</div>
                                    </div>
                                </div>
                                <div>
                                    <div class="bar-track" style="margin:0 0 10px 0;">
                                        <div class="bar-fill" style="width:{fill_pct}%;"></div>
                                    </div>
                                    <div style="display:flex;align-items:center;gap:8px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;">
                                        <div style="display:inline-flex;align-items:center;">{avatars_row}</div>
                                        <span style="font-size:12.5px;color:var(--muted);overflow:hidden;text-overflow:ellipsis;">Anggota: <b style="color:#fff">{esc(', '.join(cur_members))}</b></span>
                                    </div>
                                </div>
                                <div>
                                    <div style="font-size:10.5px;font-weight:700;text-transform:uppercase;letter-spacing:.1em;color:var(--brown-light);margin-bottom:6px;">Mencari Peran</div>
                                    <div style="white-space:nowrap;overflow:hidden;text-overflow:ellipsis;">{roles_html}</div>
                                </div>
                            </div>
                        """)
                        b_col1, b_col2 = st.columns(2, gap="small")
                        with b_col1:
                            if not already_in and not is_full:
                                if st.button(f"Gabung ke {tm['name']}", key=f"join_tm_{idx}", width="stretch", type="primary"):
                                    tm["members"].append(user_label)
                                    st.toast(f"Berhasil bergabung ke {tm['name']}.")
                                    st.rerun()
                            elif not is_full:
                                if st.button("+ Cari Anggota Lagi →", key=f"find_more_{idx}", width="stretch", type="primary"):
                                    if tm["competition"] in [c["title"] for c in comps]:
                                        st.session_state.selected_comp = tm["competition"]
                                    st.session_state.active_page = "Rekomendasi"
                                    st.rerun()
                            else:
                                st.button("Tim Sudah Penuh", key=f"join_tm_{idx}", width="stretch", disabled=True)
                        with b_col2:
                            if tm.get("contact"):
                                html(f'<a class="action-link secondary" style="width:100%" href="{esc(safe_url(tm["contact"]))}" target="_blank">Hubungi Tim ↗</a>')
                            else:
                                st.button("Kontak Belum Diisi", key=f"no_contact_tm_{idx}", width="stretch", disabled=True)
                st.write("")
