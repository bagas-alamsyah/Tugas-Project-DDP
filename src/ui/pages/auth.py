"""Login and Sign Up pages backed by UserDB (bcrypt)."""
import streamlit as st
from services.data_bridge import load_user_profile
from ui.styles import html, set_view


def render_login(dbs: dict) -> None:
    """Render the login page and authenticate against UserDB."""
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
                ident = email_in.strip()
                if not ident or not pass_in:
                    st.error("Masukkan email/username dan kata sandi.")
                else:
                    user_db = dbs["users"]
                    user = user_db.get_by_email(ident) if "@" in ident else user_db.get_by_username(ident)
                    if not user:
                        st.error("Akun belum terdaftar. Silakan buat akun terlebih dahulu di halaman Sign Up.")
                    elif not user.get("is_active", 1):
                        st.error("Akun ini telah dinonaktifkan.")
                    else:
                        verified = user_db.verify_password(user["email"], pass_in)
                        if not verified:
                            st.error("Kata sandi tidak sesuai.")
                        else:
                            st.session_state.current_user_id = verified["id"]
                            st.session_state.current_account = verified["email"]
                            st.session_state.user_profile = load_user_profile(dbs, verified["id"])
                            set_view("app")

        if st.button("Belum punya akun? Sign Up →", width="stretch", type="secondary"):
            set_view("signup")


def render_signup(dbs: dict) -> None:
    """Render the registration page and create a new UserDB account."""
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
            reg_email = st.text_input("Email Kampus *", placeholder="farraj.bagas@ui.ac.id")
            reg_pass = st.text_input("Buat Kata Sandi *", type="password", placeholder="Minimal 6 karakter")

            if st.form_submit_button("Buat Akun & Masuk", width="stretch", type="primary"):
                name_val = reg_name.strip()
                campus_val = reg_campus.strip()
                email_val = reg_email.strip().lower()
                if not name_val or not email_val or not reg_pass:
                    st.error("Nama lengkap, email, dan kata sandi wajib diisi.")
                elif "@" not in email_val:
                    st.error("Masukkan alamat email yang valid (mengandung @).")
                elif len(reg_pass) < 6:
                    st.error("Kata sandi minimal 6 karakter.")
                elif dbs["users"].get_by_email(email_val):
                    st.error("Email sudah terdaftar. Silakan Log In.")
                else:
                    try:
                        uid = dbs["users"].register(
                            email=email_val,
                            password=reg_pass,
                            display_name=name_val,
                            affiliation=campus_val or None,
                        )
                        st.session_state.current_user_id = uid
                        st.session_state.current_account = email_val
                        st.session_state.user_profile = load_user_profile(dbs, uid)
                        set_view("app")
                    except Exception as exc:
                        st.error(f"Gagal membuat akun: {exc}")

        if st.button("Sudah punya akun? Log In →", width="stretch", type="secondary"):
            set_view("login")
