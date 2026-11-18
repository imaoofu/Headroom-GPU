# RTX 3070, stock protocol, 2026-11-03 (REPEAT session)

A second collection of the registered RTX 3070 stock protocol, the same evening, on the same card and
PC, with the same catalog (`newcard-rtx3070.json`, 0 customizations) and the same kit. **N = 1 chip; this
is a repeat of one configuration, not a second card.**

Card, VBIOS, driver, power limits, install history and the reason for the clean driver install are in
`../rtx3070-20261103/README.md` and apply here unchanged. The §1 line read before this run and after
its cleanup is identical to that one.

## Why it exists, and its role

The primary session's ascending dense sweep was left `unchecked` by the desktop-load check at run time
(a fan sensor appeared mid-log; see the primary README). Raymond chose both remedies: a closed-log
re-check in the importer, and this re-collection.

**Fixed before either session was imported or scored:** the primary is `../rtx3070-20261103/`. This
session is scored and reported beside it, never instead of it, and its main use is the same-card repeat
count (how many of the 12 per-workload optima change between two identical stock suites). It becomes
primary only if the closed-log re-check is rejected on review. Neither session is dropped for anything
found after scoring.

## Grade

**Dataset-grade: every check passed as recorded at run time.** All three measured steps were checked
`quiet` by the bench app itself; no re-check was used (`IMPORT.json` has no `recheckedOnClosedLog`).

## The session

- `bench-session-20261103-214916`: PASS, 14/14 steps, started 21:49:16, engine exited 23:23:21.
- Final state verified: clocks reset (210 MHz read back), logging stopped, no surviving processes.
  Power limit 220 W = default before and after.
- HWiNFO was not restarted between the two sessions, so this session's logs began with the second fan's
  columns already present. That is the likeliest reason none grew mid-log here; it was not tested.
- Raw HWiNFO logs: gitignored `data/HWiNFO-Data/rtx3070-20261103-repeat/`, hashes in `IMPORT.json`.
- Time zone UTC−08:00, recorded with each log and used by the voltage join.

## Row checks

All 14 CSVs (dense ascending and descending, 25 points each, 840–1680 MHz; 12 suite workloads, 13
points each, 840–2100 MHz): every row has finite positive power, throughput and achieved clock,
`bench_ok`, and a windowed power figure. No overshoot. Points below target appear only at the top of
the suite grid, where the card sits at its 220 W limit. Every voltage join covers every point, with at
least 16 HWiNFO samples per point. Highest GPU temperature sample 62.6 °C (primary: 63.1 °C).

## Score (`python analysis/score_new_card.py data/frequency-sweeps/rtx3070-20261103-repeat`, exit 0)

| test | result |
|---|---|
| dense ascending | FLAT_FLOOR, floor 0.744 V, floor end 1290 MHz |
| dense descending | **NON_MONOTONIC**, floor 0.738 V, no floor end |
| **11b** direction | **NOT_SCORED** |
| suite optima | copy 945, reduce 840, softmax 1260, layernorm 1260, bgemm32 1260, bgemm64 1365, bgemm128 1155, bgemm256 1365, bgemm1024 1260, attention 1260, conv 1260, gemm 1155 |
| median optimum | 1260 MHz |
| **11a** rule | **UNDECIDABLE** (no descending floor end) |
| **11d** (descriptive) | floor 0.744/0.738 V; borrowing the 3070 Ti's 1500 MHz predicts 1470 MHz, −210 MHz from this median |
| **11f** (6.25 mV grid) | **HOLDS** on 27 odd-count targets; both directions hold |

**Why the descending sweep is NON_MONOTONIC.** The descending point at 1185 MHz reads **0.738 V**, one
6.25 mV code below the 0.744 V that every other point from 840 to 1260 MHz reads, and 1290 MHz reads
0.741 V (probably a window median falling between the two codes; not checked sample by sample).
`classify_floor` takes the single lowest reading as the floor voltage and counts as floor only the points
within 3 mV of it: here just 1185 and 1290 MHz, which are not contiguous and do not start at the lowest
target, so the sweep is NON_MONOTONIC and 11a is UNDECIDABLE. The rise above 1290 MHz (0.750 V at 1335
onward) matches the ascending sweep and both primary sweeps. That is the registered result; it is not
re-classified by hand.

## Against the primary (same card, same configuration, same evening)

**4 of 12 per-workload optima differ** between the two sessions: softmax 1050 → 1260, layernorm 945 →
1260, bgemm64 1260 → 1365, bgemm256 1260 → 1365. All four moved up, by one to three grid steps. Dense
floor voltage and ascending floor end agree exactly (0.744 V, 1290 MHz). This is the same-card repeat
count for this card: quote any changed-workload count on the RTX 3070 only beside it. n = 1 pair.
