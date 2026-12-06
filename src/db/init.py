from db.tables.competitions import (
    CompetitionDB,
    CompetitionRoleDB,
    CompetitionSkillDB,
    ParticipantDB,
)
from db.tables.teams import TeamDB, TeamRoleDB, TeamMemberDB
from db.tables.users import SkillDB, UserDB, TimeAvailabilityDB

# --------------------------------------------------------------------------
# Create everything in dependency order
# --------------------------------------------------------------------------
def init_all(cfg) -> dict:
    """
    Parents first, children after (foreign keys point at the parents).
    Builds every table object without touching the database, then creates all
    tables and triggers in ONE connection / ONE script.

        @st.cache_resource
        def get_dbs():
            return init_all(load_settings())
    """
    dbs = {
        "users":              UserDB(cfg, auto_init=False),
        "competitions":       CompetitionDB(cfg, auto_init=False),
        "competition_roles":  CompetitionRoleDB(cfg, auto_init=False),
        "competition_skills": CompetitionSkillDB(cfg, auto_init=False),
        "participants":       ParticipantDB(cfg, auto_init=False),
        "skills":             SkillDB(cfg, auto_init=False),
        "availability":       TimeAvailabilityDB(cfg, auto_init=False),
        "teams":              TeamDB(cfg, auto_init=False),
        "team_roles":         TeamRoleDB(cfg, auto_init=False),
        "team_members":       TeamMemberDB(cfg, auto_init=False),
    }

    statements = [stmt for db in dbs.values() for stmt in db.ddl_statements()]
    script = ";\n".join(s.strip().rstrip(";") for s in statements) + ";"

    first = next(iter(dbs.values()))
    with first._connect() as conn:          # one batch; sync() runs once on exit
        conn.executescript(script)

    for db in dbs.values():                 # no-op unless required_columns is set
        if db.required_columns:
            db._sync_columns()
    return dbs


def reset_all(cfg, allow_reset: bool = False) -> dict:
    """
    DEV/TEST ONLY: drop every table, then rebuild with init_all().
    Refuses to run unless allow_reset=True, so it can't wipe data by accident.
    """
    if not allow_reset:
        raise RuntimeError(
            "reset_all() drops all tables; pass allow_reset=True to confirm.")
    dbs = init_all(cfg)
    first = next(iter(dbs.values()))
    with first._connect() as conn:
        for db in reversed(list(dbs.values())):      # children before parents
            conn.execute(f"DROP TABLE IF EXISTS {db.table_name}")
    return init_all(cfg)