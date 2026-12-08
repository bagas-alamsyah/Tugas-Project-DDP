"""Application constants, seed catalogs, and competition helper utilities."""
from pathlib import Path
import re
import pandas as pd

BASE_DIR = Path(__file__).resolve().parents[2]

SKILL_OPTS = [
    "Python", "Machine Learning", "UI/UX", "Frontend/Web",
    "Business Analysis", "Finance", "Public Speaking", "Pitching",
    "Backend", "Cyber Security",
]
ROLE_OPTS = [
    "Software / Fullstack Developer", "Frontend Developer", "Backend Developer",
    "UI/UX Designer", "Data / ML Engineer", "Business Analyst", "Product & Pitcher",
]
CAT_OPTS = ["Hackathon", "Business Case", "UI/UX Design", "Data Science", "Competitive Programming"]
LEVEL_OPTS = ["Pemula", "Menengah", "Mahir"]
LEVEL_WEIGHTS = {"Pemula": 0.6, "Menengah": 0.8, "Mahir": 1.0, "Expert": 1.0}
VIBE_USER_OPTS = ["Boleh Vibe Coding (AI-Assisted)", "No-AI / Coding Manual", "Fleksibel"]
VIBE_COMP_OPTS = ["Boleh Vibe Coding", "No-AI / Manual Only"]
TIME_SLOT_OPTS = [
    "Senin–Jumat Sore (15:00–18:00)",
    "Senin–Jumat Malam (18:00–22:00)",
    "Sabtu–Minggu Pagi–Siang (09:00–15:00)",
    "Sabtu–Minggu Sore–Malam (15:00–22:00)",
    "Fleksibel Setiap Hari",
]
PAGES = ["Profil", "Kompetisi", "Rekomendasi", "Tim Saya"]

DEFAULT_USER_PROFILE = {
    "name": "", "major": "", "year": 2026, "campus": "",
    "role": "Software / Fullstack Developer", "skills": [], "skill_levels": {},
    "level": "Menengah", "vibe_pref": "Fleksibel",
    "availability": "", "availability_slots": [],
    "contact": "", "portfolio": "", "photo": "",
}

AVATAR_PORTRAITS = [
    "https://images.unsplash.com/photo-1534528741775-53994a69daeb?auto=format&fit=crop&w=300&q=80",
    "https://images.unsplash.com/photo-1539571696357-5a69c17a67c6?auto=format&fit=crop&w=300&q=80",
    "https://images.unsplash.com/photo-1517841905240-472988babdf9?auto=format&fit=crop&w=300&q=80",
    "https://images.unsplash.com/photo-1507003211169-0a1dd7228f2d?auto=format&fit=crop&w=300&q=80",
    "https://images.unsplash.com/photo-1500648767791-00dcc994a43e?auto=format&fit=crop&w=300&q=80",
    "https://images.unsplash.com/photo-1524504388940-b1c1722653e1?auto=format&fit=crop&w=300&q=80",
]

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

BG_PHOTOS = {
    "auth": "https://images.unsplash.com/photo-1504384308090-c894fdcc538d?auto=format&fit=crop&w=2000&q=85",
    "Profil": "https://images.unsplash.com/photo-1517245386807-bb43f82c33c4?auto=format&fit=crop&w=1920&q=85",
    "Kompetisi": "https://images.unsplash.com/photo-1519389950473-47ba0277781c?auto=format&fit=crop&w=1920&q=85",
    "Rekomendasi": "https://images.unsplash.com/photo-1523240795612-9a054b0db644?auto=format&fit=crop&w=1920&q=85",
    "Tim Saya": "https://images.unsplash.com/photo-1522202176988-66273c2fd55f?auto=format&fit=crop&w=1920&q=85",
}

SEED_COMPETITIONS = [
    {
        "title": "GEMASTIK XIX — Pengembangan Perangkat Lunak",
        "category": "Hackathon",
        "organizer": "Puspresnas Kemendikbudristek",
        "deadline": "2026-12-18",
        "team_size": 3,
        "vibe_policy": "Boleh Vibe Coding",
        "roles_needed": ["Software / Fullstack Developer", "UI/UX Designer", "Product & Pitcher"],
        "required_skills": ["Python", "Frontend/Web", "Backend", "UI/UX"],
    },
    {
        "title": "COMPFEST 18 — Data Science & AI Datathon",
        "category": "Data Science",
        "organizer": "Fasilkom Universitas Indonesia",
        "deadline": "2026-12-10",
        "team_size": 3,
        "vibe_policy": "Boleh Vibe Coding",
        "roles_needed": ["Data / ML Engineer", "Business Analyst", "Backend Developer"],
        "required_skills": ["Python", "Machine Learning", "Business Analysis"],
    },
    {
        "title": "ARKAVIDIA 10.0 — Hackvidia Software Sprint",
        "category": "Hackathon",
        "organizer": "HMIF Institut Teknologi Bandung",
        "deadline": "2027-01-14",
        "team_size": 3,
        "vibe_policy": "Boleh Vibe Coding",
        "roles_needed": ["Frontend Developer", "Backend Developer", "Product & Pitcher"],
        "required_skills": ["Frontend/Web", "Backend", "Pitching"],
    },
    {
        "title": "FIND IT! 2026 — UI/UX Product Design Challenge",
        "category": "UI/UX Design",
        "organizer": "DTETI Universitas Gadjah Mada",
        "deadline": "2027-01-22",
        "team_size": 3,
        "vibe_policy": "Boleh Vibe Coding",
        "roles_needed": ["UI/UX Designer", "Frontend Developer", "Product & Pitcher"],
        "required_skills": ["UI/UX", "Frontend/Web", "Public Speaking", "Pitching"],
    },
    {
        "title": "National Business Case Competition (NBCC)",
        "category": "Business Case",
        "organizer": "FEB Universitas Indonesia",
        "deadline": "2026-12-28",
        "team_size": 3,
        "vibe_policy": "No-AI / Manual Only",
        "roles_needed": ["Business Analyst", "Product & Pitcher"],
        "required_skills": ["Business Analysis", "Finance", "Public Speaking", "Pitching"],
    },
    {
        "title": "HOLOGY 8.0 — Competitive Programming & CTF",
        "category": "Competitive Programming",
        "organizer": "Filkom Universitas Brawijaya",
        "deadline": "2027-02-05",
        "team_size": 3,
        "vibe_policy": "No-AI / Manual Only",
        "roles_needed": ["Backend Developer", "Software / Fullstack Developer"],
        "required_skills": ["Python", "Backend", "Cyber Security"],
    },
]


def load_initial_competitions() -> list:
    """Load seed competitions from data/competitions.csv if available, merged with built-in catalog."""
    loaded = []
    csv_path = BASE_DIR / "data" / "competitions.csv"
    if csv_path.exists():
        try:
            df = pd.read_csv(csv_path)
            for _, row in df.iterrows():
                t_val = str(row.get("title") or row.get("name") or "").strip()
                if not t_val:
                    continue
                r_raw = str(row.get("roles_needed", ""))
                s_raw = str(row.get("required_skills", ""))
                loaded.append({
                    "title": t_val,
                    "category": str(row.get("category", "Hackathon")).strip() or "Hackathon",
                    "organizer": str(row.get("organizer", "Universitas / Nasional")).strip(),
                    "deadline": str(row.get("deadline") or row.get("registration_deadline") or "2026-12-31")[:10],
                    "team_size": int(row.get("team_size") or row.get("min_team_size") or 3),
                    "vibe_policy": str(row.get("vibe_policy", "Boleh Vibe Coding")).strip() or "Boleh Vibe Coding",
                    "roles_needed": [x.strip() for x in r_raw.split(";") if x.strip()] if r_raw and r_raw != "nan" else [ROLE_OPTS[0], ROLE_OPTS[3]],
                    "required_skills": [x.strip() for x in s_raw.split(";") if x.strip()] if s_raw and s_raw != "nan" else ["Python", "UI/UX"],
                })
        except Exception:
            pass
    existing_titles = {c["title"].lower() for c in loaded}
    for sc in SEED_COMPETITIONS:
        if sc["title"].lower() not in existing_titles:
            loaded.append(dict(sc))
    return loaded


def classify_competition_match(query: str, comps: list) -> tuple[dict | None, bool]:
    """
    Match query against existing competitions.
    Returns (matched_competition, is_exact_title_match).
    """
    q = " ".join((query or "").strip().lower().split())
    if not q:
        return None, False
    for c in comps:
        t_norm = " ".join(c["title"].strip().lower().split())
        if t_norm == q:
            return c, True
    if len(q) >= 3:
        for c in comps:
            t_norm = " ".join(c["title"].strip().lower().split())
            if q in t_norm or t_norm in q:
                return c, False
    return None, False


def find_existing_competition(query: str, comps: list) -> dict | None:
    """Return matching existing competition if query matches or closely overlaps an existing title."""
    matched, _ = classify_competition_match(query, comps)
    return matched


def _contains_comp_keyword(title_low: str, keywords: tuple[str, ...]) -> bool:
    """Match short acronyms (<=3 chars) on word boundaries and longer keywords by substring."""
    for kw in keywords:
        if len(kw) <= 3:
            if re.search(rf"\b{re.escape(kw)}\b", title_low):
                return True
        elif kw in title_low:
            return True
    return False


def auto_detect_comp_specs(title_text: str) -> tuple[str, list, list]:
    """Auto-detect competition category, roles_needed, and required_skills from title keywords."""
    t = title_text.lower()
    if _contains_comp_keyword(t, ("data", "ai", "ml", "machine learning", "analytics", "datathon", "kaggle")):
        return (
            "Data Science",
            ["Data / ML Engineer", "Business Analyst", "Backend Developer"],
            ["Python", "Machine Learning", "Business Analysis"],
        )
    if _contains_comp_keyword(t, ("ui", "ux", "design", "desain", "figma", "produk", "product", "prototype")):
        return (
            "UI/UX Design",
            ["UI/UX Designer", "Frontend Developer", "Product & Pitcher"],
            ["UI/UX", "Frontend/Web", "Pitching"],
        )
    if _contains_comp_keyword(t, ("business", "case", "bcc", "bisnis", "finance", "marketing", "pitch", "management")):
        return (
            "Business Case",
            ["Business Analyst", "Product & Pitcher"],
            ["Business Analysis", "Finance", "Public Speaking", "Pitching"],
        )
    if _contains_comp_keyword(t, ("cp", "competitive", "ctf", "cyber", "security", "icpc", "algoritma")):
        return (
            "Competitive Programming",
            ["Backend Developer", "Software / Fullstack Developer"],
            ["Python", "Backend", "Cyber Security"],
        )
    return (
        "Hackathon",
        ["Software / Fullstack Developer", "UI/UX Designer", "Product & Pitcher"],
        ["Python", "Frontend/Web", "Backend", "UI/UX"],
    )
