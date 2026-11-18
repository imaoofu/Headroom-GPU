# RTX 3070, §25 rung R1 (cliff) dense build check, 2026-11-10: floor end 1470 MHz, floor check PASS, inside its window

**A BUILD CHECK, not §25 session data, and not scored.** R1 as registered in `docs/REGISTERED-PREDICTIONS.md` §25
(`6455257`), built in `docs/section25/rung-specs/` (`499bc91`). Raymond gave his go in the 3070 PC chat ("Go, step
3"). **N = 1 card, one sweep.**

**Result: the measured floor end is 1470 MHz.** 0.744 V holds at every target from 1320 through 1470 MHz. The
voltage reads 0.750 at 1500 and 0.819 at 1530. R1's registered acceptance window is
1417.5–1522.5 MHz, so the floor end is inside it. Gate 4's floor check passes: every target at or below 1470 reads
0.744, within 0.003 V, and no target above it does. OCCT and the 30-minute soak have not run.

## Conditions

| field | value |
|---|---|
| card / PC | RTX 3070, `PC-RTX3070`, driver 621.01 |
| store | `docs/section25/rung-specs/VEN_10DE_section25-rungs.cfg`, SHA-256 `4898114b…e7f419`, re-hashed before the sweeps. The idle check (`docs/section25/idle-check-20261110/`, `22133b9`) reported MATCH against both P1 reads. |
| curve | Afterburner Profile 2 = R1. `-profile2` at 22:24:34; `read_live_curve.py --compare` MATCH. |
| power / memory | 220 W limit (default); memory +0 |
| sweep | `tools/frequency-sweep/Invoke-FrequencySweep.ps1`, `gemm --iterations 120 --json`. **Descending, 11 targets 1620 → 1320 MHz in 30 MHz steps**, settle 8 s, measure 20 s, sample 0.5 s. Same command and timings as §24's build checks. |
| run | 22:24:47–22:28:40 local (UTC−08:00); baseline 0%. 11 of 11 measured, every lock held. Temperature 54.3–59.7 °C. Clocks reset in the tool's `finally`. |
| order | first of four build checks run back to back by one script (R1, R2, R3, R4), with `-profile1` (MATCH) and the HWiNFO log stopped between each. R3 ended in a driver reset and R4 did not run; see `../rtx3070-s25-r3-buildcheck-20261110/`. |
| desktop | Claude window minimized by script before the sweep. ChatGPT, the Codex app, Chrome and Outlook not running; the Codex sandbox service (no window) was running. Elitech logger stopped (22:13), so no ambient record. |
| HWiNFO | kit build, 0.5 s, gitignored log `data/HWiNFO-Data/rtx3070-s25-r1-buildcheck-20261110/hwinfo-r1-dense-20261110.csv` |
| after | live curve still P2 after the sweep (MATCH). `-profile1` at 22:28:48, MATCH to P1. Read-back: 210 MHz idle, 220 W, no application-clock reason. |

## Result

Voltage joined by benchmark window: `join_hwinfo_voltage.py --join-by time --hwinfo-utc-offset=-08:00`, giving
`20261110-222447_rtx3070-s25-r1-buildcheck_sweep_voltage.csv`.

| target | achieved | W | n | V median | crossbar |
|---:|---:|---:|---:|---:|---:|
| 1620 | 1620 | 196.5 | 18 | 0.863 | 1545 |
| 1590 | 1590 | 182.0 | 18 | 0.850 | 1515 |
| 1560 | 1560 | 174.9 | 19 | 0.831 | 1470 |
| 1530 | 1530 | 169.1 | 19 | 0.819 | 1440 |
| 1500 | 1500 | 144.2 | 19 | 0.750 | 1260 |
| 1470 | 1470 | 139.0 | 20 | **0.744** | 1245 |
| 1440 | 1440 | 137.5 | 20 | 0.744 | 1230 |
| 1410 | 1410 | 137.1 | 21 | 0.744 | 1230 |
| 1380 | 1380 | 133.2 | 21 | 0.744 | 1200 |
| 1350 | 1350 | 133.3 | 22 | 0.744 | 1200 |
| 1320 | 1320 | 128.3 | 22 | 0.744 | 1185 |

**Measured floor end: 1470 MHz.** In §24, U1 had this shape and read 0.738 V at 1380 MHz, one code low. R1 read
0.744 at 1380 here.

## Afterburner's live memory (not the driver's table)

After the sweep, the live floor code (743.75 mV) read 1485 MHz. `check_live_rung.py` against the P1 read taken
right after it gives MATCH, with a common drift of +30 MHz; design 1470 plus that drift is about 1500. Not explained.

## What this does and does not say

- R1 as built places the floor end inside its window and passes the floor check, on one sweep. This is a build check,
  not a §25 result.
- **No OCCT, no soak and no stability claim.** Eleven 20-second gemm windows without a failure are not a stability
  test.
- N = 1 card.
