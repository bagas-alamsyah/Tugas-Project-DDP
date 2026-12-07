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

