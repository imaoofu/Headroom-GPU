# RTX 3070, P5 (E1 candidate) dense build check, 2026-11-05

**A BUILD CHECK, not §23's session E1 dense sweep.** It was run because A5c failed at 840 MHz
(`data/stability-runs/README.md`, `20261104-235746_rtx3070-p5-a5c`). Its job is to see where P5's floor
sits. It is not scored under §23 and is never a substitute for the session's sweep. Raymond gave his go in
the 3070 PC chat. **N = 1 card, one sweep.**

## Conditions

| field | value |
|---|---|
| card / PC | RTX 3070, `GPU-RTX3070-UNIT1`, `PC-RTX3070`, driver 621.01, VBIOS 94.04.25.80.60 |
| curve | Afterburner Profile 5, store `data/afterburner-profiles/rtx3070-20261104-p5-e1/` |
| power / memory | 220 W limit (default), memory +0 (6801 MHz in every window) |
| sweep | `tools/frequency-sweep/Invoke-FrequencySweep.ps1`, `gemm --iterations 120 --json` (system Python 3.12), **descending, 24 explicit targets 1440 → 750 MHz in 30 MHz steps**, settle 8 s, measure 20 s, sample 0.5 s. Same workload command, iterations and timings as the stock dense sweeps in `../rtx3070-20261103/` (which used the kit's Python) |
| run | 00:14:57 → 00:25:05 local (UTC−08:00); baseline 1.8%, encoder and decoder 0 |
| HWiNFO | kit build, 0.5 s, gitignored log `data/HWiNFO-Data/rtx3070-p5-dense-buildcheck-20261105/hwinfo-p5-dense-20261105.csv`, SHA-256 `5471AA67…54F703C7` |
| desktop | the Claude window minimized by script at 00:14:46; nothing else started. Armoury Crate running, as in the stock session |

## Sequence

1. 00:14 HWiNFO logging started. Live curve MATCH against P1 (`live-curve-before-P1.json`).
2. 00:14:32 `MSIAfterburner.exe -profile5`: MATCH against P5; live base differs from stored at 51 points by
   up to +15 MHz (drift, not compared). `live-curve-P5-applied.json`.
3. The sweep. 24 of 24 measured, every lock held, 0 drifted, overshot or undershot, `bench_ok` at every
   point, throttle masks only 0x0 and 0x1, temperature peak 55.0–59.4 °C. Clocks reset in the tool's
   `finally`; read back afterwards at 210 MHz, max 2100.
4. Live curve still P5 after the sweep (MATCH; base up to +60 MHz from stored at 101 points).
   `live-curve-P5-after-sweep.json`.
5. 00:25:32 `-profile1`: MATCH against P1. `live-curve-P1-reapplied.json`. 00:25:38 logging stopped.

## Result

Voltage joined by benchmark window (`join_hwinfo_voltage.py --join-by time --hwinfo-utc-offset=-08:00`),
`…_sweep_voltage.csv`. The stock column is `../rtx3070-20261103/` descending dense; its grid is 840–1680 in
35 MHz steps, so `*` marks the nearest stock target where none matches. Below 840 MHz stock has no point.

| target | achieved | samples | V median | V min–max | crossbar | stock target | stock V | stock crossbar |
|---:|---:|---:|---:|---|---:|---:|---:|---:|
| 1440 | 1440 | 20 | 0.800 | 0.800–0.800 | 1395 | 1440 | 0.787 | 1365 |
| 1410 | 1410 | 21 | 0.794 | 0.794–0.794 | 1380 | 1395* | 0.769 | 1320 |
| 1380 | 1380 | 22 | 0.794 | 0.794–0.794 | 1380 | 1395* | 0.769 | 1320 |
| 1350 | 1350 | 22 | 0.787 | 0.787–0.787 | 1365 | 1365* | 0.762 | 1290 |
| 1320 | 1320 | 22 | 0.787 | 0.787–0.787 | 1365 | 1335* | 0.750 | 1260 |
| 1290 | 1290 | 23 | 0.781 | 0.781–0.781 | 1350 | 1290 | 0.744 | 1230 |
| 1260 | 1260 | 24 | 0.781 | 0.781–0.781 | 1350 | 1260 | 0.744 | 1185 |
| 1230 | 1230 | 24 | 0.775 | 0.775–0.775 | 1335 | 1230 | 0.744 | 1170 |
| 1200 | 1200 | 25 | 0.775 | 0.775–0.775 | 1335 | 1185* | 0.744 | 1125 |
| 1170 | 1170 | 25 | 0.769 | 0.769–0.769 | 1320 | 1185* | 0.744 | 1125 |
| 1140 | 1140 | 26 | 0.769 | 0.769–0.769 | 1320 | 1155* | 0.744 | 1110 |
| 1110 | 1110 | 26 | 0.762 | 0.762–0.762 | 1305 | 1125* | 0.744 | 1080 |
| 1080 | 1080 | 28 | 0.762 | 0.762–0.762 | 1305 | 1080 | 0.744 | 1050 |
| 1050 | 1050 | 28 | 0.756 | 0.756–0.756 | 1275 | 1050 | 0.744 | 990 |
| 1020 | 1020 | 29 | 0.756 | 0.756–0.756 | 1275 | 1020 | 0.744 | 975 |
| 990 | 990 | 30 | 0.750 | 0.750–0.750 | 1260 | 975* | 0.744 | 975 |
| 960 | 960 | 31 | 0.750 | 0.750–0.750 | 1260 | 975* | 0.744 | 975 |
| 930 | 930 | 31 | 0.744 | 0.744–0.744 | 1245 | 945* | 0.744 | 975 |
| 900 | 900 | 33 | 0.744 | 0.744–0.744 | 1185 | 915* | 0.744 | 975 |
| 870 | 870 | 34 | 0.744 | 0.744–0.744 | 1155 | 870 | 0.744 | 975 |
| 840 | 840 | 35 | 0.744 | 0.744–0.744 | 1125 | 840 | 0.744 | 975 |
| 810 | 810 | 37 | 0.744 | 0.744–0.744 | 1110 | — | — | — |
| 780 | 780 | 38 | 0.744 | 0.744–0.744 | 1080 | — | — | — |
| 750 | 750 | 39 | 0.744 | 0.744–0.744 | 1050 | — | — | — |

What the data says:

- **Under P5 the floor sits at 0.744 V**, the same voltage as stock, at every target from 750 to 930 MHz.
- **The highest target at 0.744 V is 930 MHz**; 960 reads 0.750. The decoded P5 floor end is 915 MHz.
  Stock's floor end in this sweep is 1290 MHz.
- **The voltage is monotonic down the band:** it never rises from one target to the next lower one, and every
  window held a single voltage code from first sample to last.
- Every target from 960 MHz up reads one or more codes above the stock reading at the same or nearest target.
- The crossbar clock is above stock's at every target compared, including on the floor (840: 1125 against
  975).

**This disagrees with A5c at 840 MHz.** A5c, 17 minutes earlier, read **0.750 V** at 840 under P5 (39 samples,
all 0.750, crossbar 1125). This sweep reads **0.744 V** at 840 (35 samples, all 0.744, crossbar 1125). The two
differ in how they were run: A5c locked and started `gemm` with no settle period, inside a two-lock sequence
starting from idle, with the Claude window not minimized, peaking at 47 °C. This sweep settled 8 s per point,
came down from 1440 MHz, ran minimized and peaked at 55–59 °C. Which of those, if any, moved the voltage is not
tested. `gemm` throughput at 840 was 7654.0 GFLOP/s here against 7654.4 in the stock sweep and 6906 in A5c.

N = 1 card; one descending sweep; no ascending sweep was run.
