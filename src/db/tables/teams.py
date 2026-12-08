from db.base import Database

# --------------------------------------------------------------------------
# teams
# --------------------------------------------------------------------------
class TeamDB(Database):
    table_name = "teams"
    schema = """
        id                INTEGER PRIMARY KEY AUTOINCREMENT,
        competition_id    INTEGER NOT NULL
                          REFERENCES competitions(id) ON DELETE CASCADE,
        name              TEXT NOT NULL,
        created_by        INTEGER REFERENCES users(id) ON DELETE SET NULL,
        contact           TEXT,
        max_size_override INTEGER,
        created_at        TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
        UNIQUE (competition_id, name)
    """

    def create(self, competition_id, name, created_by=None,
               contact=None, max_size_override=None):
        return self.insert(
            competition_id=competition_id,
            name=name.strip(),
            created_by=created_by,
            contact=(contact or "").strip() or None,
            max_size_override=max_size_override,
        )

    def for_competition(self, competition_id):
        return self.find(competition_id=competition_id)


# --------------------------------------------------------------------------
# team_roles_needed  (open roles per team)
# --------------------------------------------------------------------------
class TeamRoleDB(Database):
    table_name = "team_roles_needed"
    schema = """
        id        INTEGER PRIMARY KEY AUTOINCREMENT,
        team_id   INTEGER NOT NULL
                  REFERENCES teams(id) ON DELETE CASCADE,
        role_name TEXT NOT NULL,
        is_filled INTEGER NOT NULL DEFAULT 0,
        UNIQUE (team_id, role_name)
    """

    def add_role(self, team_id, role_name: str):
        clean = role_name.strip()
        if not clean:
            raise ValueError("role_name cannot be empty")
        return self.insert(team_id=team_id, role_name=clean)

    def mark_filled(self, team_id, role_name: str, is_filled: bool = True):
        flag = 1 if is_filled else 0
        clean = role_name.strip()

        def _op():
            with self._connect() as conn:
                cur = conn.execute(
                    "UPDATE team_roles_needed SET is_filled = ? "
                    "WHERE team_id = ? AND role_name = ?",
                    (flag, team_id, clean),
                )
                return cur.rowcount > 0

        return self._run_with_retry(_op)

    def list_for_team(self, team_id, only_open: bool = False):
        if only_open:
            return self.find(team_id=team_id, is_filled=0)
        return self.find(team_id=team_id)

    def remove_role(self, team_id, role_name: str):
        clean = role_name.strip()

        def _op():
            with self._connect() as conn:
                cur = conn.execute(
                    "DELETE FROM team_roles_needed "
                    "WHERE team_id = ? AND role_name = ?",
                    (team_id, clean),
                )
                return cur.rowcount > 0

        return self._run_with_retry(_op)


# --------------------------------------------------------------------------
# team members  (link: participant <-> team)
# --------------------------------------------------------------------------
class TeamMemberDB(Database):
    table_name = "team_members"
    schema = """
        id             INTEGER PRIMARY KEY AUTOINCREMENT,
        team_id        INTEGER NOT NULL
                       REFERENCES teams(id) ON DELETE CASCADE,
        participant_id INTEGER NOT NULL UNIQUE
                       REFERENCES participants(id) ON DELETE CASCADE,
        role           TEXT NOT NULL DEFAULT 'member',
        joined_at      TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
    """
    # participant_id is UNIQUE: a participant (user in ONE competition)
    # can only be in one team.

    @staticmethod
    def _resolve_cap(team: dict) -> int:
        return (
            team["max_size_override"]
            if team["max_size_override"] is not None
            else team["min_team_size"] + team["team_size_range"]
        )

    @classmethod
    def _fetch_team_and_check_cap(cls, conn, team_id):
        team = conn.execute("""
            SELECT t.competition_id, t.max_size_override,
                   c.min_team_size, c.team_size_range
            FROM teams t JOIN competitions c ON c.id = t.competition_id
            WHERE t.id = ?
        """, (team_id,)).fetchone()
        if team is None:
            raise ValueError("Team not found")

        cap = cls._resolve_cap(team)
        size = conn.execute(
            "SELECT COUNT(*) AS n FROM team_members WHERE team_id = ?",
            (team_id,),
        ).fetchone()["n"]
        if size >= cap:
            raise ValueError("Team is full")
        return team

    @staticmethod
    def _insert_member_row(conn, team_id, participant_id, role, cap: int):
        # Single-statement conditional INSERT enforces capacity atomically at the
        # SQLite/Turso engine level even across concurrent remote connections.
        cur = conn.execute(
            """
            INSERT INTO team_members (team_id, participant_id, role)
            SELECT ?, ?, ?
            WHERE (SELECT COUNT(*) FROM team_members WHERE team_id = ?) < ?
            """,
            (team_id, participant_id, role, team_id, cap),
        )
        if cur.rowcount == 0:
            raise ValueError("Team is full")
        conn.execute(
            "UPDATE participants SET is_in_team = 1 WHERE id = ?",
            (participant_id,))

    def add_member(self, team_id, participant_id, role="member"):
        """
        Adds the member and flags participants.is_in_team in ONE transaction.
        Enforces teams.max_size_override or competition max_team_size.
        Raises ValueError if the team is full or the competitions differ.
        """
        def _op():
            with self._connect() as conn:
                team = self._fetch_team_and_check_cap(conn, team_id)
                cap = self._resolve_cap(team)

                part = conn.execute(
                    "SELECT competition_id FROM participants WHERE id = ?",
                    (participant_id,),
                ).fetchone()
                if part is None or part["competition_id"] != team["competition_id"]:
                    raise ValueError("Participant is not in this team's competition")

                self._insert_member_row(conn, team_id, participant_id, role, cap=cap)

        return self._run_with_retry(_op)

    def add_user(self, team_id, user_id, role="member"):
        """
        Atomically ensure a participants row exists (INSERT OR IGNORE),
        enforce team capacity, add to team_members, and set is_in_team = 1.
        """
        def _op():
            with self._connect() as conn:
                team = self._fetch_team_and_check_cap(conn, team_id)
                comp_id = team["competition_id"]
                cap = self._resolve_cap(team)

                conn.execute(
                    "INSERT OR IGNORE INTO participants (user_id, competition_id) "
                    "VALUES (?, ?)", (user_id, comp_id))
                part = conn.execute(
                    "SELECT id FROM participants WHERE user_id = ? AND competition_id = ?",
                    (user_id, comp_id),
                ).fetchone()
                existing = conn.execute(
                    "SELECT team_id FROM team_members WHERE participant_id = ?",
                    (part["id"],),
                ).fetchone()
                if existing and existing["team_id"] == team_id:
                    conn.execute(
                        "UPDATE participants SET is_in_team = 1 WHERE id = ?",
                        (part["id"],),
                    )
                    return part["id"]
                self._insert_member_row(conn, team_id, part["id"], role, cap=cap)
                return part["id"]

        return self._run_with_retry(_op)

    def remove_member(self, participant_id):
        def _op():
            with self._connect() as conn:
                cur = conn.execute(
                    "DELETE FROM team_members WHERE participant_id = ?",
                    (participant_id,))
                conn.execute(
                    "UPDATE participants SET is_in_team = 0 WHERE id = ?",
                    (participant_id,))
                return cur.rowcount > 0

        return self._run_with_retry(_op)

    def members(self, team_id):
        def _op():
            with self._connect() as conn:
                rows = conn.execute("""
                    SELECT tm.participant_id, tm.role, p.user_id,
                           u.username, u.display_name, u.photo
                    FROM team_members tm
                    JOIN participants p ON p.id = tm.participant_id
                    JOIN users u ON u.id = p.user_id
                    WHERE tm.team_id = ?
                    ORDER BY tm.id
                """, (team_id,)).fetchall()
            return [dict(r) for r in rows]

        return self._run_with_retry(_op)

    def is_complete(self, team_id):
        """True once the team has at least min_team_size members."""
        def _op():
            with self._connect() as conn:
                row = conn.execute("""
                    SELECT (SELECT COUNT(*) FROM team_members WHERE team_id = t.id)
                           >= c.min_team_size AS ok
                    FROM teams t JOIN competitions c ON c.id = t.competition_id
                    WHERE t.id = ?
                """, (team_id,)).fetchone()
            return bool(row["ok"]) if row else False

        return self._run_with_retry(_op)