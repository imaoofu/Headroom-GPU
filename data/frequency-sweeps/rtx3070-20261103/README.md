# RTX 3070, stock protocol, 2026-11-03 (PRIMARY session)

The registered stock session for the RTX 3070 (REGISTERED-PREDICTIONS §11, Amendment 2026-10-25 for
the RTX 3070; §23 B1). Collected unattended with the USB kit's Headroom Bench, catalog
`newcard-rtx3070.json`, plan valid with **0 customizations**. **N = 1 chip, one session.**

The same configuration was collected a second time the same evening:
`../rtx3070-20261103-repeat/`. **Which session is primary was written down before either was imported
or scored** (see "Primary and repeat" below).

## Grade

**Dataset-grade, with one disclosed exception: the ascending dense sweep's desktop-load check was
`unchecked` when the run made it, and `quiet` only when re-checked on the closed log** (next section).
Every other check passed as recorded at run time. The closed-log re-check has since had an outside audit
(GPT Job 121) and a replay from the raw logs under the corrected rule, which accepted it (next section).
That rule was written, and then corrected, **after this data existed**, so quote this session beside
the repeat, which passed every check at run time.

## The card and the PC

| field | value |
|---|---|
| GPU | NVIDIA GeForce RTX 3070, UUID `GPU-RTX3070-UNIT1` |
| PCI subsystem | `SUBSYS_37513842` (vendor 0x3842). The board model was not read off the card. |
| VBIOS | 94.04.25.80.60 |
| driver | 621.01, clean install through the NVIDIA App (see install history) |
| power limit | 220 W = default; maximum 264 W. Read before and after the run. |
| max clocks | SM 2100 MHz (top of the lock table), memory 7001 MHz |
| PC | `PC-RTX3070`, Windows 11 Pro build 26300 |
| HWiNFO | the kit's `HWiNFO64.exe`, Sensors only, 500 ms interval (kit INI). Raw logs are in the gitignored `data/HWiNFO-Data/rtx3070-20261103/`; their SHA-256 values are in `IMPORT.json`. |
| time zone | UTC−08:00, recorded with each log and used by the voltage join |

The §1 line, identical before the run and after cleanup:

```
NVIDIA GeForce RTX 3070, GPU-RTX3070-UNIT1, 94.04.25.80.60, 621.01, 220.00 W, 220.00 W, 264.00 W, 2100 MHz, 7001 MHz
```

## Install history, and why the driver was reinstalled

From the operator's session notes (kept outside the repository). Dates as recorded by Windows.

- 2026-11-02: NVIDIA driver 621.01, NVIDIA App (with ShadowPlay and the FrameView SDK), Armoury Crate,
  ASUS Aura/AIOFan HALs, Patriot Viper RGB, ENE RGB HAL.
- 2026-11-03: SignalRGB 2.5.84, OpenRGB 1.1.0, HWiNFO 8.54.
- **2026-11-03 16:59: MSI Afterburner 4.6.7 Beta 2 was installed** and opened once (cfg files written
  17:21–17:22). Its per-GPU cfg had an empty `[Startup]` section: no power limit, curve, core or memory
  offset stored, `StartWithWindows=0`, no profiles saved. The owner reports no settings were changed.
- Git, Python 3.12.10, the Python requirements and torch 2.11.0+cu128 (Claude, at Raymond's request).
  None are tuning tools.
- **~18:50: Afterburner uninstalled.** Two NVIDIA App reinstalls of 621.01 were **not** clean
  (`Setting clean install: 0` in the App's log). **The third, ~19:02, was clean**
  (`Setting clean install: 1`, `All packages installed successfully`).
- After the clean install: power limit 220 W = default, NVML P0 graphics offset 0 MHz, Afterburner
  absent. The PC rebooted at 19:28, taking a Windows update (build 26200 → 26300); the same readings
  held afterwards.

**Why:** the RTX 3070 amendment says a run with Afterburner present is NOT SCOREABLE under 11a/11b and
is collected again after a clean driver install. No RTX 3070 data had been collected when Afterburner
was found. The NVML offset reading alone does not prove a stock curve, since Afterburner curve offsets
do not show through NVML; the clean install is what covers that.

Running during collection: Armoury Crate (Raymond's decision to keep it). SignalRGB was closed by hand
before the run; OpenRGB was installed but not running. Whether these utilities can set clocks or fans on
this board was not checked. The Claude desktop app was minimized before the start.

## The closed-log re-check of the ascending dense sweep

At 20:11:23 HWiNFO added two sensors mid-log, `GPU Right Fan [RPM]` and `GPU Right Fan PWM [%]` (the
second fan started under load), so 1165 later rows are 328 columns wide against a 326-column opening
header. The bench app's desktop-load checker reads a longer row only when HWiNFO's closing header proves
the columns were appended, and HWiNFO writes that header only when the next step stops the log. The
check ran at the end of the sweep step, before that, so **3 of 25 windows were checked and 22 were left
`unchecked`**. The session still finished PASS.

Imported with `analysis/import_bench_session.py --recheck-closed-log` (added the same evening for this
case): the same checker, re-run on the closed log, read **25 of 25 windows, 0 flagged**, presented
framerate median 5.5–7.6 fps against the 30 fps limit, bus load 0, 18–35 samples per window. The closing
header keeps the opening names in place and appends the two fan columns. `IMPORT.json` records the
run-time verdict beside the re-check and the checker's SHA-256. The descending and suite logs started
after the fan sensor existed and were recorded `quiet` at run time.

**Audited by GPT Job 121, 2026-11-04** (`docs/gpt-findings/2026-11-04-rtx3070-stock-audit.md`): no P1, and
the scores reproduce. It found the rule judged eligibility per step rather than per window, and did not
fingerprint the helper that sets the thresholds. Checked against this session's own record, all 22
unchecked windows carry the one reason refused rows produce (no samples read), and no benchmark windows
overlap across steps, so neither gap applies here. The importer now enforces both rules. Job 121 could not
replay the re-check, because the raw HWiNFO logs are gitignored and stay on the RTX 3070 PC. On that PC,
`python analysis/recheck_archived_import.py data/frequency-sweeps/rtx3070-20261103` applies the current
rule to the archived files and raw logs. **It was run on that PC on 2026-11-04, and it did NOT pass the
first time:**

1. **At `c660b69`, after Job 121, it REFUSED the ascending dense step** (exit 1): the 915 MHz window read
   differently on the closed log, "so the sources changed between the checks". Diagnosed against the raw
   log, whose SHA-256 matches `IMPORT.json`: the window (20:11:14–20:11:30) straddles the 20:11:23 column
   append. At run time the checker read its 16 opening-width rows; on the closed log it also reads the
   16 longer ones, giving 32 samples, with the median framerate 6.4 fps both ways.
2. **The rule's premise was false.** It assumed closing a log only appends rows, so any change meant the
   sources had moved. For a window that straddles the append, the run-time read was partial because of
   the very mechanism the re-check exists for. `61d5c30` corrected it to compare against the closed log
   read the way the run read it (opening-width rows only). That rule, and its correction, were written
   after this data existed.
3. **At `b377eec` it ACCEPTED** (exit 0): 25 windows, framerate median 5.5–7.6 fps against the 30 fps
   limit, 18–35 samples per window, "Matches the verdict IMPORT.json recorded". That agrees with the
   figures above. The repeat's import has no re-checked step and also exits 0.

The re-check covers desktop load only; a quiet verdict does not prove a clean run.

## Primary and repeat, fixed before anything was scored

Written in the operator's notes at ~21:50, before either session was imported or scored:

- this session is primary for §11/§23 scoring, provided the re-check path survives review;
- the repeat (`../rtx3070-20261103-repeat/`) is the same configuration on the same card, scored and
  reported beside the primary, never instead of it; its main use is the same-card repeat count;
- only if the re-check path is rejected on review does the repeat become primary;
- neither session is dropped for any reason found after scoring.

## Attempts

- `bench-session-20261103-195658` failed the preflight quiet gate (SM=34, ENC=0, DEC=0) before measuring
  anything; clocks reset. Not imported. The cause was not proven; the Claude window had been minimized
  only just after launch.
- `bench-session-20261103-195831` (this directory): PASS, 14/14 steps, 19:58:31 → 21:41:40. Final state
  verified: clocks reset (210 MHz read back), logging stopped, no surviving processes.

## Row checks

All 14 CSVs (dense ascending and descending, 25 points each, 840–1680 MHz; 12 suite workloads, 13 points
each, 840–2100 MHz): every row has finite positive power, throughput and achieved clock, `bench_ok`, and
a windowed power figure. No overshoot. Points below target appear only at the top of the suite grid,
where the card sits at its 220 W limit. Every voltage join covers every point, with at least 17 HWiNFO
samples per point.

## Score (`python analysis/score_new_card.py data/frequency-sweeps/rtx3070-20261103`, exit 0)

Scored 2026-11-03 after both sessions were imported, with the primary/repeat rule above already written.

| test | result |
|---|---|
| dense ascending | FLAT_FLOOR, floor **0.744 V**, floor end **1290 MHz** |
| dense descending | FLAT_FLOOR, floor 0.744 V, floor end 1290 MHz |
| **11b** direction | **AGREE** (floor ends within one 30 MHz dense step) |
| suite optima | copy 945, reduce 840, softmax 1050, layernorm 945, bgemm32 1260, bgemm64 1260, bgemm128 1155, bgemm256 1260, bgemm1024 1260, attention 1260, conv 1260, gemm 1155 |
| median optimum | **1207.5 MHz** (suite grid spacing 105 MHz) |
| **11a** rule | **FAIL_BELOW**: pass window 1237.5–1342.5 MHz; the median is −0.79 grid steps from F = 1290 |
| regret at the grid point nearest F | mean **1.109%**, worst 4.305% (`copy`) |
| **11d** (descriptive) | floor 0.744 V against the 3070 Ti's 0.812/0.819 V; floor end 1290 against 1500 MHz. Borrowing the 3070 Ti's 1500 MHz predicts 1470 MHz, **−262.5 MHz** from this card's median optimum |
| **11f** (6.25 mV grid) | **HOLDS** on 30 odd-count targets; ascending and descending both hold |

**How the FAIL_BELOW arises, stated so it is neither hidden nor explained away.** Six workloads peak
at 1260 MHz and six below it (840, 945, 945, 1050, 1155, 1155), so the median of twelve is the midpoint
of 1155 and 1260. On this grid a median can only land on a grid point or halfway between two, and
1207.5 sits 0.29 grid steps outside the window. **That is the registered result and it stands.** The
repeat's median is 1260 MHz, but the repeat is not scoreable under 11a (see its README), and per the
rule fixed before scoring it is reported beside this result, never in place of it.

n = 1 card, one session; the twelve workloads are repeated outcomes on it.
