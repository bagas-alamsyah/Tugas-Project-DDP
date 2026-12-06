from datetime import date

import pytest

from db import DB_CONSTRAINT_ERRORS, is_db_constraint_error as _is_constraint_error
from db.tables.users import _intersect, _merge_intervals, _validate_slot
from utils.time import (
    Weekday,
    coerce_weekday as _coerce_weekday,
    validate_time as _validate_time,
)


class TestTimeAndWeekdayUtils:
    @pytest.mark.parametrize(
        "sunday_zero,expected",
        [
            (0, Weekday.SUNDAY),
            (1, Weekday.MONDAY),
            (2, Weekday.TUESDAY),
            (6, Weekday.SATURDAY),
        ],
    )
    def test_weekday_from_sunday_zero(self, sunday_zero, expected):
        assert Weekday.from_sunday_zero(sunday_zero) == expected

    @pytest.mark.parametrize("bad", [-1, 7, True, False, "0"])
    def test_weekday_from_sunday_zero_invalid(self, bad):
        with pytest.raises(ValueError):
            Weekday.from_sunday_zero(bad)

    def test_weekday_from_date(self):
        # 2026-12-02 is a Wednesday
        assert Weekday.from_date(date(2026, 12, 2)) == Weekday.WEDNESDAY

    def test_coerce_weekday(self):
        assert _coerce_weekday(Weekday.FRIDAY) == Weekday.FRIDAY
        assert _coerce_weekday(0) == Weekday.MONDAY
        with pytest.raises(TypeError):
            _coerce_weekday(True)
        with pytest.raises(TypeError):
            _coerce_weekday("1")
        with pytest.raises(ValueError):
            _coerce_weekday(7)

    def test_validate_time_and_slot(self):
        assert _validate_time("09:05", "start_time") == "09:05"
        assert _validate_time("24:00", "end_time") == "24:00"
        with pytest.raises(ValueError):
            _validate_time("24:00", "start_time")
        with pytest.raises(ValueError):
            _validate_time("9:00", "start_time")
        with pytest.raises(ValueError):
            _validate_time("10:00\n", "start_time")

        assert _validate_slot("08:00", "24:00") == ("08:00", "24:00")
        with pytest.raises(ValueError):
            _validate_slot("00:00", "00:00")
        with pytest.raises(ValueError):
            _validate_slot("18:00", "17:00")

    def test_merge_and_intersect_intervals(self):
        merged = _merge_intervals([("14:00", "16:00"), ("09:00", "12:00"), ("11:00", "14:00")])
        assert merged == [("09:00", "16:00")]

        # Touching endpoints [09:00, 12:00] and [12:00, 15:00] do not intersect
        assert _intersect([("09:00", "12:00")], [("12:00", "15:00")]) == []
        assert _intersect([("09:00", "13:00"), ("15:00", "18:00")], [("11:00", "16:00")]) == [
            ("11:00", "13:00"),
            ("15:00", "16:00"),
        ]


class TestTimeAvailabilityDB:
    def test_add_slot_merges_touching_and_bridging(self, dbs, sample_users):
        u1, _ = sample_users
        avail = dbs["availability"]

        avail.add_slot(u1, Weekday.MONDAY, "10:00", "12:00")
        avail.add_slot(u1, Weekday.MONDAY, "14:00", "16:00")
        # Touching + bridging slot merges all three into [10:00, 17:00]
        avail.add_slot(u1, Weekday.MONDAY, "12:00", "15:00")
        avail.add_slot(u1, Weekday.MONDAY, "16:00", "17:00")

        slots = avail.for_user(u1)
        assert len(slots) == 1
        assert (slots[0]["start_time"], slots[0]["end_time"]) == ("10:00", "17:00")

    def test_overlap_triggers_block_direct_insert_and_update(self, dbs, sample_users):
        u1, _ = sample_users
        avail = dbs["availability"]

        r1 = avail.add_slot(u1, 0, "09:00", "11:00")
        r2 = avail.add_slot(u1, 0, "13:00", "15:00")

        with pytest.raises(DB_CONSTRAINT_ERRORS) as exc_ins:
            avail.insert(user_id=u1, weekday=0, start_time="10:30", end_time="12:00")
        assert _is_constraint_error(exc_ins.value)

        with pytest.raises(DB_CONSTRAINT_ERRORS) as exc_upd:
            avail.update(r2["id"], start_time="11:00")  # touches r1
        assert _is_constraint_error(exc_upd.value)

        assert avail.clear_user(u1) == 2
        assert avail.for_user(u1) == []

    def test_common_overlap_and_edge_cases(self, dbs, sample_users):
        u1, u2 = sample_users
        u3 = dbs["users"].register("carol@ui.ac.id", "pw123456")
        avail = dbs["availability"]

        assert avail.common_overlap([]) == []
        with pytest.raises(TypeError):
            avail.common_overlap("123")

        avail.add_slot(u1, Weekday.TUESDAY, "09:00", "13:00")
        avail.add_slot(u1, Weekday.FRIDAY, "18:00", "22:00")

        avail.add_slot(u2, Weekday.TUESDAY, "11:00", "15:00")
        avail.add_slot(u2, Weekday.FRIDAY, "22:00", "24:00")  # only touches u1 at 22:00

        avail.add_slot(u3, Weekday.TUESDAY, "10:00", "12:00")

        # Duplicate IDs are deduped; touching endpoints on Friday excluded
        assert avail.overlap(u1, u2) == [(Weekday.TUESDAY, "11:00", "13:00")]
        assert avail.common_overlap([u1, u2, u3, u1]) == [
            (Weekday.TUESDAY, "11:00", "12:00")
        ]
