"""Scrollable showcase landing page."""
import streamlit as st
from ui.constants import BG_PHOTOS
from ui.styles import html, set_view


def render_landing() -> None:
    """Render the public landing page with hero, pillars, workflow, and footer CTAs."""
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
