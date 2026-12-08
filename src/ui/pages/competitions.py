"""Competitions catalog page backed by CompetitionDB."""
from datetime import date, timedelta
from html import escape as esc
import inspect
import streamlit as st
from services.data_bridge import create_competition, load_competitions
from ui.constants import (
    BG_PHOTOS,
    CAT_OPTS,
    ROLE_OPTS,
    SKILL_OPTS,
    VIBE_COMP_OPTS,
    auto_detect_comp_specs,
    classify_competition_match,
)
from ui.styles import badges, html, vibe_badge


def render_competitions(dbs: dict) -> None:
    """Render the competitions catalog and handle creating new competitions in DB."""
    comps = load_competitions(dbs)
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
    q = c1.text_input(
        "Cari",
        placeholder="Cari nama kompetisi, penyelenggara, peran, atau skill...",
        label_visibility="collapsed",
    ).strip().lower()
    cat_f = c2.selectbox("Kategori", ["Semua Kategori", *CAT_OPTS], label_visibility="collapsed")
    vibe_f = c3.selectbox("Kebijakan AI", ["Semua Kebijakan AI", *VIBE_COMP_OPTS], label_visibility="collapsed")
    sort_f = c4.selectbox("Urutan", ["Deadline Terdekat", "Nama (A-Z)", "Terbaru"], label_visibility="collapsed")

    with st.expander("+ Cek atau Tambah Kompetisi Baru (Auto-Suggest & Anti-Duplikat)"):
        html("""
            <div style="font-size:12.5px;color:var(--muted);margin-bottom:10px;">
                Ketik nama lomba (misal: <i>gema</i> untuk cek <b>GEMASTIK</b>). Jika nama persis sudah terdaftar, sistem mengarahkanmu ke lomba tersebut; jika hanya mirip (misal cabang lomba berbeda), kamu tetap bisa menambahkannya.
            </div>
        """)
        last_saved_title = st.session_state.pop("last_saved_comp_title", None)
        if last_saved_title:
            st.success(f"Kompetisi '{last_saved_title}' berhasil ditambahkan ke katalog di bawah.")

        comp_form_ver = st.session_state.get("new_comp_form_ver", 0)
        existing_titles = [c["title"] for c in comps]
        if "accept_new_options" in inspect.signature(st.selectbox).parameters:
            title_in = st.selectbox(
                "Cari atau Ketik Nama Kompetisi *",
                existing_titles,
                index=None,
                placeholder="Ketik 'gema' untuk cek Gemastik, atau ketik nama lomba baru lalu tekan Enter...",
                accept_new_options=True,
                key=f"new_comp_title_select_{comp_form_ver}",
            ) or ""
        else:
            title_in = st.text_input(
                "Cari atau Ketik Nama Kompetisi *",
                key=f"new_comp_title_{comp_form_ver}",
                placeholder="Contoh: Gemastik atau GarudaHacks AI Datathon 2026",
            )

        matched_existing, is_exact_match = classify_competition_match(title_in, comps)
        if matched_existing:
            banner_label = (
                "KOMPETISI SUDAH TERDAFTAR DI KATALOG"
                if is_exact_match
                else "DITEMUKAN KOMPETISI SERUPA DI KATALOG"
            )
            banner_note = (
                "Nama kompetisi ini sudah terdaftar persis di katalog — langsung bentuk tim atau cari rekan untuk kompetisi ini."
                if is_exact_match
                else f"Jika yang kamu maksud adalah kompetisi di atas, langsung gunakan tombol di bawah. Jika '{esc(title_in.strip())}' adalah cabang atau ajang berbeda, tetap lengkapi formulir di bawah."
            )
            html(f"""
                <div style="background:rgba(139,94,60,0.16);border:1px solid var(--border-strong);border-radius:12px;padding:16px 18px;margin:8px 0 12px;">
                    <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:8px;margin-bottom:6px;">
                        <span style="font-size:10.5px;font-weight:800;letter-spacing:.14em;text-transform:uppercase;color:var(--brown-light);">{banner_label}</span>
                        {vibe_badge(matched_existing.get('vibe_policy', 'Boleh Vibe Coding'))}
                    </div>
                    <div style="font-size:17px;font-weight:800;color:#fff;margin-bottom:3px;">{esc(matched_existing['title'])}</div>
                    <div style="font-size:12.5px;color:var(--muted);">
                        {esc(matched_existing['category'])} · Penyelenggara: <b style="color:var(--ink)">{esc(matched_existing['organizer'])}</b> · Tenggat: <b style="color:var(--ink)">{esc(matched_existing['deadline'])}</b>
                    </div>
                    <div style="font-size:12.5px;color:var(--ink);margin-top:8px;">
                        {banner_note}
                    </div>
                </div>
            """)
            dup_c1, dup_c2 = st.columns(2, gap="small")
            with dup_c1:
                if st.button("Bentuk Tim untuk Lomba Ini →", key=f"dup_go_team_{comp_form_ver}", width="stretch", type="primary"):
                    st.session_state.team_target_comp = matched_existing["title"]
                    st.session_state.active_page = "Tim Saya"
                    st.rerun()
            with dup_c2:
                if st.button("Cari Rekan untuk Lomba Ini →", key=f"dup_go_rec_{comp_form_ver}", width="stretch", type="secondary"):
                    st.session_state.selected_comp = matched_existing["title"]
                    st.session_state.active_page = "Rekomendasi"
                    st.rerun()

        if title_in.strip() and not is_exact_match:
            if matched_existing:
                st.write("")
            auto_cat, auto_roles, auto_skills = auto_detect_comp_specs(title_in)
            f2, f3 = st.columns([1.4, 0.8], gap="small")
            cat_in = f2.selectbox(
                "Kategori Bidang",
                CAT_OPTS,
                index=CAT_OPTS.index(auto_cat),
                key=f"new_comp_cat_{auto_cat}_{comp_form_ver}",
            )
            team_size_in = f3.number_input(
                "Ukuran Tim (Orang)",
                2,
                8,
                3,
                key=f"new_comp_size_{comp_form_ver}",
            )

            f4, f5, f6_v = st.columns([1.2, 0.9, 1], gap="small")
            org_in = f4.text_input(
                "Penyelenggara",
                key=f"new_comp_org_{comp_form_ver}",
                placeholder="Contoh: Universitas / Kementerian / Institusi",
            )
            ddl_in = f5.date_input(
                "Batas Pendaftaran",
                value=date.today() + timedelta(days=14),
                key=f"new_comp_ddl_{comp_form_ver}",
            )
            default_vibe_idx = 1 if auto_cat == "Competitive Programming" else 0
            vibe_in = f6_v.selectbox(
                "Kebijakan Vibe Coding / AI",
                VIBE_COMP_OPTS,
                index=default_vibe_idx,
                key=f"new_comp_vibe_{auto_cat}_{comp_form_ver}",
            )

            f6, f7 = st.columns(2, gap="small")
            roles_req = f6.multiselect(
                "Peran yang Dibutuhkan",
                ROLE_OPTS,
                default=[r for r in auto_roles if r in ROLE_OPTS],
                key=f"roles_auto_{auto_cat}_{comp_form_ver}",
            )
            skills_req = f7.multiselect(
                "Keahlian yang Dibutuhkan",
                SKILL_OPTS,
                default=[s for s in auto_skills if s in SKILL_OPTS],
                key=f"skills_auto_{auto_cat}_{comp_form_ver}",
            )

            if st.button("Simpan Kompetisi ke Katalog", key=f"btn_save_comp_{comp_form_ver}", width="stretch", type="primary"):
                clean_title = " ".join(title_in.strip().split())
                final_roles = roles_req or auto_roles
                final_skills = skills_req or auto_skills
                try:
                    create_competition(
                        dbs,
                        {
                            "title": clean_title,
                            "category": cat_in,
                            "organizer": org_in.strip() or "Penyelenggara Nasional",
                            "deadline": str(ddl_in),
                            "team_size": int(team_size_in),
                            "vibe_policy": vibe_in,
                            "roles_needed": final_roles,
                            "required_skills": final_skills,
                        },
                        created_by=st.session_state.get("current_user_id"),
                    )
                    st.session_state.new_comp_form_ver = comp_form_ver + 1
                    st.session_state.last_saved_comp_title = clean_title
                    st.toast(f"Kompetisi '{clean_title}' berhasil ditambahkan ke database.")
                    st.rerun()
                except Exception as exc:
                    st.error(f"Gagal menyimpan kompetisi: {exc}")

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
    elif sort_f == "Terbaru":
        filtered.sort(key=lambda x: x.get("id", 0), reverse=True)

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
