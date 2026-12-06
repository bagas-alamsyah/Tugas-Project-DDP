from enum import IntEnum
from datetime import date

import re

class Weekday(IntEnum):
    # Monday-first, same as date.weekday(). 
    # NOT the Sunday-first numbering; use from_sunday_zero() for those.
    MONDAY = 0
    TUESDAY = 1
    WEDNESDAY = 2
    THURSDAY = 3
    FRIDAY = 4
    SATURDAY = 5
    SUNDAY = 6
 
    @classmethod
    def from_sunday_zero(cls, n: int) -> "Weekday":
        if isinstance(n, bool) or not isinstance(n, int) or not 0 <= n <= 6:
            raise ValueError(
                f"Sunday-indexed weekday must be an int 0..6, got {n!r}")
        return cls((n - 1) % 7)
 
    @classmethod
    def from_date(cls, d: date) -> "Weekday":
        return cls(d.weekday())
 
 
# [0-9] instead of \d (which matches non-ASCII digits); fullmatch rejects "\n".
_TIME_RE = re.compile(r"(?:[01][0-9]|2[0-3]):[0-5][0-9]")
END_OF_DAY = "24:00"

def coerce_weekday(value) -> Weekday:
    """Return a Weekday; raise ValueError for non-int, bool, or out-of-range values."""
    if isinstance(value, Weekday):
        return value
    if isinstance(value, bool) or not isinstance(value, int):
        raise TypeError(
            f"weekday must be a Weekday or int 0 (Monday)..6 (Sunday), "
            f"got {type(value).__name__}: {value!r}")
    try:
        return Weekday(value)
    except ValueError:
        raise ValueError(
            f"weekday must be 0 (Monday)..6 (Sunday), got {value!r}. "
            f"For strftime('%w') / getDay() values use Weekday.from_sunday_zero()."
        ) from None
    
def validate_time(value: str, field: str) -> str:
    """Check a zero-padded 'HH:MM' string; '24:00' is allowed only as end_time."""
    if not isinstance(value, str):
        raise ValueError(
            f"{field} must be a zero-padded 'HH:MM' string, "
            f"got {type(value).__name__}: {value!r}")
    if value == END_OF_DAY:
        if field != "end_time":
            raise ValueError(f"{field} cannot be '24:00' (only valid as end_time)")
        return value
    if not _TIME_RE.fullmatch(value):
        raise ValueError(
            f"{field} must be 'HH:MM' from '00:00' to '23:59' "
            f"(or '24:00' for end_time), got {value!r}")
    return value

