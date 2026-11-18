# RTX 3070, §25 edge test, attempt 1 of 3, 2026-11-12: NOT SCOREABLE (stock-return gate failed on the median)

<!-- dataset-grade: yes -->

**§25 session data, attempt 1 (`docs/section25/ATTEMPTS.md` line 1).** Scored by `analysis/score_section25.py`, as
registered with Amendment 1 and the numbers block (2026-11-11), all before any session data. Raymond gave his go in the
3070 PC chat ("can we get started now?"). **N = 1 card. Every statement below is about this one RTX 3070, and the
twelve workloads are repeated outcomes on it.**

**Attempt 1 is NOT SCOREABLE as a whole.** Attempt-level gate 1 (stock return) requires the two stock suites to share
a twelve-workload median optimum. They did not: **1207.5 MHz (stock-1) against 1260 MHz (stock-last)**. The throughput
half of the gate was met (largest workload median absolute matched-target change 0.29%, limit 1.5%). Q1 and Q2 are
therefore NOT SCOREABLE for this attempt, and Q3 was already NOT SCOREABLE (R3 and R4 dropped). **No verdict exists
for any §25 prediction from this attempt.** Under the registered re-run rule an attempt-level NOT SCOREABLE may be
re-run as a whole session, with the cause addressed first, at most three attempts; **whether attempt 2 runs is
Raymond's decision**, not made here.

## Conditions

| field | value |
|---|---|
| card / PC | RTX 3070, `GPU-RTX3070-UNIT1`, driver 621.01, power limit 220 W (default; gate maximum 264 W) |
| tooling | repository at `650020e` (ATTEMPTS line pushed before launch), kit `F:\headroom-kit` synced to it by `Update-Kit.ps1` (`KIT-COMMIT.txt`); run list `section25-rtx3070.json`, pinned in `analysis/test_bench_app.py` |
| before start | PC restarted 15:52; ChatGPT and Codex closed; Afterburner started with `-profile1`, `read_live_curve.py --compare` MATCH to Profile1; store SHA-256 `4898114b…e7f419` re-hashed; HWiNFO Sensors-only opened before launch (0.5 s interval); 2% utilization and 210 MHz just before launch; Claude minimized by the launch script |
| session name | the launch script started the launcher at 16:15:00.012; the launcher stamps the session name after validating the plan, so the name is `…-161501`, one second later than the `…-161500` named in the pushed ATTEMPTS line (corrected there by strike-through) |
| session | `bench-session-20261112-161501`, 16:15:03 → 21:23:13 local (UTC−08:00), **PASS, 78 of 78 steps**; desktop-load check quiet on every collect and both dense sweeps (`IMPORT.json`) |
| live curve | every apply check and the revert's check passed (scorer output below). A MATCH identifies the slot Afterburner holds, not what the driver applies |
| after | clocks reset, read-back 210 MHz; power 220 W; logging stopped and verified; no workload processes left; no nvlddmkm events in the System log since 15:50 |
| room | ~~**Ambient unmeasured: the Elitech logger was not started.** The two stock suites cannot be compared on air temperature~~ **Corrected 2026-11-12 21:45: ambient WAS measured.** The Elitech RC-5+ (S/N EFI266106890) held a trip that began at **15:55:43**, before launch (who or what started it was not recorded), and was still logging when read at 21:40 in ElitechLog: 2067 points, 15:55:43–21:40:03, every 10 s, no gaps. Position as on 2026-11-10 (front IO USB port, near the intake vents), so it reads air at the case intake. `elitech-rc5-ambient-20261112.csv` is distilled from the XLS export, kept unmodified outside the repository as `Headroom 3070 notes\EFI266106890_20261112214035.xls`, SHA-256 `8e2cdda3b06abb8e8cae4559dee0d6db33bd4b8de0b493778a015cd2a9ea990b`. Per-window figures below. Descriptive only; changes no verdict |

## Witnesses (all PASS; voltage = median of loaded samples, n in brackets; memory 6801 MHz at every one)

| run | slot | witness 1 | witness 2 |
|---|---|---|---|
| preflight | P1 stock | 1290: 0.744 V (35) | 1470: 0.800 V (32) |
| stock-1 | P1 stock | 1290: 0.744 V (36) | 1470: 0.800 V (32) |
| r1-dense / r1 | P2 R1 | 1440: 0.744 / 0.738 V (33) | 1575: 0.838 / 0.844 V (30) |
| r2-dense / r2 | P3 R2 | 1440: 0.744 / 0.738 V (33) | 1575: 0.756 / 0.756 V (30) |
| stock-last | P1 stock | 1290: 0.744 V (36) | 1470: 0.800 V (32) |
| cleanup | P1 stock | 1290: 0.744 V (36) | 1470: 0.794 V (32) |

## Score (`python analysis/score_section25.py data/frequency-sweeps/rtx3070-s25-20261112 --context docs/section25/scorer-context.json`, output verbatim)

```
Section 25 attempt 1 of 3 is NOT SCOREABLE on driver 621.01; N = 1 card.
The live-curve record preflight/live-curve is REPORTED: slot 1, exit code 0, verdict PASS.
The live-curve record stock-1/live-curve is REPORTED: slot 1, exit code 0, verdict PASS.
The live-curve record r1-dense/live-curve is REPORTED: slot 2, exit code 0, verdict PASS.
The live-curve record r1/live-curve is REPORTED: slot 2, exit code 0, verdict PASS.
The live-curve record r2-dense/live-curve is REPORTED: slot 3, exit code 0, verdict PASS.
The live-curve record r2/live-curve is REPORTED: slot 3, exit code 0, verdict PASS.
The live-curve record stock-last/live-curve is REPORTED: slot 1, exit code 0, verdict PASS.
The live-curve record cleanup/live-curve is REPORTED: slot 1, exit code 0, verdict PASS.
The live-curve record revertLiveCurve is REPORTED: slot 1, exit code 0, verdict RECORDED.
G1 stock return is NOT SCOREABLE: The twelve-workload stock medians are 1207.5 and 1260 MHz; the largest median absolute matched-target throughput change is 0.294663% (equal medians and at most 1.5% are required). Descriptive compute-eight stock medians are 1260 and 1260 MHz. N = 1 card.
G4 floor R1 is SCOREABLE: R1's dense floor check is PASS under Amendment 1 C: one target, 1380 MHz, read 0.738 V, one code low, inside the floor; every other target up to 1500 MHz read 0.744 V within 0.003 V. N = 1 card.
G5 window R1 is SCOREABLE: R1's measured floor end is 1500 MHz; its inclusive acceptance window is 1417.5-1522.5 MHz. N = 1 card.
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
Q1 is NOT SCOREABLE: Blocked by the stock-return gate failed. N = 1 card.
Q2 is NOT SCOREABLE: Blocked by the stock-return gate failed. N = 1 card.
Q3 R3 is NOT SCOREABLE: Blocked by the stock-return gate failed; R3 dropped: the card would not hold a deeper floor: two identical driver resets at R3's 1830 MHz first build-check target (0.981 V, where R3's decoded curve equals stock, at the step to full memory as gemm started), dropped 2026-11-10. N = 1 card.
Q3 R4 is NOT SCOREABLE: Blocked by the stock-return gate failed; R4 dropped: dropped with R3 under the registered rule (R3 unstable drops R3 and R4); never built-checked. N = 1 card.
Q3 order is NOT SCOREABLE: Blocked by the stock-return gate failed; Q3 order needs at least two unblocked arms, including a deeper arm; R3 and R4 were dropped: the card would not hold a deeper floor. N = 1 card.
For stock-1, the compute-eight median is 1260 MHz; target optima are {'copy': 840, 'reduce': 840, 'softmax': 1260, 'layernorm': 1155, 'bgemm32': 1260, 'bgemm64': 1365, 'bgemm128': 1155, 'bgemm256': 1260, 'bgemm1024': 1365, 'attention': 1260, 'conv': 1155, 'gemm': 1155}.
For r1, the compute-eight median is 1470 MHz; target optima are {'copy': 840, 'reduce': 945, 'softmax': 1365, 'layernorm': 1260, 'bgemm32': 1470, 'bgemm64': 1470, 'bgemm128': 1155, 'bgemm256': 1470, 'bgemm1024': 1470, 'attention': 1470, 'conv': 1470, 'gemm': 1470}.
For r2, the compute-eight median is 1470 MHz; target optima are {'copy': 840, 'reduce': 840, 'softmax': 1470, 'layernorm': 1365, 'bgemm32': 1575, 'bgemm64': 1470, 'bgemm128': 1155, 'bgemm256': 1470, 'bgemm1024': 1470, 'attention': 1470, 'conv': 1575, 'gemm': 1470}.
For stock-last, the compute-eight median is 1260 MHz; target optima are {'copy': 840, 'reduce': 945, 'softmax': 1155, 'layernorm': 1260, 'bgemm32': 1260, 'bgemm64': 1260, 'bgemm128': 1155, 'bgemm256': 1260, 'bgemm1024': 1260, 'attention': 1260, 'conv': 1260, 'gemm': 1260}.
The stock-stock changed count is 7 of 12.
R1 to R2 movement is REPORTED as {'compute': {'above': ['bgemm32', 'conv'], 'equal': ['bgemm64', 'bgemm128', 'bgemm256', 'bgemm1024', 'attention', 'gemm'], 'below': []}, 'memory': {'above': ['softmax', 'layernorm'], 'equal': ['copy'], 'below': ['reduce']}, 'perWorkloadMhz': {'copy': 0, 'reduce': -105, 'softmax': 105, 'layernorm': 105, 'bgemm32': 105, 'bgemm64': 0, 'bgemm128': 0, 'bgemm256': 0, 'bgemm1024': 0, 'attention': 0, 'conv': 105, 'gemm': 0}}; the memory-four no-movement prediction is reported separately from Q1.
For R1, the decoded floor end is 1470 MHz and measured floor end is 1500 MHz.
For R1, above/equal/below opening stock counts are 10/2/0; 10 of 12 changed beside stock-stock 7 of 12.
For R1, regret at the nearest measured-floor grid point is {'gridPointMhz': 1470, 'perWorkloadPct': {'copy': 5.672893212197061, 'reduce': 3.2620129771210538, 'softmax': 2.646791320653652, 'layernorm': 3.080566163768761, 'bgemm32': 0.0, 'bgemm64': 0.0, 'bgemm128': 3.2699715055970024, 'bgemm256': 0.0, 'bgemm1024': 0.0, 'attention': 0.0, 'conv': 0.0, 'gemm': 0.0}, 'meanPct': 1.494352931611461, 'worstPct': 5.672893212197061, 'worstWorkload': 'copy'}.
For R1, undershot suite rows by workload are {'copy': [{'targetMhz': 1995, 'achievedMhz': 1946.5}, {'targetMhz': 2100, 'achievedMhz': 1948.2}], 'reduce': [{'targetMhz': 1995, 'achievedMhz': 1950.0}, {'targetMhz': 2100, 'achievedMhz': 1948.2}], 'softmax': [{'targetMhz': 1995, 'achievedMhz': 1948.2}, {'targetMhz': 2100, 'achievedMhz': 1948.2}], 'layernorm': [{'targetMhz': 1995, 'achievedMhz': 1941.2}, {'targetMhz': 2100, 'achievedMhz': 1934.1}], 'bgemm32': [{'targetMhz': 1995, 'achievedMhz': 1908.5}, {'targetMhz': 2100, 'achievedMhz': 1907.6}], 'bgemm64': [{'targetMhz': 1890, 'achievedMhz': 1774.7}, {'targetMhz': 1995, 'achievedMhz': 1764.7}, {'targetMhz': 2100, 'achievedMhz': 1766.5}], 'bgemm128': [{'targetMhz': 1890, 'achievedMhz': 1785.9}, {'targetMhz': 1995, 'achievedMhz': 1790.3}, {'targetMhz': 2100, 'achievedMhz': 1791.2}], 'bgemm256': [{'targetMhz': 1680, 'achievedMhz': 1590.9}, {'targetMhz': 1785, 'achievedMhz': 1603.2}, {'targetMhz': 1890, 'achievedMhz': 1620.0}, {'targetMhz': 1995, 'achievedMhz': 1617.5}, {'targetMhz': 2100, 'achievedMhz': 1600.6}], 'bgemm1024': [{'targetMhz': 1785, 'achievedMhz': 1672.1}, {'targetMhz': 1890, 'achievedMhz': 1664.1}, {'targetMhz': 1995, 'achievedMhz': 1669.4}, {'targetMhz': 2100, 'achievedMhz': 1657.1}], 'attention': [{'targetMhz': 1995, 'achievedMhz': 1865.6}, {'targetMhz': 2100, 'achievedMhz': 1862.6}], 'conv': [{'targetMhz': 1785, 'achievedMhz': 1731.6}, {'targetMhz': 1890, 'achievedMhz': 1745.0}, {'targetMhz': 1995, 'achievedMhz': 1727.6}, {'targetMhz': 2100, 'achievedMhz': 1744.4}], 'gemm': [{'targetMhz': 1785, 'achievedMhz': 1667.8}, {'targetMhz': 1890, 'achievedMhz': 1657.5}, {'targetMhz': 1995, 'achievedMhz': 1653.8}, {'targetMhz': 2100, 'achievedMhz': 1669.7}]}; dense undershot rows are [].
For R1, dense target voltages, VID codes and die temperatures are 1620 MHz: 0.863 V, code 138, 59.7 C, 1590 MHz: 0.844 V, code 135, 58.7 C, 1560 MHz: 0.831 V, code 133, 57.7 C, 1530 MHz: 0.825 V, code 132, 57.2 C, 1500 MHz: 0.744 V, code 119, 55.1 C, 1470 MHz: 0.744 V, code 119, 57.1 C, 1440 MHz: 0.744 V, code 119, 55.6 C, 1410 MHz: 0.744 V, code 119, 55.1 C, 1380 MHz: 0.738 V, code 118, 57.7 C, 1350 MHz: 0.744 V, code 119, 55.6 C, 1320 MHz: 0.744 V, code 119, 54.5 C.
For R2, the decoded floor end is 1470 MHz and measured floor end is 1500 MHz.
For R2, above/equal/below opening stock counts are 9/3/0; 9 of 12 changed beside stock-stock 7 of 12.
For R2, regret at the nearest measured-floor grid point is {'gridPointMhz': 1470, 'perWorkloadPct': {'copy': 5.579399390653328, 'reduce': 3.0694924395065937, 'softmax': 0.0, 'layernorm': 2.9041255813945677, 'bgemm32': 0.13693271273403917, 'bgemm64': 0.0, 'bgemm128': 1.771655543956241, 'bgemm256': 0.0, 'bgemm1024': 0.0, 'attention': 0.0, 'conv': 3.1244564761117144, 'gemm': 0.0}, 'meanPct': 1.3821718453630403, 'worstPct': 5.579399390653328, 'worstWorkload': 'copy'}.
For R2, undershot suite rows by workload are {'copy': [{'targetMhz': 1995, 'achievedMhz': 1948.2}, {'targetMhz': 2100, 'achievedMhz': 1948.2}], 'reduce': [{'targetMhz': 1995, 'achievedMhz': 1934.1}, {'targetMhz': 2100, 'achievedMhz': 1934.1}], 'softmax': [{'targetMhz': 1995, 'achievedMhz': 1934.1}, {'targetMhz': 2100, 'achievedMhz': 1934.1}], 'layernorm': [{'targetMhz': 1995, 'achievedMhz': 1935.9}, {'targetMhz': 2100, 'achievedMhz': 1935.9}], 'bgemm32': [{'targetMhz': 1995, 'achievedMhz': 1906.8}, {'targetMhz': 2100, 'achievedMhz': 1905.0}], 'bgemm64': [{'targetMhz': 1890, 'achievedMhz': 1776.2}, {'targetMhz': 1995, 'achievedMhz': 1766.2}, {'targetMhz': 2100, 'achievedMhz': 1774.4}], 'bgemm128': [{'targetMhz': 1890, 'achievedMhz': 1786.8}, {'targetMhz': 1995, 'achievedMhz': 1798.2}, {'targetMhz': 2100, 'achievedMhz': 1788.5}], 'bgemm256': [{'targetMhz': 1680, 'achievedMhz': 1619.1}, {'targetMhz': 1785, 'achievedMhz': 1620.9}, {'targetMhz': 1890, 'achievedMhz': 1620.9}, {'targetMhz': 1995, 'achievedMhz': 1623.5}, {'targetMhz': 2100, 'achievedMhz': 1621.8}], 'bgemm1024': [{'targetMhz': 1785, 'achievedMhz': 1672.5}, {'targetMhz': 1890, 'achievedMhz': 1675.6}, {'targetMhz': 1995, 'achievedMhz': 1673.8}, {'targetMhz': 2100, 'achievedMhz': 1669.4}], 'attention': [{'targetMhz': 1995, 'achievedMhz': 1872.4}, {'targetMhz': 2100, 'achievedMhz': 1866.6}], 'conv': [{'targetMhz': 1785, 'achievedMhz': 1734.4}, {'targetMhz': 1890, 'achievedMhz': 1731.2}, {'targetMhz': 1995, 'achievedMhz': 1733.8}, {'targetMhz': 2100, 'achievedMhz': 1754.1}], 'gemm': [{'targetMhz': 1785, 'achievedMhz': 1655.6}, {'targetMhz': 1890, 'achievedMhz': 1670.6}, {'targetMhz': 1995, 'achievedMhz': 1667.8}, {'targetMhz': 2100, 'achievedMhz': 1651.9}]}; dense undershot rows are [{'targetMhz': 1740, 'achievedMhz': 1665.0}, {'targetMhz': 1710, 'achievedMhz': 1657.5}].
For R2, dense target voltages, VID codes and die temperatures are 1740 MHz: 0.875 V, code 140, 60.4 C, 1710 MHz: 0.878 V, code 140, 60.2 C, 1680 MHz: 0.881 V, code 141, 59.8 C, 1650 MHz: 0.875 V, code 140, 59.8 C, 1620 MHz: 0.756 V, code 121, 56.0 C, 1590 MHz: 0.756 V, code 121, 57.3 C, 1560 MHz: 0.750 V, code 120, 55.9 C, 1530 MHz: 0.750 V, code 120, 56.1 C, 1500 MHz: 0.744 V, code 119, 56.5 C, 1470 MHz: 0.744 V, code 119, 55.8 C, 1440 MHz: 0.744 V, code 119, 56.7 C, 1410 MHz: 0.744 V, code 119, 55.4 C, 1380 MHz: 0.744 V, code 119, 55.6 C, 1350 MHz: 0.744 V, code 119, 56.9 C, 1320 MHz: 0.744 V, code 119, 55.3 C.
For R3, the decoded floor end is 1680 MHz and measured floor end is None MHz.
R3 is DROPPED: the card would not hold a deeper floor: two identical driver resets at R3's 1830 MHz first build-check target (0.981 V, where R3's decoded curve equals stock, at the step to full memory as gemm started), dropped 2026-11-10; its affected predictions are NOT SCOREABLE, never FAIL.
For R4, the decoded floor end is 1785 MHz and measured floor end is None MHz.
R4 is DROPPED: dropped with R3 under the registered rule (R3 unstable drops R3 and R4); never built-checked; its affected predictions are NOT SCOREABLE, never FAIL.
Section 24 U2 is REPORTED as 1575.0 MHz from section 24 attempt 1, bench-session-20261110-085000.json, U2 median optimum 1575 MHz (score_section24.py, data/frequency-sweeps/rtx3070-s24-20261110/README.md); another session, descriptive only, excluded from Q3.
The first SCOREABLE attempt is the result; a FAIL or arm-level block is never a reason to re-run. Twelve workloads are repeated outcomes on one card. The ledger parser does not enforce prior-attempt history or prove pre-launch registration of drops or context. Build checks are not session scores. Import hashes and recorded witnesses do not prove cleanliness or stability. A live-curve MATCH identifies the slot Afterburner holds, not what the driver applies. N = 1 card.
```

## Amendment 2 REPORTED lines (energy counter; added 2026-11-12, after this attempt)

§25 Amendment 2, registered after this attempt's data, makes the scorer print these lines after the registered ones.
The block above is unchanged: re-running the scorer reproduces it byte for byte, then prints the lines below. They
decide nothing. This attempt is NOT SCOREABLE, so none of them is a §25 result. The registered figure is sampled
power; which figure is right is unknown. N = 1 card.

```
Amendment 2 REPORTED pass: every value below uses NVML's integrated energy counter (energy_avg_power_w) in place of sampled power (power_avg_w). It decides nothing; the registered figure above alone decides every status. Which figure is right is unknown; neither is a shunt.
REPORTED counter figure: for stock-1, the compute-eight median is 1260.0 MHz and the twelve-workload median is 1260.0 MHz; target optima are {'copy': 840, 'reduce': 840, 'softmax': 1050, 'layernorm': 1260, 'bgemm32': 1260, 'bgemm64': 1365, 'bgemm128': 1155, 'bgemm256': 1260, 'bgemm1024': 1260, 'attention': 1260, 'conv': 1260, 'gemm': 1155}.
REPORTED counter figure: for r1, the compute-eight median is 1470.0 MHz and the twelve-workload median is 1417.5 MHz; target optima are {'copy': 840, 'reduce': 840, 'softmax': 1260, 'layernorm': 1260, 'bgemm32': 1365, 'bgemm64': 1470, 'bgemm128': 1155, 'bgemm256': 1470, 'bgemm1024': 1470, 'attention': 1470, 'conv': 1470, 'gemm': 1470}.
REPORTED counter figure: for r2, the compute-eight median is 1470.0 MHz and the twelve-workload median is 1417.5 MHz; target optima are {'copy': 840, 'reduce': 945, 'softmax': 1050, 'layernorm': 1365, 'bgemm32': 1365, 'bgemm64': 1470, 'bgemm128': 1155, 'bgemm256': 1470, 'bgemm1024': 1470, 'attention': 1470, 'conv': 1470, 'gemm': 1470}.
REPORTED counter figure: for stock-last, the compute-eight median is 1260.0 MHz and the twelve-workload median is 1260.0 MHz; target optima are {'copy': 840, 'reduce': 840, 'softmax': 1260, 'layernorm': 1260, 'bgemm32': 1260, 'bgemm64': 1260, 'bgemm128': 1155, 'bgemm256': 1260, 'bgemm1024': 1260, 'attention': 1260, 'conv': 1260, 'gemm': 1155}.
REPORTED counter figure: the stock-stock changed count is 2 of 12 (registered figure 7 of 12).
REPORTED counter figure: for R1, above/equal/below opening stock counts are 8/4/0; 8 of 12 changed; compute optima within 52.5 MHz of the measured floor end are ['bgemm64', 'bgemm256', 'bgemm1024', 'attention', 'conv', 'gemm'].
REPORTED counter figure: for R1, regret at 1470 MHz is 1.337% mean, worst 5.218% (reduce).
REPORTED counter figure: for R2, above/equal/below opening stock counts are 9/3/0; 9 of 12 changed; compute optima within 52.5 MHz of the measured floor end are ['bgemm64', 'bgemm256', 'bgemm1024', 'attention', 'conv', 'gemm'].
REPORTED counter figure: for R2, regret at 1470 MHz is 1.357% mean, worst 4.658% (reduce).
REPORTED agreement for G1: the registered figure's condition is not met, the counter figure's is met; DISAGREE: the result depends on the power estimator.
REPORTED agreement for Q1: the registered figure's condition is not met, the counter figure's is not met; AGREE.
REPORTED agreement for Q2: the registered figure's condition is met, the counter figure's is met; AGREE.
REPORTED agreement for Q3 order: the registered figure's condition is unavailable, the counter figure's is unavailable; not comparable.
The counter figures above are REPORTED under Amendment 2 and never change a status, verdict or the re-run rule. N = 1 card.
```

## What this does and does not say

- **Why the gate failed.** stock-1's twelve optima split six and six around 1155/1260 MHz (copy and reduce at 840;
  layernorm, bgemm128, conv and gemm at 1155; softmax, bgemm32, bgemm256 and attention at 1260; bgemm64 and bgemm1024
  at 1365), so the median is their midpoint, 1207.5. stock-last put eight workloads at 1260, so its median is 1260.
  **7 of 12 workloads changed** between the two stock suites, against 2 of 12 in §24 attempt 1. The compute-eight
  stock medians (descriptive) are 1260 and 1260 MHz.
- **The registered cause checks for a failed stock return** (§24 re-run item 3, inherited): desktop load was quiet on
  every collection, and the driver was 621.01 throughout. **Neither identifies a cause.** ~~Ambient was not measured, so
  temperature cannot be ruled in or out.~~ Ambient was measured (corrected above): the two stock suites saw the same
  air, mean 28.37 and 28.36 °C, so a room-temperature difference does not explain the change. The cause of the median change is not established.
- **The arm-level gates passed:** R1's dense floor check passed under Amendment 1 C (one target, 1380 MHz, read 0.738 V,
  one code low inside the floor) and R2's passed outright; both measured floor ends are 1500 MHz, inside 1417.5–1522.5.
  These passes do not make the attempt scoreable.
- **Descriptive only, not a Q1 or Q2 result:** the compute-eight medians are 1470 MHz for both R1 and R2, beside 1260
  for both stock suites; R1 to R2 changed 5 of 12 workloads, each by one grid step (four up, reduce down). No prediction is scored from these
  numbers, and they must not be quoted as a §25 result.
- R2's dense 1710 and 1740 MHz targets undershot (1657.5 and 1665.0 MHz), as stated before data; the suites' 1785–2100
  MHz targets undershot on both arms, also as stated.
- "No failure observed" for the 5 h 08 min session; nothing here is a stability claim.

## Air at the logger, per window (from the CSV, descriptive only)

| window | samples | range | mean |
|---|---|---|---|
| before launch, 15:55:43–16:15:00 | 116 | 26.4–27.9 °C | 27.38 °C |
| stock-1 collect, 16:30:18–17:37:20 | 402 | 28.2–28.5 °C | 28.37 °C |
| r1-dense, 17:39:26–17:44:09 | 28 | 28.3 °C | 28.30 °C |
| r1 collect, 17:46:15–18:53:18 | 402 | 28.1–28.3 °C | 28.22 °C |
| r2-dense, 18:55:26–19:01:43 | 38 | 28.2 °C | 28.20 °C |
| r2 collect, 19:03:51–20:10:58 | 403 | 28.2–28.3 °C | 28.25 °C |
| stock-last collect, 20:13:12–21:20:18 | 403 | 28.2–28.4 °C | 28.36 °C |
| whole session, 16:15:03–21:23:13 | 1850 | 27.9–28.5 °C | 28.29 °C |

The logger's resolution is 0.1 °C and it sits at the case intake, not the open room.

## Files

- `bench-session-20261112-161501.json`, `bench-plan-20261112-161501.json`: the session record and its validated plan.
- `IMPORT.json`: what the importer accepted, with hashes and the desktop-load check per collection.
- `20261112-163052_rtx3070-s25-stock-1/`, `20261112-174649_rtx3070-s25-r1/`, `20261112-190425_rtx3070-s25-r2/`, `20261112-201346_rtx3070-s25-stock-last/`: the four twelve-workload suites, with voltage extracts.
- `bench-session-20261112-161501-rtx3070-s25-{r1,r2}-dense/`: the dense gemm floor sweeps.
- `elitech-rc5-ambient-20261112.csv`: air at the case intake, 10 s, distilled from the logger export.
- Raw HWiNFO logs are kept outside the repository (`data/HWiNFO-Data/rtx3070-s25-20261112/`, gitignored).
