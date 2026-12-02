import pytest

from models import DB_CONSTRAINT_ERRORS


class TestTeamAndMembership:
    def test_team_roles_and_membership_flow(self, dbs, sample_users, open_comp):
        u1, u2 = sample_users
        u3 = dbs["users"].register("carol@ui.ac.id", "pw123456", display_name="Carol")
        u4 = dbs["users"].register("dave@ui.ac.id", "pw123456", display_name="Dave")

        teams = dbs["teams"]
        t_roles = dbs["team_roles"]
        t_members = dbs["team_members"]
        parts = dbs["participants"]

        tid = teams.create(open_comp, "Tim Garuda", created_by=u1, contact="wa.me/123")
        assert len(teams.for_competition(open_comp)) == 1

        t_roles.add_role(tid, "Backend")
        t_roles.add_role(tid, "Designer")
        assert t_roles.mark_filled(tid, "Backend", True) is True
        assert [r["role_name"] for r in t_roles.list_for_team(tid, only_open=True)] == ["Designer"]
        assert t_roles.remove_role(tid, "Designer") is True

        # add_user creates participant automatically and sets is_in_team = 1
        p1 = t_members.add_user(tid, u1, role="Leader")
        assert parts.get(p1)["is_in_team"] == 1
        assert t_members.is_complete(tid) is False  # min_team_size is 2

        p2 = parts.join(u2, open_comp)
        t_members.add_member(tid, p2, role="Member")
        assert t_members.is_complete(tid) is True

        # Add 3rd member (max_team_size = 2 + 1 = 3)
        t_members.add_user(tid, u3, role="Member")
        assert len(t_members.members(tid)) == 3

        # 4th member exceeds capacity
        with pytest.raises(ValueError, match="full"):
            t_members.add_user(tid, u4, role="Member")

        # Duplicate participant in another team rejected
        tid2 = teams.create(open_comp, "Tim Elang", created_by=u4)
        with pytest.raises(DB_CONSTRAINT_ERRORS):
            t_members.add_member(tid2, p2)

        # Removing member resets is_in_team = 0
        assert t_members.remove_member(p2) is True
        assert parts.get(p2)["is_in_team"] == 0

    def test_add_member_rejects_wrong_competition_and_respects_override(
        self, dbs, sample_users, open_comp
    ):
        u1, u2 = sample_users
        other_comp = dbs["competitions"].create("Other Comp", "UI/UX", "2099-01-01")

        tid = dbs["teams"].create(open_comp, "Small Team", max_size_override=1)
        p_other = dbs["participants"].join(u2, other_comp)

        with pytest.raises(ValueError, match="competition"):
            dbs["team_members"].add_member(tid, p_other)

        dbs["team_members"].add_user(tid, u1)
        with pytest.raises(ValueError, match="full"):
            dbs["team_members"].add_user(tid, u2)
