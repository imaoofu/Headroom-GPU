# RTX 3070, §24 rung U1 dense build check, 2026-11-08: INSIDE ITS WINDOW (floor end 1470 MHz)

**A BUILD CHECK, not §24 session data, and not scored.** It is counted in the census like the 2026-11-05 dense
build checks and the L1 build checks, by the same rule. U1 as built under §24 Amendment 2 (`29a5944`), with
the forced 60 MHz ramp. Raymond approved its idle-check pictures and gave his go in the 3070 PC chat ("Approved, all
three"). **N = 1 card, one sweep.**

**Result: the measured floor end is 1470 MHz.** 0.744 V holds from 1320 through 1470 MHz, and the
voltage reads 0.750 at 1500 MHz. U1 is aimed at 1470 MHz, and its registered acceptance window is
1417.5–1522.5 MHz, so the floor end is inside the window. OCCT for 10 minutes and the Amendment 1 soak have not run.
OCCT is not installed on this PC.

## Conditions

| field | value |
|---|---|
| card / PC | RTX 3070, `PC-RTX3070`, driver 621.01 |
| store | `docs/section24/rung-specs/VEN_10DE_section24-rungs.cfg`, SHA-256 `34e5281b…51bfc5`, re-hashed before the three sweeps. The A2-3 idle check (`docs/section24/idle-check-20261108/`, `56ed35b`) reported MATCH against both P1 reads. |
| curve | Afterburner Profile 4 = U1. `-profile4` at 19:43:13; `read_live_curve.py --compare` MATCH. Live core boost +180 MHz. |
| power / memory | 220 W limit (default); memory +0 |
| sweep | `tools/frequency-sweep/Invoke-FrequencySweep.ps1`, `gemm --iterations 120 --json` (system Python 3.12). **Descending, 11 explicit targets 1620 → 1320 MHz in 30 MHz steps** (aim ±150), settle 8 s, measure 20 s, sample 0.5 s. Same command and timings as the L1 build checks. |
| run | ending 19:47:21 local (UTC−08:00); baseline 1.2%, encoder and decoder 0%. 11 of 11 measured. Temperature 54.9–61.9 °C. Clocks reset in the tool's `finally`. Sweep CSV/JSON `20261108-194327_rtx3070-s24-u1-buildcheck_sweep.*`. |
| order | one of three build checks run back to back by one script: L2, U1, U2, with `-profile1` (MATCH) and the HWiNFO log stopped between each. |
| desktop | three Claude windows minimized by script (EnumWindows) before the sweep. ChatGPT, the Codex app, Chrome and Outlook not running; the Codex sandbox service (no window) was running. Elitech logger stopped, so no ambient record. |
| HWiNFO | kit build, 0.5 s, gitignored log `data/HWiNFO-Data/rtx3070-s24-u1-buildcheck-20261108/hwinfo-u1-dense-20261108.csv` |
| after | live curve still P4 after the sweep (MATCH). `-profile1` at 19:47:29, MATCH to P1. Read-back: 210 MHz idle, 220 W, no application-clock reason. |

## Result

Voltage joined by benchmark window: `join_hwinfo_voltage.py --join-by time --hwinfo-utc-offset=-08:00`, giving
`20261108-194327_rtx3070-s24-u1-buildcheck_sweep_voltage.csv`.

| target | achieved | W | n | V median | crossbar |
|---:|---:|---:|---:|---:|---:|
| 1620 | 1620 | 198.0 | 18 | 0.863 | 1545 |
| 1590 | 1590 | 192.8 | 18 | 0.850 | 1515 |
| 1560 | 1560 | 181.2 | 19 | 0.838 | 1485 |
| 1530 | 1530 | 172.9 | 19 | 0.819 | 1440 |
| 1500 | 1500 | 147.7 | 20 | 0.750 | 1260 |
| 1470 | 1470 | 142.3 | 20 | **0.744** | 1245 |
| 1440 | 1440 | 141.0 | 21 | 0.744 | 1230 |
| 1410 | 1410 | 139.1 | 20 | 0.744 | 1230 |
| 1380 | 1380 | 135.9 | 21 | 0.744 | 1200 |
| 1350 | 1350 | 133.0 | 21 | 0.744 | 1200 |
| 1320 | 1320 | 132.2 | 23 | 0.744 | 1185 |

**Measured floor end: 1470 MHz.** The crossbar steps from 1245 to 1260 MHz between 1470 and 1500, and climbs with the voltage above that. Above the floor end the voltage rises fast (0.819 V at 1530, 0.863 V at 1620), and power rises from 142 W at 1470 to 198 W at 1620.

## Afterburner's live memory (not the driver's table)

After the sweep, the live floor code (743.75 mV) read **1485 MHz**. `check_live_rung.py` against the P1 read
taken right after it: MATCH; common drift +30; design 1470 + drift would put it at about 1500.

- **The post-sweep live floor code, 1485, is 15 MHz above the measured floor end (1470).** In L1 and L2 the two were equal. One clock bin, one sweep; not explained.
- Live core boost read +180 MHz, the offset with the largest magnitude in this rung, as at idle.

## What this does and does not say

- U1 as built places the floor end inside its window, on one sweep. This is a build check, not a §24 result.
- **No OCCT, no soak and no stability claim.** Eleven 20-second gemm windows without a failure are not a stability
  test. OCCT is not installed on this PC.
- N = 1 card.
