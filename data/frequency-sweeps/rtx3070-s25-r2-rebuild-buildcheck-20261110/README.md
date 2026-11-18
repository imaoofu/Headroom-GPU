# RTX 3070, §25 rung R2 rebuild re-check, 2026-11-10: floor end 1500 MHz, floor check PASS

**A BUILD CHECK, not §25 session data, and not scored.** The registered rebuild and re-check owed after R2's first
dense build check failed gate 4's floor check (0.738 V at 1380 MHz; `../rtx3070-s25-r2-buildcheck-20261110/`). The
rules for this check were recorded and pushed before it ran (`689c1b7`, in that README). Raymond gave his go in the
3070 PC chat ("go both"). **N = 1 card, one sweep.**

**Result: the floor check passes.** 0.744 V holds at every target from 1320 through 1500 MHz, including 1380, and no
target above 1500 reads 0.744. The measured floor end is 1500 MHz, the same as the first build check and inside R2's
acceptance window (1417.5–1522.5). Under the pre-recorded rule R2 goes on to OCCT and its soak. **The first build
check's failure stands beside this pass; the two are not averaged.** Why 1380 read one code low the first time, and
in §24's U1, is still not established.

## What the rebuild was

The design was not changed. The store was reinstalled with the same bytes
(`docs/section25/rung-specs/VEN_10DE_section25-rungs.cfg`, SHA-256 `4898114b…e7f419`, identical before the copy,
after it and after the restart): Afterburner killed, file copied, restarted with `-profile1` (MATCH). So this is a
second build of the same curve, not a new design.

## Conditions

| field | value |
|---|---|
| card / PC | RTX 3070, `PC-RTX3070`, driver 621.01 |
| curve | Afterburner Profile 3 = R2. `-profile3` at 23:09:25; `read_live_curve.py --compare` MATCH before and after the sweep. |
| power / memory | 220 W limit (default); memory +0 |
| sweep | `Invoke-FrequencySweep.ps1`, `gemm --iterations 120 --json`, **descending, 15 targets 1740 → 1320 MHz in 30 MHz steps**, settle 8 s, measure 20 s, sample 0.5 s. Same command and timings as the first build check. |
| run | 23:09:39–23:14:50 local (UTC−08:00). 15 of 15 measured. Temperature 54.3–59.4 °C. Clocks reset in the tool's `finally`. |
| desktop | Claude window minimized by script; GPU 0%, 210 MHz, 17.0 W before the sweep. ChatGPT, the Codex app, Chrome and Outlook not running; the Codex sandbox service (no window) was running. |
| HWiNFO | kit build, 0.5 s, gitignored log `data/HWiNFO-Data/rtx3070-s25-r2-rebuild-buildcheck-20261110/hwinfo-r2-rebuild-20261110.csv` |
| faults | no `nvlddmkm` System-log event from the start of the script to the end of this sweep |
| after | followed directly by the high-target check (`../rtx3070-s25-r2-hightarget-buildcheck-20261110/`) with R2 still applied; then `-profile1` at 23:16:48, MATCH (`live-curve-P1-reapplied.txt`). Read-back: driver 621.01, 210 MHz, 220 W, no application-clock reason. |

## Result

`20261110-230939_rtx3070-s25-r2-rebuild-buildcheck_sweep_voltage.csv`, joined by benchmark window
(`join_hwinfo_voltage.py --join-by time --hwinfo-utc-offset=-08:00`).

| target | achieved | W | n | V median | crossbar |
|---:|---:|---:|---:|---:|---:|
| 1740 | 1673.4 | 204.4 | 18 | 0.887 | 1575 |
| 1710 | 1664.1 | 204.9 | 17 | 0.881 | 1575 |
| 1680 | 1662.4 | 204.1 | 18 | 0.881 | 1575 |
| 1650 | 1650 | 203.4 | 18 | 0.875 | 1560 |
| 1620 | 1620 | 156.0 | 18 | 0.756 | 1275 |
| 1590 | 1590 | 151.7 | 19 | 0.756 | 1275 |
| 1560 | 1560 | 147.9 | 19 | 0.750 | 1260 |
| 1530 | 1530 | 145.4 | 19 | 0.750 | 1260 |
| 1500 | 1500 | 146.9 | 19 | **0.744** | 1245 |
| 1470 | 1470 | 138.7 | 20 | 0.744 | 1245 |
| 1440 | 1440 | 140.8 | 20 | 0.744 | 1230 |
| 1410 | 1410 | 138.6 | 21 | 0.744 | 1230 |
| 1380 | 1380 | 135.6 | 21 | **0.744** | 1200 |
| 1350 | 1350 | 129.9 | 21 | 0.744 | 1200 |
| 1320 | 1320 | 132.9 | 22 | 0.744 | 1185 |

- The shelf is where the first build check found it: 0.750 V at 1530–1560, 0.756 at 1590–1620, then 0.875 at 1650.
- 1740 and 1710 undershot again (about 1664–1673 MHz at about 205 W); 1680 achieved 1662.4. These are above the shelf
  and do not affect the floor.

## What this does and does not say

- R2, rebuilt with the same bytes, passes the floor check on this sweep and failed it on the first. That is two
  sweeps of one curve, one pass and one fail. It is reported as both, not as "R2 holds its floor".
- **No OCCT, no soak and no stability claim.** No driver fault in these fifteen windows.
- N = 1 card.
