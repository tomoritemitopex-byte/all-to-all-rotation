"""Rung 8: duty rotates through every zone — all-to-all means no excuses.

One epoch, one permutation, seeded by the beacon. Dead zones are skipped
loudly. Anyone can recompute who should have produced.
"""
from __future__ import annotations

import hashlib
from dataclasses import dataclass, field
from enum import Enum


class RotationError(ValueError):
    pass


class SlotStatus(str, Enum):
    PRODUCED = "PRODUCED"
    MISSED_DUTY = "MISSED_DUTY"


@dataclass(frozen=True)
class RotationSchedule:
    """Pure function of (seed, epoch, zones): anyone can recompute it."""

    seed: str
    epoch: int
    zones: tuple[str, ...]

    def __post_init__(self) -> None:
        if len(set(self.zones)) != len(self.zones):
            raise RotationError("duplicate zone names")
        if len(self.zones) < 2:
            raise RotationError("rotation needs at least two zones")

    def permutation(self) -> tuple[str, ...]:
        """Fisher-Yates over a hash-derived keystream: deterministic,
        unpredictable in advance without the seed."""
        zones = list(self.zones)
        h = hashlib.sha256()
        h.update(self.seed.encode())
        h.update(str(self.epoch).encode())
        for i in range(len(zones) - 1, 0, -1):
            h.update(b"round")
            j = int.from_bytes(h.digest()[:4], "big") % (i + 1)
            zones[i], zones[j] = zones[j], zones[i]
        return tuple(zones)

    def expected_producer(self, round_in_epoch: int) -> str:
        perm = self.permutation()
        return perm[round_in_epoch % len(perm)]


@dataclass
class EpochRecord:
    schedule: RotationSchedule
    healthy: set[str] = field(default_factory=set)
    slots: list[tuple[str, str, SlotStatus]] = field(default_factory=list)

    def __post_init__(self) -> None:
        if not self.healthy:
            self.healthy = set(self.schedule.zones)

    def record(self, round_in_epoch: int, produced_by: str | None) -> SlotStatus:
        if round_in_epoch != len(self.slots):
            raise RotationError("slots must be recorded in order")
        expected = self.schedule.expected_producer(round_in_epoch)
        if produced_by == expected:
            status = SlotStatus.PRODUCED
            actor = produced_by
        elif expected not in self.healthy:
            status = SlotStatus.MISSED_DUTY
            actor = expected
        else:
            raise RotationError(
                f"round {round_in_epoch}: healthy zone {expected} skipped its slot"
            )
        self.slots.append((expected, actor, status))
        return status

    def close(self) -> dict:
        """Every slot accounted for: produced, or missed. Nothing erased."""
        perm = self.schedule.permutation()
        if len(self.slots) != len(perm):
            raise RotationError("epoch closed before every slot was recorded")
        missed = [expected for expected, _, s in self.slots if s is SlotStatus.MISSED_DUTY]
        produced = [expected for expected, _, s in self.slots if s is SlotStatus.PRODUCED]
        return {
            "epoch": self.schedule.epoch,
            "produced": produced,
            "missed": missed,
            "permutation": perm,
        }


def duty_counts(records: list[dict]) -> dict[str, int]:
    """Fairness check across closed epochs: healthy zones converge to equal
    counts; dead zones fall behind visibly."""
    counts: dict[str, int] = {}
    for rec in records:
        for zone in rec["produced"]:
            counts[zone] = counts.get(zone, 0) + 1
        for zone in rec["missed"]:
            counts.setdefault(zone, 0)
    return counts
