import pytest

from matching import (
    FLEXIBLE_SLOT,
    compute_match,
    compute_match_breakdown,
    compute_match_score,
    rank_candidates,
    role_fit,
    skill_overlap,
    time_overlap,
)


def test_skill_overlap_supports_expert_and_gap_targeting():
    user = {"skills": ["Python"]}
    comp = {"required_skills": ["Python", "UI/UX", "Backend"]}
    cand_expert = {
        "skills": ["UI/UX", "Backend"],
        "skill_levels": {"ui/ux": "Expert", "Backend": "Mahir"},
    }
    cand_beginner = {
        "skills": ["UI/UX", "Backend"],
        "skill_levels": {"UI/UX": "Pemula", "Backend": "Pemula"},
    }

    assert skill_overlap(user, cand_expert, comp) == pytest.approx(1.0)
    assert skill_overlap(user, cand_beginner, comp) == pytest.approx(0.6)


def test_role_fit_and_time_overlap():
    user = {
        "role": "Backend Developer",
        "availability_slots": ["Senin–Jumat Malam (18:00–22:00)"],
    }
    comp = {"roles_needed": ["Backend Developer", "UI/UX Designer"]}
    complement = {
        "role": "UI/UX Designer",
        "availability_slots": [FLEXIBLE_SLOT],
    }
    same_role = {
        "role": "Backend Developer",
        "availability_slots": ["Sabtu–Minggu Pagi–Siang (09:00–15:00)"],
    }

    assert role_fit(user, complement, comp) == pytest.approx(1.0)
    assert role_fit(user, same_role, comp) == pytest.approx(0.7)
    assert time_overlap(user, complement) == pytest.approx(1.0)
    assert time_overlap(user, same_role) == pytest.approx(0.0)


def test_compute_match_50_30_20_and_ranking():
    user = {
        "name": "Bagas",
        "role": "Backend Developer",
        "skills": ["Python"],
        "availability_slots": ["Senin–Jumat Malam (18:00–22:00)"],
    }
    comp = {
        "roles_needed": ["Backend Developer", "UI/UX Designer"],
        "required_skills": ["Python", "UI/UX"],
    }
    c_top = {
        "name": "Rafi",
        "campus": "UI",
        "major": "Sistem Informasi",
        "role": "UI/UX Designer",
        "skills": ["UI/UX"],
        "skill_levels": {"UI/UX": "Expert"},
        "availability_slots": ["Senin–Jumat Malam (18:00–22:00)"],
    }
    c_mid = {
        "name": "Kevin",
        "campus": "ITB",
        "major": "Informatika",
        "role": "Backend Developer",
        "skills": ["Python"],
        "skill_levels": {"Python": "Menengah"},
        "availability_slots": ["Sabtu–Minggu Pagi–Siang (09:00–15:00)"],
    }

    res = compute_match(user, c_top, comp)
    assert res.score == pytest.approx(1.0)
    assert compute_match_score(user, c_top, comp) == pytest.approx(1.0)
    assert compute_match_breakdown(user, c_top, comp) == (100, 100, 100, 100)

    ranked = rank_candidates(user, [c_mid, c_top], comp=comp)
    assert [r.candidate["name"] for r in ranked] == ["Rafi", "Kevin"]

    filtered = rank_candidates(user, [c_mid, c_top], role_filter="Backend Developer", query="itb")
    assert [r.candidate["name"] for r in filtered] == ["Kevin"]
