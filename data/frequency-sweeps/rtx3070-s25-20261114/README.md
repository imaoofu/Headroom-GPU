# RTX 3070, §25 edge test, attempt 2 of 3, 2026-11-14: SCOREABLE. Q1 FAIL, Q2 HOLD, Q3 NOT SCOREABLE

<!-- dataset-grade: yes -->

**§25 session data, attempt 2 (`docs/section25/ATTEMPTS.md` line 2).** Scored by `analysis/score_section25.py`, as
registered with Amendment 1, the numbers block (2026-11-11) and Amendment 2 (`c1d3e67`, 2026-11-12, a REPORTED energy
counter that decides nothing), all before this session's data. Raymond gave his go in the 3070 PC chat ("get started
on attempt 2"). **N = 1 card. Every statement below is about this one RTX 3070, and the twelve workloads are repeated
outcomes on it.**

**Attempt 2 is SCOREABLE, so under the registered rule it is the §25 result; no attempt 3 runs.** Every
attempt-level gate passed: stock return (twelve-workload medians 1260 and 1260 MHz, largest median absolute
matched-target throughput change 0.13%, limit 1.5%), every witness and every live-curve check. Both arms passed their
floor checks and acceptance windows.

- **Q1 (primary, the edge test): FAIL.** R2's compute-eight median is 1470 MHz, equal to R1's 1470, not strictly
  above; 3 of 8 R2 compute-bound optima are at or above 1575 MHz, against at least 6 required. As registered for
  this outcome: **the floor end, not the exit slope, places the optimum, and H-edge is refuted on this card.** §24's
  L-rung failure then needs another explanation, which this session does not supply.
- **Q2 (the cliff baseline): HOLD.** On R1, 6 of 8 compute-bound optima lie within 52.5 MHz (0.5 grid positions)
  of R1's measured floor end, 1470 MHz; at least 6 required. It holds at the threshold, not with margin.
- **Q3 (the deeper ladder): NOT SCOREABLE.** R3 and R4 were dropped before the session (2026-11-10), as recorded.
- **Reported beside Q1, decided at registration:** the memory-bound four were predicted NOT to move between R1 and
  R2. Three did not (copy, reduce, layernorm); **softmax moved up one step (1260 → 1365)**, so that side prediction
  is not met on one of four. Of the compute eight, 4 moved up one step between R1 and R2, 4 stayed, none moved down.

## Conditions

| field | value |
|---|---|
| card / PC | RTX 3070, `GPU-RTX3070-UNIT1`, driver 621.01, power limit 220 W (default; gate maximum 264 W) |
| tooling | repository at `e3f95a3` (ATTEMPTS line pushed before launch), kit `F:\headroom-kit` synced by `Update-Kit.ps1` (`KIT-COMMIT.txt`); run list `section25-rtx3070.json`, unchanged from attempt 1 |
| before start | PC booted 11:03; Claude desktop updated to 5.11492, auto-updates left on by Raymond's decision (he was at the desk; a background task kept Claude busy so no idle-triggered update could run); ChatGPT and Codex closed; Afterburner started with `-profile1`, `read_live_curve.py --compare` MATCH to Profile1; store SHA-256 `4898114b…e7f419`; HWiNFO Sensors-only opened before launch (0.5 s); 4% utilization and 210 MHz just before launch; Claude minimized by the launch script |
| session name | the launch script started the launcher at 11:59:59.023 and the launcher stamped `…-115959`, in the same second. The pushed ATTEMPTS line had named `…-120000`, predicting attempt 1's ~1 s stamp delay; corrected there by strike-through after the run. The plan's hash in `IMPORT.json` ties the file to this run |
| session | `bench-session-20261114-115959`, 12:00:01 → 17:08:08 local (UTC−08:00), **PASS, 78 of 78 steps**; desktop-load check quiet on every collect and both dense sweeps (`IMPORT.json`) |
| live curve | every apply check and the revert's check passed (scorer output below). A MATCH identifies the slot Afterburner holds, not what the driver applies |
| after | clocks reset, read-back 210 MHz; power 220 W; live curve MATCH to Profile1; logging stopped and verified; no workload processes left; no nvlddmkm events in the System log since 11:00 |
| room | Elitech RC-5+ (S/N EFI266106890) logging since 11:34:24, read at 17:09 in ElitechLog: 2011 points, 11:34:24–17:09:24, every 10 s, no gaps. Same position as attempt 1 (front IO USB port, near the intake vents), so it reads air at the case intake. `elitech-rc5-ambient-20261114.csv` is distilled from the XLS export, kept unmodified outside the repository as `Headroom 3070 notes\EFI266106890_20261114170951.xls`, SHA-256 `b4fdf7d1b770f326d857b0ca92d9fe379bd445a3e808a825c34724ad6fc3c81f`. Per-window figures below. Descriptive only |

## Witnesses (all PASS; voltage = median of loaded samples, n in brackets; memory 6801 MHz at every one)

| run | slot | witness 1 | witness 2 |
|---|---|---|---|
| preflight | P1 stock | 1290: 0.744 V (36) | 1470: 0.800 V (32) |
| stock-1 | P1 stock | 1290: 0.738 V (36) | 1470: 0.800 V (32) |
| r1-dense / r1 | P2 R1 | 1440: 0.744 / 0.738 V (33) | 1575: 0.844 / 0.844 V (30) |
| r2-dense / r2 | P3 R2 | 1440: 0.744 / 0.744 V (33) | 1575: 0.756 / 0.756 V (30) |
| stock-last | P1 stock | 1290: 0.744 V (36) | 1470: 0.794 V (32) |
| cleanup | P1 stock | 1290: 0.744 V (36) | 1470: 0.800 V (32) |

## Score (`python analysis/score_section25.py data/frequency-sweeps/rtx3070-s25-20261114 --context docs/section25/scorer-context.json`, output verbatim)

The Amendment 2 lines at the end are REPORTED only and decide nothing.

```
Section 25 attempt 2 of 3 is SCOREABLE on driver 621.01; N = 1 card.
The live-curve record preflight/live-curve is REPORTED: slot 1, exit code 0, verdict PASS.
The live-curve record stock-1/live-curve is REPORTED: slot 1, exit code 0, verdict PASS.
The live-curve record r1-dense/live-curve is REPORTED: slot 2, exit code 0, verdict PASS.
The live-curve record r1/live-curve is REPORTED: slot 2, exit code 0, verdict PASS.
The live-curve record r2-dense/live-curve is REPORTED: slot 3, exit code 0, verdict PASS.
The live-curve record r2/live-curve is REPORTED: slot 3, exit code 0, verdict PASS.
The live-curve record stock-last/live-curve is REPORTED: slot 1, exit code 0, verdict PASS.
The live-curve record cleanup/live-curve is REPORTED: slot 1, exit code 0, verdict PASS.
The live-curve record revertLiveCurve is REPORTED: slot 1, exit code 0, verdict RECORDED.
G1 stock return is SCOREABLE: The twelve-workload stock medians are 1260 and 1260 MHz; the largest median absolute matched-target throughput change is 0.126482% (equal medians and at most 1.5% are required). Descriptive compute-eight stock medians are 1260 and 1260 MHz. N = 1 card.
G4 floor R1 is SCOREABLE: R1's dense floor check is PASS against 0.744 V within 0.003 V. N = 1 card.
G5 window R1 is SCOREABLE: R1's measured floor end is 1470 MHz; its inclusive acceptance window is 1417.5-1522.5 MHz. N = 1 card.
G4 floor R2 is SCOREABLE: R2's dense floor check is PASS against 0.744 V within 0.003 V. N = 1 card.
G5 window R2 is SCOREABLE: R2's measured floor end is 1500 MHz; its inclusive acceptance window is 1417.5-1522.5 MHz. N = 1 card.
G2 stock-1 is SCOREABLE: stock-1/witness-1290 passed before its suite; stock-1/witness-1470 passed before its suite. N = 1 card.
G2 r1 is SCOREABLE: r1/witness-1440 passed before its suite; r1/witness-1575 passed before its suite. N = 1 card.
G2 r2 is SCOREABLE: r2/witness-1440 passed before its suite; r2/witness-1575 passed before its suite. N = 1 card.
G2 stock-last is SCOREABLE: stock-last/witness-1290 passed before its suite; stock-last/witness-1470 passed before its suite. N = 1 card.
G3 live-curve preflight is SCOREABLE: preflight/live-curve (slot 1) passed in all 1 record(s). N = 1 card.
G3 live-curve stock-1 is SCOREABLE: stock-1/live-curve (slot 1) passed once before its suite. N = 1 card.
G3 live-curve r1-dense is SCOREABLE: r1-dense/live-curve (slot 2) passed in all 1 record(s). N = 1 card.
G3 live-curve r1 is SCOREABLE: r1/live-curve (slot 2) passed once before its suite. N = 1 card.
G3 live-curve r2-dense is SCOREABLE: r2-dense/live-curve (slot 3) passed in all 1 record(s). N = 1 card.
G3 live-curve r2 is SCOREABLE: r2/live-curve (slot 3) passed once before its suite. N = 1 card.
G3 live-curve stock-last is SCOREABLE: stock-last/live-curve (slot 1) passed once before its suite. N = 1 card.
G3 live-curve cleanup is SCOREABLE: cleanup/live-curve (slot 1) passed in all 1 record(s). N = 1 card.
G3 live-curve revert is SCOREABLE: The revert's check (slot 1) recorded exit code 0; exit 0 for that slot is required. N = 1 card.
Q1 is FAIL: R2's compute-eight median is 1470.0 MHz against R1's 1470.0 MHz; 3 of 8 R2 optima are at or above 1575 MHz. Strictly above and at least 6 are required. N = 1 card.
Q2 is HOLD: R1 has 6 of 8 compute-bound optima within 52.5 MHz (0.5 grid positions) of its measured floor end; at least 6 are required. N = 1 card.
Q3 R3 is NOT SCOREABLE: Blocked by R3 dropped: the card would not hold a deeper floor: two identical driver resets at R3's 1830 MHz first build-check target (0.981 V, where R3's decoded curve equals stock, at the step to full memory as gemm started), dropped 2026-11-10. N = 1 card.
Q3 R4 is NOT SCOREABLE: Blocked by R4 dropped: dropped with R3 under the registered rule (R3 unstable drops R3 and R4); never built-checked. N = 1 card.
Q3 order is NOT SCOREABLE: Blocked by Q3 order needs at least two unblocked arms, including a deeper arm; R3 and R4 were dropped: the card would not hold a deeper floor. N = 1 card.
For stock-1, the compute-eight median is 1260 MHz; target optima are {'copy': 840, 'reduce': 840, 'softmax': 1260, 'layernorm': 1260, 'bgemm32': 1260, 'bgemm64': 1365, 'bgemm128': 1155, 'bgemm256': 1365, 'bgemm1024': 1260, 'attention': 1260, 'conv': 1260, 'gemm': 1155}.
For r1, the compute-eight median is 1470 MHz; target optima are {'copy': 840, 'reduce': 840, 'softmax': 1260, 'layernorm': 1260, 'bgemm32': 1470, 'bgemm64': 1470, 'bgemm128': 1155, 'bgemm256': 1470, 'bgemm1024': 1470, 'attention': 1470, 'conv': 1470, 'gemm': 1365}.
For r2, the compute-eight median is 1470 MHz; target optima are {'copy': 840, 'reduce': 840, 'softmax': 1365, 'layernorm': 1260, 'bgemm32': 1575, 'bgemm64': 1470, 'bgemm128': 1155, 'bgemm256': 1575, 'bgemm1024': 1470, 'attention': 1575, 'conv': 1470, 'gemm': 1470}.
For stock-last, the compute-eight median is 1260 MHz; target optima are {'copy': 840, 'reduce': 840, 'softmax': 1260, 'layernorm': 1050, 'bgemm32': 1260, 'bgemm64': 1260, 'bgemm128': 1155, 'bgemm256': 1365, 'bgemm1024': 1260, 'attention': 1260, 'conv': 1260, 'gemm': 1155}.
The stock-stock changed count is 2 of 12.
R1 to R2 movement is REPORTED as {'compute': {'above': ['bgemm32', 'bgemm256', 'attention', 'gemm'], 'equal': ['bgemm64', 'bgemm128', 'bgemm1024', 'conv'], 'below': []}, 'memory': {'above': ['softmax'], 'equal': ['copy', 'reduce', 'layernorm'], 'below': []}, 'perWorkloadMhz': {'copy': 0, 'reduce': 0, 'softmax': 105, 'layernorm': 0, 'bgemm32': 105, 'bgemm64': 0, 'bgemm128': 0, 'bgemm256': 105, 'bgemm1024': 0, 'attention': 105, 'conv': 0, 'gemm': 105}}; the memory-four no-movement prediction is reported separately from Q1.
For R1, the decoded floor end is 1470 MHz and measured floor end is 1470 MHz.
For R1, above/equal/below opening stock counts are 7/5/0; 7 of 12 changed beside stock-stock 2 of 12.
For R1, regret at the nearest measured-floor grid point is {'gridPointMhz': 1470, 'perWorkloadPct': {'copy': 6.903474799891862, 'reduce': 4.441572198674915, 'softmax': 0.8595281065591931, 'layernorm': 1.8288599225980584, 'bgemm32': 0.0, 'bgemm64': 0.0, 'bgemm128': 2.7823466188155233, 'bgemm256': 0.0, 'bgemm1024': 0.0, 'attention': 0.0, 'conv': 0.0, 'gemm': 0.5438556634550507}, 'meanPct': 1.4466364424995504, 'worstPct': 6.903474799891862, 'worstWorkload': 'copy'}.
For R1, undershot suite rows by workload are {'copy': [{'targetMhz': 1995, 'achievedMhz': 1950.0}, {'targetMhz': 2100, 'achievedMhz': 1948.2}], 'reduce': [{'targetMhz': 1995, 'achievedMhz': 1948.2}, {'targetMhz': 2100, 'achievedMhz': 1948.2}], 'softmax': [{'targetMhz': 1995, 'achievedMhz': 1934.1}, {'targetMhz': 2100, 'achievedMhz': 1934.1}], 'layernorm': [{'targetMhz': 1995, 'achievedMhz': 1934.1}, {'targetMhz': 2100, 'achievedMhz': 1935.0}], 'bgemm32': [{'targetMhz': 1995, 'achievedMhz': 1909.4}, {'targetMhz': 2100, 'achievedMhz': 1909.4}], 'bgemm64': [{'targetMhz': 1890, 'achievedMhz': 1784.1}, {'targetMhz': 1995, 'achievedMhz': 1770.0}, {'targetMhz': 2100, 'achievedMhz': 1770.0}], 'bgemm128': [{'targetMhz': 1890, 'achievedMhz': 1785.9}, {'targetMhz': 1995, 'achievedMhz': 1797.4}, {'targetMhz': 2100, 'achievedMhz': 1781.5}], 'bgemm256': [{'targetMhz': 1680, 'achievedMhz': 1605.0}, {'targetMhz': 1785, 'achievedMhz': 1608.5}, {'targetMhz': 1890, 'achievedMhz': 1616.7}, {'targetMhz': 1995, 'achievedMhz': 1611.7}, {'targetMhz': 2100, 'achievedMhz': 1615.0}], 'bgemm1024': [{'targetMhz': 1785, 'achievedMhz': 1674.7}, {'targetMhz': 1890, 'achievedMhz': 1686.7}, {'targetMhz': 1995, 'achievedMhz': 1670.8}, {'targetMhz': 2100, 'achievedMhz': 1675.0}], 'attention': [{'targetMhz': 1995, 'achievedMhz': 1866.2}, {'targetMhz': 2100, 'achievedMhz': 1867.1}], 'conv': [{'targetMhz': 1785, 'achievedMhz': 1719.7}, {'targetMhz': 1890, 'achievedMhz': 1730.3}, {'targetMhz': 1995, 'achievedMhz': 1725.9}, {'targetMhz': 2100, 'achievedMhz': 1731.6}], 'gemm': [{'targetMhz': 1785, 'achievedMhz': 1651.9}, {'targetMhz': 1890, 'achievedMhz': 1652.8}, {'targetMhz': 1995, 'achievedMhz': 1683.8}, {'targetMhz': 2100, 'achievedMhz': 1661.2}]}; dense undershot rows are [].
For R1, dense target voltages, VID codes and die temperatures are 1620 MHz: 0.863 V, code 138, 59.7 C, 1590 MHz: 0.844 V, code 135, 58.9 C, 1560 MHz: 0.831 V, code 133, 57.8 C, 1530 MHz: 0.819 V, code 131, 57.1 C, 1500 MHz: 0.750 V, code 120, 55.3 C, 1470 MHz: 0.744 V, code 119, 57.2 C, 1440 MHz: 0.744 V, code 119, 55.7 C, 1410 MHz: 0.744 V, code 119, 55.3 C, 1380 MHz: 0.744 V, code 119, 57.7 C, 1350 MHz: 0.744 V, code 119, 55.7 C, 1320 MHz: 0.744 V, code 119, 54.5 C.
For R2, the decoded floor end is 1470 MHz and measured floor end is 1500 MHz.
For R2, above/equal/below opening stock counts are 8/4/0; 8 of 12 changed beside stock-stock 2 of 12.
For R2, regret at the nearest measured-floor grid point is {'gridPointMhz': 1470, 'perWorkloadPct': {'copy': 4.949370786028551, 'reduce': 3.3067179885592712, 'softmax': 0.5454410861985837, 'layernorm': 1.4718647916613592, 'bgemm32': 0.8021625625419304, 'bgemm64': 0.0, 'bgemm128': 2.129993143794351, 'bgemm256': 0.9599782497240028, 'bgemm1024': 0.0, 'attention': 0.5268599300730203, 'conv': 0.0, 'gemm': 0.0}, 'meanPct': 1.2243657115484223, 'worstPct': 4.949370786028551, 'worstWorkload': 'copy'}.
For R2, undershot suite rows by workload are {'copy': [{'targetMhz': 1995, 'achievedMhz': 1936.8}, {'targetMhz': 2100, 'achievedMhz': 1937.6}], 'reduce': [{'targetMhz': 1995, 'achievedMhz': 1940.3}, {'targetMhz': 2100, 'achievedMhz': 1947.4}], 'softmax': [{'targetMhz': 1995, 'achievedMhz': 1936.8}, {'targetMhz': 2100, 'achievedMhz': 1936.8}], 'layernorm': [{'targetMhz': 1995, 'achievedMhz': 1935.9}, {'targetMhz': 2100, 'achievedMhz': 1935.9}], 'bgemm32': [{'targetMhz': 1995, 'achievedMhz': 1908.8}, {'targetMhz': 2100, 'achievedMhz': 1905.0}], 'bgemm64': [{'targetMhz': 1890, 'achievedMhz': 1772.6}, {'targetMhz': 1995, 'achievedMhz': 1780.6}, {'targetMhz': 2100, 'achievedMhz': 1774.4}], 'bgemm128': [{'targetMhz': 1890, 'achievedMhz': 1800.9}, {'targetMhz': 1995, 'achievedMhz': 1784.1}, {'targetMhz': 2100, 'achievedMhz': 1777.9}], 'bgemm256': [{'targetMhz': 1680, 'achievedMhz': 1623.5}, {'targetMhz': 1785, 'achievedMhz': 1618.2}, {'targetMhz': 1890, 'achievedMhz': 1647.4}, {'targetMhz': 1995, 'achievedMhz': 1638.5}, {'targetMhz': 2100, 'achievedMhz': 1641.2}], 'bgemm1024': [{'targetMhz': 1785, 'achievedMhz': 1665.0}, {'targetMhz': 1890, 'achievedMhz': 1680.0}, {'targetMhz': 1995, 'achievedMhz': 1674.7}, {'targetMhz': 2100, 'achievedMhz': 1688.8}], 'attention': [{'targetMhz': 1995, 'achievedMhz': 1866.2}, {'targetMhz': 2100, 'achievedMhz': 1867.9}], 'conv': [{'targetMhz': 1785, 'achievedMhz': 1736.2}, {'targetMhz': 1890, 'achievedMhz': 1726.8}, {'targetMhz': 1995, 'achievedMhz': 1740.0}, {'targetMhz': 2100, 'achievedMhz': 1728.8}], 'gemm': [{'targetMhz': 1785, 'achievedMhz': 1679.1}, {'targetMhz': 1890, 'achievedMhz': 1657.5}, {'targetMhz': 1995, 'achievedMhz': 1659.4}, {'targetMhz': 2100, 'achievedMhz': 1680.9}]}; dense undershot rows are [{'targetMhz': 1740, 'achievedMhz': 1660.3}, {'targetMhz': 1710, 'achievedMhz': 1663.1}].
For R2, dense target voltages, VID codes and die temperatures are 1740 MHz: 0.887 V, code 142, 60.3 C, 1710 MHz: 0.881 V, code 141, 60.1 C, 1680 MHz: 0.881 V, code 141, 59.7 C, 1650 MHz: 0.875 V, code 140, 59.7 C, 1620 MHz: 0.756 V, code 121, 55.9 C, 1590 MHz: 0.756 V, code 121, 57.7 C, 1560 MHz: 0.750 V, code 120, 56.0 C, 1530 MHz: 0.750 V, code 120, 55.6 C, 1500 MHz: 0.744 V, code 119, 57.2 C, 1470 MHz: 0.744 V, code 119, 55.5 C, 1440 MHz: 0.744 V, code 119, 55.1 C, 1410 MHz: 0.744 V, code 119, 57.9 C, 1380 MHz: 0.744 V, code 119, 55.4 C, 1350 MHz: 0.744 V, code 119, 54.5 C, 1320 MHz: 0.744 V, code 119, 57.3 C.
For R3, the decoded floor end is 1680 MHz and measured floor end is None MHz.
R3 is DROPPED: the card would not hold a deeper floor: two identical driver resets at R3's 1830 MHz first build-check target (0.981 V, where R3's decoded curve equals stock, at the step to full memory as gemm started), dropped 2026-11-10; its affected predictions are NOT SCOREABLE, never FAIL.
For R4, the decoded floor end is 1785 MHz and measured floor end is None MHz.
R4 is DROPPED: dropped with R3 under the registered rule (R3 unstable drops R3 and R4); never built-checked; its affected predictions are NOT SCOREABLE, never FAIL.
Section 24 U2 is REPORTED as 1575.0 MHz from section 24 attempt 1, bench-session-20261110-085000.json, U2 median optimum 1575 MHz (score_section24.py, data/frequency-sweeps/rtx3070-s24-20261110/README.md); another session, descriptive only, excluded from Q3.
The first SCOREABLE attempt is the result; a FAIL or arm-level block is never a reason to re-run. Twelve workloads are repeated outcomes on one card. The ledger parser does not enforce prior-attempt history or prove pre-launch registration of drops or context. Build checks are not session scores. Import hashes and recorded witnesses do not prove cleanliness or stability. A live-curve MATCH identifies the slot Afterburner holds, not what the driver applies. N = 1 card.
Amendment 2 REPORTED pass: every value below uses NVML's integrated energy counter (energy_avg_power_w) in place of sampled power (power_avg_w). It decides nothing; the registered figure above alone decides every status. Which figure is right is unknown; neither is a shunt.
REPORTED counter figure: for stock-1, the compute-eight median is 1260 MHz and the twelve-workload median is 1260 MHz; target optima are {'copy': 840, 'reduce': 945, 'softmax': 1260, 'layernorm': 1260, 'bgemm32': 1260, 'bgemm64': 1260, 'bgemm128': 1155, 'bgemm256': 1260, 'bgemm1024': 1260, 'attention': 1260, 'conv': 1260, 'gemm': 1155}.
REPORTED counter figure: for r1, the compute-eight median is 1470 MHz and the twelve-workload median is 1470 MHz; target optima are {'copy': 840, 'reduce': 840, 'softmax': 1470, 'layernorm': 1260, 'bgemm32': 1365, 'bgemm64': 1470, 'bgemm128': 1155, 'bgemm256': 1470, 'bgemm1024': 1470, 'attention': 1470, 'conv': 1470, 'gemm': 1470}.
REPORTED counter figure: for r2, the compute-eight median is 1470 MHz and the twelve-workload median is 1417.5 MHz; target optima are {'copy': 840, 'reduce': 945, 'softmax': 1050, 'layernorm': 1365, 'bgemm32': 1365, 'bgemm64': 1470, 'bgemm128': 1155, 'bgemm256': 1470, 'bgemm1024': 1470, 'attention': 1575, 'conv': 1470, 'gemm': 1470}.
REPORTED counter figure: for stock-last, the compute-eight median is 1260 MHz and the twelve-workload median is 1207.5 MHz; target optima are {'copy': 840, 'reduce': 840, 'softmax': 1050, 'layernorm': 1050, 'bgemm32': 1260, 'bgemm64': 1260, 'bgemm128': 1155, 'bgemm256': 1155, 'bgemm1024': 1260, 'attention': 1260, 'conv': 1260, 'gemm': 1260}.
REPORTED counter figure: the stock-stock changed count is 5 of 12 (registered figure 2 of 12).
REPORTED counter figure: for R1, above/equal/below opening stock counts are 8/3/1; 9 of 12 changed; compute optima within 52.5 MHz of the measured floor end are ['bgemm64', 'bgemm256', 'bgemm1024', 'attention', 'conv', 'gemm'].
REPORTED counter figure: for R1, regret at 1470 MHz is 1.195% mean, worst 5.177% (copy).
REPORTED counter figure: for R2, above/equal/below opening stock counts are 8/3/1; 9 of 12 changed; compute optima within 52.5 MHz of the measured floor end are ['bgemm64', 'bgemm256', 'bgemm1024', 'conv', 'gemm'].
REPORTED counter figure: for R2, regret at 1470 MHz is 1.041% mean, worst 4.223% (copy).
REPORTED agreement for G1: the registered figure's condition is met, the counter figure's is not met; DISAGREE: the result depends on the power estimator.
REPORTED agreement for Q1: the registered figure's condition is not met, the counter figure's is not met; AGREE.
REPORTED agreement for Q2: the registered figure's condition is met, the counter figure's is met; AGREE.
REPORTED agreement for Q3 order: the registered figure's condition is not computable, the counter figure's is not computable; not comparable.
The counter figures above are REPORTED under Amendment 2 and never change a status, verdict or the re-run rule. N = 1 card.
```

## What this does and does not say

- **The result is Q1 FAIL on one card.** R1 (P2, the cliff shape) and R2 (P3, the shelf, which reads 0.750–0.756 V
  up to 1620 MHz in its dense sweep) put the compute-eight median at the same grid point, 1470 MHz. R2's shelf moved
  4 of 8 compute workloads up one step and none down, but not enough to move the median or reach 6 of 8 at 1575.
  That is a directional pattern in repeated outcomes on one card, not a second result.
- **R1's measured floor end is 1470 MHz in this attempt, 1500 MHz in attempt 1** (the dense 1500 MHz target read
  0.750 V, one code above the 0.744 V floor, here; 0.744 V there). Both are inside the registered window. Q2 is
  scored against this attempt's 1470.
- **Stock return this time:** 2 of 12 workloads changed between stock-1 and stock-last (layernorm 1260 → 1050,
  bgemm64 1365 → 1260), against 7 of 12 in attempt 1. Attempt 1's median failure has no identified cause, and this
  attempt passing does not identify one.
- **Amendment 2's counter disagrees on G1 for this attempt** (on the counter, stock-last's twelve-workload median is
  1207.5 against stock-1's 1260). As registered, the counter decides nothing; G1 is SCOREABLE on the registered
  sampled-power figure. On Q1 and Q2 the two figures agree. Which figure is right is unknown; neither is a shunt.
- R2's dense 1710 and 1740 MHz targets undershot (1663.1 and 1660.3 MHz), and the suites' upper targets undershot on
  both arms, as in attempt 1 and as stated before data.
- "No failure observed" for the 5 h 08 min session; nothing here is a stability claim.

## Air at the logger, per window (from the CSV, descriptive only)

| window | samples | range | mean |
|---|---|---|---|
| before launch, 11:34:24–11:59:59 | 154 | 27.7–28.2 °C | 28.00 °C |
| stock-1 collect, 12:14:16–13:21:29 | 403 | 28.3–28.7 °C | 28.49 °C |
| r1-dense, 13:23:36–13:28:18 | 28 | 28.7 °C | 28.70 °C |
| r1 collect, 13:30:25–14:37:40 | 403 | 28.6–28.9 °C | 28.79 °C |
| r2-dense, 14:39:48–14:46:05 | 38 | 28.2–28.5 °C | 28.36 °C |
| r2 collect, 14:48:14–15:55:35 | 405 | 28.1–28.8 °C | 28.51 °C |
| stock-last collect, 15:57:50–17:05:13 | 404 | 28.2–28.3 °C | 28.25 °C |
| whole session, 12:00:01–17:08:08 | 1849 | 28.1–28.9 °C | 28.50 °C |

The logger's resolution is 0.1 °C and it sits at the case intake, not the open room. The two stock suites differ
by 0.24 °C in mean air.

## Files

- `bench-session-20261114-115959.json`, `bench-plan-20261114-115959.json`: the session record and its validated plan.
- `IMPORT.json`: what the importer accepted, with hashes and the desktop-load check per collection.
- `20261114-121449_rtx3070-s25-stock-1/`, `20261114-133059_rtx3070-s25-r1/`, `20261114-144848_rtx3070-s25-r2/`, `20261114-155824_rtx3070-s25-stock-last/`: the four twelve-workload suites, with voltage extracts.
- `bench-session-20261114-115959-rtx3070-s25-{r1,r2}-dense/`: the dense gemm floor sweeps.
- `elitech-rc5-ambient-20261114.csv`: air at the case intake, 10 s, distilled from the logger export.
- Raw HWiNFO logs are kept outside the repository (`data/HWiNFO-Data/rtx3070-s25-20261114/`, gitignored).
