# RTX 3070, §24 rung U2 dense build check, 2026-11-08: INSIDE ITS WINDOW (floor end 1575 MHz)

**A BUILD CHECK, not §24 session data, and not scored.** It is counted in the census like the 2026-11-05 dense
build checks and the L1 build checks, by the same rule. U2 as built under §24 Amendment 2 (`29a5944`), with
the forced 60 MHz ramp. Raymond approved its idle-check pictures and gave his go in the 3070 PC chat ("Approved, all
three"). **N = 1 card, one sweep.**

**Result: the measured floor end is 1575 MHz.** 0.744 V holds from 1425 through 1575 MHz, and the
voltage reads 0.750 at 1605 MHz. U2 is aimed at 1575 MHz, and its registered acceptance window is
1522.5–1627.5 MHz, so the floor end is inside the window. OCCT for 10 minutes and the Amendment 1 soak have not run.
OCCT is not installed on this PC.

## Conditions

| field | value |
|---|---|
| card / PC | RTX 3070, `PC-RTX3070`, driver 621.01 |
| store | `docs/section24/rung-specs/VEN_10DE_section24-rungs.cfg`, SHA-256 `34e5281b…51bfc5`, re-hashed before the three sweeps. The A2-3 idle check (`docs/section24/idle-check-20261108/`, `56ed35b`) reported MATCH against both P1 reads. |
| curve | Afterburner Profile 5 = U2. `-profile5` at 19:47:50; `read_live_curve.py --compare` MATCH. Live core boost +285 MHz. |
| power / memory | 220 W limit (default); memory +0 |
| sweep | `tools/frequency-sweep/Invoke-FrequencySweep.ps1`, `gemm --iterations 120 --json` (system Python 3.12). **Descending, 11 explicit targets 1725 → 1425 MHz in 30 MHz steps** (aim ±150), settle 8 s, measure 20 s, sample 0.5 s. Same command and timings as the L1 build checks. |
| run | ending 19:51:51 local (UTC−08:00); baseline 0.8%, encoder and decoder 0%. 11 of 11 measured. Temperature 55.7–61.4 °C. Clocks reset in the tool's `finally`. Sweep CSV/JSON `20261108-194803_rtx3070-s24-u2-buildcheck_sweep.*`. |
| order | one of three build checks run back to back by one script: L2, U1, U2, with `-profile1` (MATCH) and the HWiNFO log stopped between each. |
| desktop | three Claude windows minimized by script (EnumWindows) before the sweep. ChatGPT, the Codex app, Chrome and Outlook not running; the Codex sandbox service (no window) was running. Elitech logger stopped, so no ambient record. |
| HWiNFO | kit build, 0.5 s, gitignored log `data/HWiNFO-Data/rtx3070-s24-u2-buildcheck-20261108/hwinfo-u2-dense-20261108.csv` |
| after | live curve still P5 after the sweep (MATCH). `-profile1` at 19:51:59, MATCH to P1. Read-back: 210 MHz idle, 220 W, no application-clock reason. |

## Result

Voltage joined by benchmark window: `join_hwinfo_voltage.py --join-by time --hwinfo-utc-offset=-08:00`, giving
`20261108-194803_rtx3070-s24-u2-buildcheck_sweep_voltage.csv`.

| target | achieved | W | n | V median | crossbar |
|---:|---:|---:|---:|---:|---:|
| 1725 | 1661.2 | 211.0 | 18 | 0.878 | 1575 |
| 1695 | 1653.8 | 210.7 | 17 | 0.875 | 1560 |
| 1665 | 1656.6 | 209.6 | 18 | 0.878 | 1560 |
| 1635 | 1635 | 203.6 | 18 | 0.863 | 1545 |
| 1605 | 1605 | 159.4 | 18 | 0.750 | 1260 |
| 1575 | 1575 | 152.6 | 19 | **0.744** | 1245 |
| 1545 | 1545 | 150.0 | 19 | 0.744 | 1230 |
| 1515 | 1515 | 146.2 | 19 | 0.744 | 1230 |
| 1485 | 1485 | 142.7 | 20 | 0.744 | 1200 |
| 1455 | 1455 | 142.5 | 20 | 0.744 | 1200 |
| 1425 | 1425 | 140.0 | 21 | 0.744 | 1185 |

**Measured floor end: 1575 MHz.** The crossbar steps from 1245 to 1260 MHz between 1575 and 1605, and climbs with the voltage above that. **The top three targets did not all hold:** 1725 achieved 1661.2 MHz and 1695 achieved 1653.8 (UNDERSHOT, at 210.7–211.0 W against the 220 W limit); 1665 achieved 1656.6, which the tool still counted as held. Which limit acted was not read. These points are 60–150 MHz above the floor end and do not affect it.

## Afterburner's live memory (not the driver's table)

After the sweep, the live floor code (743.75 mV) read **1590 MHz**. `check_live_rung.py` against the P1 read
taken right after it: MATCH; common drift +0; design 1575 + drift would put it at about 1605.

- **The post-sweep live floor code, 1590, is 15 MHz above the measured floor end (1575)**, as for U1. In L1 and L2 the two were equal. One clock bin, one sweep; not explained.
- Live core boost read +285 MHz, the offset with the largest magnitude in this rung, as at idle.

## What this does and does not say

- U2 as built places the floor end inside its window, on one sweep. This is a build check, not a §24 result.
- **No OCCT, no soak and no stability claim.** Eleven 20-second gemm windows without a failure are not a stability
  test. OCCT is not installed on this PC.
- N = 1 card.
