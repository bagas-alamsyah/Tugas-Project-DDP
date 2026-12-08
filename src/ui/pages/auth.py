"""Login and Sign Up pages backed by UserDB (bcrypt)."""
import streamlit as st
from services.data_bridge import load_user_profile
from ui.styles import html, set_view


def authenticate_email_login(user_db, email_input: str, password_input: str) -> tuple[dict | None, str | None]:
    """Validate email-only login credentials and return (verified_user, error_message)."""
    ident = (email_input or "").strip().lower()
    if not ident or not password_input:
        return None, "Masukkan alamat email dan kata sandi."
    if "@" not in ident or not ident.split("@", 1)[0] or not ident.split("@", 1)[1]:
        return None, "Gunakan alamat email yang terdaftar untuk masuk (contoh: nama@ui.ac.id)."
    user = user_db.get_by_email(ident)
    if not user:
        return None, "Email belum terdaftar. Silakan buat akun terlebih dahulu di halaman Sign Up."
    if not user.get("is_active", 1):
        return None, "Akun ini telah dinonaktifkan."
    verified = user_db.verify_password(user["email"], password_input)
    if not verified:
        return None, "Kata sandi tidak sesuai."
    return verified, None


def validate_signup_inputs(
    user_db,
    name: str,
    email: str,
    password: str,
    confirm_password: str,
) -> str | None:
    """Return an Indonesian validation error message for Sign Up inputs, or None if valid."""
    name_val = (name or "").strip()
    email_val = (email or "").strip().lower()
    if not name_val or not email_val or not password or not confirm_password:
        return "Nama lengkap, email, kata sandi, dan konfirmasi kata sandi wajib diisi."
    if "@" not in email_val or not email_val.split("@", 1)[0] or not email_val.split("@", 1)[1]:
        return "Masukkan alamat email yang valid (mengandung @)."
    if len(password) < 6:
        return "Kata sandi minimal 6 karakter."
    if password != confirm_password:
        return "Konfirmasi kata sandi tidak cocok."
    if user_db.get_by_email(email_val):
        return "Email sudah terdaftar. Silakan Log In."
    return None


def render_login(dbs: dict) -> None:
    """Render the login page and authenticate against UserDB using email only."""
    _, col_card, _ = st.columns([0.9, 1.2, 0.9])
    with col_card:
        if st.button("← Kembali ke Beranda", type="secondary"):
            set_view("landing")

        with st.form("login_form"):
            html("""
                <div style="margin-bottom:14px;">
                    <div style="font-size:11px;font-weight:700;letter-spacing:.14em;text-transform:uppercase;color:var(--brown-light);margin-bottom:4px;">Autentikasi Akun</div>
                    <div style="font-size:26px;font-weight:800;letter-spacing:-0.03em;color:#fff;">Log In</div>
                    <div style="font-size:13px;color:var(--muted);margin-top:4px;">Masuk menggunakan email terdaftar untuk melanjutkan.</div>
                </div>
            """)
            email_in = st.text_input("Email", placeholder="nama@ui.ac.id")
            pass_in = st.text_input("Kata Sandi", type="password", placeholder="••••••••")

            if st.form_submit_button("Masuk ke Aplikasi", width="stretch", type="primary"):
                verified, err_msg = authenticate_email_login(dbs["users"], email_in, pass_in)
                if err_msg:
                    st.error(err_msg)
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
            reg_email = st.text_input("Email Kampus / Pribadi *", placeholder="farraj.bagas@ui.ac.id")
            reg_pass = st.text_input("Buat Kata Sandi *", type="password", placeholder="Minimal 6 karakter")
            reg_pass_confirm = st.text_input("Konfirmasi Kata Sandi *", type="password", placeholder="Ketik ulang kata sandi")

            if st.form_submit_button("Buat Akun & Masuk", width="stretch", type="primary"):
                name_val = reg_name.strip()
                campus_val = reg_campus.strip()
                email_val = reg_email.strip().lower()
                err_msg = validate_signup_inputs(
                    dbs["users"],
                    name_val,
                    email_val,
                    reg_pass,
                    reg_pass_confirm,
                )
                if err_msg:
                    st.error(err_msg)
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
