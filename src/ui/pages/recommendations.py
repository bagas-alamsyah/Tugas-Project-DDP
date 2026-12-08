"""Recommendations page using matching.py and DB candidates."""
from html import escape as esc
import streamlit as st
from matching import compute_match_breakdown
from services.data_bridge import (
    create_team,
    find_user_team,
    join_team,
    load_all_candidates,
    load_competitions,
    load_teams,
    unique_team_name,
)
from ui.constants import AVATAR_PORTRAITS, ROLE_OPTS, VIBE_USER_OPTS
from ui.styles import avatar, html, safe_url, skill_level_badges, vibe_badge

DEMO_COLLABORATOR_POOL = [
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


def render_recommendations(dbs: dict, prof: dict) -> None:
    """Render ranked teammate recommendations using 50-30-20 matching."""
    curr_user_id = st.session_state.get("current_user_id")
    db_candidates = load_all_candidates(dbs, exclude_user_id=curr_user_id)
    seen_names = {prof.get("name"), *[c.get("name") for c in db_candidates]}
    candidates = db_candidates + [
        c for c in DEMO_COLLABORATOR_POOL if c["name"] not in seen_names
    ]

    comps = load_competitions(dbs)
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
    q_cand = c1.text_input(
        "Cari Kandidat",
        placeholder="Cari nama, universitas, atau keahlian rekan...",
        label_visibility="collapsed",
    ).strip().lower()
    sel_title = c2.selectbox(
        "Target Kompetisi",
        comp_titles,
        index=comp_titles.index(st.session_state.selected_comp),
        label_visibility="collapsed",
    )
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
        return

    for row_start in range(0, len(scored_list), 2):
        cols = st.columns(2, gap="medium")
        for col_idx, (c, (score, s_pct, r_pct, t_pct)) in enumerate(scored_list[row_start:row_start + 2]):
            i = row_start + col_idx
            avail_txt = c.get("availability") or c.get("avail", "Fleksibel")
            c_role = c.get("role", "Kolaborator")
            c_level = c.get("level", "Menengah")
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
                        target_comp = active_comp or (comps[0] if comps else None)
                        if not target_comp:
                            st.toast("Belum ada kompetisi tersedia.")
                        elif c.get("id") is None:
                            st.toast(f"Kandidat demo {c['name']} — hubungi lewat kontak untuk mengundang ke tim.")
                        elif curr_user_id is None:
                            st.error("Silakan Log In terlebih dahulu untuk mengajak rekan ke tim.")
                        else:
                            teams = load_teams(dbs)
                            existing = find_user_team(teams, target_comp["id"], curr_user_id)
                            cand_team = find_user_team(
                                teams, target_comp["id"], c["id"], include_created=False
                            )
                            try:
                                if existing and cand_team and cand_team["id"] == existing["id"]:
                                    st.toast(f"{c['name']} sudah berada di {existing['name']}.")
                                elif cand_team:
                                    st.toast(
                                        f"{c['name']} sudah tergabung di {cand_team['name']} untuk kompetisi ini."
                                    )
                                elif existing:
                                    if len(existing["members"]) >= existing["max_size"]:
                                        st.toast(f"{existing['name']} sudah penuh.")
                                    else:
                                        join_team(dbs, existing["id"], c["id"])
                                        st.toast(f"{c['name']} berhasil direkrut ke {existing['name']}!")
                                else:
                                    leader_words = (prof.get("name") or "").split()
                                    leader_first = leader_words[0] if leader_words else "Ketua"
                                    team_name = unique_team_name(
                                        f"Tim {leader_first}", teams, target_comp["id"]
                                    )
                                    needed = [r for r in ROLE_OPTS if r not in {prof.get("role"), c_role}][:2]
                                    create_team(
                                        dbs,
                                        name=team_name,
                                        competition_id=target_comp["id"],
                                        max_size=int(target_comp.get("team_size") or 3),
                                        roles_needed=needed,
                                        contact=prof.get("contact", ""),
                                        creator_user_id=curr_user_id,
                                        initial_member_ids=[curr_user_id, c["id"]],
                                    )
                                    st.toast(f"{team_name} dibentuk bersama {c['name']}! Cek di halaman Tim Saya.")
                            except Exception as exc:
                                st.error(f"Gagal menambahkan ke tim: {exc}")
                with act2:
                    if c.get("contact"):
                        html(f'<a class="action-link secondary" style="width:100%" href="{esc(safe_url(c["contact"]))}" target="_blank">Hubungi {esc(c["name"].split()[0])} ↗</a>')
        st.write("")
