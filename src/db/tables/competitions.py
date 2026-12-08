import re
from datetime import date

from db.base import Database

# --------------------------------------------------------------------------
# competitions
# --------------------------------------------------------------------------
class CompetitionDB(Database):
    table_name = "competitions"
    schema = """
        id                    INTEGER PRIMARY KEY AUTOINCREMENT,
        title                 TEXT NOT NULL UNIQUE,
        category              TEXT NOT NULL,
        organizer             TEXT NOT NULL DEFAULT 'Penyelenggara Nasional',
        description           TEXT NOT NULL DEFAULT '',
        created_by            INTEGER REFERENCES users(id) ON DELETE SET NULL,
        created_at            TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
        registration_deadline TEXT NOT NULL,
        is_open               INTEGER NOT NULL DEFAULT 1,
        min_team_size         INTEGER NOT NULL DEFAULT 2
                              CHECK (min_team_size >= 2),
        team_size_range       INTEGER NOT NULL DEFAULT 0
                              CHECK (team_size_range >= 0)
    """

    @staticmethod
    def normalize_deadline(deadline) -> str:
        """Normalize 'YYYY-MM-DD' or date to 'YYYY-MM-DD 23:59:59' UTC string."""
        if isinstance(deadline, date):
            return f"{deadline.isoformat()} 23:59:59"
        if not isinstance(deadline, str):
            raise ValueError(f"Invalid registration_deadline: {deadline!r}")
        clean = deadline.strip()
        if re.fullmatch(r"\d{4}-\d{2}-\d{2}", clean):
            return f"{clean} 23:59:59"
        if re.fullmatch(r"\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}", clean):
            return clean
        raise ValueError(
            f"registration_deadline must be 'YYYY-MM-DD' or "
            f"'YYYY-MM-DD HH:MM:SS', got {deadline!r}"
        )

    def create(self, title: str, category: str, registration_deadline,
               organizer: str = "Penyelenggara Nasional",
               description: str = "", created_by=None,
               is_open: int = 1, min_team_size: int = 2,
               team_size_range: int = 0):
        """Create a competition after normalizing registration_deadline."""
        return self.insert(
            title=title.strip(),
            category=category.strip(),
            organizer=(organizer or "Penyelenggara Nasional").strip(),
            description=(description or "").strip(),
            created_by=created_by,
            registration_deadline=self.normalize_deadline(registration_deadline),
            is_open=int(bool(is_open)),
            min_team_size=int(min_team_size),
            team_size_range=int(team_size_range),
        )

    @staticmethod
    def max_team_size(comp) -> int:
        """
        Return the largest allowed team size for a competition.

        A competition stores a minimum size and a range on top of it, so
        max = min_team_size + team_size_range.

        Args:
            comp (dict): a competition row, e.g. from CompetitionDB.get().
                Must contain "min_team_size" and "team_size_range".

        Returns:
            int: maximum number of members per team.

        Example:
            min_team_size=3, team_size_range=2  ->  5  (teams of 3 to 5)
        """
        return comp["min_team_size"] + comp["team_size_range"]

    def get_open_competition(self):
        """Open and before the deadline (both stored as UTC 'YYYY-MM-DD HH:MM:SS')."""
        def _op():
            with self._connect() as conn:
                rows = conn.execute("""
                    SELECT * FROM competitions
                    WHERE is_open = 1 AND registration_deadline > CURRENT_TIMESTAMP
                    ORDER BY registration_deadline
                """).fetchall()
            return [dict(r) for r in rows]

        return self._run_with_retry(_op)

    def can_register(self, competition_id):
        def _op():
            with self._connect() as conn:
                row = conn.execute("""
                    SELECT 1 FROM competitions
                    WHERE id = ? AND is_open = 1
                      AND registration_deadline > CURRENT_TIMESTAMP
                """, (competition_id,)).fetchone()
            return row is not None

        return self._run_with_retry(_op)

    def close(self, competition_id):
        return self.set(competition_id, "is_open", 0)

    # --------------------------------------------------------------------------
# competition_roles & competition_skills  (normalized child tables)
# --------------------------------------------------------------------------
class CompetitionRoleDB(Database):
    table_name = "competition_roles"
    schema = """
        id             INTEGER PRIMARY KEY AUTOINCREMENT,
        competition_id INTEGER NOT NULL
                       REFERENCES competitions(id) ON DELETE CASCADE,
        role_name      TEXT NOT NULL,
        UNIQUE (competition_id, role_name)
    """

    def add_role(self, competition_id, role_name: str):
        clean = role_name.strip()
        if not clean:
            raise ValueError("role_name cannot be empty")
        return self.insert(competition_id=competition_id, role_name=clean)

    def list_for_competition(self, competition_id):
        return self.find(competition_id=competition_id)

    def remove_role(self, competition_id, role_name: str):
        clean = role_name.strip()

        def _op():
            with self._connect() as conn:
                cur = conn.execute(
                    "DELETE FROM competition_roles "
                    "WHERE competition_id = ? AND role_name = ?",
                    (competition_id, clean),
                )
                return cur.rowcount > 0

        return self._run_with_retry(_op)

class CompetitionSkillDB(Database):
    table_name = "competition_skills"
    schema = """
        id              INTEGER PRIMARY KEY AUTOINCREMENT,
        competition_id  INTEGER NOT NULL
                        REFERENCES competitions(id) ON DELETE CASCADE,
        skill_name      TEXT NOT NULL COLLATE NOCASE,
        min_proficiency INTEGER NOT NULL DEFAULT 1
                        CHECK (min_proficiency BETWEEN 1 AND 4),
        UNIQUE (competition_id, skill_name)
    """

    def set_skill(self, competition_id, skill_name: str, min_proficiency: int = 1):
        clean = skill_name.strip()
        if not clean:
            raise ValueError("skill_name cannot be empty")
        prof = int(min_proficiency)

        def _op():
            with self._connect() as conn:
                conn.execute("""
                    INSERT INTO competition_skills (competition_id, skill_name, min_proficiency)
                    VALUES (?, ?, ?)
                    ON CONFLICT(competition_id, skill_name) DO UPDATE SET
                        min_proficiency = excluded.min_proficiency
                """, (competition_id, clean, prof))

        self._run_with_retry(_op)

    def list_for_competition(self, competition_id):
        return self.find(competition_id=competition_id)

    def remove_skill(self, competition_id, skill_name: str):
        clean = skill_name.strip()

        def _op():
            with self._connect() as conn:
                cur = conn.execute(
                    "DELETE FROM competition_skills "
                    "WHERE competition_id = ? AND skill_name = ?",
                    (competition_id, clean),
                )
                return cur.rowcount > 0

        return self._run_with_retry(_op)

# --------------------------------------------------------------------------
# participants  (link: user <-> competition)
# --------------------------------------------------------------------------
class ParticipantDB(Database):
    table_name = "participants"
    schema = """
        id             INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id        INTEGER NOT NULL
                       REFERENCES users(id) ON DELETE CASCADE,
        competition_id INTEGER NOT NULL
                       REFERENCES competitions(id) ON DELETE CASCADE,
        is_in_team     INTEGER NOT NULL DEFAULT 0,
        created_at     TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
        UNIQUE (user_id, competition_id)
    """

    def join(self, user_id, competition_id):
        """Raises a DB_CONSTRAINT_ERRORS exception if already joined."""
        return self.insert(user_id=user_id, competition_id=competition_id)

    def leave(self, user_id, competition_id):
        def _op():
            with self._connect() as conn:
                cur = conn.execute(
                    "DELETE FROM participants WHERE user_id = ? AND competition_id = ?",
                    (user_id, competition_id),
                )
                return cur.rowcount > 0

        return self._run_with_retry(_op)

    def is_joined(self, user_id, competition_id):
        return self.find_one(user_id=user_id,
                             competition_id=competition_id) is not None

    def list_for_competition(self, competition_id, only_unteamed=False):
        """Participants joined with user info."""
        query = """
            SELECT p.id AS participant_id, p.user_id, p.is_in_team,
                   u.username, u.display_name, u.affiliation
            FROM participants p
            JOIN users u ON u.id = p.user_id
            WHERE p.competition_id = ?
        """
        if only_unteamed:
            query += " AND p.is_in_team = 0"

        def _op():
            with self._connect() as conn:
                rows = conn.execute(query + " ORDER BY p.id",
                                    (competition_id,)).fetchall()
            return [dict(r) for r in rows]

        return self._run_with_retry(_op)

    def competitions_of_user(self, user_id):
        def _op():
            with self._connect() as conn:
                rows = conn.execute("""
                    SELECT c.* FROM competitions c
                    JOIN participants p ON p.competition_id = c.id
                    WHERE p.user_id = ?
                    ORDER BY c.registration_deadline
                """, (user_id,)).fetchall()
            return [dict(r) for r in rows]

        return self._run_with_retry(_op)