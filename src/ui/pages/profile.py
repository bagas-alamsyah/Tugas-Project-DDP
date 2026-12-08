"""Profile page backed by UserDB, SkillDB, and TimeAvailabilityDB."""
from html import escape as esc
import streamlit as st
from services.data_bridge import save_user_profile
from ui.constants import (
    LEVEL_OPTS,
    LEVEL_WEIGHTS,
    ROLE_OPTS,
    SKILL_OPTS,
    TIME_SLOT_OPTS,
    VIBE_USER_OPTS,
)
from ui.styles import (
    avatar,
    badges,
    html,
    process_profile_photo,
    safe_url,
    skill_level_badges,
    vibe_badge,
)


def render_profile(dbs: dict, prof: dict) -> None:
    """Render the user profile view and persist edits to the database."""
    disp_name = prof["name"] if prof["name"] else "Profil Belum Dilengkapi"
    disp_affil = (
        f"{prof.get('major') or 'Program Studi Belum Diisi'} · "
        f"{prof.get('campus') or 'Universitas Belum Diisi'} · Angkatan {prof['year']}"
    )
    curr_skill_levels = prof.get("skill_levels") or {
        s: prof.get("level", "Menengah") for s in prof.get("skills", [])
    }
    curr_slots = prof.get("availability_slots") or (
        [prof["availability"]] if prof.get("availability") else []
    )
    skills_markup = skill_level_badges(
        prof.get("skills", []), curr_skill_levels, prof.get("level", "Menengah")
    )
    slots_markup = (
        badges(curr_slots, muted=True)
        if curr_slots
        else '<span class="rect-tag subtle">Belum ada jadwal dipilih</span>'
    )
    hero_avatar = avatar(prof["name"], size=76, photo_url=prof.get("photo", ""))

    links_list = []
    if prof.get("contact"):
        links_list.append(
            f'<a class="action-link" style="height:34px !important;font-size:12px !important;" '
            f'href="{esc(safe_url(prof["contact"]))}" target="_blank">WhatsApp / LinkedIn ↗</a>'
        )
    if prof.get("portfolio"):
        links_list.append(
            f'<a class="action-link secondary" style="height:34px !important;font-size:12px !important;" '
            f'href="{esc(safe_url(prof["portfolio"]))}" target="_blank">Portofolio / GitHub ↗</a>'
        )
    links_html = (
        f'<div style="display:flex;flex-wrap:wrap;gap:8px;">{"".join(links_list)}</div>'
        if links_list
        else '<span class="rect-tag subtle">Kontak belum diisi</span>'
    )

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
            role = st.selectbox(
                "Peran Utama dalam Tim *",
                ROLE_OPTS,
                index=ROLE_OPTS.index(curr_role) if curr_role in ROLE_OPTS else 0,
            )
            campus = st.text_input("Universitas / Institusi", value=prof["campus"], placeholder="Universitas Indonesia")
            c_maj, c_yr = st.columns([1.4, 0.8], gap="small")
            major = c_maj.text_input("Program Studi", value=prof["major"], placeholder="Ilmu Komputer")
            year = c_yr.number_input("Angkatan", 2015, 2030, int(prof["year"]))
        with col_r:
            valid_skills = [s for s in prof.get("skills", []) if s in SKILL_OPTS]
            skills = st.multiselect("Pilih Keahlian Utama *", SKILL_OPTS, default=valid_skills)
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

        up_ver = int(st.session_state.get("_photo_uploader_ver", 0))
        uploaded_photo = st.file_uploader(
            "Foto Profil (Opsional, PNG/JPG/WEBP, maks. 5 MB)",
            type=["png", "jpg", "jpeg", "webp"],
            key=f"profile_photo_up_{up_ver}",
        )
        remove_photo = False
        if prof.get("photo"):
            remove_photo = st.checkbox(
                "Hapus foto profil saat ini (kembali ke avatar inisial)",
                value=False,
                key=f"remove_profile_photo_{up_ver}",
            )

        st.write("")
        if st.button("Simpan Perubahan Profil", key="save_profile_btn", width="stretch", type="primary"):
            if not name.strip() or not skills:
                st.error("Nama lengkap dan minimal 1 keahlian wajib diisi.")
            else:
                photo_data = prof.get("photo", "")
                photo_ok = True
                if uploaded_photo is not None:
                    try:
                        photo_data = process_profile_photo(uploaded_photo.getvalue())
                    except ValueError as exc:
                        st.error(str(exc))
                        photo_ok = False
                elif remove_photo:
                    photo_data = ""

                if photo_ok:
                    avg_weight = sum(LEVEL_WEIGHTS.get(new_skill_levels.get(s, "Menengah"), 0.8) for s in skills) / len(skills)
                    dominant_lvl = "Mahir" if avg_weight >= 0.9 else ("Menengah" if avg_weight >= 0.72 else "Pemula")
                    avail_str = ", ".join(avail_slots) if avail_slots else "Fleksibel Setiap Hari"
                    updated_prof = {
                        "name": name.strip(),
                        "major": major.strip(),
                        "year": int(year),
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
                    user_id = st.session_state.get("current_user_id")
                    if user_id is not None:
                        updated_prof = save_user_profile(dbs, user_id, updated_prof)
                    st.session_state.user_profile = updated_prof
                    st.session_state["_photo_uploader_ver"] = up_ver + 1
                    st.toast("Profil berhasil diperbarui dan disimpan ke database.")
                    st.rerun()
