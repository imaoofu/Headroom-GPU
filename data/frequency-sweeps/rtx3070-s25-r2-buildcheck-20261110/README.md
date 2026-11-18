# RTX 3070, §25 rung R2 (shelf) dense build check, 2026-11-10: floor end 1500 MHz, inside its window, but FAILS the floor check (0.738 V at 1380 MHz)

**A BUILD CHECK, not §25 session data, and not scored.** R2 as registered in `docs/REGISTERED-PREDICTIONS.md` §25
(`6455257`), built in `docs/section25/rung-specs/` (`499bc91`). Raymond gave his go in the 3070 PC chat ("Go, step
3"). **N = 1 card, one sweep.**

**Result: the measured floor end is 1500 MHz**, 30 MHz above the decoded 1470. The highest target reading 0.744 V is
1500. The shelf reads 0.750 at 1530 and 1560 and 0.756 at 1590 and 1620, then the voltage jumps to 0.869 at 1650.
R2's registered acceptance window is 1417.5–1522.5 MHz, so the floor end is inside it.

**Gate 4's floor check FAILS.** It requires every target at or below the floor end to read within 0.003 V of 0.744.
**1380 MHz reads 0.738 V**, one code low, while 1350 and 1410 read 0.744. This is the failure U1 had in §24 at the same
target. The registered rule (§25, "A rung that fails its build-check floor check is rebuilt once and re-checked")
applies: R2 is to be rebuilt once and re-checked; if the rebuild also fails, R2 is dropped and Q1 is NOT SCOREABLE.
**That rebuild has not been designed or run.** The shelf targets do pass the other half of the check: none of them
reads 0.744.

## Conditions

| field | value |
|---|---|
| card / PC | RTX 3070, `PC-RTX3070`, driver 621.01 |
| store | `docs/section25/rung-specs/VEN_10DE_section25-rungs.cfg`, SHA-256 `4898114b…e7f419`. Idle check MATCH (`22133b9`). |
| curve | Afterburner Profile 3 = R2. `-profile3` at 22:29:08; `read_live_curve.py --compare` MATCH. |
| power / memory | 220 W limit (default); memory +0 |
| sweep | `Invoke-FrequencySweep.ps1`, `gemm --iterations 120 --json`. **Descending, 15 targets 1740 → 1320 MHz in 30 MHz steps** (the floor end −150 to the shelf end +150, as registered), settle 8 s, measure 20 s, sample 0.5 s. |
| run | 22:29:22–22:34:32 local (UTC−08:00); baseline 0.8%. 15 of 15 measured. Temperature 54.9–63.5 °C. Clocks reset in the tool's `finally`. |
| order | second of the four build checks run by one script. See R1's README for the desktop state; it was the same here. |
| HWiNFO | kit build, 0.5 s, gitignored log `data/HWiNFO-Data/rtx3070-s25-r2-buildcheck-20261110/hwinfo-r2-dense-20261110.csv` |
| after | live curve still P3 after the sweep (MATCH). `-profile1` at 22:34:41, MATCH to P1. Read-back: 210 MHz idle, 220 W, no application-clock reason. |

## Result

`20261110-222922_rtx3070-s25-r2-buildcheck_sweep_voltage.csv`, joined by benchmark window as for R1.

| target | achieved | W | n | V median | crossbar |
|---:|---:|---:|---:|---:|---:|
| 1740 | 1669.7 | 205.1 | 18 | 0.881 | 1590 |
| 1710 | 1670.3 | 206.8 | 18 | 0.878 | 1575 |
| 1680 | 1671.6 | 202.7 | 18 | 0.875 | 1575 |
| 1650 | 1650 | 201.6 | 18 | 0.869 | 1560 |
| 1620 | 1620 | 156.1 | 18 | 0.756 | 1275 |
| 1590 | 1590 | 152.4 | 18 | 0.756 | 1275 |
| 1560 | 1560 | 149.7 | 19 | 0.750 | 1260 |
| 1530 | 1530 | 144.9 | 19 | 0.750 | 1260 |
| 1500 | 1500 | 141.2 | 20 | **0.744** | 1245 |
| 1470 | 1470 | 139.6 | 20 | 0.744 | 1245 |
| 1440 | 1440 | 141.3 | 21 | 0.744 | 1230 |
| 1410 | 1410 | 138.3 | 21 | 0.744 | 1230 |
| 1380 | 1380 | 132.7 | 21 | **0.738** | 1200 |
| 1350 | 1350 | 134.8 | 21 | 0.744 | 1200 |
| 1320 | 1320 | 131.9 | 22 | 0.744 | 1185 |

- **1740 and 1710 MHz did not hold the lock** (UNDERSHOT, achieved about 1670 MHz at 205–207 W against the 220 W
  limit); 1680 achieved 1671.6. Which limit acted was not read. These are above the shelf and do not affect the floor.
- **The shelf is 30 MHz higher than decoded:** 0.750 V covers 1530–1560 and 0.756 covers 1590–1620, against a design of
  1530 at 750 mV and 1590 at 756.25 mV. The floor end, 1500, is the same 30 MHz above the design.
- R1 has the same floor code and the same design below 750 mV, and read 0.744 at 1380 in the sweep just before this
  one. Why 1380 read low here, and in §24's U1, is not established.

## Afterburner's live memory (not the driver's table)

After the sweep, the live floor code (743.75 mV) read **1500 MHz**, the measured floor end. `check_live_rung.py`
against the P1 read taken right after it: MATCH, common drift +0, design 1470.

## What this does and does not say

- R2 fails the registered floor check on one sweep; its floor end is inside its window. A rebuild is owed under the
  registered rule before R2 can go to a session.
- **No OCCT, no soak and no stability claim.**
- N = 1 card.

## Rebuild and high-target check: rules recorded before either runs (2026-11-10, about 23:05)

Raymond gave his go in the 3070 PC chat ("go both") for two checks in one sitting: R2's registered rebuild and
re-check, and a high-target check proposed by the main PC after R3's two driver resets. These rules are written
**before** either runs, so they are not chosen after the result. They are working decisions for the build checks,
not an amendment to `docs/REGISTERED-PREDICTIONS.md`.

- **Rebuild.** R2's design is not changed: nothing in it explains the 0.738 V reading, and R1, with the identical
  floor and below-floor ramp, read 0.744 at 1380 MHz. The rebuild reinstalls the same store bytes (`4898114b…e7f419`),
  re-applies Profile 3 and requires a live MATCH. It is therefore a second build of the same curve, not a new design,
  and is reported as that.
- **Re-check.** The same dense descending sweep as the first build check (15 targets, 1740 → 1320 MHz, same command
  and timings), scored by gate 4's floor check. **A pass** lets R2 go on to OCCT and its soak. **A fail** is the
  rebuild failing: under the registered rule R2 is dropped and **Q1 is NOT SCOREABLE**, reported as dropped, not as
  failed. Both sweeps are reported, the first included; the pass or fail is not averaged across them.
- **High-target check.** After the re-check, with R2 still applied: one descending sweep at 1995, 1890, 1830 and
  1785 MHz, same command and timings. Each target is a fresh `gemm` launch starting from idle memory, the transition
  at which R3 faulted twice. At these targets R2's decoded curve is stock's. Targets are expected to undershoot at the
  220 W limit, as 1740 and 1710 did; that is not a fault.
- **Any driver fault or crash** (`nvlddmkm` event 13 or 153, a sweep exit from a reset) during either check = **R2
  unstable** under §25 Safety: R2 is dropped, Q1 is NOT SCOREABLE, and R1 is the only rung left. If it happens in the
  re-check, the high-target check does not run.
- Neither check is a stability test. A clean result is reported as "no fault in these windows", never "stable".

### Outcome (added after both checks ran, 2026-11-10 23:17)

- **Rebuild re-check: floor check PASS.** 0.744 V at every target 1320–1500 MHz, 1380 included; floor end 1500,
  inside the window. See `../rtx3070-s25-r2-rebuild-buildcheck-20261110/`. This sweep's failure stands beside it.
- **High-target check: no driver fault** at four fresh launches (1995, 1890, 1830, 1785 MHz); every lock undershot to
  about 1656–1681 MHz at the power limit. See `../rtx3070-s25-r2-hightarget-buildcheck-20261110/`.
- Under the rules above, R2 is retained and goes on to OCCT and its soak.
