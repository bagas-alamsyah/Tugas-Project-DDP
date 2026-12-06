from datetime import date

import pytest

from db import (
    CompetitionDB,
    DB_CONSTRAINT_ERRORS,
    is_db_constraint_error as _is_constraint_error,
)


class TestCompetitionDBs:
    def test_normalize_deadline(self):
        assert CompetitionDB.normalize_deadline(date(2030, 5, 1)) == "2030-05-01 23:59:59"
        assert CompetitionDB.normalize_deadline("2030-05-01") == "2030-05-01 23:59:59"
        assert (
            CompetitionDB.normalize_deadline("2030-05-01 12:00:00")
            == "2030-05-01 12:00:00"
        )
        with pytest.raises(ValueError):
            CompetitionDB.normalize_deadline("01-05-2030")

    def test_competition_lifecycle_and_constraints(self, dbs):
        comps = dbs["competitions"]
        open_id = comps.create(
            "Open Comp", "Hackathon", "2099-01-01", min_team_size=3, team_size_range=2
        )
        past_id = comps.create("Past Comp", "Data Science", "2000-01-01")

        assert CompetitionDB.max_team_size(comps.get(open_id)) == 5
        assert comps.can_register(open_id) is True
        assert comps.can_register(past_id) is False
        assert [c["id"] for c in comps.get_open_competition()] == [open_id]

        comps.close(open_id)
        assert comps.can_register(open_id) is False
        assert comps.get_open_competition() == []

        with pytest.raises(DB_CONSTRAINT_ERRORS) as exc_info:
            comps.create("Bad Size", "Hackathon", "2099-01-01", min_team_size=1)
        assert _is_constraint_error(exc_info.value)

    def test_competition_roles_and_skills_cascade(self, dbs, open_comp):
        roles = dbs["competition_roles"]
        c_skills = dbs["competition_skills"]

        roles.add_role(open_comp, "Backend")
        roles.add_role(open_comp, "UI/UX")
        assert len(roles.list_for_competition(open_comp)) == 2
        with pytest.raises(ValueError):
            roles.add_role(open_comp, "   ")
        with pytest.raises(DB_CONSTRAINT_ERRORS):
            roles.add_role(open_comp, "Backend")

        assert roles.remove_role(open_comp, "UI/UX") is True
        assert roles.remove_role(open_comp, "UI/UX") is False

        c_skills.set_skill(open_comp, "Python", 2)
        c_skills.set_skill(open_comp, "python", 4)  # COLLATE NOCASE upsert
        listed = c_skills.list_for_competition(open_comp)
        assert len(listed) == 1
        assert listed[0]["min_proficiency"] == 4

        with pytest.raises(DB_CONSTRAINT_ERRORS):
            c_skills.set_skill(open_comp, "Go", 5)

        assert c_skills.remove_skill(open_comp, "python") is True

        # Re-add and verify ON DELETE CASCADE from competitions
        roles.add_role(open_comp, "Frontend")
        c_skills.set_skill(open_comp, "React", 2)
        dbs["competitions"].delete(open_comp)
        assert roles.list_for_competition(open_comp) == []
        assert c_skills.list_for_competition(open_comp) == []


class TestParticipantDB:
    def test_participant_join_leave_and_queries(self, dbs, sample_users, open_comp):
        u1, u2 = sample_users
        parts = dbs["participants"]

        p1 = parts.join(u1, open_comp)
        parts.join(u2, open_comp)
        assert parts.is_joined(u1, open_comp) is True

        with pytest.raises(DB_CONSTRAINT_ERRORS):
            parts.join(u1, open_comp)

        all_p = parts.list_for_competition(open_comp)
        assert [p["user_id"] for p in all_p] == [u1, u2]

        parts.set(p1, "is_in_team", 1)
        unteamed = parts.list_for_competition(open_comp, only_unteamed=True)
        assert [p["user_id"] for p in unteamed] == [u2]

        assert [c["id"] for c in parts.competitions_of_user(u1)] == [open_comp]
        assert parts.leave(u2, open_comp) is True
        assert parts.is_joined(u2, open_comp) is False
