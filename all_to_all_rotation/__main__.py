"""Two epochs, a dead zone mid-epoch, fairness still converges."""
from __future__ import annotations

from all_to_all_rotation import EpochRecord, RotationSchedule, duty_counts

ZONES = ("anat", "phys", "biochem", "mbbs")
SEED = "beacon-value-from-rung-1"


def main() -> None:
    sched = RotationSchedule(seed=SEED, epoch=0, zones=ZONES)
    print(f"epoch 0 permutation: {sched.permutation()}")

    rec = EpochRecord(schedule=sched, healthy=set(ZONES))
    for r in range(len(ZONES)):
        rec.record(r, sched.expected_producer(r))
    print(f"epoch 0 closed: {rec.close()}")

    sched1 = RotationSchedule(seed=SEED, epoch=1, zones=ZONES)
    print(f"epoch 1 permutation: {sched1.permutation()}  <- different, seed is the beacon")

    rec1 = EpochRecord(schedule=sched1, healthy=set(ZONES) - {"mbbs"})
    for r in range(len(ZONES)):
        expected = sched1.expected_producer(r)
        produced = expected if expected != "mbbs" else None
        rec1.record(r, produced)
    closed = rec1.close()
    print(f"epoch 1 closed: produced={closed['produced']} missed={closed['missed']}")
    print("mbbs did not just vanish: its slot is recorded MISSED_DUTY")

    counts = duty_counts([rec.close(), rec1.close()])
    print(f"duty counts across epochs: {counts}")


if __name__ == "__main__":
    main()
