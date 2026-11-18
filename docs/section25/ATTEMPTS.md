# Section 25 attempt log (RTX 3070 edge test and deeper ladder)

Every attempt at the section 25 session, failures included, in the order they
begin (`docs/REGISTERED-PREDICTIONS.md`, section 25, Gates and Re-runs). N = 1 card.
An attempt's line is committed and pushed before launch, naming its bench session
file. Its outcome is added afterwards. Nothing is removed from this log.
`analysis/score_section25.py` refuses a session without a line or a fourth attempt.

Only an attempt-level NOT SCOREABLE is re-run, as a whole session with its cause
addressed first. At most three attempts. A FAIL is a result and is never re-run.
An arm-level block leaves the attempt SCOREABLE and never permits a re-run. The
first scoreable attempt is the result. A failed live-curve check counts as an
attempt-level failure under section 24's clarification of A3-2, inherited by section 25.

Build checks, idle live checks, OCCT, soaks and witness build checks are not
attempts. Dropped arms must be recorded in the registered numbers block before
session data; they are reported as dropped, never failed.

~~No attempts yet. The numbers block and production run list have not been registered.
The future run list is `tools/bench-app/catalog/section25-rtx3070.json`; this job
deliberately does not create it. The future scorer context must use the registered
numbers and this attempt log, following `analysis/fixtures_section25/README.md`.~~
(Superseded 2026-11-11, below.)

**2026-11-11: the numbers block is registered** (Raymond, 3070 PC chat: "Approve the block"), before any
section 25 session data. R3 and R4 are dropped. Run list: `tools/bench-app/catalog/section25-rtx3070.json`
(built by `build_section25.py --drop R3`), pinned by SHA-256 in `analysis/test_bench_app.py`. Scorer context:
`docs/section25/scorer-context.json`. The live witness check `bench-session-20261111-172147` is not an
attempt. No attempts yet; the first line is committed and pushed before its launch, which needs Raymond's go.

| # | Bench session | Local date | Launched from | Outcome |
|---|---|---|---|---|
| 1 | `bench-session-20261112-161501.json` (pushed as ~~`…-161500.json`~~; corrected 2026-11-12 after the run, see Outcome) | 2026-11-12 | The commit that adds this line, after `bfbce1e` (kit synced to it by `Update-Kit.ps1`, `KIT-COMMIT.txt`). Raymond's go in the 3070 PC chat ("can we get started now?"). Before launch: PC restarted 15:52, ChatGPT and Codex closed, Afterburner started with `-profile1` and `read_live_curve.py --compare` MATCH to Profile1, store SHA-256 `4898114b…e7f419` re-hashed, HWiNFO Sensors-only opened before launch (0.5 s INI), 220 W, driver 621.01, Claude minimized. ~~Elitech not started: ambient unmeasured.~~ (wrong when written: the Elitech had been logging since 15:55:43; see Outcome) Launcher to start at 16:15:00 so its stamp is this name | **Session PASS, 78 of 78 steps**, 16:15:03–21:23:13; launch script started the launcher at 16:15:00.012, and the launcher stamps the session name after validating the plan, so the file is `…-161501`, not the `…-161500` this line named when pushed (corrected above by strike-through). **Attempt-level gate 1 (stock return) FAILED: the twelve-workload stock medians are 1207.5 MHz (stock-1) and 1260 MHz (stock-last)**; largest workload change 0.29% (limit 1.5%); 7 of 12 workloads changed between the stock suites. **Attempt 1 is NOT SCOREABLE**: Q1 and Q2 NOT SCOREABLE; Q3 NOT SCOREABLE (R3, R4 dropped). Gates 2 and 3 (every witness, every live-curve check and the revert) PASS; R1 and R2 floor checks PASS (R1 under Amendment 1 C), both measured floor ends 1500 MHz. Cause checks for a failed stock return: desktop load quiet on every collection, driver 621.01 throughout; neither identifies a cause. ~~Elitech not started: ambient unmeasured.~~ (Corrected 21:45: the Elitech had been logging since 15:55:43, through the whole session; stock suites 28.37 and 28.36 °C mean at the case intake; see the README.) Clocks reset (210 MHz), power 220 W. Whether attempt 2 runs is Raymond's decision. Imported to `data/frequency-sweeps/rtx3070-s25-20261112/`. N = 1 card |
| 2 | ~~`bench-session-20261114-120000.json`~~ `bench-session-20261114-115959.json` (corrected after the run: the launcher stamped within the second it started, not ~1 s later) | 2026-11-14 | The commit that adds this line, after `c1d3e67` (Amendment 2 registered; kit synced to this commit by `Update-Kit.ps1`, `KIT-COMMIT.txt`). Raymond's go in the 3070 PC chat ("get started on attempt 2"). Cause of attempt 1's NOT SCOREABLE: the registered checks (desktop load, driver change) found none, and ambient was measured and equal across the two stock suites (28.37 / 28.36 °C); Amendment 2 adds the energy counter as a REPORTED figure only, so the run list, gates and power figure that decide are unchanged. Before launch: PC booted 11:03, Claude updated to 5.11492 with auto-updates left on by Raymond's decision (he is at the desk; a watcher task keeps Claude busy), ChatGPT and Codex closed, Afterburner started with `-profile1` and `read_live_curve.py --compare` MATCH to Profile1, store SHA-256 `4898114b…e7f419`, driver 621.01, 220 W; the Elitech state at launch is recorded in the Outcome. The launch script starts the launcher at 11:59:59, because attempt 1 showed the launcher stamps about 1 s after it starts, so the stamp is meant to be this name | **SCOREABLE; this attempt is the §25 result.** `bench-session-20261114-115959`, 12:00:01–17:08:08, PASS 78 of 78 steps, desktop load quiet on every collection. Every gate passed: stock return 1260 / 1260 MHz (largest median throughput change 0.13%), every witness, every live-curve check and the revert; R1 floor PASS with measured floor end 1470 MHz, R2 floor PASS at 1500 MHz, both inside 1417.5–1522.5. **Q1 FAIL** (R2 compute-eight median 1470 = R1's 1470; 3 of 8 at or above 1575, 6 required). **Q2 HOLD** (6 of 8 within 52.5 MHz of 1470). **Q3 NOT SCOREABLE** (R3, R4 dropped). Amendment 2's counter, REPORTED only, disagrees on G1 (stock-last 1207.5) and agrees on Q1 and Q2. Elitech logging since 11:34:24 (started by Raymond before launch), 2011 points to 17:09:24; stock suites 28.49 / 28.25 °C mean air. Data: `data/frequency-sweeps/rtx3070-s25-20261114/`. N = 1 card |
