# RTX 3070, stock protocol, 2026-11-16 (PRIMARY session, driver 621.24)

The generic stock protocol (REGISTERED-PREDICTIONS §11, RTX 3070 amendment), collected again on Raymond's
own RTX 3070 on a newer driver. Collected unattended with the USB kit's Headroom Bench, catalog
`newcard-rtx3070.json`, plan valid with **0 customizations**, kit commit `e77e0ca`. **N = 1 chip, one session.**
It was run on Raymond's go in the 3070 PC chat ("Yes, go", 2026-11-16), to the plan in the mailbox item of
2026-11-14 night (`88a6f0b`).

**Why it exists:** the second RTX 3070 (`../rtx3070-unit2-20261114/`) ran on driver 621.24, and this card's
stock sessions of 2026-11-03 (`../rtx3070-20261103/`, `-repeat`) are on 621.01. This pair puts this card on
the same driver as the second unit. **It is descriptive only: no new prediction was registered for it.**

The same configuration was collected a second time straight afterwards: `../rtx3070-20261116-repeat/`.
**This session is the primary and that one the repeat. That was fixed in the mailbox before either ran.**

## Grade

**Dataset-grade, with the same disclosed exception as 2026-11-03.** The ascending dense sweep's
desktop-load check was `unchecked` when the run made it. It became `quiet` only when re-checked on the closed
log (next section). Every other check passed as recorded at run time.

**Not scoreable under 11a/11b, by the RTX 3070 amendment.** The amendment runs the stock protocol before
Afterburner or any tuning tool is installed. With Afterburner already present, a run is NOT SCOREABLE under
11a/11b. MSI Afterburner has been installed on this PC since the §23–§25 work (it holds the §25 profile store).
So `score_new_card.py`'s verdicts below are reported as descriptive output, not as registered outcomes.
The registered 11a result for this card remains the 2026-11-03 primary.

## The card and the PC

| field | value |
|---|---|
| GPU | NVIDIA GeForce RTX 3070, UUID `GPU-RTX3070-UNIT1` (the same card as 2026-11-03) |
| driver | **621.24**, read off `nvidia-smi` before launch and recorded by the bench in the session JSON |
| power limit | 220 W = default; maximum 264 W. Read before and after each session. |
| HWiNFO | the kit's `HWiNFO64.exe`, Sensors only. Raw logs are in the gitignored `data/HWiNFO-Data/rtx3070-20261116/`, and their SHA-256 values are in `IMPORT.json`. |
| time zone | UTC−08:00, recorded with each log and used by the voltage join |

## How the stock condition was met

The amendment's alternative wording is "every tuning tool reset and closed". It was met as follows, before launch:

1. Afterburner was started on Profile 1, the stock slot. The live curve was read with
   `tools/afterburner/read_live_curve.py` and compared against the stored stock P1: **MATCH**. Every
   per-point offset was 0, the power limit was 100% (the default), and the core and memory boosts were 0.
   The live base clock differed from the stored base at 43 points by at most −15 MHz. That is a property of
   the live read, not an offset. The record was kept outside the repository.
2. **Afterburner was then closed.** Its `StartWithWindows=0` was confirmed, and it was not running at either
   launch (the launcher's process check recorded no tuning tool).
3. NVML P0 graphics offset read 0 MHz. Power limit 220 W = default.
4. The Codex sandbox service was stopped. ChatGPT, Codex, browsers and media players were not running. The
   Claude desktop app was minimized before each launch. Idle before launch: 2% utilization, 210 MHz.

A matching live curve and a closed Afterburner are what this rests on. **This is not the clean-driver state
of 2026-11-03.** A driver update between the two dates may also have changed what the curve store holds;
that was not separately tested. The Elitech air logger was not running, so ambient air is unmeasured.

## The session

- `bench-session-20261116-153133`: **PASS, 14 of 14 steps**, 15:31:35 → 17:08:33.
- Final state verified by the bench: clocks reset (210 MHz read back), logging stopped, no surviving processes,
  no cleanup warnings. After the session `nvidia-smi` read 210 MHz, 220 W, default 220 W.

## The closed-log re-check of the ascending dense sweep

As on 2026-11-03, HWiNFO added `GPU Right Fan [RPM]` and `GPU Right Fan PWM [%]` mid-log when the second
fan started under load, and 1013 later rows were longer than the opening header. At run time the checker read
**4 of 25 windows** and left 21 `unchecked`, with 0 flagged. The session still finished PASS.

Imported with `analysis/import_bench_session.py --recheck-closed-log`. The operator chose this, and
`IMPORT.json` records it beside the run-time verdict. The same checker, re-run on the closed log, read
**25 of 25 windows with 0 flagged**: framerate median 5.45–6.6 fps against the 30 fps limit, and 17–35
samples per window. `python analysis/recheck_archived_import.py data/frequency-sweeps/rtx3070-20261116` on
this PC, 2026-11-16: **ACCEPTED under the current rule, matching the verdict IMPORT.json recorded** (exit 0).
The re-check covers desktop load only, and a quiet verdict does not prove a clean run. The repeat session
passed every check at run time.

## Row checks

All 14 CSVs (206 rows): the dense ascending and descending sweeps (25 points each, 840–1680 MHz) and
12 suite workloads (13 points each, 840–2100 MHz). Every row has finite positive power, throughput and
achieved clock, `bench_ok`, and a windowed power figure. Every dense point held its lock. Points below target
appear only at the top of the suite grid (35 rows, from 1680 MHz up on `bgemm256`), where the card sits at its
220 W limit. Every voltage join has at least 17 HWiNFO samples per point. The highest per-point maximum
temperature is 62.3 °C.

## Score (`python analysis/score_new_card.py data/frequency-sweeps/rtx3070-20261116`, exit 0)

Descriptive (see Grade). Verbatim figures:

| test | result |
|---|---|
| dense ascending | FLAT_FLOOR, floor **0.744 V**, floor end **1290 MHz** |
| dense descending | FLAT_FLOOR, floor 0.744 V, floor end 1290 MHz |
| 11b direction | AGREE |
| suite optima | copy 840, reduce 840, softmax 945, layernorm 1155, bgemm32 1260, bgemm64 1260, bgemm128 1155, bgemm256 1260, bgemm1024 1260, attention 1260, conv 1260, gemm 1155 |
| median optimum | **1207.5 MHz** (suite grid spacing 105 MHz) |
| 11a rule | FAIL_BELOW: window 1237.5–1342.5 MHz; the median is −0.79 grid steps from F = 1290 |
| regret at the grid point nearest F | mean 1.183%, worst 5.291% (`copy`) |
| 11d | floor 0.744 V against the 3070 Ti's 0.812/0.819 V; borrowing 1500 MHz predicts 1470, −262.5 MHz from this median |
| 11f (6.25 mV grid) | HOLDS on 24 odd-count targets; both directions hold |

## 11e against the second unit (`--pair data/frequency-sweeps/rtx3070-unit2-20261114`, exit 0)

**Not computed**: the scorer's words are "a floor end was not located on both units". Both of the second unit's
dense sweeps are NON_MONOTONIC (floor 0.713 V), so it has no floor end. Both units' median suite optima are
1207.5 MHz. That is a coincidence of two medians on one grid, n = 2 units, not a comparison 11e makes.

## Against 2026-11-03 (same card, two dates)

| comparison | per-workload optima that differ |
|---|---|
| 11-16 primary vs 11-16 repeat (same day) | **5 of 12** |
| 11-03 primary vs 11-03 repeat (same day) | 4 of 12 |
| 11-16 primary vs 11-03 primary | 3 of 12 (copy 945 → 840, softmax 1050 → 945, layernorm 945 → 1155) |
| 11-16 primary vs 11-03 repeat | 5 of 12 |
| 11-16 repeat vs 11-03 primary / repeat | 5 / 6 of 12 |

The dense floor voltage (0.744 V) and the ascending floor end (1290 MHz) are the same in all four sessions;
the 11-03 repeat's descending sweep had none. The median suite optimum is 1207.5 MHz in the 11-03 primary and
in both 11-16 sessions, and 1260 MHz in the 11-03 repeat. **Across the two dates, 3 to 6 of 12 workloads
differ. Within one day, 4 and 5 differ.** The cross-date counts are not larger than the same-day repeat
counts.

**Do not attribute any difference between the dates to the driver.** One card, two dates. Besides the driver
(621.01 → 621.24), the 11-03 sessions followed a clean driver install with Afterburner absent. These sessions
ran with Afterburner installed and its store changed in between (the §24 and §25 profiles). Ambient was not
measured on either date.

n = 1 card; the twelve workloads are repeated outcomes on it.
