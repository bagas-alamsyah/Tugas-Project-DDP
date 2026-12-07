from concurrent.futures import ThreadPoolExecutor
import threading

import pytest

from db import is_db_constraint_error as _is_constraint_error
from utils.time import Weekday

WAVE_SIZES = (4, 8, 16, 8, 4)


def _run_barrier_wave(fn, items):
    """Run fn(item) across len(items) threads released together via a Barrier."""
    barrier = threading.Barrier(len(items))

    def _worker(item):
        barrier.wait(timeout=30)
        return fn(item)

    with ThreadPoolExecutor(max_workers=len(items)) as pool:
        futures = [pool.submit(_worker, item) for item in items]
        return [f.result() for f in futures]


def _run_barrier_wave_capture(fn, items):
    """Like _run_barrier_wave, returning (results, exceptions) without failing fast."""
    barrier = threading.Barrier(len(items))

    def _worker(item):
        barrier.wait(timeout=30)
        try:
            return ("ok", fn(item))
        except Exception as exc:  # noqa: BLE001
            return ("err", exc)

    with ThreadPoolExecutor(max_workers=len(items)) as pool:
        outcomes = [f.result() for f in [pool.submit(_worker, item) for item in items]]

    results = [val for kind, val in outcomes if kind == "ok"]
    errors = [val for kind, val in outcomes if kind == "err"]
    return results, errors


def _run_scaling_waves(fn, wave_sizes=WAVE_SIZES):
    """
    Execute waves that grow and shrink active concurrent workers (e.g. 4 -> 8 -> 16 -> 8 -> 4).
    Each item passed to fn is (wave_index, worker_index, global_index).
    """
    all_results = []
    global_idx = 0
    for wave_idx, size in enumerate(wave_sizes):
        items = []
        for worker_idx in range(size):
            items.append((wave_idx, worker_idx, global_idx))
            global_idx += 1
        all_results.append(_run_barrier_wave(fn, items))
    return all_results


class TestRemoteConcurrency:
    def test_scaling_multi_user_connection_waves(self, dbs, open_comp):
        """Simulate 4 -> 8 -> 16 -> 8 -> 4 concurrent users fighting for connections."""
        users = dbs["users"]
        skills = dbs["skills"]
        participants = dbs["participants"]
        availability = dbs["availability"]
        competitions = dbs["competitions"]

        def _user_journey(coords):
            wave_idx, worker_idx, idx = coords
            email = f"wave{wave_idx}_u{worker_idx}_{idx}@ui.ac.id"
            uid = users.register(
                email,
                "secret123",
                display_name=f"User {idx}",
                affiliation="UI",
            )
            skills.set_skill(uid, "Python", (idx % 4) + 1)
            pid = participants.join(uid, open_comp)
            day = Weekday(idx % 7)
            availability.add_slot(uid, day, "18:00", "20:00")

            fetched = users.get(uid)
            assert fetched is not None and fetched["email"] == email
            assert any(c["id"] == open_comp for c in competitions.get_open_competition())
            return uid, pid

        wave_outputs = _run_scaling_waves(_user_journey)
        flat = [pair for wave in wave_outputs for pair in wave]
        expected_total = sum(WAVE_SIZES)

        assert len(flat) == expected_total
        assert len({uid for uid, _ in flat}) == expected_total
        assert len(users.all()) == expected_total
        assert len(participants.list_for_competition(open_comp)) == expected_total

    def test_concurrent_lazy_column_init_across_waves(self, dbs):
        """
        dbs comes from init_all()/reset_all() with self.columns == [].
        Verify simultaneous first-use _check_columns() calls under 4 -> 8 -> 16 -> 8 -> 4 load.
        """
        users = dbs["users"]
        assert users.columns == []

        def _first_touch(coords):
            _, _, idx = coords
            uid = users.register(f"lazy_{idx}@ui.ac.id", "pw123456")
            found = users.find_one(email=f"lazy_{idx}@ui.ac.id")
            assert found is not None and found["id"] == uid
            return uid

        wave_outputs = _run_scaling_waves(_first_touch)
        all_ids = [uid for wave in wave_outputs for uid in wave]
        assert len(all_ids) == sum(WAVE_SIZES)
        assert len(users.columns) > 0

    def test_duplicate_registration_and_join_race(self, dbs, open_comp):
        """16 threads race to register the same email; 8 threads race to join the same comp."""
        users = dbs["users"]
        participants = dbs["participants"]

        def _register_same(_idx):
            return users.register("race@ui.ac.id", "pw123456", display_name="Racer")

        reg_ok, reg_err = _run_barrier_wave_capture(_register_same, range(16))
        assert len(reg_ok) == 1
        assert len(reg_err) == 15
        assert all(_is_constraint_error(e) for e in reg_err)
        assert len(users.all()) == 1

        winner_id = reg_ok[0]

        def _join_same(_idx):
            return participants.join(winner_id, open_comp)

        join_ok, join_err = _run_barrier_wave_capture(_join_same, range(8))
        assert len(join_ok) == 1
        assert len(join_err) == 7
        assert all(_is_constraint_error(e) for e in join_err)
        assert len(participants.list_for_competition(open_comp)) == 1

    def test_team_capacity_contention(self, dbs, open_comp):
        """16 concurrent users race to join a team capped at 4 members."""
        users = dbs["users"]
        teams = dbs["teams"]
        team_members = dbs["team_members"]
        participants = dbs["participants"]

        cap = 4
        tid = teams.create(open_comp, "Contention Squad", max_size_override=cap)
        uids = [
            users.register(f"cap_{i}@ui.ac.id", "pw123456", display_name=f"Cap {i}")
            for i in range(16)
        ]

        ok, errs = _run_barrier_wave_capture(
            lambda uid: team_members.add_user(tid, uid, role="Member"),
            uids,
        )

        members = team_members.members(tid)
        assert len(members) <= cap
        assert len(members) == len(ok)
        assert len(members) >= 1
        for err in errs:
            assert isinstance(err, ValueError) and "full" in str(err).lower()

        member_uids = {m["user_id"] for m in members}
        for uid in uids:
            part = participants.find_one(user_id=uid, competition_id=open_comp)
            if uid in member_uids:
                assert part is not None and part["is_in_team"] == 1
            elif part is not None:
                assert part["is_in_team"] == 0

    def test_concurrent_availability_overlap_merge(self, dbs, sample_users):
        """Growing/shrinking concurrency adding overlapping slots for the same user."""
        u1, u2 = sample_users
        avail = dbs["availability"]

        overlapping_slots = [
            ("08:00", "10:00"),
            ("09:00", "11:00"),
            ("10:00", "12:00"),
            ("11:00", "13:00"),
            ("12:00", "14:00"),
            ("13:00", "15:00"),
            ("14:00", "16:00"),
            ("15:00", "17:00"),
        ]
        ok, errs = _run_barrier_wave_capture(
            lambda slot: avail.add_slot(u1, Weekday.MONDAY, slot[0], slot[1]),
            overlapping_slots,
        )

        assert not errs, f"Unexpected errors during concurrent add_slot: {errs}"
        assert len(ok) == len(overlapping_slots)

        rows = avail.for_user(u1)
        # No overlapping or touching slots may exist in the database.
        for prev, curr in zip(rows, rows[1:]):
            assert prev["end_time"] < curr["start_time"]

        # Scaling wave of disjoint slots for u2 across weekdays (4 -> 8 -> 16 -> 8 -> 4).
        def _disjoint_slot(coords):
            _, _, idx = coords
            day = Weekday(idx % 7)
            hour = (idx // 7) * 2
            start = f"{hour:02d}:00"
            end = f"{hour + 1:02d}:00"
            return avail.add_slot(u2, day, start, end)

        _run_scaling_waves(_disjoint_slot)
        u2_rows = avail.for_user(u2)
        assert len(u2_rows) == sum(WAVE_SIZES)
