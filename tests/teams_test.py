import pytest

from db import DB_CONSTRAINT_ERRORS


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

    def test_find_user_team_and_unique_team_name(self, dbs, sample_users, open_comp):
        from services.data_bridge import create_team, find_user_team, load_teams, unique_team_name

        u1, u2 = sample_users
        u3 = dbs["users"].register("carol@ui.ac.id", "pw123456", display_name="Carol")

        t1_id = create_team(
            dbs,
            name="Tim Alice",
            competition_id=open_comp,
            max_size=3,
            roles_needed=["UI/UX Designer"],
            contact="wa.me/111",
            creator_user_id=u1,
            initial_member_ids=[u1],
        )
        teams = load_teams(dbs)

        # u1 owns/is in Tim Alice, while u2 has NO team in open_comp yet
        assert find_user_team(teams, open_comp, u1)["id"] == t1_id
        assert find_user_team(teams, open_comp, u2) is None
        assert find_user_team(teams, open_comp, None) is None

        # Auto-generated team name avoids collision in the same competition
        assert unique_team_name("Tim Alice", teams, open_comp) == "Tim Alice 2"
        assert unique_team_name("Tim Bob", teams, open_comp) == "Tim Bob"

        # When u2 creates their own team and invites u3, it does not touch u1's team
        t2_id = create_team(
            dbs,
            name=unique_team_name("Tim Alice", teams, open_comp),
            competition_id=open_comp,
            max_size=3,
            roles_needed=[],
            contact="",
            creator_user_id=u2,
            initial_member_ids=[u2, u3],
        )
        teams_after = load_teams(dbs)
        assert find_user_team(teams_after, open_comp, u1)["id"] == t1_id
        assert find_user_team(teams_after, open_comp, u2)["id"] == t2_id
        assert find_user_team(teams_after, open_comp, u3, include_created=False)["id"] == t2_id

    def test_create_join_leave_team_prevents_ghost_teams_and_wrong_team_leave(
        self, dbs, sample_users, open_comp
    ):
        from services.data_bridge import create_team, join_team, leave_team, load_teams

        u1, u2 = sample_users
        t1_id = create_team(
            dbs,
            name="Tim Satu",
            competition_id=open_comp,
            max_size=3,
            roles_needed=["Backend Developer"],
            contact="wa.me/1",
            creator_user_id=u1,
            initial_member_ids=[u1],
        )
        t2_id = create_team(
            dbs,
            name="Tim Dua",
            competition_id=open_comp,
            max_size=3,
            roles_needed=["UI/UX Designer"],
            contact="wa.me/2",
            creator_user_id=u2,
            initial_member_ids=[u2],
        )

        # u1 cannot create another team in the same competition, and no ghost team is left behind
        with pytest.raises(ValueError, match="Tim Satu"):
            create_team(
                dbs,
                name="Tim Hantu",
                competition_id=open_comp,
                max_size=3,
                roles_needed=["UI/UX Designer"],
                contact="",
                creator_user_id=u1,
                initial_member_ids=[u1],
            )
        assert [t["name"] for t in load_teams(dbs)] == ["Tim Satu", "Tim Dua"]

        # u1 cannot join Tim Dua while still in Tim Satu
        with pytest.raises(ValueError, match="Tim Satu"):
            join_team(dbs, t2_id, u1)

        # Leaving the WRONG team_id must return False and keep u1 in Tim Satu
        assert leave_team(dbs, t2_id, u1) is False
        assert [m["user_id"] for m in dbs["team_members"].members(t1_id)] == [u1]

        # When the sole member u1 leaves Tim Satu, Tim Satu is automatically deleted (no 0/3 ghost team)
        assert leave_team(dbs, t1_id, u1) is True
        assert dbs["teams"].get(t1_id) is None
        assert [t["name"] for t in load_teams(dbs)] == ["Tim Dua"]

        # Now u1 is free to join Tim Dua, and leaving when another member remains keeps Tim Dua alive
        join_team(dbs, t2_id, u1)
        assert len(dbs["team_members"].members(t2_id)) == 2
        assert leave_team(dbs, t2_id, u1) is True
        assert dbs["teams"].get(t2_id) is not None
        assert [m["user_id"] for m in dbs["team_members"].members(t2_id)] == [u2]
