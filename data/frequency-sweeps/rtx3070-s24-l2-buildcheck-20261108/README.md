# RTX 3070, §24 rung L2 dense build check, 2026-11-08: INSIDE ITS WINDOW (floor end 1080 MHz)

**A BUILD CHECK, not §24 session data, and not scored.** It is counted in the census like the 2026-11-05 dense
build checks and the L1 build checks, by the same rule. L2 as built under §24 Amendment 2 (`29a5944`), with
the forced 60 MHz ramp. Raymond approved its idle-check pictures and gave his go in the 3070 PC chat ("Approved, all
three"). **N = 1 card, one sweep.**

**Result: the measured floor end is 1080 MHz.** 0.744 V holds from 900 through 1080 MHz, and the
voltage reads 0.750 at 1110 MHz. L2 is aimed at 1050 MHz, and its registered acceptance window is
997.5–1102.5 MHz, so the floor end is inside the window. OCCT for 10 minutes and the Amendment 1 soak have not run.
OCCT is not installed on this PC.

## Conditions

| field | value |
|---|---|
| card / PC | RTX 3070, `PC-RTX3070`, driver 621.01 |
| store | `docs/section24/rung-specs/VEN_10DE_section24-rungs.cfg`, SHA-256 `34e5281b…51bfc5`, re-hashed before the three sweeps. The A2-3 idle check (`docs/section24/idle-check-20261108/`, `56ed35b`) reported MATCH against both P1 reads. |
| curve | Afterburner Profile 3 = L2. `-profile3` at 19:37:49; `read_live_curve.py --compare` MATCH. Live core boost -240 MHz. |
| power / memory | 220 W limit (default); memory +0 |
| sweep | `tools/frequency-sweep/Invoke-FrequencySweep.ps1`, `gemm --iterations 120 --json` (system Python 3.12). **Descending, 11 explicit targets 1200 → 900 MHz in 30 MHz steps** (aim ±150), settle 8 s, measure 20 s, sample 0.5 s. Same command and timings as the L1 build checks. |
| run | ending 19:42:45 local (UTC−08:00); baseline 0.8%, encoder and decoder 0%. 11 of 11 measured. Temperature 50.7–56.4 °C. Clocks reset in the tool's `finally`. Sweep CSV/JSON `20261108-193802_rtx3070-s24-l2-buildcheck_sweep.*`. |
| order | one of three build checks run back to back by one script: L2, U1, U2, with `-profile1` (MATCH) and the HWiNFO log stopped between each. |
| desktop | three Claude windows minimized by script (EnumWindows) before the sweep. ChatGPT, the Codex app, Chrome and Outlook not running; the Codex sandbox service (no window) was running. Elitech logger stopped, so no ambient record. |
| HWiNFO | kit build, 0.5 s, gitignored log `data/HWiNFO-Data/rtx3070-s24-l2-buildcheck-20261108/hwinfo-l2-dense-20261108.csv` |
| after | live curve still P3 after the sweep (MATCH). `-profile1` at 19:42:53, MATCH to P1. Read-back: 210 MHz idle, 220 W, no application-clock reason. |

## Result

Voltage joined by benchmark window: `join_hwinfo_voltage.py --join-by time --hwinfo-utc-offset=-08:00`, giving
`20261108-193802_rtx3070-s24-l2-buildcheck_sweep_voltage.csv`.

| target | achieved | W | n | V median | crossbar |
|---:|---:|---:|---:|---:|---:|
| 1200 | 1200 | 120.6 | 25 | 0.762 | 1275 |
| 1170 | 1170 | 118.0 | 25 | 0.756 | 1275 |
| 1140 | 1140 | 116.0 | 26 | 0.750 | 1260 |
| 1110 | 1110 | 113.4 | 27 | 0.750 | 1260 |
| 1080 | 1080 | 109.2 | 28 | **0.744** | 1050 |
| 1050 | 1050 | 107.7 | 28 | 0.744 | 990 |
| 1020 | 1020 | 105.6 | 29 | 0.744 | 975 |
| 990 | 990 | 102.6 | 30 | 0.744 | 975 |
| 960 | 960 | 100.1 | 30 | 0.744 | 975 |
| 930 | 930 | 97.9 | 32 | 0.744 | 975 |
| 900 | 900 | 95.5 | 33 | 0.744 | 975 |

**Measured floor end: 1080 MHz.** The crossbar steps from 1050 to 1260 MHz between 1080 and 1110, where the voltage leaves the floor. 

## Afterburner's live memory (not the driver's table)

After the sweep, the live floor code (743.75 mV) read **1080 MHz**. `check_live_rung.py` against the P1 read
taken right after it: MATCH; common drift +0; design 1050 + drift would put it at about 1065.

- The post-sweep live floor code, 1080, equals the measured floor end, as in both L1 build checks.
- Live core boost read -240 MHz, the offset with the largest magnitude in this rung, as at idle.

## What this does and does not say

- L2 as built places the floor end inside its window, on one sweep. This is a build check, not a §24 result.
- **No OCCT, no soak and no stability claim.** Eleven 20-second gemm windows without a failure are not a stability
  test. OCCT is not installed on this PC.
- N = 1 card.
