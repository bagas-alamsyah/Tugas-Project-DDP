import pytest

from db import (
    DB_CONSTRAINT_ERRORS,
    SkillDB,
    UserDB,
    is_db_constraint_error as _is_constraint_error,
)


class TestUserDB:
    def test_hash_password_validation(self):
        hashed = UserDB.hash_password("valid_pw")
        assert hashed.startswith("$2")

        with pytest.raises(ValueError):
            UserDB.hash_password("")
        with pytest.raises(ValueError):
            UserDB.hash_password("a" * 73)
        with pytest.raises(ValueError):
            # 37 * 2 bytes = 74 UTF-8 bytes
            UserDB.hash_password("é" * 37)

    def test_register_and_auth(self, dbs):
        users = dbs["users"]
        uid = users.register(
            "  Alice.Smith@UI.AC.ID ",
            "secret123",
            display_name="  Alice Smith ",
            affiliation="  ",
            whatsapp="",
        )
        row = users.get(uid)
        assert row["email"] == "alice.smith@ui.ac.id"
        assert row["username"] == "alice.smith"
        assert row["display_name"] == "Alice Smith"
        assert row["affiliation"] is None
        assert row["whatsapp"] is None

        # Blank optional UNIQUE columns stored as NULL must not collide
        uid2 = users.register("bob@ui.ac.id", "secret123", whatsapp="")
        assert users.get(uid2)["whatsapp"] is None

        assert users.get_by_email("ALICE.SMITH@ui.ac.id")["id"] == uid
        assert users.get_by_username("alice.smith")["id"] == uid
        assert users.get_by_username("ALICE.SMITH")["id"] == uid

        assert users.verify_password("alice.smith@ui.ac.id", "secret123")["id"] == uid
        assert users.verify_password("alice.smith@ui.ac.id", "wrong") is None
        assert users.verify_password("unknown@ui.ac.id", "secret123") is None
        assert users.verify_password("alice.smith@ui.ac.id", "") is None
        assert users.verify_password("alice.smith@ui.ac.id", "x" * 73) is None

        with pytest.raises(ValueError):
            users.register("not-an-email", "secret123")

        with pytest.raises(DB_CONSTRAINT_ERRORS) as exc_info:
            users.register("alice.smith@ui.ac.id", "secret123")
        assert _is_constraint_error(exc_info.value)

        users.deactivate(uid)
        assert users.get(uid)["is_active"] == 0
        assert users.verify_password("alice.smith@ui.ac.id", "secret123") is None

    def test_register_deduplicates_auto_username_across_domains(self, dbs):
        users = dbs["users"]
        u1 = users.register("bagas@ui.ac.id", "secret123", display_name="Bagas UI")
        u2 = users.register("bagas@gmail.com", "secret123", display_name="Bagas Gmail")
        u3 = users.register("bagas@itb.ac.id", "secret123")

        assert users.get(u1)["username"] == "bagas"
        assert users.get(u2)["username"] == "bagas2"
        assert users.get(u3)["username"] == "bagas3"
        assert users.get(u3)["display_name"] == "bagas3"

        # Explicit duplicate username must still fail with a constraint error
        with pytest.raises(DB_CONSTRAINT_ERRORS) as exc_info:
            users.register("other@ui.ac.id", "secret123", username="bagas")
        assert _is_constraint_error(exc_info.value)


class TestSkillDB:
    def test_skill_labels_and_queries(self, dbs, sample_users):
        u1, u2 = sample_users
        skills = dbs["skills"]

        assert SkillDB.level_to_label(1) == "Pemula"
        assert SkillDB.level_to_label(4) == "Expert"
        assert SkillDB.label_to_level("menengah") == 2
        assert SkillDB.label_to_level("3") == 3
        with pytest.raises(ValueError):
            SkillDB.level_to_label(True)
        with pytest.raises(ValueError):
            SkillDB.label_to_level("Master")

        skills.set_skill(u1, "Python", "Mahir")
        skills.set_skill(u1, "python", 4)  # upsert case-insensitive
        skills.set_skill(u2, "Python", 2)

        assert len(skills.for_user(u1)) == 1
        assert skills.for_user(u1)[0]["proficiency"] == 4

        matches = skills.users_with_skill("python", min_level=2)
        assert [(m["user_id"], m["proficiency"]) for m in matches] == [(u1, 4), (u2, 2)]
        assert [m["user_id"] for m in skills.users_with_skill("python", min_level=3)] == [u1]

        assert skills.remove_skill(u2, "Python") is True
        assert skills.remove_skill(u2, "Python") is False
