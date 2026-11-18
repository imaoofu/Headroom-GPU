# RTX 3070, §25 rung R2 high-target check, 2026-11-10: no driver fault at four fresh launches; every lock undershot

**A BUILD CHECK, not §25 session data, and not scored.** Proposed by the main PC after R3's two driver resets at the
first `gemm` launch at 1830 MHz (`../rtx3070-s25-r3-buildcheck-20261110/`,
`../rtx3070-s25-r3-retry-buildcheck-20261110/`), to ask whether R2 shows the same fault at a high-clock launch. Rules
recorded and pushed before it ran (`689c1b7`, in `../rtx3070-s25-r2-buildcheck-20261110/README.md`). Raymond gave his
go in the 3070 PC chat ("go both"). **N = 1 card, one sweep, four launches.**

**Result: no driver fault.** There was no `nvlddmkm` System-log event from the start of the script to the end of
this sweep, and the sweep exited 0. Under the pre-recorded rule R2 is not dropped. **This is not a stability result.**

## Conditions

As the rebuild re-check (`../rtx3070-s25-r2-rebuild-buildcheck-20261110/`), which ran immediately before it with R2
(Profile 3) still applied: same store, same command (`gemm --iterations 120 --json`), settle 8 s, measure 20 s,
sample 0.5 s, 220 W, memory +0, driver 621.01. **Descending, 4 targets: 1995, 1890, 1830, 1785 MHz.** Live curve
MATCH to P3 before and after. GPU 0%, 210 MHz, 16.1 W before the sweep; Claude window minimized by script. Run
23:15:16–23:16:36 local (UTC−08:00); temperature 60.4–61.4 °C. Clocks reset in the tool's `finally`. HWiNFO at 0.5 s,
gitignored log `data/HWiNFO-Data/rtx3070-s25-r2-hightarget-buildcheck-20261110/hwinfo-r2-hightarget-20261110.csv`.
Afterwards `-profile1`, MATCH; read-back 210 MHz, 220 W (see the rebuild README).

## The launch transition, from HWiNFO

R3 faulted as the memory clock left idle when `gemm` started, with the core locked at 1830 MHz and 0.981 V. Here are
the last sample before each launch's memory step and the first after it:

| target | before: set / measured clock, core V, memory | after: set / measured clock, core V, memory, W, load |
|---:|---|---|
| 1995 | 1920 / 1068, 1.069, 202.5 | 1695 / 1694.5, 0.887, 1700.2, 66.4, 100% |
| 1890 | 1890 / 1425, 1.038, 202.5 | 1665 / 1665.1, 0.881, 1700.2, 64.8, 100% |
| 1830 | 1830 / 1308.5, 0.969, 202.5 | 1680 / 1667.7, 0.887, 1700.2, 50.5, 100% |
| 1785 | 1785 / 1605.6, 0.956, 202.5 | 1665 / 1665.0, 0.881, 1700.2, 62.1, 86% |

- So each launch made the idle-to-full memory step while the card was set at the high clock and its high-voltage
  code, the condition at which R3 faulted. The 1830 launch read 0.969 V before the step against R3's 0.981; why they
  differ is not established. At the 1995 target the set clock read 1920.
- Within 0.5 s of the step the clock fell to about 1665–1695 MHz, and every lock then undershot for its whole window.
  At 0.5 s resolution, the order of events inside that half second is not seen.

## Result

`20261110-231516_rtx3070-s25-r2-hightarget-buildcheck_sweep_voltage.csv`, joined by benchmark window.

| target | achieved | W | n | V median | crossbar |
|---:|---:|---:|---:|---:|---:|
| 1995 | 1673.4 | 205.9 | 17 | 0.875 | 1575 |
| 1890 | 1680.9 | 207.8 | 18 | 0.875 | 1575 |
| 1830 | 1663.1 | 209.0 | 17 | 0.875 | 1575 |
| 1785 | 1655.6 | 206.6 | 18 | 0.881 | 1575 |

Every target UNDERSHOT, at about 206–209 W against the 220 W limit, as 1740 and 1710 did in both R2 dense sweeps.
Which limit acted was not read. These four rows are four launches at about the same clock, not four frequency points.

## What this does and does not say

- R2 went through four fresh high-clock launches without a driver fault, once each. R3 faulted at its first launch,
  twice. That is a difference between two curves on one card at one transition, not a cause: R3's decoded curve is
  stock's at 1830 MHz, as R2's is.
- **Not a stability test.** OCCT and the 30-minute soak have not run on R2.
- N = 1 card.
