"""Property tests: permutation, determinism, miss accounting, fairness."""
from __future__ import annotations

import unittest

from all_to_all_rotation import (
    EpochRecord,
    RotationError,
    RotationSchedule,
    SlotStatus,
    duty_counts,
)

ZONES = ("a", "b", "c", "d", "e")
SEED = "seed"


class TestSchedule(unittest.TestCase):
    def test_permutation_is_complete(self):
        perm = RotationSchedule(SEED, 0, ZONES).permutation()
        self.assertEqual(sorted(perm), list(ZONES))

    def test_deterministic(self):
        s = RotationSchedule(SEED, 7, ZONES)
        self.assertEqual(s.permutation(), s.permutation())

    def test_epoch_changes_permutation(self):
        a = RotationSchedule(SEED, 0, ZONES).permutation()
        b = RotationSchedule(SEED, 1, ZONES).permutation()
        self.assertNotEqual(a, b)

    def test_seed_changes_permutation(self):
        a = RotationSchedule(SEED, 0, ZONES).permutation()
        b = RotationSchedule("other", 0, ZONES).permutation()
        self.assertNotEqual(a, b)

    def test_duplicate_zones_refused(self):
        with self.assertRaises(RotationError):
            RotationSchedule(SEED, 0, ("a", "a", "b"))

    def test_expected_producer_follows_permutation(self):
        s = RotationSchedule(SEED, 0, ZONES)
        for r, zone in enumerate(s.permutation()):
            self.assertEqual(s.expected_producer(r), zone)
        self.assertEqual(s.expected_producer(len(ZONES)), s.permutation()[0])


class TestEpochRecord(unittest.TestCase):
    def _full(self, healthy=None, produced_by=None):
        sched = RotationSchedule(SEED, 0, ZONES)
        rec = EpochRecord(schedule=sched, healthy=healthy or set(ZONES))
        for r in range(len(ZONES)):
            expected = sched.expected_producer(r)
            actual = produced_by(r, expected) if produced_by else expected
            rec.record(r, actual)
        return sched, rec

    def test_honest_epoch_closes_clean(self):
        _, rec = self._full()
        closed = rec.close()
        self.assertEqual(closed["missed"], [])
        self.assertEqual(sorted(closed["produced"]), list(ZONES))

    def test_healthy_zone_cannot_skip(self):
        sched = RotationSchedule(SEED, 0, ZONES)
        rec = EpochRecord(schedule=sched, healthy=set(ZONES))
        with self.assertRaises(RotationError):
            rec.record(0, None)

    def test_dead_zone_missed_loudly(self):
        dead = "c"
        _, rec = self._full(healthy=set(ZONES) - {dead}, produced_by=lambda r, e: None if e == dead else e)
        closed = rec.close()
        self.assertIn(dead, closed["missed"])
        self.assertNotIn(dead, closed["produced"])

    def test_close_before_all_slots_refused(self):
        sched = RotationSchedule(SEED, 0, ZONES)
        rec = EpochRecord(schedule=sched, healthy=set(ZONES))
        rec.record(0, sched.expected_producer(0))
        with self.assertRaises(RotationError):
            rec.close()

    def test_slots_in_order_enforced(self):
        sched = RotationSchedule(SEED, 0, ZONES)
        rec = EpochRecord(schedule=sched, healthy=set(ZONES))
        with self.assertRaises(RotationError):
            rec.record(1, sched.expected_producer(1))

    def test_imposter_cannot_produce_for_a_zone(self):
        sched = RotationSchedule(SEED, 0, ZONES)
        rec = EpochRecord(schedule=sched, healthy=set(ZONES))
        expected = sched.expected_producer(0)
        imposter = next(z for z in ZONES if z != expected)
        with self.assertRaises(RotationError):
            rec.record(0, imposter)


class TestFairness(unittest.TestCase):
    def test_counts_converge_over_full_epochs(self):
        records = []
        for epoch in range(4):
            sched = RotationSchedule(SEED, epoch, ZONES)
            rec = EpochRecord(schedule=sched, healthy=set(ZONES))
            for r in range(len(ZONES)):
                rec.record(r, sched.expected_producer(r))
            records.append(rec.close())
        counts = duty_counts(records)
        self.assertEqual(set(counts.values()), {4})

    def test_dead_zone_falls_behind_visibly(self):
        dead = "a"
        records = []
        for epoch in range(3):
            sched = RotationSchedule(SEED, epoch, ZONES)
            rec = EpochRecord(schedule=sched, healthy=set(ZONES) - {dead})
            for r in range(len(ZONES)):
                expected = sched.expected_producer(r)
                rec.record(r, None if expected == dead else expected)
            records.append(rec.close())
        counts = duty_counts(records)
        self.assertEqual(counts[dead], 0)
        self.assertEqual(set(counts[z] for z in ZONES if z != dead), {3})

    def test_no_double_duty_within_epoch(self):
        for epoch in range(5):
            sched = RotationSchedule(SEED, epoch, ZONES)
            rec = EpochRecord(schedule=sched, healthy=set(ZONES))
            closed = rec.close() if rec.slots else None
            self.assertIsNone(closed)
            perm = sched.permutation()
            self.assertEqual(len(set(perm)), len(perm))


if __name__ == "__main__":
    unittest.main()
