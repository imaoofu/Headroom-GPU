# RTX 3070, §24 rung L1 dense build check, 2026-11-08: OUTSIDE ITS WINDOW (floor end 1275 MHz)

**A BUILD CHECK, not §24 session data, and not scored.** Counted in the census like the 2026-11-05 dense build checks, by the same rule. It was the first step of L1's build (dense sweep, then
OCCT, then the Amendment 1 soak). Raymond gave his go in the 3070 PC chat ("yes" to installing the rung store
and starting the builds with L1). **N = 1 card, one sweep.**

**Result: the measured floor end is 1275 MHz.** L1 was aimed at 1155, and its registered acceptance window is
1102.5–1207.5 MHz. So L1 as built is outside its window, and OCCT and the soak were not run on it. Under §24's
re-run rules (item 3), a rung outside its window is rebuilt and passes a new build check.

## Conditions

| field | value |
|---|---|
| card / PC | RTX 3070, `PC-RTX3070`, driver 621.01 |
| store | `docs/section24/rung-specs/VEN_10DE_section24-rungs.cfg` (main PC, `36df5f0`). Installed with Afterburner closed at about 17:30; the installed store hashed `ace4b3551340…49ae42` before and after Afterburner started, so it was not rewritten. Before installing, the live `[Profile1]` body and everything outside `[Profile2]`–`[Profile5]` were byte-identical to the rung store's. |
| curve | Afterburner Profile 2 = L1. `-profile2` at 17:33:12; `read_live_curve.py --compare` MATCH (6 offsets, power limit 100%, memory +0). **Live core boost −135 MHz** (step 1 read −60). |
| power / memory | 220 W limit (default); memory +0 |
| sweep | `tools/frequency-sweep/Invoke-FrequencySweep.ps1`, `gemm --iterations 120 --json` (system Python 3.12). **Descending, 11 explicit targets 1305 → 1005 MHz in 30 MHz steps** (L1's aim ±150, as §24's dense sweeps), settle 8 s, measure 20 s, sample 0.5 s. Same command and timings as the 2026-11-05 P5 build check. |
| run | 17:33:44 → 17:38:12 local (UTC−08:00); baseline 0%, encoder and decoder 0%. 11 of 11 measured, every lock held. Temperature 53.5–56.4 °C. Clocks reset in the tool's `finally`. |
| desktop | every Claude window minimized by script (EnumWindows) before the sweep. ChatGPT, Codex app, Chrome and Outlook not running. Elitech logger stopped (no ambient record). |
| HWiNFO | kit build, 0.5 s, gitignored log `data/HWiNFO-Data/rtx3070-s24-l1-buildcheck-20261108/hwinfo-l1-dense-20261108.csv` |
| after | live curve still P2 after the sweep (MATCH). `-profile1` at 17:38:31, MATCH to P1. Read-back: 210 MHz idle, 220 W. The rung store stays installed; P1 in it is byte-identical to the earlier store's. |

## Result

Voltage joined by benchmark window: `join_hwinfo_voltage.py --join-by time --hwinfo-utc-offset=-08:00`, giving
`…_sweep_voltage.csv`.

| target | achieved | W | n | V median | crossbar |
|---:|---:|---:|---:|---:|---:|
| 1305 | 1305 | 130.6 | 22 | **0.750** | 1260 |
| 1275 | 1275 | 127.5 | 23 | 0.744 | 1245 |
| 1245 | 1245 | 121.7 | 24 | 0.744 | 1245 |
| 1215 | 1215 | 119.6 | 24 | 0.744 | 1230 |
| 1185 | 1185 | 118.0 | 25 | 0.744 | 1125 |
| 1155 | 1155 | 114.2 | 25 | 0.744 | 1110 |
| 1125 | 1125 | 112.4 | 26 | 0.744 | 1080 |
| 1095 | 1095 | 110.9 | 27 | 0.744 | 1050 |
| 1065 | 1065 | 109.2 | 28 | 0.744 | 1020 |
| 1035 | 1035 | 106.7 | 29 | 0.744 | 990 |
| 1005 | 1005 | 105.2 | 30 | 0.744 | 975 |

0.744 V holds through 1275 MHz and 1305 reads 0.750. **Measured floor end: 1275 MHz.** The crossbar steps from
1230 to 1125 MHz between 1215 and 1185. Nothing here explains that.

## Why it missed, from Afterburner's live memory (not the driver's table)

Afterburner's live records already carry the next-record pairing (`--compare` matches live record *i* to stored
record *i*+1). So the clock Afterburner holds at code *i* is live `base[i] + offset[i]`.

| code (mV) | live at 17:33 (applied) | live at 17:38 (after sweep) |
|---:|---|---|
| 712.5 | 1185 − 30 = **1155** | 1215 − 30 = 1185 |
| 718.75 | 1200 − 45 = **1155** | 1230 − 45 = 1185 |
| 725 | 1230 − 75 = **1155** | 1260 − 75 = 1185 |
| 731.25 | 1245 − 90 = **1155** | 1275 − 90 = 1185 |
| 737.5 | 1290 − 105 = 1185 | 1320 − 105 = 1215 |
| **743.75** (floor code) | **1380 − 135 = 1245** | **1410 − 135 = 1275** |
| 750 | 1305 + 0 = 1305 | 1335 + 0 = 1335 |

- **The after-sweep clock at the floor code, 1275, equals the measured floor end.**
- The lower codes (712.5–731.25 mV) were capped at 1155 when applied, as aimed.

**Corrected the same evening (the main PC's reading of these dumps, re-checked here).** The first version of this
README blamed **base drift** at the floor code. The dumps do not support that:
- **Drift is uniform, and matches P1's.** Live base minus the rung store's stored base, over all 127 points:
  - P2 as applied: −15 / 0 / +15 / +30 / +90 at 53 / 54 / 18 / 1 / 1 points;
  - P2 after the sweep: 0 / +15 / +30 / +45 / +60 / +120 at 50 / 26 / 25 / 13 / 12 / 1;
  - P1 reapplied at 17:38: 0 / +15 / +30 / +45 / +60 at 50 / 26 / 27 / 13 / 11.
- **The only outliers are 743.75 mV** (+90 as applied, +120 after) **and, less so, 737.5 mV** (+30, then +60, where
  its neighbours read 0, then +30). Those are the two codes just below 750 mV, the first unedited code.
- **The clocks there rise in steps of no more than 60 MHz.** Same-record clocks, as applied: 731.25 → 1155,
  737.5 → 1185, 743.75 → 1245, 750 → 1305 (steps +30, +60, +60). After the sweep: 1185, 1215, 1275, 1335, the
  same steps 30 MHz higher. The floor end, 1275, is 1335 − 60.
- **Uniform drift alone would have put the floor code at about 1290 + 30 − 135 = 1185,** inside L1's window.
- **The working hypothesis:** a code is held no more than 60 MHz below the code above it.
  - The same exact 60 MHz steps appear in the 3070 Ti's Edit 1 "forced ramp" (§4b Amendment 2) and in this card's
    §23 E1, whose decoded P5 climbs 915, 975, 1035 … above the floor code.
  - **It is a hypothesis from two reads of one curve, not a decoded rule.** It rests on Afterburner's shared
    memory, not the driver's table. N = 1 card.

## What this does and does not say

- L1 as built does not place the floor end in its window. **The cause is in the build, not the rule.** This
  build check is not a §24 result.
- **Every rung's build is affected.** If the step limit holds, a cap more than 60 MHz below the first unedited code
  above it cannot hold at the codes just below that code.
- **For U1 and U2 the risk runs the other way.** If the same limit pulls up the codes below 743.75 mV, U1 would raise
  737.5 → 1410, 731.25 → 1350, 725 → 1290 and 718.75 → 1230 MHz. That is an undervolt below the floor, which nothing
  has measured. That is why U1 and U2 were not applied.
- The rebuild is Raymond's decision with the main PC. No OCCT, no soak and no stability claim. N = 1 card.
