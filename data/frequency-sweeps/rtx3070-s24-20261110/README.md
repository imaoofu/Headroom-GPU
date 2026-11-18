# RTX 3070, §24 floor ladder, attempt 1 of 3, 2026-11-10: U1 floor check FAILED; L1, L2, U2 scored

<!-- dataset-grade: yes -->

**§24 session data, attempt 1 (`docs/section24/ATTEMPTS.md` line 1).** Scored by `analysis/score_section24.py`, as
registered with Amendment 3, the numbers block and clarification C1/C2, all before any session data. Raymond gave his go
in the 3070 PC chat ("Go, launch it"). **N = 1 card. Every verdict below is about this one RTX 3070, and the twelve
workloads are repeated outcomes on it.**

**Whether this attempt is re-run is Raymond's decision, not made here.** U1's dense floor check failed, which by the
registered rule blocks U1's P2–P4 and P1. The other rungs' gates passed and their predictions were scored, with FAILs
among them. The registered re-run rule ("Only a NOT SCOREABLE attempt is re-run. A FAIL is a result"; "The FIRST
scoreable attempt is the result") does not say in so many words how it treats an attempt that is partly scored. That
reading is open and is not settled in this file.

## Conditions

| field | value |
|---|---|
| card / PC | RTX 3070, `GPU-RTX3070-UNIT1`, driver 621.01, power limit 220 W (default) |
| tooling | repository at `bc36031` (ATTEMPTS line pushed before launch), kit `F:\headroom-kit` synced to it by `Update-Kit.ps1` (`KIT-COMMIT.txt`); plan validated, 0 customizations; run list `section24-rtx3070.json` pinned in `analysis/test_bench_app.py` |
| before start | PC restarted 08:23 (Claude's auto-update policy active); Afterburner started with `-profile1`, `read_live_curve.py --compare` MATCH to Profile1; HWiNFO Sensors-only opened from the kit before launch; no ChatGPT/Codex window (Codex's background sandbox service was running, no window); Claude minimized by the launcher at 08:49:50 |
| session | `bench-session-20261110-085000`, launcher 08:50:00.054, 08:50:02 → 16:32:28 local (UTC−08:00), **PASS, 118 of 118 steps**; desktop-load check quiet on every collect and every dense sweep (import log) |
| live curve (Amendment 3) | MATCH on read 1 at all 12 apply checks, and the revert's check exit 0, slot 1. Afterburner was already running at every check (`startedAfterburner: false`), so the start path remains untested live |
| after | clocks reset, read-back 210 MHz; power 220 W; logging stopped and verified; no workload processes left |
| room | **Ambient unmeasured before launch, and for the first 5 h 41 min: the Elitech RC-5+ (S/N EFI266106890) was not started before launch.** Raymond started it mid-run; its first point is **14:31:12**, during the U2 collect (which began 14:12:49). Placed plugged into the front IO USB port of the Jonsbo D32 Pro, very close to the front intake vents, so it reads air at the case intake, not the open room. Interval 10 s, clock UTC−08:00, immediate start. `elitech-rc5-ambient-20261110.csv` is distilled from the logger's XLS export (read in ElitechLog V8.0.6.4 at 18:02 with the logger still logging): 1259 points, 14:31:12–18:00:52, every 10 s, no gaps. The raw export is kept unmodified outside the repository as `Headroom 3070 notes\EFI266106890_20261110180154.xls`, SHA-256 `a4bad4be7ab2a517f5fd86e0e65430c730faf7402d69c260ae657b93d44b0e81` (a zip-format workbook despite its .xls name). Descriptive only; changes no verdict |

## Witnesses (all PASS; voltage = median of loaded samples, n in brackets)

| run | slot | witness 1 | witness 2 |
|---|---|---|---|
| preflight | P1 stock | 1290: 0.744 V (38) | 1470: 0.800 V (32) |
| stock-1 | P1 stock | 1290: 0.744 V (36) | 1470: 0.800 V (32) |
| l1-dense / l1 | P2 L1 | 1200: 0.750 / 0.750 V (39) | 1290: 0.756 / 0.756 V (36) |
| l2-dense / l2 | P3 L2 | 1200: 0.756 / 0.756 V (39) | 1305: 0.769 / 0.769 V (36) |
| u1-dense / u1 | P4 U1 | 1440: 0.744 / 0.738 V (33) | 1575: 0.844 / 0.844 V (30) |
| u2-dense / u2 | P5 U2 | 1440: 0.738 / 0.744 V (32, 33) | 1575: 0.744 / 0.744 V (30) |
| stock-last | P1 stock | 1290: 0.744 V (36) | 1470: 0.794 V (32) |
| cleanup | P1 stock | 1290: 0.744 V (36) | 1470: 0.794 V (32) |

Memory read 6801 MHz at every witness except preflight's 1290 MHz one (7001 MHz, inside its 6700–7100 band).

## Score (`python analysis/score_section24.py data/frequency-sweeps/rtx3070-s24-20261110 --context docs/section24/scorer-context.json`, output verbatim)

```
Section 24 scores the RTX 3070 on driver 621.01, attempt 1 of 3; N = 1 card.
The live-curve record preflight/live-curve is REPORTED: slot 1, exit code 0, verdict PASS. A MATCH identifies the slot Afterburner holds, not what the driver applies.
The live-curve record stock-1/live-curve is REPORTED: slot 1, exit code 0, verdict PASS. A MATCH identifies the slot Afterburner holds, not what the driver applies.
The live-curve record l1-dense/live-curve is REPORTED: slot 2, exit code 0, verdict PASS. A MATCH identifies the slot Afterburner holds, not what the driver applies.
The live-curve record l1/live-curve is REPORTED: slot 2, exit code 0, verdict PASS. A MATCH identifies the slot Afterburner holds, not what the driver applies.
The live-curve record l2-dense/live-curve is REPORTED: slot 3, exit code 0, verdict PASS. A MATCH identifies the slot Afterburner holds, not what the driver applies.
The live-curve record l2/live-curve is REPORTED: slot 3, exit code 0, verdict PASS. A MATCH identifies the slot Afterburner holds, not what the driver applies.
The live-curve record u1-dense/live-curve is REPORTED: slot 4, exit code 0, verdict PASS. A MATCH identifies the slot Afterburner holds, not what the driver applies.
The live-curve record u1/live-curve is REPORTED: slot 4, exit code 0, verdict PASS. A MATCH identifies the slot Afterburner holds, not what the driver applies.
The live-curve record u2-dense/live-curve is REPORTED: slot 5, exit code 0, verdict PASS. A MATCH identifies the slot Afterburner holds, not what the driver applies.
The live-curve record u2/live-curve is REPORTED: slot 5, exit code 0, verdict PASS. A MATCH identifies the slot Afterburner holds, not what the driver applies.
The live-curve record stock-last/live-curve is REPORTED: slot 1, exit code 0, verdict PASS. A MATCH identifies the slot Afterburner holds, not what the driver applies.
The live-curve record cleanup/live-curve is REPORTED: slot 1, exit code 0, verdict PASS. A MATCH identifies the slot Afterburner holds, not what the driver applies.
The live-curve record revertLiveCurve is REPORTED: slot 1, exit code 0, verdict RECORDED. A MATCH identifies the slot Afterburner holds, not what the driver applies.
G1 stock return is SCOREABLE: The stock medians are 1260 and 1260 MHz; the largest workload median absolute matched-target throughput change is 0.121982% (at most 1.5% is required, with equal medians). N = 1 card.
G2 L1 is SCOREABLE: L1's dense floor check is PASS against 0.744 V within 0.003 V. N = 1 card.
G2 L2 is SCOREABLE: L2's dense floor check is PASS against 0.744 V within 0.003 V. N = 1 card.
G2 U1 is NOT SCOREABLE: U1's dense floor check is FLOOR_CHECK_FAILED against 0.744 V within 0.003 V. N = 1 card.
G2 U2 is SCOREABLE: U2's dense floor check is PASS against 0.744 V within 0.003 V. N = 1 card.
G3 L1 is SCOREABLE: L1's measured floor end is 1185 MHz; its inclusive acceptance window is 1102.5-1207.5 MHz. N = 1 card.
G3 L2 is SCOREABLE: L2's measured floor end is 1080 MHz; its inclusive acceptance window is 997.5-1102.5 MHz. N = 1 card.
G3 U1 is SCOREABLE: U1's measured floor end is 1500 MHz; its inclusive acceptance window is 1417.5-1522.5 MHz. N = 1 card.
G3 U2 is SCOREABLE: U2's measured floor end is 1575 MHz; its inclusive acceptance window is 1522.5-1627.5 MHz. N = 1 card.
G4 stock-1 is SCOREABLE: stock-1/witness-1290 passed before its suite; stock-1/witness-1470 passed before its suite. N = 1 card.
G4 l1 is SCOREABLE: l1/witness-1200 passed before its suite; l1/witness-1290 passed before its suite. N = 1 card.
G4 l2 is SCOREABLE: l2/witness-1200 passed before its suite; l2/witness-1305 passed before its suite. N = 1 card.
G4 u1 is SCOREABLE: u1/witness-1440 passed before its suite; u1/witness-1575 passed before its suite. N = 1 card.
G4 u2 is SCOREABLE: u2/witness-1440 passed before its suite; u2/witness-1575 passed before its suite. N = 1 card.
G4 stock-last is SCOREABLE: stock-last/witness-1290 passed before its suite; stock-last/witness-1470 passed before its suite. N = 1 card.
G4 live-curve preflight is SCOREABLE: preflight/live-curve (slot 1) passed in all 1 record(s). N = 1 card.
G4 live-curve stock-1 is SCOREABLE: stock-1/live-curve (slot 1) passed once before its suite. N = 1 card.
G4 live-curve l1-dense is SCOREABLE: l1-dense/live-curve (slot 2) passed in all 1 record(s). N = 1 card.
G4 live-curve l1 is SCOREABLE: l1/live-curve (slot 2) passed once before its suite. N = 1 card.
G4 live-curve l2-dense is SCOREABLE: l2-dense/live-curve (slot 3) passed in all 1 record(s). N = 1 card.
G4 live-curve l2 is SCOREABLE: l2/live-curve (slot 3) passed once before its suite. N = 1 card.
G4 live-curve u1-dense is SCOREABLE: u1-dense/live-curve (slot 4) passed in all 1 record(s). N = 1 card.
G4 live-curve u1 is SCOREABLE: u1/live-curve (slot 4) passed once before its suite. N = 1 card.
G4 live-curve u2-dense is SCOREABLE: u2-dense/live-curve (slot 5) passed in all 1 record(s). N = 1 card.
G4 live-curve u2 is SCOREABLE: u2/live-curve (slot 5) passed once before its suite. N = 1 card.
G4 live-curve stock-last is SCOREABLE: stock-last/live-curve (slot 1) passed once before its suite. N = 1 card.
G4 live-curve cleanup is SCOREABLE: cleanup/live-curve (slot 1) passed in all 1 record(s). N = 1 card.
G4 live-curve revert is SCOREABLE: The revert's check (slot 1) recorded exit code 0; exit 0 for that slot is required. N = 1 card.
P1 is NOT SCOREABLE: Blocked by U1's dense floor check is FLOOR_CHECK_FAILED against 0.744 V within 0.003 V. N = 1 card.
P2 L1 is FAIL: 2 of 8 compute-bound optima are within 52.5 MHz (0.5 grid positions) of the measured floor end; at least 6 are required. N = 1 card.
P3 L1 is HOLD: The median optimum is 1207.5 MHz, 22.5 MHz from the measured floor end; at most 52.5 MHz is required. N = 1 card.
P4 L1 is FAIL: 4 of 12 optima are strictly below opening stock; at least 9 are required. N = 1 card.
P2 L2 is FAIL: 0 of 8 compute-bound optima are within 52.5 MHz (0.5 grid positions) of the measured floor end; at least 6 are required. N = 1 card.
P3 L2 is FAIL: The median optimum is 1207.5 MHz, 127.5 MHz from the measured floor end; at most 52.5 MHz is required. N = 1 card.
P4 L2 is FAIL: 4 of 12 optima are strictly below opening stock; at least 9 are required. N = 1 card.
P2 U1 is NOT SCOREABLE: Blocked by U1's dense floor check is FLOOR_CHECK_FAILED against 0.744 V within 0.003 V. N = 1 card.
P3 U1 is NOT SCOREABLE: Blocked by U1's dense floor check is FLOOR_CHECK_FAILED against 0.744 V within 0.003 V. N = 1 card.
P4 U1 is NOT SCOREABLE: Blocked by U1's dense floor check is FLOOR_CHECK_FAILED against 0.744 V within 0.003 V. N = 1 card.
P2 U2 is HOLD: 7 of 8 compute-bound optima are within 52.5 MHz (0.5 grid positions) of the measured floor end; at least 6 are required. N = 1 card.
P3 U2 is HOLD: The median optimum is 1575 MHz, 0.0 MHz from the measured floor end; at most 52.5 MHz is required. N = 1 card.
P4 U2 is HOLD: 7 of 8 compute-bound optima are strictly above opening stock; at least 6 are required. N = 1 card.
P1-down is REPORTED: its strict order is not observed; this is descriptive only. N = 1 card.
P1-up is REPORTED: its strict order is observed; this is descriptive only. N = 1 card.
For stock-1, the median optimum is 1260 MHz; per-workload target optima are {'copy': 945, 'reduce': 1050, 'softmax': 1260, 'layernorm': 1260, 'bgemm32': 1260, 'bgemm64': 1260, 'bgemm128': 1155, 'bgemm256': 1260, 'bgemm1024': 1260, 'attention': 1260, 'conv': 1260, 'gemm': 1155}.
For l1, the median optimum is 1207.5 MHz; per-workload target optima are {'copy': 840, 'reduce': 840, 'softmax': 1050, 'layernorm': 1050, 'bgemm32': 1260, 'bgemm64': 1260, 'bgemm128': 1155, 'bgemm256': 1260, 'bgemm1024': 1260, 'attention': 1260, 'conv': 1365, 'gemm': 1155}.
For l2, the median optimum is 1207.5 MHz; per-workload target optima are {'copy': 840, 'reduce': 945, 'softmax': 1050, 'layernorm': 1050, 'bgemm32': 1260, 'bgemm64': 1365, 'bgemm128': 1155, 'bgemm256': 1365, 'bgemm1024': 1260, 'attention': 1365, 'conv': 1470, 'gemm': 1155}.
For u1, the median optimum is 1470 MHz; per-workload target optima are {'copy': 840, 'reduce': 840, 'softmax': 1470, 'layernorm': 1155, 'bgemm32': 1470, 'bgemm64': 1470, 'bgemm128': 1155, 'bgemm256': 1470, 'bgemm1024': 1365, 'attention': 1470, 'conv': 1470, 'gemm': 1470}.
For u2, the median optimum is 1575 MHz; per-workload target optima are {'copy': 840, 'reduce': 840, 'softmax': 1260, 'layernorm': 1470, 'bgemm32': 1575, 'bgemm64': 1575, 'bgemm128': 1155, 'bgemm256': 1575, 'bgemm1024': 1575, 'attention': 1575, 'conv': 1575, 'gemm': 1575}.
For stock-last, the median optimum is 1260 MHz; per-workload target optima are {'copy': 945, 'reduce': 945, 'softmax': 1050, 'layernorm': 1260, 'bgemm32': 1260, 'bgemm64': 1260, 'bgemm128': 1155, 'bgemm256': 1260, 'bgemm1024': 1260, 'attention': 1260, 'conv': 1260, 'gemm': 1155}.
For L1, optima above/equal/below opening stock number 1/7/4; the changed count is 5 of 12 beside this session's stock-stock 2 of 12 and the registered stock repeat 4 of 12.
For L1, the decoded floor end is 1155 MHz and the measured floor end is 1185 MHz.
For L1, regret at the grid point nearest the measured floor end is {'gridPointMhz': 1155, 'perWorkloadPct': {'copy': 5.3402234286708765, 'reduce': 4.356909546518395, 'softmax': 1.8676335818532563, 'layernorm': 0.5941746397060799, 'bgemm32': 3.197225538621129, 'bgemm64': 2.2791020331259015, 'bgemm128': 0.0, 'bgemm256': 0.03445949088249911, 'bgemm1024': 0.2986091236531818, 'attention': 0.9602833965457358, 'conv': 2.624001924902153, 'gemm': 0.0}, 'meanPct': 1.796051892039934, 'worstPct': 5.3402234286708765, 'worstWorkload': 'copy'}.
For L1, undershot suite rows by workload (targetMhz and achievedMhz) are {'copy': [{'targetMhz': 1995, 'achievedMhz': 1936.8}, {'targetMhz': 2100, 'achievedMhz': 1950.0}], 'reduce': [{'targetMhz': 1995, 'achievedMhz': 1936.8}, {'targetMhz': 2100, 'achievedMhz': 1938.5}], 'softmax': [{'targetMhz': 1995, 'achievedMhz': 1935.9}, {'targetMhz': 2100, 'achievedMhz': 1935.9}], 'layernorm': [{'targetMhz': 1995, 'achievedMhz': 1934.1}, {'targetMhz': 2100, 'achievedMhz': 1934.1}], 'bgemm32': [{'targetMhz': 1995, 'achievedMhz': 1910.3}, {'targetMhz': 2100, 'achievedMhz': 1910.3}], 'bgemm64': [{'targetMhz': 1890, 'achievedMhz': 1764.7}, {'targetMhz': 1995, 'achievedMhz': 1770.9}, {'targetMhz': 2100, 'achievedMhz': 1774.4}], 'bgemm128': [{'targetMhz': 1890, 'achievedMhz': 1782.4}, {'targetMhz': 1995, 'achievedMhz': 1788.5}, {'targetMhz': 2100, 'achievedMhz': 1797.4}], 'bgemm256': [{'targetMhz': 1680, 'achievedMhz': 1610.3}, {'targetMhz': 1785, 'achievedMhz': 1605.0}, {'targetMhz': 1890, 'achievedMhz': 1597.9}, {'targetMhz': 1995, 'achievedMhz': 1591.8}, {'targetMhz': 2100, 'achievedMhz': 1603.3}], 'bgemm1024': [{'targetMhz': 1785, 'achievedMhz': 1669.4}, {'targetMhz': 1890, 'achievedMhz': 1691.5}, {'targetMhz': 1995, 'achievedMhz': 1662.4}, {'targetMhz': 2100, 'achievedMhz': 1666.8}], 'attention': [{'targetMhz': 1995, 'achievedMhz': 1867.9}, {'targetMhz': 2100, 'achievedMhz': 1879.4}], 'conv': [{'targetMhz': 1785, 'achievedMhz': 1739.1}, {'targetMhz': 1890, 'achievedMhz': 1747.9}, {'targetMhz': 1995, 'achievedMhz': 1722.2}, {'targetMhz': 2100, 'achievedMhz': 1737.4}], 'gemm': [{'targetMhz': 1785, 'achievedMhz': 1650.9}, {'targetMhz': 1890, 'achievedMhz': 1651.9}, {'targetMhz': 1995, 'achievedMhz': 1650.9}, {'targetMhz': 2100, 'achievedMhz': 1657.5}]}; dense gemm undershot rows are [].
For L1, dense target voltages, VID codes and die temperatures are 1305 MHz: 0.756 V, code 121, 54.9 C, 1275 MHz: 0.756 V, code 121, 57.6 C, 1245 MHz: 0.750 V, code 120, 55.0 C, 1215 MHz: 0.750 V, code 120, 53.8 C, 1185 MHz: 0.744 V, code 119, 56.6 C, 1155 MHz: 0.744 V, code 119, 54.6 C, 1125 MHz: 0.744 V, code 119, 54.3 C, 1095 MHz: 0.744 V, code 119, 57.0 C, 1065 MHz: 0.744 V, code 119, 54.1 C, 1035 MHz: 0.744 V, code 119, 53.2 C, 1005 MHz: 0.744 V, code 119, 56.0 C.
For L2, optima above/equal/below opening stock number 4/4/4; the changed count is 8 of 12 beside this session's stock-stock 2 of 12 and the registered stock repeat 4 of 12.
For L2, the decoded floor end is 1050 MHz and the measured floor end is 1080 MHz.
For L2, regret at the grid point nearest the measured floor end is {'gridPointMhz': 1050, 'perWorkloadPct': {'copy': 0.6938982957025996, 'reduce': 2.779066438679756, 'softmax': 0.0, 'layernorm': 0.0, 'bgemm32': 7.35196943923857, 'bgemm64': 4.728309062215807, 'bgemm128': 0.9580389004172574, 'bgemm256': 0.7656674862094537, 'bgemm1024': 3.6180091921029667, 'attention': 3.289737400447401, 'conv': 1.6702675149832258, 'gemm': 0.8429587826494278}, 'meanPct': 2.224826876053872, 'worstPct': 7.35196943923857, 'worstWorkload': 'bgemm32'}.
For L2, undershot suite rows by workload (targetMhz and achievedMhz) are {'copy': [{'targetMhz': 1995, 'achievedMhz': 1935.9}, {'targetMhz': 2100, 'achievedMhz': 1933.2}], 'reduce': [{'targetMhz': 1995, 'achievedMhz': 1933.2}, {'targetMhz': 2100, 'achievedMhz': 1934.1}], 'softmax': [{'targetMhz': 1995, 'achievedMhz': 1934.1}, {'targetMhz': 2100, 'achievedMhz': 1934.1}], 'layernorm': [{'targetMhz': 1995, 'achievedMhz': 1934.1}, {'targetMhz': 2100, 'achievedMhz': 1934.1}], 'bgemm32': [{'targetMhz': 1995, 'achievedMhz': 1909.4}, {'targetMhz': 2100, 'achievedMhz': 1910.3}], 'bgemm64': [{'targetMhz': 1890, 'achievedMhz': 1763.8}, {'targetMhz': 1995, 'achievedMhz': 1777.1}, {'targetMhz': 2100, 'achievedMhz': 1766.5}], 'bgemm128': [{'targetMhz': 1890, 'achievedMhz': 1785.9}, {'targetMhz': 1995, 'achievedMhz': 1787.6}, {'targetMhz': 2100, 'achievedMhz': 1785.0}], 'bgemm256': [{'targetMhz': 1680, 'achievedMhz': 1594.4}, {'targetMhz': 1785, 'achievedMhz': 1610.3}, {'targetMhz': 1890, 'achievedMhz': 1611.2}, {'targetMhz': 1995, 'achievedMhz': 1608.3}, {'targetMhz': 2100, 'achievedMhz': 1604.1}], 'bgemm1024': [{'targetMhz': 1785, 'achievedMhz': 1671.2}, {'targetMhz': 1890, 'achievedMhz': 1687.9}, {'targetMhz': 1995, 'achievedMhz': 1663.2}, {'targetMhz': 2100, 'achievedMhz': 1662.4}], 'attention': [{'targetMhz': 1995, 'achievedMhz': 1869.7}, {'targetMhz': 2100, 'achievedMhz': 1867.1}], 'conv': [{'targetMhz': 1785, 'achievedMhz': 1732.9}, {'targetMhz': 1890, 'achievedMhz': 1715.3}, {'targetMhz': 1995, 'achievedMhz': 1735.3}, {'targetMhz': 2100, 'achievedMhz': 1744.4}], 'gemm': [{'targetMhz': 1785, 'achievedMhz': 1657.5}, {'targetMhz': 1890, 'achievedMhz': 1669.7}, {'targetMhz': 1995, 'achievedMhz': 1646.2}, {'targetMhz': 2100, 'achievedMhz': 1640.3}]}; dense gemm undershot rows are [].
For L2, dense target voltages, VID codes and die temperatures are 1200 MHz: 0.762 V, code 122, 54.1 C, 1170 MHz: 0.756 V, code 121, 56.8 C, 1140 MHz: 0.756 V, code 121, 54.3 C, 1110 MHz: 0.750 V, code 120, 53.6 C, 1080 MHz: 0.744 V, code 119, 56.4 C, 1050 MHz: 0.744 V, code 119, 54.3 C, 1020 MHz: 0.744 V, code 119, 54.4 C, 990 MHz: 0.744 V, code 119, 56.5 C, 960 MHz: 0.744 V, code 119, 53.7 C, 930 MHz: 0.744 V, code 119, 53.5 C, 900 MHz: 0.744 V, code 119, 56.2 C.
For U1, optima above/equal/below opening stock number 8/1/3; the changed count is 11 of 12 beside this session's stock-stock 2 of 12 and the registered stock repeat 4 of 12.
For U1, the decoded floor end is 1470 MHz and the measured floor end is 1500 MHz.
For U1, regret at the grid point nearest the measured floor end is {'gridPointMhz': 1470, 'perWorkloadPct': {'copy': 7.693396439413802, 'reduce': 3.960274653639062, 'softmax': 0.0, 'layernorm': 0.13011435319437714, 'bgemm32': 0.0, 'bgemm64': 0.0, 'bgemm128': 4.181118079283963, 'bgemm256': 0.0, 'bgemm1024': 0.4405263350694355, 'attention': 0.0, 'conv': 0.0, 'gemm': 0.0}, 'meanPct': 1.3671191550500534, 'worstPct': 7.693396439413802, 'worstWorkload': 'copy'}.
For U1, undershot suite rows by workload (targetMhz and achievedMhz) are {'copy': [{'targetMhz': 1995, 'achievedMhz': 1948.2}, {'targetMhz': 2100, 'achievedMhz': 1950.0}], 'reduce': [{'targetMhz': 1995, 'achievedMhz': 1948.2}, {'targetMhz': 2100, 'achievedMhz': 1948.2}], 'softmax': [{'targetMhz': 1995, 'achievedMhz': 1942.9}, {'targetMhz': 2100, 'achievedMhz': 1948.2}], 'layernorm': [{'targetMhz': 1995, 'achievedMhz': 1934.1}, {'targetMhz': 2100, 'achievedMhz': 1934.1}], 'bgemm32': [{'targetMhz': 1995, 'achievedMhz': 1912.1}, {'targetMhz': 2100, 'achievedMhz': 1909.4}], 'bgemm64': [{'targetMhz': 1890, 'achievedMhz': 1755.0}, {'targetMhz': 1995, 'achievedMhz': 1772.6}, {'targetMhz': 2100, 'achievedMhz': 1773.5}], 'bgemm128': [{'targetMhz': 1890, 'achievedMhz': 1798.2}, {'targetMhz': 1995, 'achievedMhz': 1797.4}, {'targetMhz': 2100, 'achievedMhz': 1803.5}], 'bgemm256': [{'targetMhz': 1680, 'achievedMhz': 1605.0}, {'targetMhz': 1785, 'achievedMhz': 1593.5}, {'targetMhz': 1890, 'achievedMhz': 1595.0}, {'targetMhz': 1995, 'achievedMhz': 1625.0}, {'targetMhz': 2100, 'achievedMhz': 1595.3}], 'bgemm1024': [{'targetMhz': 1785, 'achievedMhz': 1663.2}, {'targetMhz': 1890, 'achievedMhz': 1665.0}, {'targetMhz': 1995, 'achievedMhz': 1665.0}, {'targetMhz': 2100, 'achievedMhz': 1677.4}], 'attention': [{'targetMhz': 1995, 'achievedMhz': 1871.5}, {'targetMhz': 2100, 'achievedMhz': 1876.8}], 'conv': [{'targetMhz': 1785, 'achievedMhz': 1739.1}, {'targetMhz': 1890, 'achievedMhz': 1742.8}, {'targetMhz': 1995, 'achievedMhz': 1747.5}, {'targetMhz': 2100, 'achievedMhz': 1740.0}], 'gemm': [{'targetMhz': 1680, 'achievedMhz': 1649.1}, {'targetMhz': 1785, 'achievedMhz': 1665.0}, {'targetMhz': 1890, 'achievedMhz': 1652.8}, {'targetMhz': 1995, 'achievedMhz': 1665.0}, {'targetMhz': 2100, 'achievedMhz': 1654.7}]}; dense gemm undershot rows are [].
For U1, dense target voltages, VID codes and die temperatures are 1620 MHz: 0.863 V, code 138, 59.6 C, 1590 MHz: 0.850 V, code 136, 58.7 C, 1560 MHz: 0.838 V, code 134, 57.4 C, 1530 MHz: 0.819 V, code 131, 57.3 C, 1500 MHz: 0.744 V, code 119, 55.0 C, 1470 MHz: 0.744 V, code 119, 57.6 C, 1440 MHz: 0.744 V, code 119, 55.7 C, 1410 MHz: 0.744 V, code 119, 54.9 C, 1380 MHz: 0.738 V, code 118, 57.6 C, 1350 MHz: 0.744 V, code 119, 55.3 C, 1320 MHz: 0.744 V, code 119, 54.5 C.
For U2, optima above/equal/below opening stock number 8/2/2; the changed count is 10 of 12 beside this session's stock-stock 2 of 12 and the registered stock repeat 4 of 12.
For U2, the decoded floor end is 1575 MHz and the measured floor end is 1575 MHz.
For U2, regret at the grid point nearest the measured floor end is {'gridPointMhz': 1575, 'perWorkloadPct': {'copy': 7.04797217158637, 'reduce': 3.881367371575961, 'softmax': 0.35671710443134774, 'layernorm': 2.5993015602109315, 'bgemm32': 0.0, 'bgemm64': 0.0, 'bgemm128': 2.813356830734004, 'bgemm256': 0.0, 'bgemm1024': 0.0, 'attention': 0.0, 'conv': 0.0, 'gemm': 0.0}, 'meanPct': 1.3915595865448847, 'worstPct': 7.04797217158637, 'worstWorkload': 'copy'}.
For U2, undershot suite rows by workload (targetMhz and achievedMhz) are {'copy': [{'targetMhz': 1995, 'achievedMhz': 1941.2}, {'targetMhz': 2100, 'achievedMhz': 1936.8}], 'reduce': [{'targetMhz': 1995, 'achievedMhz': 1939.4}, {'targetMhz': 2100, 'achievedMhz': 1946.5}], 'softmax': [{'targetMhz': 1995, 'achievedMhz': 1935.9}, {'targetMhz': 2100, 'achievedMhz': 1935.9}], 'layernorm': [{'targetMhz': 1995, 'achievedMhz': 1935.9}, {'targetMhz': 2100, 'achievedMhz': 1935.0}], 'bgemm32': [{'targetMhz': 1995, 'achievedMhz': 1913.8}, {'targetMhz': 2100, 'achievedMhz': 1910.3}], 'bgemm64': [{'targetMhz': 1890, 'achievedMhz': 1769.1}, {'targetMhz': 1995, 'achievedMhz': 1775.3}, {'targetMhz': 2100, 'achievedMhz': 1766.5}], 'bgemm128': [{'targetMhz': 1890, 'achievedMhz': 1794.7}, {'targetMhz': 1995, 'achievedMhz': 1790.3}, {'targetMhz': 2100, 'achievedMhz': 1802.6}], 'bgemm256': [{'targetMhz': 1680, 'achievedMhz': 1624.4}, {'targetMhz': 1785, 'achievedMhz': 1617.4}, {'targetMhz': 1890, 'achievedMhz': 1642.9}, {'targetMhz': 1995, 'achievedMhz': 1628.8}, {'targetMhz': 2100, 'achievedMhz': 1627.9}], 'bgemm1024': [{'targetMhz': 1785, 'achievedMhz': 1675.6}, {'targetMhz': 1890, 'achievedMhz': 1692.5}, {'targetMhz': 1995, 'achievedMhz': 1679.2}, {'targetMhz': 2100, 'achievedMhz': 1682.6}], 'attention': [{'targetMhz': 1995, 'achievedMhz': 1882.9}, {'targetMhz': 2100, 'achievedMhz': 1860.9}], 'conv': [{'targetMhz': 1785, 'achievedMhz': 1747.9}, {'targetMhz': 1890, 'achievedMhz': 1749.4}, {'targetMhz': 1995, 'achievedMhz': 1742.8}, {'targetMhz': 2100, 'achievedMhz': 1744.4}], 'gemm': [{'targetMhz': 1785, 'achievedMhz': 1679.1}, {'targetMhz': 1890, 'achievedMhz': 1669.7}, {'targetMhz': 1995, 'achievedMhz': 1658.4}, {'targetMhz': 2100, 'achievedMhz': 1652.8}]}; dense gemm undershot rows are [{'targetMhz': 1725, 'achievedMhz': 1656.6}, {'targetMhz': 1695, 'achievedMhz': 1661.2}].
For U2, dense target voltages, VID codes and die temperatures are 1725 MHz: 0.881 V, code 141, 60.7 C, 1695 MHz: 0.881 V, code 141, 60.3 C, 1665 MHz: 0.875 V, code 140, 60.0 C, 1635 MHz: 0.869 V, code 139, 59.5 C, 1605 MHz: 0.750 V, code 120, 55.8 C, 1575 MHz: 0.744 V, code 119, 57.5 C, 1545 MHz: 0.744 V, code 119, 55.8 C, 1515 MHz: 0.744 V, code 119, 55.5 C, 1485 MHz: 0.744 V, code 119, 57.2 C, 1455 MHz: 0.744 V, code 119, 55.8 C, 1425 MHz: 0.744 V, code 119, 55.1 C.
Section 23's E1 median is REPORTED as 1207.5 MHz from section 23 attempt 3, bench-session-20261108-100800.json, e1-2 median optimum (docs/section23/ATTEMPTS.md line 3; data/frequency-sweeps/rtx3070-s23-20261108/README.md); it is descriptive and excluded from P1. N = 1 card.
The twelve workloads are repeated outcomes on one card. Import hashes and recorded witness verdicts do not prove a clean run or stability. The A6 parser does not enforce prior-attempt history or prove a pre-launch push.
```

## Power-figure sensitivity (post hoc, descriptive; added 2026-11-14)

§25 Amendment 2 B allows this report for the paper's limits. **It re-scores nothing: the result above stands as
registered, on sampled power (`power_avg_w`).** The second pass swaps in NVML's energy counter (`energy_avg_power_w`)
and calls the registered scorer unchanged. It was run after §25 attempt 1 showed that the two figures can disagree on
a stock-return gate. N = 1 card.

- **All 14 power-dependent statuses are the same on both figures**: the stock-return gate and the thirteen
  predictions.
- **The medians are not the same.** L1 and L2 read 1155 MHz on the counter against 1207.5, and U2 reads 1522.5
  against 1575. Between 2 and 8 of 12 per-workload optima differ in every suite.
- **U2's HOLDs survive on the counter with no margin.** P3 U2 sits exactly at its 52.5 MHz limit, and P2 U2 has
  exactly the 6 of 8 it needs. On sampled power they are 0 MHz and 7 of 8.
- **P2 L1 comes within one workload of holding on the counter**: 5 of 8 near the floor end against 2 of 8 on
  sampled power, with 6 needed. It is FAIL on both.
- L1's P3 HOLD and the other FAILs are not close to their limits on either figure.
- Which figure is right is unknown; neither is a shunt. Equal verdicts in one session do not show the result is
  independent of the power figure in general.

`python analysis/section24_counter_sensitivity.py`, output verbatim:

```
This is a post hoc, descriptive sensitivity report. Section 24's result stands as registered, on sampled power. Which power figure is right is unknown; neither is a shunt. N = 1 card.
For stock-1, the twelve-workload median optimum is 1260 MHz on sampled power and 1260 MHz on the counter; 2 of 12 optima differ: ['copy', 'reduce'].
For l1, the twelve-workload median optimum is 1207.5 MHz on sampled power and 1155 MHz on the counter; 5 of 12 optima differ: ['layernorm', 'bgemm256', 'bgemm1024', 'attention', 'conv'].
For l2, the twelve-workload median optimum is 1207.5 MHz on sampled power and 1155 MHz on the counter; 8 of 12 optima differ: ['copy', 'reduce', 'softmax', 'bgemm128', 'bgemm256', 'attention', 'conv', 'gemm'].
For u1, the twelve-workload median optimum is 1470 MHz on sampled power and 1470 MHz on the counter; 3 of 12 optima differ: ['layernorm', 'bgemm32', 'bgemm1024'].
For u2, the twelve-workload median optimum is 1575 MHz on sampled power and 1522.5 MHz on the counter; 3 of 12 optima differ: ['softmax', 'layernorm', 'bgemm64'].
For stock-last, the twelve-workload median optimum is 1260 MHz on sampled power and 1260 MHz on the counter; 3 of 12 optima differ: ['copy', 'reduce', 'softmax'].
G1 stock return is SCOREABLE on sampled power and SCOREABLE on the counter.
P1 is NOT SCOREABLE on sampled power and NOT SCOREABLE on the counter.
P2 L1 is FAIL on sampled power and FAIL on the counter.
    Sampled power: 2 of 8 compute-bound optima are within 52.5 MHz (0.5 grid positions) of the measured floor end; at least 6 are required.
    Counter:       5 of 8 compute-bound optima are within 52.5 MHz (0.5 grid positions) of the measured floor end; at least 6 are required.
P3 L1 is HOLD on sampled power and HOLD on the counter.
    Sampled power: The median optimum is 1207.5 MHz, 22.5 MHz from the measured floor end; at most 52.5 MHz is required.
    Counter:       The median optimum is 1155 MHz, 30.0 MHz from the measured floor end; at most 52.5 MHz is required.
P4 L1 is FAIL on sampled power and FAIL on the counter.
    Sampled power: 4 of 12 optima are strictly below opening stock; at least 9 are required.
    Counter:       5 of 12 optima are strictly below opening stock; at least 9 are required.
P2 L2 is FAIL on sampled power and FAIL on the counter.
    Sampled power: 0 of 8 compute-bound optima are within 52.5 MHz (0.5 grid positions) of the measured floor end; at least 6 are required.
    Counter:       2 of 8 compute-bound optima are within 52.5 MHz (0.5 grid positions) of the measured floor end; at least 6 are required.
P3 L2 is FAIL on sampled power and FAIL on the counter.
    Sampled power: The median optimum is 1207.5 MHz, 127.5 MHz from the measured floor end; at most 52.5 MHz is required.
    Counter:       The median optimum is 1155 MHz, 75.0 MHz from the measured floor end; at most 52.5 MHz is required.
P4 L2 is FAIL on sampled power and FAIL on the counter.
P2 U1 is NOT SCOREABLE on sampled power and NOT SCOREABLE on the counter.
P3 U1 is NOT SCOREABLE on sampled power and NOT SCOREABLE on the counter.
P4 U1 is NOT SCOREABLE on sampled power and NOT SCOREABLE on the counter.
P2 U2 is HOLD on sampled power and HOLD on the counter.
    Sampled power: 7 of 8 compute-bound optima are within 52.5 MHz (0.5 grid positions) of the measured floor end; at least 6 are required.
    Counter:       6 of 8 compute-bound optima are within 52.5 MHz (0.5 grid positions) of the measured floor end; at least 6 are required.
P3 U2 is HOLD on sampled power and HOLD on the counter.
    Sampled power: The median optimum is 1575 MHz, 0.0 MHz from the measured floor end; at most 52.5 MHz is required.
    Counter:       The median optimum is 1522.5 MHz, 52.5 MHz from the measured floor end; at most 52.5 MHz is required.
P4 U2 is HOLD on sampled power and HOLD on the counter.
For L1, the changed count against opening stock is 5 of 12 on sampled power and 6 of 12 on the counter, beside stock-stock 2 and 1 of 12; mean regret at the floor-end grid point is 1.796% and 0.986%.
For L2, the changed count against opening stock is 8 of 12 on sampled power and 7 of 12 on the counter, beside stock-stock 2 and 1 of 12; mean regret at the floor-end grid point is 2.225% and 1.537%.
For U1, the changed count against opening stock is 11 of 12 on sampled power and 8 of 12 on the counter, beside stock-stock 2 and 1 of 12; mean regret at the floor-end grid point is 1.367% and 1.268%.
For U2, the changed count against opening stock is 10 of 12 on sampled power and 9 of 12 on the counter, beside stock-stock 2 and 1 of 12; mean regret at the floor-end grid point is 1.392% and 1.257%.
14 of 14 power-dependent statuses (the stock-return gate and thirteen predictions) are the same on both figures.
Equal statuses do not show that the result is independent of the power figure in general: this is one session on one card, and the per-workload optima above do differ. N = 1 card.
```

## What this does and does not say

- **The stock return passed** (medians 1260 and 1260 MHz, largest change 0.12%), so the session's predictions are not
  blocked as a whole. 2 of 12 workloads changed between the two stock suites, beside 4 of 12 in the registered repeat.
- **U1's floor check failed on one dense target.** At 1380 MHz, inside U1's measured floor (floor end 1500 MHz), the
  dense sweep read **0.738 V (code 118)**, one VID code below the stock floor 0.744 V and outside the registered
  ±0.003 V. Every other U1 target at or below 1500 read 0.744 V. By the registered rule this blocks U1's P2–P4 and P1.
  The same one-code-low reading appears at U1's and U2's 1440 MHz witnesses (0.738 V), which passed their wider bands.
  Why the card read one code low there is not established.
- **Scored, N = 1 card:** L1: P2 FAIL (2 of 8), P3 HOLD (1207.5 MHz, 22.5 from the floor end), P4 FAIL (4 of 12 below).
  L2: P2 FAIL (0 of 8), P3 FAIL (1207.5, 127.5 from the floor end), P4 FAIL (4 of 12). U2: P2 HOLD (7 of 8), P3 HOLD
  (1575 = floor end), P4 HOLD (7 of 8 above). A FAIL is a result.
- **Descriptive only:** the downward strict order is not observed (L1 and L2 share a median of 1207.5 MHz); the upward
  order is observed (stock 1260, U1 1470, U2 1575 MHz). U1's numbers are reported, not scored.
- **The re-run question is decided: attempt 1 is §24's result, with no re-run.** The clarification of the re-run rule
  was registered 2026-11-10 after this data, on Raymond's approval in the main PC chat. Gates 2 and 3 block only the
  predictions they name, so U1's P2–P4 and P1 are NOT SCOREABLE, and the L1/L2 FAILs and U2 HOLDs are results. Matching
  the registered "what each outcome means" list is left to the write-up.
- **Air at the logger, per window (from the CSV, descriptive only; nothing before 14:31:12):**

  | window | samples | range | mean |
  |---|---|---|---|
  | U2 collect, from the logger's start only, 14:31–15:20 | 293 | 28.2–29.0 °C | 28.71 °C |
  | stock-last collect, 15:22–16:29 | 403 | 29.0–29.6 °C | 29.36 °C |
  | cleanup, 16:29–16:32 | 18 | 29.6–29.7 °C | 29.66 °C |
  | logged part of the session, 14:31–16:32 | 728 | 28.2–29.7 °C | 29.10 °C |

  The stock-1, L1, L2 and U1 windows have no air record, so the two stock suites cannot be compared on air temperature.
