# RTX 3070, §23 live check, 2026-11-05: PASS

<!-- dataset-grade: yes -->

**A BUILD CHECK, not §23 session data and not a §23 attempt.** It exercises three runs of the §23 list live, from
the check-only list `tools/bench-app/catalog/section23-rtx3070-check.json` (procedure:
`docs/section23/CHECK-RUNSHEET.md`). It gets no `ATTEMPTS.md` line, `score_section23.py` does not read its label,
and §23's M1 uses the session's own dense sweep, never this one. Raymond gave his go in the 3070 PC chat.
**N = 1 card, one descending sweep.** The sweep is counted as dataset-grade in the census by Raymond's decision
(2026-11-05), as the earlier P5 build check `../rtx3070-p5-dense-buildcheck-20261105/` is.

## Conditions

| field | value |
|---|---|
| card / PC | RTX 3070, `GPU-RTX3070-UNIT1`, `PC-RTX3070`, driver 621.01 |
| tooling | repository at `338e51b` (witness fix `4670d7c`), kit `F:\headroom-kit` synced to it, launched by `tools/bench-app/Start-BenchUnattended.ps1 -KitRoot F:\headroom-kit`; plan validated, 0 customizations |
| before start | P1 live (read-back MATCH), power 220 W = default, encoder sessions 0, HWiNFO Sensors from the kit, not logging; the Claude window minimized by `Minimize-BenchRenderers` at 21:17:21 |
| session | `bench-session-20261105-211726`, 21:17:28 → 21:36:18 local (UTC−08:00), **PASS, 24 of 24 steps** |
| sweep | `e1-dense/sweep`: P5 (E1), `gemm`, descending 1440 → 750 MHz in 30 MHz steps, 21:21:38 → 21:33:27; desktop-load check **quiet** (0 flagged, 0 unchecked) |

Two earlier launches the same evening did not get this far, and neither measured anything that is used here:

- **19:51:55** failed at the first witness on a tooling defect. Recorded in `../rtx3070-s23check-20261105-witnessfail/`; fixed in `4670d7c`.
- **21:14:53** (`bench-session-20261105-211453`) stopped at step 6. The engine refused to overwrite the 19:51 run's witness log, which has a fixed filename in the kit's results folder. That log's SHA-256 was checked against the committed record, and the file was moved to `F:\headroom-kit\results\superseded-20261105-195155\`, nothing deleted. Then this session started.

## Witnesses (all inside their bounds)

| run | slot | 1155 MHz (bound) | 1575 MHz (bound) |
|---|---|---|---|
| preflight | P1 stock | **0.744 V** (0.735–0.756) | **0.838 V** (0.825–0.870) |
| e1-dense | P5 E1 | **0.769 V** (0.759–0.790) | **0.838 V** (0.825–0.870) |
| cleanup | P1 stock | **0.738 V** (0.735–0.756) | **0.844 V** (0.825–0.870) |

Each witness took 0.7–0.9 min; this run's first one took 0.8 min, against 18.6 at 19:51 (cause still not known).
The session JSON does not record the witness's `voltageSamples` count that `4670d7c` adds: a passing witness
records the step's return value, which does not carry it. The count is therefore not stated here.

## Sweep result (`python analysis/check_section23_dense.py data/frequency-sweeps/rtx3070-s23check-20261105`)

The sweep passed the import verification and the scorer's dense reader. **B1's floor check: PASS, F′ = 930 MHz**,
the same as the 11-05 build check (`../rtx3070-p5-dense-buildcheck-20261105/`).

- **Voltage:** 0.744 V from 750 to 930 MHz and 0.750 from 960. Every target reads the same voltage as in that build check.
- **Die temperature:** averages 53.3–57.5 °C.
- **Run quality:** all 24 points held their lock and returned `bench_ok`, memory sat at 6801 MHz, and the only throttle masks were 0x0 and 0x1.
- **`gemm` throughput against the build check:** a mean difference of −0.04%. All points fall within ±0.18% except 930 MHz, at −1.60%. Not explained.

## Files

`IMPORT.json` (the importer's record with hashes), the bench plan and session JSONs, and
`rtx3070-s23check-e1-dense/` with the sweep CSV, JSON and the time-joined `_sweep_voltage.csv`. The raw HWiNFO
log is gitignored at `data/HWiNFO-Data/rtx3070-s23check-20261105/hwinfo-rtx3070-s23check-e1-dense.csv`, SHA-256
`C970D30A…5BB0C3`, in `IMPORT.json`. The witness logs stay on the kit and are not imported.
