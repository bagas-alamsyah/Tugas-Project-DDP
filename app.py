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

# 1. State Initialization
st.session_state.setdefault("view", "landing")  # "landing" | "login" | "signup" | "app"
st.session_state.setdefault("accounts", {})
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
# STAGE 1: SCROLLABLE APPLE / ASUS SHOWCASE LANDING PAGE
# ==============================================================================
if curr_view == "landing":
    # --- SECTION 1: HERO UTAMA (Above the Fold) ---
    html("""
        <div class="landing-wrap">
            <div class="landing-eyebrow">CARI TEMAN LOMBA &nbsp;·&nbsp; FASILKOM UI</div>
            <div class="landing-title">Bangun Tim Terbaik.<br>Menangkan Kompetisi.</div>
            <div class="landing-sub">
                Platform kolaborasi mahasiswa untuk menemukan rekan satu frekuensi berdasarkan kesesuaian keahlian, peran tim, dan ketersediaan waktu.
            </div>
        </div>
    """)

    _, btn_left, btn_right, _ = st.columns([1.3, 0.7, 0.7, 1.3], gap="small")
    with btn_left:
        if st.button("Log In", key="hero_login", width="stretch", type="primary"):
            set_view("login")
    with btn_right:
        if st.button("Sign Up", key="hero_signup", width="stretch", type="secondary"):
            set_view("signup")

    html("""
        <div class="scroll-cue">
            <div class="scroll-cue-lbl">Scroll untuk Eksplorasi</div>
            <div class="scroll-cue-line"></div>
        </div>
    """)

    # --- SECTION 2: THE 50-30-20 MATCHING ENGINE (Scroll-Driven Spec Showcase) ---
    html("""
        <div class="sec-head sr-up">
            <div class="sec-eyebrow">ALGORITMA PENCOCOKAN OBJEKTIF</div>
            <div class="sec-title">Dirancang dengan presisi matematis.</div>
            <div class="sec-desc">
                Bukan sekadar daftar kontak. Setiap rekomendasi kandidat dihitung menggunakan pembobotan tiga variabel utama agar komposisi tim saling melengkapi.
            </div>
        </div>

        <div class="spec-master sr-scale">
            <div style="display:flex;justify-content:space-between;align-items:flex-end;flex-wrap:wrap;gap:16px;margin-bottom:18px;">
                <div>
                    <div style="font-size:11px;font-weight:700;letter-spacing:.16em;text-transform:uppercase;color:var(--brown-light);margin-bottom:6px;">FORMULA SKOR KECOCOKAN</div>
                    <div style="font-size:clamp(20px, 2.5vw, 30px);font-weight:800;color:#fff;letter-spacing:-0.03em;">
                        Score = (0.50 × Skill) + (0.30 × Role) + (0.20 × Time)
                    </div>
                </div>
                <div style="font-size:13px;font-weight:700;color:var(--brown-light);background:var(--brown-soft);border:1px solid var(--border-strong);padding:6px 14px;border-radius:6px;">
                    Diurutkan Otomatis dari Skor Tertinggi
                </div>
            </div>
            <div style="display:grid;grid-template-columns:5fr 3fr 2fr;gap:6px;height:10px;border-radius:99px;overflow:hidden;background:rgba(255,255,255,.06);">
                <div style="background:linear-gradient(90deg,#8B5E3C,#C49A6C);"></div>
                <div style="background:rgba(196,154,108,.65);"></div>
                <div style="background:rgba(196,154,108,.35);"></div>
            </div>
            <div style="display:grid;grid-template-columns:5fr 3fr 2fr;gap:6px;margin-top:8px;font-size:11px;font-weight:700;color:var(--muted);">
                <div>50% SKILL OVERLAP</div>
                <div>30% ROLE FIT</div>
                <div>20% TIME OVERLAP</div>
            </div>
        </div>

        <div class="spec-grid-3">
            <div class="spec-box sr-left">
                <div style="font-size:11px;font-weight:700;letter-spacing:.14em;color:var(--brown-light);">VARIABEL 01</div>
                <div class="spec-big-num">50%</div>
                <div style="font-size:18px;font-weight:800;color:#fff;margin-bottom:8px;">Skill Overlap</div>
                <div style="font-size:13px;color:var(--muted);line-height:1.6;">
                    Mengukur irisan maupun komplementaritas keahlian teknis (Python, ML, UI/UX, Finance) yang dikalikan dengan bobot tingkat kemahiran: Pemula (60%), Menengah (80%), dan Mahir (100%).
                </div>
            </div>
            <div class="spec-box sr-up">
                <div style="font-size:11px;font-weight:700;letter-spacing:.14em;color:var(--brown-light);">VARIABEL 02</div>
                <div class="spec-big-num">30%</div>
                <div style="font-size:18px;font-weight:800;color:#fff;margin-bottom:8px;">Role Fit</div>
                <div style="font-size:13px;color:var(--muted);line-height:1.6;">
                    Memastikan tim tidak menumpuk di satu peran yang sama. Kandidat dengan peran yang sedang dibutuhkan oleh target kompetisimu mendapatkan prioritas skor tertinggi.
                </div>
            </div>
            <div class="spec-box sr-right">
                <div style="font-size:11px;font-weight:700;letter-spacing:.14em;color:var(--brown-light);">VARIABEL 03</div>
                <div class="spec-big-num">20%</div>
                <div style="font-size:18px;font-weight:800;color:#fff;margin-bottom:8px;">Time Overlap</div>
                <div style="font-size:13px;color:var(--muted);line-height:1.6;">
                    Mencocokkan ketersediaan waktu luang mingguan antara kamu dan calon rekan tim agar eksekusi proyek, riset, dan latihan pitching berjalan tanpa kendala jadwal.
                </div>
            </div>
        </div>
    """)

    # --- SECTION 3: ANATOMI TIM JUARA (Photographic Discipline Cards) ---
    html(f"""
        <div class="sec-head sr-up">
            <div class="sec-eyebrow">KOMPOSISI LINTAS DISIPLIN</div>
            <div class="sec-title">Satu tim. Tiga kekuatan utama.</div>
            <div class="sec-desc">
                Kompetisi mahasiswa modern menuntut kolaborasi antara eksekusi kode, ketajaman analisis data, estetika antarmuka, dan strategi bisnis.
            </div>
        </div>

        <div class="role-showcase-grid">
            <div class="role-photo-card sr-left">
                <div class="role-photo-bg" style="background-image:linear-gradient(180deg, rgba(10,8,7,.15) 0%, rgba(10,8,7,.94) 85%), url('{BG_PHOTOS['Kompetisi']}');"></div>
                <div class="role-photo-content">
                    <div style="font-size:10.5px;font-weight:700;letter-spacing:.14em;color:var(--brown-light);margin-bottom:6px;">HACKATHON &amp; SOFTWARE</div>
                    <div style="font-size:22px;font-weight:800;color:#fff;margin-bottom:8px;letter-spacing:-0.02em;">Engineering &amp; Architecture</div>
                    <div style="font-size:13px;color:var(--muted);line-height:1.55;margin-bottom:14px;">
                        Membangun prototipe fungsional dari sisi frontend, arsitektur backend API, hingga keamanan siber dalam waktu terbatas.
                    </div>
                    <div>
                        <span class="rect-tag">Fullstack Dev</span>
                        <span class="rect-tag">Backend</span>
                        <span class="rect-tag">Cyber Security</span>
                    </div>
                </div>
            </div>

            <div class="role-photo-card sr-up">
                <div class="role-photo-bg" style="background-image:linear-gradient(180deg, rgba(10,8,7,.15) 0%, rgba(10,8,7,.94) 85%), url('{BG_PHOTOS['Profil']}');"></div>
                <div class="role-photo-content">
                    <div style="font-size:10.5px;font-weight:700;letter-spacing:.14em;color:var(--brown-light);margin-bottom:6px;">AI &amp; DATA SCIENCE</div>
                    <div style="font-size:22px;font-weight:800;color:#fff;margin-bottom:8px;letter-spacing:-0.02em;">Intelligence &amp; Analytics</div>
                    <div style="font-size:13px;color:var(--muted);line-height:1.55;margin-bottom:14px;">
                        Mengolah dataset kompleks, melatih model machine learning prediktif, serta menerjemahkan metrik menjadi insight tajam.
                    </div>
                    <div>
                        <span class="rect-tag">Machine Learning</span>
                        <span class="rect-tag">Python</span>
                        <span class="rect-tag">Data / ML Engineer</span>
                    </div>
                </div>
            </div>

            <div class="role-photo-card sr-right">
                <div class="role-photo-bg" style="background-image:linear-gradient(180deg, rgba(10,8,7,.15) 0%, rgba(10,8,7,.94) 85%), url('{BG_PHOTOS['Tim Saya']}');"></div>
                <div class="role-photo-content">
                    <div style="font-size:10.5px;font-weight:700;letter-spacing:.14em;color:var(--brown-light);margin-bottom:6px;">PRODUCT, UI/UX &amp; BUSINESS</div>
                    <div style="font-size:22px;font-weight:800;color:#fff;margin-bottom:8px;letter-spacing:-0.02em;">Design &amp; Deal-Making</div>
                    <div style="font-size:13px;color:var(--muted);line-height:1.55;margin-bottom:14px;">
                        Merancang pengalaman pengguna yang intuitif, menyusun proyeksi finansial, dan memukau dewan juri saat sesi pitching.
                    </div>
                    <div>
                        <span class="rect-tag">UI/UX Design</span>
                        <span class="rect-tag">Business Analysis</span>
                        <span class="rect-tag">Pitching</span>
                    </div>
                </div>
            </div>
        </div>
    """)

    # --- SECTION 4: ALUR KERJA 4 LANGKAH & KOMPETISI TARGET ---
    html("""
        <div class="sec-head sr-up">
            <div class="sec-eyebrow">ALUR KOLABORASI</div>
            <div class="sec-title">Dari profil menuju podium.</div>
            <div class="sec-desc">
                Empat tahapan terstruktur untuk membantu kamu membangun tim impian tanpa membuang waktu mencari secara manual.
            </div>
        </div>

        <div class="workflow-grid">
            <div class="workflow-step sr-left">
                <div style="font-size:12px;font-weight:800;color:var(--brown-light);margin-bottom:10px;">LANGKAH 01</div>
                <div style="font-size:16.5px;font-weight:800;color:#fff;margin-bottom:6px;">Bangun Profil &amp; Skill</div>
                <div style="font-size:12.5px;color:var(--muted);line-height:1.55;">
                    Daftarkan akun, pilih peran utama, keahlian, tingkat kemahiran, jadwal luang, serta tautan portofolio GitHub atau LinkedIn.
                </div>
            </div>
            <div class="workflow-step sr-up">
                <div style="font-size:12px;font-weight:800;color:var(--brown-light);margin-bottom:10px;">LANGKAH 02</div>
                <div style="font-size:16.5px;font-weight:800;color:#fff;margin-bottom:6px;">Pilih Target Kompetisi</div>
                <div style="font-size:12.5px;color:var(--muted);line-height:1.55;">
                    Telusuri katalog lomba aktif berdasarkan kategori bidang, batas waktu pendaftaran, kapasitas tim, dan daftar peran yang dicari.
                </div>
            </div>
            <div class="workflow-step sr-up">
                <div style="font-size:12px;font-weight:800;color:var(--brown-light);margin-bottom:10px;">LANGKAH 03</div>
                <div style="font-size:16.5px;font-weight:800;color:#fff;margin-bottom:6px;">Analisis Peringkat Rekan</div>
                <div style="font-size:12.5px;color:var(--muted);line-height:1.55;">
                    Dapatkan daftar rekomendasi kandidat yang telah diurutkan otomatis berdasarkan skor kecocokan tertinggi untuk lomba pilihanmu.
                </div>
            </div>
            <div class="workflow-step sr-right">
                <div style="font-size:12px;font-weight:800;color:var(--brown-light);margin-bottom:10px;">LANGKAH 04</div>
                <div style="font-size:16.5px;font-weight:800;color:#fff;margin-bottom:6px;">Bentuk &amp; Gabung Tim</div>
                <div style="font-size:12.5px;color:var(--muted);line-height:1.55;">
                    Buka rekrutmen tim barumu sendiri atau langsung bergabung ke tim terbuka dan hubungi rekan lewat tautan WhatsApp/LinkedIn.
                </div>
            </div>
        </div>

        <div class="arena-strip sr-scale">
            <div>
                <div style="font-size:10.5px;font-weight:700;letter-spacing:.14em;text-transform:uppercase;color:var(--brown-light);margin-bottom:4px;">DIREKTORI AJANG KOMPETISI MAHASISWA</div>
                <div style="font-size:18px;font-weight:800;color:#fff;">Siap digunakan untuk berbagai kompetisi tingkat nasional.</div>
            </div>
            <div style="display:flex;flex-wrap:wrap;gap:8px;">
                <span class="rect-tag">GEMASTIK</span>
                <span class="rect-tag">COMPFEST UI</span>
                <span class="rect-tag">Arkavidia ITB</span>
                <span class="rect-tag">Find IT! UGM</span>
                <span class="rect-tag">National Business Case</span>
                <span class="rect-tag">ICPC Regional</span>
            </div>
        </div>
    """)

    # --- SECTION 5: BOTTOM CTA & OFFICIAL FOOTER ---
    html("""
        <div class="sec-head sr-up" style="margin-top:90px;margin-bottom:24px;">
            <div class="sec-eyebrow">MULAI KOLABORASI SEKARANG</div>
            <div class="sec-title" style="font-size:clamp(26px, 3.2vw, 40px);">Siap menemukan rekan tim terbaikmu?</div>
        </div>
    """)

    _, b_bot_l, b_bot_r, _ = st.columns([1.3, 0.7, 0.7, 1.3], gap="small")
    with b_bot_l:
        if st.button("Masuk ke Akun", key="footer_login", width="stretch", type="primary"):
            set_view("login")
    with b_bot_r:
        if st.button("Daftar Akun Baru", key="footer_signup", width="stretch", type="secondary"):
            set_view("signup")

    html("""
        <div class="landing-footer">
            <div>
                <b style="color:#fff;">Cari Teman Lomba</b> &nbsp;·&nbsp; Tugas Akhir DDP 1 (G) Fasilkom Universitas Indonesia
            </div>
            <div>
                Kelompok 17: Haris Zidan &nbsp;·&nbsp; Farraj Bagas Alamsyah &nbsp;·&nbsp; Muhammad Nur Ataya
            </div>
        </div>
    """)

# ==============================================================================
# STAGE 2A: DEDICATED LOG IN PAGE
# ==============================================================================
elif curr_view == "login":
    _, col_card, _ = st.columns([0.9, 1.2, 0.9])
    with col_card:
        if st.button("← Kembali ke Beranda", type="secondary"):
            set_view("landing")

        with st.form("login_form"):
            html("""
                <div style="margin-bottom:14px;">
                    <div style="font-size:11px;font-weight:700;letter-spacing:.14em;text-transform:uppercase;color:var(--brown-light);margin-bottom:4px;">Autentikasi Akun</div>
                    <div style="font-size:26px;font-weight:800;letter-spacing:-0.03em;color:#fff;">Log In</div>
                    <div style="font-size:13px;color:var(--muted);margin-top:4px;">Masuk ke akun kolaborasimu untuk melanjutkan.</div>
                </div>
            """)
            email_in = st.text_input("Email atau Username", placeholder="nama@ui.ac.id")
            pass_in = st.text_input("Kata Sandi", type="password", placeholder="••••••••")

            if st.form_submit_button("Masuk ke Aplikasi", width="stretch", type="primary"):
                if not email_in.strip() or not pass_in.strip():
                    st.error("Masukkan email/username dan kata sandi.")
                else:
                    acc_key = email_in.strip().lower()
                    acc = st.session_state.accounts.get(acc_key)
                    if not acc:
                        st.error("Akun belum terdaftar. Silakan buat akun terlebih dahulu di halaman Sign Up.")
                    elif acc["password"] != pass_in:
                        st.error("Kata sandi tidak sesuai.")
                    else:
                        st.session_state.current_account = acc_key
                        if "profile" in acc:
                            st.session_state.user_profile = dict(acc["profile"])
                        else:
                            st.session_state.user_profile["name"] = acc["name"]
                            st.session_state.user_profile["campus"] = acc["campus"]
                        set_view("app")

        if st.button("Belum punya akun? Sign Up →", width="stretch", type="secondary"):
            set_view("signup")

# ==============================================================================
# STAGE 2B: DEDICATED SIGN UP PAGE
# ==============================================================================
elif curr_view == "signup":
    _, col_card, _ = st.columns([0.85, 1.3, 0.85])
    with col_card:
        if st.button("← Kembali ke Beranda", type="secondary"):
            set_view("landing")

        with st.form("signup_form"):
            html("""
                <div style="margin-bottom:14px;">
                    <div style="font-size:11px;font-weight:700;letter-spacing:.14em;text-transform:uppercase;color:var(--brown-light);margin-bottom:4px;">Registrasi Peserta</div>
                    <div style="font-size:26px;font-weight:800;letter-spacing:-0.03em;color:#fff;">Sign Up</div>
                    <div style="font-size:13px;color:var(--muted);margin-top:4px;">Buat akun baru untuk mulai mencari rekan tim lomba.</div>
                </div>
            """)
            reg_name = st.text_input("Nama Lengkap *", placeholder="Farraj Bagas")
            reg_campus = st.text_input("Universitas / Institusi *", placeholder="Universitas Indonesia")
            reg_email = st.text_input("Email Kampus / Username *", placeholder="farraj.bagas@ui.ac.id")
            reg_pass = st.text_input("Buat Kata Sandi *", type="password", placeholder="Minimal 6 karakter")

            if st.form_submit_button("Buat Akun & Masuk", width="stretch", type="primary"):
                if not reg_name.strip() or not reg_email.strip() or not reg_pass.strip():
                    st.error("Nama lengkap, email, dan kata sandi wajib diisi.")
                else:
                    acc_key = reg_email.strip().lower()
                    new_prof = {
                        "name": reg_name.strip(), "major": "", "year": 2026, "campus": reg_campus.strip(),
                        "role": "Software / Fullstack Developer", "skills": [], "skill_levels": {},
                        "level": "Menengah", "vibe_pref": "Fleksibel",
                        "availability": "", "availability_slots": [], "contact": "", "portfolio": "", "photo": ""
                    }
                    st.session_state.accounts[acc_key] = {
                        "name": reg_name.strip(),
                        "campus": reg_campus.strip(),
                        "password": reg_pass,
                        "profile": dict(new_prof),
                    }
                    st.session_state.current_account = acc_key
                    st.session_state.user_profile = dict(new_prof)
                    set_view("app")

        if st.button("Sudah punya akun? Log In →", width="stretch", type="secondary"):
            set_view("login")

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
            set_view("landing")

    # --------------------------------------------------------------------------
    # HALAMAN 1: PROFIL (Workspace Header + Unified Identity Card + Glass Editor)
    # --------------------------------------------------------------------------
    if page == "Profil":
        disp_name = prof["name"] if prof["name"] else "Profil Belum Dilengkapi"
        disp_affil = (
            f"{prof.get('major') or 'Program Studi Belum Diisi'} · {prof.get('campus') or 'Universitas Belum Diisi'} · Angkatan {prof['year']}"
        )
        curr_skill_levels = prof.get("skill_levels") or {s: prof.get("level", "Menengah") for s in prof.get("skills", [])}
        curr_slots = prof.get("availability_slots") or ([prof["availability"]] if prof.get("availability") else [])
        skills_markup = skill_level_badges(prof.get("skills", []), curr_skill_levels, prof.get("level", "Menengah"))
        slots_markup = badges(curr_slots, muted=True) if curr_slots else '<span class="rect-tag subtle">Belum ada jadwal dipilih</span>'
        hero_avatar = avatar(prof["name"], size=76, photo_url=prof.get("photo", ""))

        links_list = []
        if prof.get("contact"):
            links_list.append(f'<a class="action-link" style="height:34px !important;font-size:12px !important;" href="{esc(safe_url(prof["contact"]))}" target="_blank">WhatsApp / LinkedIn ↗</a>')
        if prof.get("portfolio"):
            links_list.append(f'<a class="action-link secondary" style="height:34px !important;font-size:12px !important;" href="{esc(safe_url(prof["portfolio"]))}" target="_blank">Portofolio / GitHub ↗</a>')
        links_html = f'<div style="display:flex;flex-wrap:wrap;gap:8px;">{"".join(links_list)}</div>' if links_list else '<span class="rect-tag subtle">Kontak belum diisi</span>'

        html(f"""
            <div class="catalog-header" style="margin-top:6px;">
                <div>
                    <div style="font-size:11px;font-weight:700;letter-spacing:.15em;text-transform:uppercase;color:var(--brown-light);margin-bottom:4px;">Profil Peserta</div>
                    <div style="font-size:clamp(26px, 3vw, 34px);font-weight:800;letter-spacing:-0.03em;color:#fff;line-height:1.1;">Identitas &amp; Keahlian</div>
                </div>
                <div style="font-size:12.5px;color:var(--muted);">
                    Data profil digunakan sebagai acuan perhitungan skor kecocokan tim.
                </div>
            </div>

            <div class="spec-box" style="padding:24px 28px;margin-bottom:20px;">
                <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:16px;padding-bottom:18px;margin-bottom:18px;border-bottom:1px solid var(--border);">
                    <div style="display:flex;align-items:center;gap:16px;min-width:0;">
                        {hero_avatar}
                        <div style="min-width:0;">
                            <div style="display:flex;align-items:center;gap:6px;flex-wrap:wrap;margin-bottom:5px;">
                                <span class="rect-tag" style="margin:0;">{esc(prof.get('role', 'Kolaborator'))}</span>
                                {vibe_badge(prof.get('vibe_pref', 'Fleksibel'))}
                            </div>
                            <div style="font-size:22px;font-weight:800;letter-spacing:-0.025em;color:#fff;line-height:1.2;">{esc(disp_name)}</div>
                            <div style="font-size:13px;color:var(--muted);margin-top:3px;">{esc(disp_affil)}</div>
                        </div>
                    </div>
                    {links_html}
                </div>
                <div style="display:grid;grid-template-columns:1.25fr 1fr;gap:22px;">
                    <div>
                        <div style="font-size:10.5px;font-weight:700;letter-spacing:.12em;text-transform:uppercase;color:var(--brown-light);margin-bottom:8px;">Keahlian &amp; Level ({len(prof.get('skills', []))})</div>
                        <div>{skills_markup}</div>
                    </div>
                    <div>
                        <div style="font-size:10.5px;font-weight:700;letter-spacing:.12em;text-transform:uppercase;color:var(--brown-light);margin-bottom:8px;">Jadwal Luang Mingguan</div>
                        <div>{slots_markup}</div>
                    </div>
                </div>
            </div>
        """)

        with st.container(key="glass_profile_editor"):
            st.markdown("#### Edit Data Profil")
            col_l, col_r = st.columns(2, gap="medium")
            with col_l:
                name = st.text_input("Nama Lengkap *", value=prof["name"], placeholder="Farraj Bagas")
                curr_role = prof.get("role", ROLE_OPTS[0])
                role = st.selectbox("Peran Utama dalam Tim *", ROLE_OPTS, index=ROLE_OPTS.index(curr_role) if curr_role in ROLE_OPTS else 0)
                campus = st.text_input("Universitas / Institusi", value=prof["campus"], placeholder="Universitas Indonesia")
                c_maj, c_yr = st.columns([1.4, 0.8], gap="small")
                major = c_maj.text_input("Program Studi", value=prof["major"], placeholder="Ilmu Komputer")
                year = c_yr.number_input("Angkatan", 2015, 2030, prof["year"])
            with col_r:
                skills = st.multiselect("Pilih Keahlian Utama *", SKILL_OPTS, default=prof["skills"])
                valid_default_slots = [s for s in curr_slots if s in TIME_SLOT_OPTS]
                avail_slots = st.multiselect(
                    "Jadwal Luang Mingguan *",
                    TIME_SLOT_OPTS,
                    default=valid_default_slots or [TIME_SLOT_OPTS[1], TIME_SLOT_OPTS[3]],
                )
                curr_vibe = prof.get("vibe_pref", "Fleksibel")
                vibe_pref = st.selectbox(
                    "Preferensi Vibe Coding / AI *",
                    VIBE_USER_OPTS,
                    index=VIBE_USER_OPTS.index(curr_vibe) if curr_vibe in VIBE_USER_OPTS else 2,
                )
                c_wa, c_pf = st.columns(2, gap="small")
                contact = c_wa.text_input("WhatsApp / LinkedIn", value=prof.get("contact", ""), placeholder="wa.me/62812...")
                portfolio = c_pf.text_input("Portofolio / GitHub", value=prof["portfolio"], placeholder="github.com/username")

            new_skill_levels = {}
            if skills:
                html('<div style="font-size:11px;font-weight:700;letter-spacing:.1em;text-transform:uppercase;color:var(--brown-light);margin:8px 0 8px;">Tingkat Kemahiran per Keahlian</div>')
                lvl_cols = st.columns(min(len(skills), 3), gap="small")
                for idx, sk in enumerate(skills):
                    prev_lvl = curr_skill_levels.get(sk, prof.get("level", "Menengah"))
                    with lvl_cols[idx % len(lvl_cols)]:
                        new_skill_levels[sk] = st.selectbox(
                            f"Level {sk}",
                            LEVEL_OPTS,
                            index=LEVEL_OPTS.index(prev_lvl) if prev_lvl in LEVEL_OPTS else 1,
                            key=f"sk_lvl_{sk}",
                        )

            uploaded_photo = st.file_uploader("Foto Profil (Opsional, PNG/JPG/WEBP)", type=["png", "jpg", "jpeg", "webp"])

            st.write("")
            if st.button("Simpan Perubahan Profil", key="save_profile_btn", width="stretch", type="primary"):
                if not name.strip() or not skills:
                    st.error("Nama lengkap dan minimal 1 keahlian wajib diisi.")
                else:
                    photo_data = prof.get("photo", "")
                    if uploaded_photo is not None:
                        mime = uploaded_photo.type or "image/jpeg"
                        b64 = base64.b64encode(uploaded_photo.getvalue()).decode("ascii")
                        photo_data = f"data:{mime};base64,{b64}"
                    avg_weight = sum(LEVEL_WEIGHTS[new_skill_levels.get(s, "Menengah")] for s in skills) / len(skills)
                    dominant_lvl = "Mahir" if avg_weight >= 0.9 else ("Menengah" if avg_weight >= 0.72 else "Pemula")
                    avail_str = ", ".join(avail_slots) if avail_slots else "Fleksibel Setiap Hari"
                    updated_prof = {
                        "name": name.strip(),
                        "major": major.strip(),
                        "year": year,
                        "campus": campus.strip(),
                        "role": role,
                        "skills": skills,
                        "skill_levels": new_skill_levels,
                        "level": dominant_lvl,
                        "vibe_pref": vibe_pref,
                        "availability": avail_str,
                        "availability_slots": avail_slots,
                        "contact": contact.strip(),
                        "portfolio": portfolio.strip(),
                        "photo": photo_data,
                    }
                    st.session_state.user_profile = updated_prof
                    curr_acc = st.session_state.get("current_account", "")
                    if curr_acc and curr_acc in st.session_state.accounts:
                        st.session_state.accounts[curr_acc]["name"] = updated_prof["name"]
                        st.session_state.accounts[curr_acc]["campus"] = updated_prof["campus"]
                        st.session_state.accounts[curr_acc]["profile"] = dict(updated_prof)
                    st.toast("Profil berhasil diperbarui.")
                    st.rerun()

    # --------------------------------------------------------------------------
    # HALAMAN 2: KOMPETISI (Workspace Header + Integrated Glass Cards + Auto-Detect)
    # --------------------------------------------------------------------------
    elif page == "Kompetisi":
        if not st.session_state.competitions:
            st.session_state.competitions = load_initial_competitions()
        comps = st.session_state.competitions
        cat_photos = {
            "Hackathon": BG_PHOTOS["auth"],
            "Data Science": BG_PHOTOS["Profil"],
            "UI/UX Design": BG_PHOTOS["Tim Saya"],
            "Business Case": BG_PHOTOS["Rekomendasi"],
            "Competitive Programming": BG_PHOTOS["Kompetisi"],
        }

        html(f"""
            <div class="catalog-header" style="margin-top:6px;">
                <div>
                    <div style="font-size:11px;font-weight:700;letter-spacing:.15em;text-transform:uppercase;color:var(--brown-light);margin-bottom:4px;">Direktori Kompetisi</div>
                    <div style="font-size:clamp(26px, 3vw, 34px);font-weight:800;letter-spacing:-0.03em;color:#fff;line-height:1.1;">Katalog Ajang Lomba</div>
                </div>
                <div style="font-size:12.5px;font-weight:700;color:var(--brown-light);background:var(--brown-soft);border:1px solid var(--border-strong);padding:7px 14px;border-radius:8px;">
                    {len(comps)} Kompetisi Terdaftar
                </div>
            </div>
        """)

        c1, c2, c3, c4 = st.columns([1.8, 1, 1.05, 0.9], gap="small")
        q = c1.text_input("Cari", placeholder="Cari nama kompetisi, penyelenggara, peran, atau skill...", label_visibility="collapsed").strip().lower()
        cat_f = c2.selectbox("Kategori", ["Semua Kategori", *CAT_OPTS], label_visibility="collapsed")
        vibe_f = c3.selectbox("Kebijakan AI", ["Semua Kebijakan AI", *VIBE_COMP_OPTS], label_visibility="collapsed")
        sort_f = c4.selectbox("Urutan", ["Deadline Terdekat", "Nama (A-Z)", "Terbaru"], label_visibility="collapsed")

        with st.expander("+ Cek atau Tambah Kompetisi Baru (Auto-Suggest & Anti-Duplikat)"):
            html("""
                <div style="font-size:12.5px;color:var(--muted);margin-bottom:10px;">
                    Ketik nama lomba (misal: <i>gema</i> untuk <b>GEMASTIK</b>). Jika sudah ada di katalog, sistem langsung mengarahkanmu untuk membuat tim agar tidak ada data ganda.
                </div>
            """)
            existing_titles = [c["title"] for c in comps]
            if "accept_new_options" in inspect.signature(st.selectbox).parameters:
                title_in = st.selectbox(
                    "Cari atau Ketik Nama Kompetisi *",
                    existing_titles,
                    index=None,
                    placeholder="Ketik 'gema' untuk lihat Gemastik, atau ketik nama lomba baru...",
                    accept_new_options=True,
                    key="new_comp_title_select",
                ) or ""
            else:
                title_in = st.text_input(
                    "Cari atau Ketik Nama Kompetisi *",
                    key="new_comp_title",
                    placeholder="Contoh: Gemastik atau GarudaHacks AI Datathon 2026",
                )

            matched_existing = find_existing_competition(title_in, comps)
            if matched_existing:
                html(f"""
                    <div style="background:rgba(139,94,60,0.16);border:1px solid var(--border-strong);border-radius:12px;padding:16px 18px;margin:8px 0 12px;">
                        <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:8px;margin-bottom:6px;">
                            <span style="font-size:10.5px;font-weight:800;letter-spacing:.14em;text-transform:uppercase;color:var(--brown-light);">KOMPETISI SUDAH TERDAFTAR DI KATALOG</span>
                            {vibe_badge(matched_existing.get('vibe_policy', 'Boleh Vibe Coding'))}
                        </div>
                        <div style="font-size:17px;font-weight:800;color:#fff;margin-bottom:3px;">{esc(matched_existing['title'])}</div>
                        <div style="font-size:12.5px;color:var(--muted);">
                            {esc(matched_existing['category'])} · Penyelenggara: <b style="color:var(--ink)">{esc(matched_existing['organizer'])}</b> · Tenggat: <b style="color:var(--ink)">{esc(matched_existing['deadline'])}</b>
                        </div>
                        <div style="font-size:12.5px;color:var(--ink);margin-top:8px;">
                            Kamu tidak perlu menambahkan lomba ini lagi — langsung bentuk tim atau cari rekan untuk kompetisi ini.
                        </div>
                    </div>
                """)
                dup_c1, dup_c2 = st.columns(2, gap="small")
                with dup_c1:
                    if st.button("Bentuk Tim untuk Lomba Ini →", key="dup_go_team", width="stretch", type="primary"):
                        st.session_state.team_target_comp = matched_existing["title"]
                        st.session_state.active_page = "Tim Saya"
                        st.rerun()
                with dup_c2:
                    if st.button("Cari Rekan untuk Lomba Ini →", key="dup_go_rec", width="stretch", type="secondary"):
                        st.session_state.selected_comp = matched_existing["title"]
                        st.session_state.active_page = "Rekomendasi"
                        st.rerun()
            elif title_in.strip():
                auto_cat, auto_roles, auto_skills = auto_detect_comp_specs(title_in)
                f2, f3 = st.columns([1.4, 0.8], gap="small")
                cat_in = f2.selectbox("Kategori Bidang", CAT_OPTS, index=CAT_OPTS.index(auto_cat))
                team_size_in = f3.number_input("Ukuran Tim (Orang)", 2, 8, 3)

                f4, f5, f6_v = st.columns([1.2, 0.9, 1], gap="small")
                org_in = f4.text_input("Penyelenggara", key="new_comp_org", placeholder="Contoh: Universitas / Kementerian / Institusi")
                ddl_in = f5.date_input("Batas Pendaftaran", key="new_comp_ddl")
                default_vibe_idx = 1 if auto_cat == "Competitive Programming" else 0
                vibe_in = f6_v.selectbox("Kebijakan Vibe Coding / AI", VIBE_COMP_OPTS, index=default_vibe_idx)

                f6, f7 = st.columns(2, gap="small")
                roles_req = f6.multiselect(
                    "Peran yang Dibutuhkan",
                    ROLE_OPTS,
                    default=[r for r in auto_roles if r in ROLE_OPTS],
                    key=f"roles_auto_{auto_cat}",
                )
                skills_req = f7.multiselect(
                    "Keahlian yang Dibutuhkan",
                    SKILL_OPTS,
                    default=[s for s in auto_skills if s in SKILL_OPTS],
                    key=f"skills_auto_{auto_cat}",
                )

                if st.button("Simpan Kompetisi ke Katalog", key="btn_save_comp", width="stretch", type="primary"):
                    final_roles = roles_req or auto_roles
                    final_skills = skills_req or auto_skills
                    comps.insert(0, {
                        "title": title_in.strip(),
                        "category": cat_in,
                        "organizer": org_in.strip() or "Penyelenggara Nasional",
                        "deadline": str(ddl_in),
                        "team_size": team_size_in,
                        "vibe_policy": vibe_in,
                        "roles_needed": final_roles,
                        "required_skills": final_skills,
                    })
                    st.toast(f"Kompetisi '{title_in.strip()}' berhasil ditambahkan.")
                    st.rerun()

        filtered = [
            c for c in comps
            if (cat_f == "Semua Kategori" or c["category"] == cat_f)
            and (vibe_f == "Semua Kebijakan AI" or c.get("vibe_policy", "Boleh Vibe Coding") == vibe_f)
            and (
                not q
                or q in c["title"].lower()
                or q in c["organizer"].lower()
                or q in " ".join(c.get("roles_needed", [])).lower()
                or q in " ".join(c.get("required_skills", [])).lower()
            )
        ]
        if sort_f == "Deadline Terdekat":
            filtered.sort(key=lambda x: x["deadline"])
        elif sort_f == "Nama (A-Z)":
            filtered.sort(key=lambda x: x["title"].lower())

        if not filtered:
            html("""
                <div class="spec-box" style="text-align:center;padding:42px 28px;margin-top:14px;">
                    <div style="font-size:11px;font-weight:700;letter-spacing:.15em;color:var(--brown-light);margin-bottom:8px;">HASIL PENCARIAN KOSONG</div>
                    <div style="font-size:22px;font-weight:800;letter-spacing:-0.025em;color:#fff;margin-bottom:6px;">Kompetisi Tidak Ditemukan</div>
                    <div style="font-size:13.5px;color:var(--muted);max-width:480px;margin:0 auto;line-height:1.6;">
                        Ubah filter kategori/kata kunci, atau tambahkan lomba baru lewat panel <b>+ Tambah Kompetisi Baru</b> di atas.
                    </div>
                </div>
            """)
        else:
            st.write("")
            for row_start in range(0, len(filtered), 2):
                cols = st.columns(2, gap="medium")
                for col_idx, comp in enumerate(filtered[row_start:row_start + 2]):
                    i = row_start + col_idx
                    t_size = comp.get("team_size", 3)
                    r_needed = comp.get("roles_needed", [])
                    s_needed = comp.get("required_skills", [])
                    roles_markup = badges(r_needed) if r_needed else '<span class="rect-tag subtle">Semua Peran</span>'
                    skills_markup = badges(s_needed, muted=True) if s_needed else '<span class="rect-tag subtle">Semua Keahlian</span>'
                    photo_bg = cat_photos.get(comp["category"], BG_PHOTOS["Kompetisi"])
                    with cols[col_idx]:
                        with st.container(key=f"glass_card_comp_{i}"):
                            html(f"""
                                <div class="comp-banner-wrap">
                                    <div class="comp-banner-bg" style="background-image:linear-gradient(180deg, rgba(10,8,7,.32) 0%, rgba(18,15,13,.96) 100%), url('{photo_bg}');"></div>
                                    <div style="position:relative;z-index:1;display:flex;align-items:center;gap:6px;flex-wrap:wrap;">
                                        <span class="rect-tag" style="margin:0;backdrop-filter:blur(8px);">{esc(comp['category'])}</span>
                                        {vibe_badge(comp.get('vibe_policy', 'Boleh Vibe Coding'))}
                                    </div>
                                    <span style="position:relative;z-index:1;font-size:11.5px;color:#fff;font-weight:700;background:rgba(10,8,7,0.68);border:1px solid var(--border);padding:4px 10px;border-radius:6px;backdrop-filter:blur(8px);white-space:nowrap;">
                                        Tim {t_size} Orang &nbsp;·&nbsp; Tenggat {esc(comp['deadline'])}
                                    </span>
                                </div>
                                <div style="display:flex;flex-direction:column;justify-content:space-between;margin-bottom:4px;">
                                    <div style="height:78px;overflow:hidden;margin-bottom:8px;">
                                        <div style="font-size:19px;font-weight:800;letter-spacing:-0.025em;color:#fff;line-height:1.25;margin-bottom:4px;display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden;">{esc(comp['title'])}</div>
                                        <div style="font-size:12.5px;color:var(--muted);white-space:nowrap;overflow:hidden;text-overflow:ellipsis;">Penyelenggara: <b style="color:var(--ink);font-weight:600;">{esc(comp['organizer'])}</b></div>
                                    </div>
                                    <div>
                                        <div style="font-size:10.5px;font-weight:700;text-transform:uppercase;letter-spacing:.1em;color:var(--brown-light);margin-bottom:4px;">Peran Tim yang Dicari</div>
                                        <div style="display:flex;flex-wrap:wrap;align-content:flex-start;gap:2px;height:64px;overflow:hidden;margin-bottom:6px;">{roles_markup}</div>
                                        <div style="font-size:10.5px;font-weight:700;text-transform:uppercase;letter-spacing:.1em;color:var(--brown-light);margin-bottom:4px;">Keahlian Terkait</div>
                                        <div style="display:flex;flex-wrap:wrap;align-content:flex-start;gap:2px;height:64px;overflow:hidden;">{skills_markup}</div>
                                    </div>
                                </div>
                            """)
                            cb1, cb2 = st.columns(2, gap="small")
                            with cb1:
                                if st.button("Buat Tim", key=f"team_comp_{i}", width="stretch", type="secondary"):
                                    st.session_state.team_target_comp = comp["title"]
                                    st.session_state.active_page = "Tim Saya"
                                    st.rerun()
                            with cb2:
                                if st.button("Cari Rekan →", key=f"match_comp_{i}", width="stretch", type="primary"):
                                    st.session_state.selected_comp = comp["title"]
                                    st.session_state.active_page = "Rekomendasi"
                                    st.rerun()
                st.write("")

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
