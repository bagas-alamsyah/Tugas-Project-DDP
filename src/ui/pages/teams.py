"""Team management page backed by TeamDB, TeamRoleDB, and TeamMemberDB."""
from html import escape as esc
import streamlit as st
from services.data_bridge import (
    create_team,
    find_user_team,
    join_team,
    leave_team,
    load_competitions,
    load_teams,
)
from ui.constants import ROLE_OPTS
from ui.styles import avatar, badges, html, safe_url


def render_teams(dbs: dict, prof: dict) -> None:
    """Render the team creation form and active teams list from DB."""
    curr_user_id = st.session_state.get("current_user_id")
    teams = load_teams(dbs)
    comps = load_competitions(dbs)
    comp_by_title = {c["title"]: c for c in comps}
    comp_choices = list(comp_by_title.keys()) or ["Kompetisi Umum"]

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
            elif t_comp not in comp_by_title:
                st.error("Pilih kompetisi yang valid.")
            else:
                comp_obj = comp_by_title[t_comp]
                existing_in_comp = find_user_team(
                    teams, comp_obj["id"], curr_user_id, include_created=False
                )
                if existing_in_comp is not None:
                    st.error(
                        f"Kamu sudah tergabung di tim '{existing_in_comp['name']}' pada kompetisi ini. "
                        f"Keluar dari tim tersebut terlebih dahulu jika ingin membentuk tim baru."
                    )
                else:
                    try:
                        create_team(
                            dbs,
                            name=t_name.strip(),
                            competition_id=comp_obj["id"],
                            max_size=int(t_max),
                            roles_needed=t_roles,
                            contact=t_contact.strip(),
                            creator_user_id=curr_user_id,
                            initial_member_ids=[curr_user_id] if curr_user_id is not None else [],
                        )
                        st.toast("Tim berhasil dibentuk dan disimpan ke database.")
                        st.rerun()
                    except Exception as exc:
                        st.error(f"Gagal membentuk tim: {exc}")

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
        return

    for row_start in range(0, len(teams), 2):
        cols = st.columns(2, gap="medium")
        for col_idx, tm in enumerate(teams[row_start:row_start + 2]):
            cur_members = tm["members"]
            is_full = len(cur_members) >= tm["max_size"]
            user_label = prof["name"] or "Anda"
            already_in = (
                curr_user_id in tm["member_user_ids"]
                if curr_user_id is not None
                else user_label in cur_members
            )
            fill_pct = min(100, round(len(cur_members) / max(tm["max_size"], 1) * 100))
            status_tag = "Tim Penuh" if is_full else "Rekrutmen Terbuka"
            roles_html = (
                badges(tm["roles_needed"], muted=True)
                if tm["roles_needed"]
                else '<span class="rect-tag subtle">Terbuka untuk semua peran</span>'
            )
            cur_photos = tm.get("member_photos") or []
            avatars_row = "".join(
                f'<span style="display:inline-flex;margin-right:6px;">'
                f'{avatar(m, size=32, photo_url=cur_photos[i] if i < len(cur_photos) else "")}</span>'
                for i, m in enumerate(cur_members[:4])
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
                tid = tm["id"]
                other_team = find_user_team(
                    teams, tm["competition_id"], curr_user_id, include_created=False
                )
                if already_in and not is_full:
                    if tm.get("contact"):
                        b_col1, b_col2, b_col3 = st.columns([1.15, 0.9, 0.95], gap="small")
                    else:
                        b_col1, b_col2 = st.columns(2, gap="small")
                        b_col3 = None

                    with b_col1:
                        if st.button("+ Cari Anggota →", key=f"find_more_{tid}", width="stretch", type="primary"):
                            if tm["competition"] in comp_by_title:
                                st.session_state.selected_comp = tm["competition"]
                            st.session_state.active_page = "Rekomendasi"
                            st.rerun()
                    with b_col2:
                        if st.button("Keluar dari Tim", key=f"leave_tm_{tid}", width="stretch", type="secondary"):
                            if curr_user_id is not None and leave_team(dbs, tid, curr_user_id):
                                st.toast(f"Kamu keluar dari {tm['name']}.")
                                st.rerun()
                    if b_col3 is not None:
                        with b_col3:
                            html(f'<a class="action-link secondary" style="width:100%" href="{esc(safe_url(tm["contact"]))}" target="_blank">Hubungi Tim ↗</a>')
                else:
                    b_col1, b_col2 = st.columns(2, gap="small")
                    with b_col1:
                        if already_in:
                            if st.button("Keluar dari Tim", key=f"leave_tm_{tid}", width="stretch", type="secondary"):
                                if curr_user_id is not None and leave_team(dbs, tid, curr_user_id):
                                    st.toast(f"Kamu keluar dari {tm['name']}.")
                                    st.rerun()
                        elif is_full:
                            st.button("Tim Sudah Penuh", key=f"full_tm_{tid}", width="stretch", disabled=True)
                        elif other_team is not None:
                            st.button(f"Sudah di {other_team['name']}", key=f"taken_tm_{tid}", width="stretch", disabled=True)
                        else:
                            if st.button(f"Gabung ke {tm['name']}", key=f"join_tm_{tid}", width="stretch", type="primary"):
                                if curr_user_id is None:
                                    st.error("Silakan Log In terlebih dahulu.")
                                else:
                                    try:
                                        join_team(dbs, tid, curr_user_id)
                                        st.toast(f"Berhasil bergabung ke {tm['name']}.")
                                        st.rerun()
                                    except Exception as exc:
                                        st.error(f"Gagal bergabung: {exc}")
                    with b_col2:
                        if tm.get("contact"):
                            html(f'<a class="action-link secondary" style="width:100%" href="{esc(safe_url(tm["contact"]))}" target="_blank">Hubungi Tim ↗</a>')
                        else:
                            st.button("Kontak Belum Diisi", key=f"no_contact_tm_{tid}", width="stretch", disabled=True)
        st.write("")
