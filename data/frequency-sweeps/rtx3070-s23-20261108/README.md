# RTX 3070, §23 session, attempt 3 of 3, 2026-11-08: M1 FAIL, M2 FAIL, C HOLDS

<!-- dataset-grade: yes -->

**§23 session data, attempt 3 (`docs/section23/ATTEMPTS.md` line 3), the last one A6 allows, and the first scoreable
one, so under A6 it is the result.** Scored by `analysis/score_section23.py`, written before any session data.
Raymond gave his go in the 3070 PC chat ("start attempt 3"). **N = 1 card. Every verdict below is about this one RTX 3070.**

## Conditions

| field | value |
|---|---|
| card / PC | RTX 3070, `GPU-RTX3070-UNIT1`, `PC-RTX3070`, driver 621.01 |
| tooling | repository at `30e7f47` (Amendment 4 run list `5b951ec`), kit `F:\headroom-kit` synced by `Update-Kit.ps1` (`KIT-COMMIT.txt`); plan validated, 0 customizations; ATTEMPTS line pushed in `ede7fed` before launch |
| before start | PC restarted 09:47; Afterburner started; HWiNFO Sensors-only from the kit, update popup closed; ChatGPT/Codex, Outlook and Chrome closed; Claude minimized (GPU 0% read-back) |
| session | `bench-session-20261108-100800`, launcher 10:08:00.054, 10:08:03 → 15:21:49 local (UTC−08:00), **PASS, 61 of 61 steps**; desktop-load check quiet on every collect and the dense sweep (import log) |
| after | clocks reset, read-back 210 MHz; power 220 W; logging stopped |
| room | Elitech RC-5+ (S/N EFI266106890), placed near the intake vents of both PCs, plugged into this PC's USB. Interval 10 s, clock UTC−08:00, DST off. Immediate start; first point 10:01:22, last exported point 16:04:02; logging stopped 16:07. `elitech-rc5-ambient-20261108.csv` is distilled from the logger's XLS export: 2177 points, every 10 s, no gaps. The raw export is kept unmodified outside the repository as `Headroom 3070 notes\EFI266106890_20261108160437.xls`, SHA-256 `2587b9a815f563b80c414c58b35a9217a0566de842bc4c52a061a18e47bb4b79`. It measures air at the logger, not the card. Under B2 it is descriptive only and changes no verdict |

## Witnesses (all inside their bounds; voltage = median of loaded samples, n in brackets)

| run | slot | 1155 MHz | 1575 MHz |
|---|---|---|---|
| preflight | P1 | 0.744 V (40) | 0.844 V (29) |
| stock-1 | P1 | 0.744 V (39) | 0.838 V (29) |
| e1-dense | P5 E1 | 0.769 V (40) | 0.838 V (29) |
| e1-2 | P5 E1 | 0.769 V (40) | 0.838 V (29) |
| e2-3 | P3 E2 | 0.744 V (40) | **1.019 V (29), `copy`, Amendment 4** |
| stock-4 | P1 | 0.744 V (40) | 0.838 V (30) |
| cleanup | P1 | 0.744 V (39) | 0.838 V (29) |

Memory read 6801 MHz at every witness.

## Score (`python analysis/score_section23.py data/frequency-sweeps/rtx3070-s23-20261108 --curves docs/section23/curves.json`, output verbatim)

```
REGISTERED-PREDICTIONS section 23, RTX 3070 | driver 621.01 | N = 1 card
Import: bench session bench-session-20261108-100800.json on GPU-RTX3070-UNIT1, every scored file hash-matched (line endings {'as-copied': 149}). Attempt 3 of at most 3 (A6).
stock-1: median optimum 1260 MHz; copy=945, reduce=945, softmax=1050, layernorm=945, bgemm32=1260, bgemm64=1260, bgemm128=1155, bgemm256=1365, bgemm1024=1260, attention=1260, conv=1260, gemm=1260
e1-2: median optimum 1207.5 MHz; copy=840, reduce=945, softmax=840, layernorm=945, bgemm32=1470, bgemm64=1470, bgemm128=1155, bgemm256=1470, bgemm1024=1365, attention=1470, conv=1155, gemm=1260
e2-3: median optimum 1260 MHz; copy=945, reduce=945, softmax=1155, layernorm=1155, bgemm32=1260, bgemm64=1260, bgemm128=1155, bgemm256=1260, bgemm1024=1260, attention=1260, conv=1260, gemm=1260
stock-4: median optimum 1260 MHz; copy=840, reduce=840, softmax=945, layernorm=1260, bgemm32=1260, bgemm64=1260, bgemm128=1155, bgemm256=1260, bgemm1024=1260, attention=1260, conv=1365, gemm=1155
Gate (stock-1 against stock-4): medians 1260 and 1260 MHz; largest median matched-target throughput change 0.15% (layernorm) against 1.5%: PASS.
E1 floor check: PASS; F' measured 930 MHz, decoded 915 MHz, design bound 990 MHz (F - 300).
E1 dense sweep, voltage and average die temperature (Amendment 2): 1440 0.800 V 56.7 C, 1410 0.794 V 56.4 C, 1380 0.794 V 56.7 C, 1350 0.787 V 56.0 C, 1320 0.787 V 56.7 C, 1290 0.781 V 55.6 C, 1260 0.781 V 56.2 C, 1230 0.775 V 55.4 C, 1200 0.775 V 56.2 C, 1170 0.769 V 55.4 C, 1140 0.769 V 56.4 C, 1110 0.762 V 55.4 C, 1080 0.762 V 56.0 C, 1050 0.756 V 55.5 C, 1020 0.756 V 56.1 C, 990 0.750 V 55.4 C, 960 0.750 V 56.0 C, 930 0.744 V 55.9 C, 900 0.744 V 56.1 C, 870 0.744 V 55.5 C, 840 0.744 V 55.9 C, 810 0.744 V 55.7 C, 780 0.744 V 55.9 C, 750 0.744 V 55.6 C
Curves (decoded, before collection): changed codes disjoint (A1: changed = more than 15 MHz from P1). Pre-session checks: A5b PASS, A5c PASS, A7-E1 PASS, A7-E2 PASS.
E2 voltage check (A5): PASS; median code difference from stock-1 at targets up to 1365 MHz: 840 +0, 945 +0, 1050 +0, 1155 +0, 1260 +0, 1365 +0 (within 1 needed); at 1575 MHz +0.1625 V (at least +0.05 needed), E2 die temperature there 57.5-62.5 C.
M1: FAIL_ABOVE (median +2.64 grid positions from F')
M2: FAILS; E1 optima below stock 3, equal 4, above 5 (needs 9 of 12 below)
C: HOLDS; E2 median 1260 against stock-1 1260 MHz
Changed optima against stock-1: E2 3 of 12, beside stock-4 7 of 12 in this session and the registered stock repeat 4 of 12.
E1 regret at 945 MHz (nearest grid point to F'): mean 3.778%, worst 10.410% (bgemm32).
A verdict here is about one card. A quiet desktop-load screen does not prove a clean run.
```

## What this does and does not say

- **The gate passed and A5 passed, so all three predictions are scoreable.** M1 and M2 fail; that is the result, and A6
  allows no re-run of a FAIL.
- **E1 did not move the median optimum to its floor end on this card.** The median moved from 1260 to 1207.5 MHz, one
  half grid step, against a measured F' of 930 MHz. Workloads split in direction: 3 down, 4 equal, 5 up, with five
  compute workloads rising to 1365–1470 MHz.
- **C holds: E2 left the median at 1260 MHz.** 3 of 12 workloads changed against stock-1, beside 7 of 12 between the two
  stock suites in this same session (and 4 of 12 in the registered stock repeat). Quote the changed count only beside
  the stock-against-stock count.
- Not yet done here: why E1 raised the compute workloads' optima, and the per-workload efficiency curves. No
  interpretation is registered for those, so anything said about them is post hoc.
- **Room air at the logger, per window (from the CSV, descriptive only under B2):**

  | window | samples | range | mean |
  |---|---|---|---|
  | before launch, 10:01–10:08 | 40 | 27.0–27.6 °C | 27.37 °C |
  | stock-1 collect, 10:26–11:34 | 407 | 28.2–28.6 °C | 28.49 °C |
  | E1 dense, 11:36–11:48 | 71 | 28.6 °C | 28.60 °C |
  | e1-2 collect, 11:50–12:58 | 407 | 28.6–29.4 °C | 28.85 °C |
  | e2-3 collect, 13:00–14:09 | 412 | 29.3–29.7 °C | 29.47 °C |
  | stock-4 collect, 14:11–15:19 | 408 | 29.3–30.8 °C | 29.98 °C |
  | whole session, 10:08–15:22 | 1882 | 27.6–30.8 °C | 29.11 °C |

  The room warmed about 1.5 °C from stock-1 to stock-4, in the same order the slots ran, so it cannot be separated from
  slot order. The gate still passed across that warming. Whether it moved any per-workload optimum is not tested.