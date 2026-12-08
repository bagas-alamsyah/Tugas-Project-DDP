try:                                   # official package name
    import libsql
except ImportError:                    # older releases shipped as libsql_experimental
    import libsql_experimental as libsql


class ColumnExistError(Exception):
    pass

# libsql surfaces SQLite constraint / RAISE(ABORT, ...) failures as
# libsql.IntegrityError, libsql.Error, or ValueError depending on binding version.
DB_CONSTRAINT_ERRORS = tuple(
    t for t in (
        getattr(libsql, "IntegrityError", None),
        getattr(libsql, "Error", None),
        ValueError,
    )
    if isinstance(t, type)
)


def is_db_constraint_error(exc: BaseException) -> bool:
    """Return True if exc represents a SQLite/libsql constraint or trigger failure."""
    integrity_err = getattr(libsql, "IntegrityError", None)
    if isinstance(integrity_err, type) and isinstance(exc, integrity_err):
        return True
    if not isinstance(exc, DB_CONSTRAINT_ERRORS):
        return False
    msg = str(exc).lower()
    return any(
        token in msg
        for token in (
            "constraint",
            "unique",
            "foreign key",
            "check",
            "not null",
            "abort",
            "overlaps",
        )
    )


def is_transient_db_error(exc: BaseException) -> bool:
    """Return True if exc is a transient SQLite lock or remote Turso/Hrana stream error worth retrying."""
    if is_db_constraint_error(exc):
        return False
    if not isinstance(exc, (*DB_CONSTRAINT_ERRORS, OSError, TimeoutError)):
        return False
    msg = str(exc).lower()
    return any(
        token in msg
        for token in (
            "sqlite_busy",
            "database is locked",
            "database table is locked",
            "retry the transaction",
            "interactive transaction was rolled back",
            "stream not found",
            "stream was idle",
            "cannot rollback - no transaction is active",
            "timed out",
            "connection reset",
            "status=429",
            "status=502",
            "status=503",
            "status=504",
        )
    )

