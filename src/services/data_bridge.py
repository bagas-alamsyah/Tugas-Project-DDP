"""Data bridge between normalized DB tables and UI/matching dictionaries."""
from db import ColumnExistError
from ui.constants import DEFAULT_USER_PROFILE, load_initial_competitions

SLOT_WINDOWS = {
    "Senin–Jumat Sore (15:00–18:00)": (range(0, 5), "15:00", "18:00"),
    "Senin–Jumat Malam (18:00–22:00)": (range(0, 5), "18:00", "22:00"),
    "Sabtu–Minggu Pagi–Siang (09:00–15:00)": (range(5, 7), "09:00", "15:00"),
    "Sabtu–Minggu Sore–Malam (15:00–22:00)": (range(5, 7), "15:00", "22:00"),
    "Fleksibel Setiap Hari": (range(0, 7), "00:00", "24:00"),
}


def ensure_app_columns(dbs: dict) -> None:
    """Ensure optional UI columns exist on users and competitions tables."""
    for table_key, col_name, col_type, constraints in (
        ("users", "vibe_pref", "TEXT", "DEFAULT 'Fleksibel'"),
        ("competitions", "vibe_policy", "TEXT", "DEFAULT 'Boleh Vibe Coding'"),
    ):
        try:
            dbs[table_key].new_column(col_name, col_type, constraints)
        except ColumnExistError:
            pass


def _slots_from_db(rows: list[dict], summary: str = "") -> list[str]:
    """Convert TimeAvailabilityDB rows back into UI slot labels."""
    if not rows:
        return ["Fleksibel Setiap Hari"] if "fleksibel" in (summary or "").lower() else []

    by_day = {}
    for r in rows:
        by_day.setdefault(r["weekday"], []).append((r["start_time"], r["end_time"]))

    if all(
        any(s <= "00:00" and e >= "24:00" for s, e in by_day.get(d, []))
        for d in range(7)
    ):
        return ["Fleksibel Setiap Hari"]

    matched = []
    for label, (days, target_s, target_e) in SLOT_WINDOWS.items():
        if label == "Fleksibel Setiap Hari":
            continue
        if any(
            any(s <= target_s and e >= target_e for s, e in by_day.get(d, []))
            for d in days
        ):
            matched.append(label)
    return matched


def _sync_user_slots(dbs: dict, user_id: int, slots: list[str]) -> None:
    """Replace a user's TimeAvailabilityDB rows with the given UI slot labels."""
    avail_db = dbs["availability"]
    avail_db.clear_user(user_id)
    for label in slots or []:
        spec = SLOT_WINDOWS.get(label)
        if not spec:
            continue
        days, start_t, end_t = spec
        for day in days:
            avail_db.add_slot(user_id, day, start_t, end_t)


def _user_row_to_profile(dbs: dict, row: dict) -> dict:
    """Build a UI/matching profile dict from a users row and child tables."""
    uid = row["id"]
    skill_db = dbs["skills"]
    skill_rows = skill_db.for_user(uid)
    skills = [r["skill_name"] for r in skill_rows]
    skill_levels = {
        r["skill_name"]: skill_db.level_to_label(r["proficiency"])
        for r in skill_rows
    }
    avail_rows = dbs["availability"].for_user(uid)
    summary = row.get("availability_summary") or ""
    slots = _slots_from_db(avail_rows, summary)

    profile = dict(DEFAULT_USER_PROFILE)
    profile.update({
        "id": uid,
        "email": row.get("email") or "",
        "name": row.get("display_name") or row.get("username") or "",
        "campus": row.get("affiliation") or "",
        "major": row.get("major") or "",
        "year": int(row.get("year") or 2026),
        "role": row.get("role") or DEFAULT_USER_PROFILE["role"],
        "level": row.get("experience_level") or "Menengah",
        "vibe_pref": row.get("vibe_pref") or "Fleksibel",
        "skills": skills,
        "skill_levels": skill_levels,
        "availability_slots": slots,
        "availability": ", ".join(slots) if slots else summary,
        "contact": row.get("contact") or "",
        "portfolio": row.get("portfolio") or "",
        "photo": row.get("photo") or "",
    })
    return profile


def load_user_profile(dbs: dict, user_id: int) -> dict:
    """Load one user's full profile dictionary from the database."""
    row = dbs["users"].get(user_id)
    if not row:
        return dict(DEFAULT_USER_PROFILE)
    return _user_row_to_profile(dbs, row)


def save_user_profile(dbs: dict, user_id: int, profile: dict) -> dict:
    """Persist user profile, skills, and availability slots to the database."""
    slots = list(profile.get("availability_slots") or [])
    avail_text = ", ".join(slots) if slots else (profile.get("availability") or "")

    dbs["users"].update(
        user_id,
        display_name=(profile.get("name") or "").strip(),
        affiliation=(profile.get("campus") or "").strip() or None,
        major=(profile.get("major") or "").strip() or None,
        year=int(profile.get("year") or 2026),
        role=profile.get("role") or DEFAULT_USER_PROFILE["role"],
        experience_level=profile.get("level") or "Menengah",
        vibe_pref=profile.get("vibe_pref") or "Fleksibel",
        availability_summary=avail_text or None,
        contact=(profile.get("contact") or "").strip() or None,
        portfolio=(profile.get("portfolio") or "").strip() or None,
        photo=(profile.get("photo") or "").strip() or None,
    )

    skill_db = dbs["skills"]
    desired_skills = list(profile.get("skills") or [])
    levels = profile.get("skill_levels") or {}
    default_lvl = profile.get("level") or "Menengah"

    existing = {r["skill_name"] for r in skill_db.for_user(user_id)}
    for old_skill in existing - set(desired_skills):
        skill_db.remove_skill(user_id, old_skill)
    for sk in desired_skills:
        lvl_label = levels.get(sk, default_lvl)
        skill_db.set_skill(user_id, sk, lvl_label)

    _sync_user_slots(dbs, user_id, slots)
    return load_user_profile(dbs, user_id)


def load_all_candidates(dbs: dict, exclude_user_id: int | None = None) -> list[dict]:
    """Return active users with at least a name and skills as candidate dicts."""
    rows = dbs["users"].find(is_active=1)
    candidates = []
    for row in rows:
        if exclude_user_id is not None and row["id"] == exclude_user_id:
            continue
        prof = _user_row_to_profile(dbs, row)
        if prof.get("name") and prof.get("skills"):
            candidates.append(prof)
    return candidates


def load_competitions(dbs: dict) -> list[dict]:
    """Load all competitions along with their roles_needed and required_skills."""
    rows = dbs["competitions"].all()
    result = []
    for row in rows:
        cid = row["id"]
        roles = [r["role_name"] for r in dbs["competition_roles"].list_for_competition(cid)]
        skills = [s["skill_name"] for s in dbs["competition_skills"].list_for_competition(cid)]
        result.append({
            "id": cid,
            "title": row["title"],
            "category": row["category"],
            "organizer": row.get("organizer") or "Penyelenggara Nasional",
            "deadline": str(row.get("registration_deadline") or "")[:10],
            "team_size": dbs["competitions"].max_team_size(row),
            "vibe_policy": row.get("vibe_policy") or "Boleh Vibe Coding",
            "roles_needed": roles,
            "required_skills": skills,
            "is_open": bool(row.get("is_open", 1)),
        })
    return result


def create_competition(dbs: dict, data: dict, created_by: int | None = None) -> int:
    """Insert a competition and its role/skill requirements into the database."""
    team_size = max(2, int(data.get("team_size") or 3))
    cid = dbs["competitions"].create(
        title=data["title"],
        category=data.get("category") or "Hackathon",
        registration_deadline=data.get("deadline") or "2026-12-31",
        organizer=data.get("organizer") or "Penyelenggara Nasional",
        created_by=created_by,
        min_team_size=team_size,
        team_size_range=0,
    )
    if data.get("vibe_policy"):
        dbs["competitions"].set(cid, "vibe_policy", data["vibe_policy"])

    for role in data.get("roles_needed") or []:
        dbs["competition_roles"].add_role(cid, role)
    for skill in data.get("required_skills") or []:
        dbs["competition_skills"].set_skill(cid, skill, 1)
    return cid


def seed_competitions_if_empty(dbs: dict) -> None:
    """Seed initial competitions into the database once when competitions table is empty."""
    if dbs["competitions"].all():
        return
    for comp in load_initial_competitions():
        if not dbs["competitions"].find_one(title=comp["title"]):
            create_competition(dbs, comp)


def load_teams(dbs: dict) -> list[dict]:
    """Load all teams with competition title, member details, and open roles."""
    comp_map = {c["id"]: c for c in dbs["competitions"].all()}
    teams = []
    for t in dbs["teams"].all():
        tid = t["id"]
        comp = comp_map.get(t["competition_id"])
        comp_title = comp["title"] if comp else "Kompetisi Umum"
        max_size = (
            t["max_size_override"]
            if t.get("max_size_override") is not None
            else (dbs["competitions"].max_team_size(comp) if comp else 3)
        )
        member_rows = dbs["team_members"].members(tid)
        member_names = [m["display_name"] or m["username"] for m in member_rows]
        member_photos = [m.get("photo") or "" for m in member_rows]
        member_user_ids = [m["user_id"] for m in member_rows]
        roles_needed = [r["role_name"] for r in dbs["team_roles"].list_for_team(tid, only_open=True)]
        teams.append({
            "id": tid,
            "competition_id": t["competition_id"],
            "name": t["name"],
            "competition": comp_title,
            "max_size": int(max_size),
            "members": member_names,
            "member_photos": member_photos,
            "member_user_ids": member_user_ids,
            "created_by": t.get("created_by"),
            "roles_needed": roles_needed,
            "contact": t.get("contact") or "",
        })
    return teams


def find_user_team(
    teams: list[dict],
    competition_id: int,
    user_id: int | None,
    *,
    include_created: bool = True,
) -> dict | None:
    """Return the team in `competition_id` that `user_id` belongs to (or created)."""
    if user_id is None:
        return None
    for team in teams:
        if team["competition_id"] != competition_id:
            continue
        if user_id in team["member_user_ids"]:
            return team
        if include_created and team.get("created_by") == user_id:
            return team
    return None


def unique_team_name(base_name: str, teams: list[dict], competition_id: int) -> str:
    """Return `base_name` or `<base_name> <n>` so it does not collide in `competition_id`."""
    clean = (base_name or "Tim Baru").strip() or "Tim Baru"
    taken = {
        t["name"].strip().lower()
        for t in teams
        if t["competition_id"] == competition_id and t.get("name")
    }
    if clean.lower() not in taken:
        return clean
    suffix = 2
    while f"{clean} {suffix}".lower() in taken:
        suffix += 1
    return f"{clean} {suffix}"


def create_team(
    dbs: dict,
    name: str,
    competition_id: int,
    max_size: int,
    roles_needed: list[str],
    contact: str,
    creator_user_id: int | None = None,
    initial_member_ids: list[int] | None = None,
) -> int:
    """Create a team, its open roles, and add initial members without leaving orphan rows on failure."""
    clean_name = (name or "").strip()
    if not clean_name:
        raise ValueError("Nama tim wajib diisi.")

    member_ids = list(dict.fromkeys(uid for uid in (initial_member_ids or []) if uid is not None))
    existing_teams = load_teams(dbs)

    if any(
        t["competition_id"] == competition_id and t["name"].strip().lower() == clean_name.lower()
        for t in existing_teams
    ):
        raise ValueError(f"Nama tim '{clean_name}' sudah digunakan pada kompetisi ini.")

    for uid in member_ids:
        taken_team = find_user_team(existing_teams, competition_id, uid, include_created=False)
        if taken_team is not None:
            raise ValueError(
                f"Peserta sudah tergabung di tim '{taken_team['name']}' pada kompetisi ini."
            )

    tid = dbs["teams"].create(
        competition_id=competition_id,
        name=clean_name,
        created_by=creator_user_id,
        contact=contact,
        max_size_override=max(2, int(max_size)),
    )
    try:
        for role in dict.fromkeys(r for r in (roles_needed or []) if r and r.strip()):
            dbs["team_roles"].add_role(tid, role)
        for uid in member_ids:
            dbs["team_members"].add_user(tid, uid)
    except Exception:
        dbs["teams"].delete(tid)
        raise
    return tid


def join_team(dbs: dict, team_id: int, user_id: int, role: str = "member") -> None:
    """Add a user to an existing team after checking they have no other team in that competition."""
    team = dbs["teams"].get(team_id)
    if not team:
        raise ValueError("Tim tidak ditemukan.")
    existing_teams = load_teams(dbs)
    taken_team = find_user_team(
        existing_teams, team["competition_id"], user_id, include_created=False
    )
    if taken_team is not None:
        if taken_team["id"] == team_id:
            raise ValueError(f"Sudah bergabung di tim '{taken_team['name']}'.")
        raise ValueError(
            f"Sudah tergabung di tim '{taken_team['name']}' pada kompetisi ini."
        )
    dbs["team_members"].add_user(team_id, user_id, role=role)


def leave_team(dbs: dict, team_id: int, user_id: int) -> bool:
    """Remove a user from `team_id` and delete the team if no members remain."""
    team = dbs["teams"].get(team_id)
    if not team:
        return False
    current_members = dbs["team_members"].members(team_id)
    member = next((m for m in current_members if m["user_id"] == user_id), None)
    if member is None:
        return False
    removed = dbs["team_members"].remove_member(member["participant_id"])
    if removed and not dbs["team_members"].members(team_id):
        dbs["teams"].delete(team_id)
    return removed
