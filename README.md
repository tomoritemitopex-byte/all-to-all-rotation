# all-to-all-rotation

Rung 8 of the QCCD-native chain.

In a QCCD ion trap, connectivity is physical: ions are shuttled between
zones, so **every zone can reach every zone**. That kills the oldest excuse
in distributed systems — "I couldn't reach it in time." No zone is far from
duty. So duty must actually rotate.

## The rule

1. **One epoch, one permutation.** Each epoch of `n` rounds assigns
   producing duty to the `n` zones in a deterministic permutation, seeded
   by an unpredictable value (the beacon — rung 1's shape). Within an
   epoch, no zone produces twice and no zone is skipped while healthy.
2. **Deterministic, not discretionary.** Given the seed and the epoch, the
   schedule is computable by anyone. A producer cannot trade duty, and a
   verifier can recompute who *should* have produced.
3. **Dead zones are skipped loudly.** A zone that misses its slot is
   recorded as `MISSED_DUTY` in the epoch record. Duty moves to the next
   healthy zone in the permutation, but the miss is never erased — an
   epoch's record must always account for all `n` slots: produced, or
   missed.
4. **Fairness is checkable.** Over full epochs, healthy zones' duty counts
   converge exactly. Any drift means someone edited the schedule.

## What it is not

- Not stake-weighted. The machine's zones are peers; the trap carries
  every ion to every zone at the same physics price.
- Not gossip-latency-based. All-to-all connectivity is a property of the
  hardware, not of the network graph someone drew.

## Five Machines scoreboard

| # | Machine | Status |
|---|---------|--------|
| 1 | Polyglot Router | N/A — stdlib Python only |
| 2 | Elm | N/A — no UI surface in this rung |
| 3 | Bend/Dafny/property tests | ✅ property tests: permutation property, determinism, miss accounting, fairness convergence |
| 4 | TLA+ | N/A — schedule is a pure function; the TLA+ home is qbeacon's spec |
| 5 | Playwright + SOL gate | N/A — no browser surface |

## Demo

```
python -m all_to_all_rotation
```

Walks two epochs, kills a zone mid-epoch, and shows the miss recorded and
the fairness count still converging.

## Status

**Pre-hardware.** Zone health is declared by the operator layer; when rung
1 feeds real beacons, the permutation seed inherits them unchanged.
