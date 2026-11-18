# RTX 3070, §24 rebuilt rung L1 dense build check, 2026-11-08: INSIDE ITS WINDOW (floor end 1185 MHz)

**A BUILD CHECK, not §24 session data, and not scored.** It is counted in the census like the 2026-11-05 dense
build checks and the first L1 build check (`../rtx3070-s24-l1-buildcheck-20261108/`), by the same rule. This is
the build check of L1 as rebuilt under §24 Amendment 2 (`29a5944`), with the forced 60 MHz ramp. Raymond approved
L1's idle-check pictures and gave his go in the 3070 PC chat ("Approved, run it"). **N = 1 card, one sweep.**

**Result: the measured floor end is 1185 MHz.** 0.744 V holds from 1005 through 1185 MHz, and 1215 reads 0.750 V.
L1 is aimed at 1155 MHz, and its registered acceptance window is 1102.5–1207.5 MHz. So the floor end is inside the
window, 30 MHz above the aim. The next steps for L1, OCCT for 10 minutes and the Amendment 1 soak, have not run.
OCCT is not installed on this PC.

## Conditions

| field | value |
|---|---|
| card / PC | RTX 3070, `PC-RTX3070`, driver 621.01 |
| store | `docs/section24/rung-specs/VEN_10DE_section24-rungs.cfg`, SHA-256 `34e5281b…51bfc5`. Installed about 19:05 with Afterburner closed, and the hash was re-read before the sweep. The A2-3 idle check (`docs/section24/idle-check-20261108/`, `94c4271`) reported MATCH against both P1 reads. |
| curve | Afterburner Profile 2 = L1. `-profile2` at 19:17:09; `read_live_curve.py --compare` MATCH (9 offsets, power limit 100%, memory +0). Live core boost −135 MHz. |
| power / memory | 220 W limit (default); memory +0 |
| sweep | `tools/frequency-sweep/Invoke-FrequencySweep.ps1`, `gemm --iterations 120 --json` (system Python 3.12). **Descending, 11 explicit targets 1305 → 1005 MHz in 30 MHz steps**, settle 8 s, measure 20 s, sample 0.5 s. Same command and timings as the first L1 build check. |
| run | 19:17:22 → 19:21:49 local (UTC−08:00). Baseline 0.4%, encoder and decoder 0%. 11 of 11 measured, every lock held. Temperature 51.5–57.1 °C. Clocks reset in the tool's `finally`. |
| desktop | three Claude windows were minimized by script (EnumWindows) before the sweep. ChatGPT, the Codex app, Chrome and Outlook were not running. The Codex sandbox service (a Windows service, no window) was running. The Elitech logger was stopped, so there is no ambient record. |
| HWiNFO | kit build, 0.5 s, gitignored log `data/HWiNFO-Data/rtx3070-s24-l1r-buildcheck-20261108/hwinfo-l1r-dense-20261108.csv` |
| after | the live curve was still P2 after the sweep (MATCH). `-profile1` at 19:21:58, MATCH to P1. Read-back: 210 MHz idle, 220 W, no application-clock reason. The rebuilt store stays installed. |

## Result

Voltage joined by benchmark window: `join_hwinfo_voltage.py --join-by time --hwinfo-utc-offset=-08:00`, giving
`…_sweep_voltage.csv`.

| target | achieved | W | n | V median | crossbar |
|---:|---:|---:|---:|---:|---:|
| 1305 | 1305 | 132.6 | 23 | 0.762 | 1275 |
| 1275 | 1275 | 129.5 | 23 | 0.756 | 1275 |
| 1245 | 1245 | 125.7 | 24 | 0.750 | 1260 |
| 1215 | 1215 | 121.0 | 24 | 0.750 | 1260 |
| 1185 | 1185 | 117.6 | 25 | **0.744** | 1125 |
| 1155 | 1155 | 115.0 | 25 | 0.744 | 1110 |
| 1125 | 1125 | 113.0 | 26 | 0.744 | 1080 |
| 1095 | 1095 | 111.9 | 27 | 0.744 | 1050 |
| 1065 | 1065 | 109.1 | 28 | 0.744 | 1020 |
| 1035 | 1035 | 106.6 | 29 | 0.744 | 990 |
| 1005 | 1005 | 105.1 | 30 | 0.744 | 975 |

**Measured floor end: 1185 MHz.** Above it, the voltage climbs one or two codes per 30 MHz step, along the ramp.
The crossbar steps from 1125 to 1260 MHz between 1185 and 1215, where the voltage leaves the floor. In the first L1
build check the same crossbar step sat between 1185 and 1215 while the voltage was still 0.744 V. Nothing here
explains either.

## Afterburner's live memory (not the driver's table)

| read | floor code (743.75 mV) live clock | `check_live_rung.py` against the P1 read at 19:21:58 |
|---|---|---|
| L1 applied, 19:17:09 (card cool) | 1155 | MISMATCH, 23 codes; common drift −15 |
| L1 after the sweep, 19:21:49 (card warm) | **1185** | MATCH; common drift +0 |

- **The floor code read 1185 MHz after the sweep, which equals the measured floor end.** That is the design's 1155
  plus 30 MHz of drift, the same pattern as the first L1 build check (1275 after the sweep, 1275 measured).
- **The MISMATCH is a cross-sitting comparison, not an A2-3 result.** The checker requires the P1 read to come from
  the same sitting as the rung read, and the only P1 read here came after the sweep. The A2-3 idle check, done to
  that rule, is MATCH.
- Live bases differed from stored bases at 75 points after the sweep, by up to +60 MHz, against 21 points at idle.

## What this does and does not say

- L1 as rebuilt places the floor end inside its window, on one sweep. This is a build check, not a §24 result.
- **No OCCT, no soak and no stability claim.** L1 still needs OCCT for 10 minutes and the Amendment 1 soak, and
  OCCT is not installed on this PC.
- The floor end lands 30 MHz above the aim, and the live floor code moved by the same 30 MHz between idle and after
  the sweep. Whether a warm card always lands at aim + 30 is not tested. N = 1 card.
