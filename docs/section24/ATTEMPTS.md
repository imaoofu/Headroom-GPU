# Section 24 attempt log (RTX 3070 floor ladder)

Every attempt at the §24 session, failures included, in the order they began (`docs/REGISTERED-PREDICTIONS.md`
§24, "Re-runs, fixed before any data", and Amendment 3's A3-2). **An attempt's line is committed and pushed before
the session is launched**, naming the bench session file it will write, and its outcome is added afterwards.
Nothing is ever removed from this file. `analysis/score_section24.py` reads the attempt number from here and
refuses a session with no line, or a fourth attempt.

Re-runs: only a NOT SCOREABLE attempt is re-run, the whole session, with the cause addressed first; a FAIL is a
result and is never re-run. At most three attempts. The first scoreable attempt is the result. A failed live-curve
check (Amendment 3) makes an attempt NOT SCOREABLE and counts as an attempt.

Build checks, idle live checks, OCCT runs, soaks and the two witness checks (`bench-session-20261109-132653`,
`bench-session-20261109-171342`) are not attempts and are not listed here.

Run list: `tools/bench-app/catalog/section24-rtx3070.json`, pinned by SHA-256 in `analysis/test_bench_app.py`.
Scorer context: `docs/section24/scorer-context.json`.

| # | Bench session | Local date | Launched from | Outcome |
|---|---|---|---|---|
| 1 | `bench-session-20261110-085000.json` | 2026-11-10 | The commit that adds this line, after `8ca0149` (kit synced to it by `Update-Kit.ps1`, `KIT-COMMIT.txt`). Raymond's go in the 3070 PC chat ("Go, launch it"). Before launch: PC restarted 08:23 (Claude auto-update policy active), Afterburner started with `-profile1` and `read_live_curve.py --compare` MATCH to Profile1, HWiNFO Sensors-only opened from the kit before launch, 220 W, driver 621.01. Launcher to start at 08:50:00 so its stamp is this name | **Session PASS, 118 of 118 steps**, 08:50:02–16:32:28; launcher 08:50:00.054, session name matched. Gate PASS (stock medians 1260 and 1260 MHz, largest change 0.12%). **U1's dense floor check FAILED**: 1380 MHz read 0.738 V (code 118), one code below 0.744 V, inside U1's measured floor (end 1500 MHz); this blocks U1's P2–P4 and P1 (NOT SCOREABLE). L1, L2, U2 floor checks, windows and every slot witness and live-curve check PASS. Scored: L1 P2 FAIL, P3 HOLD, P4 FAIL; L2 P2 FAIL, P3 FAIL, P4 FAIL; U2 P2 HOLD, P3 HOLD, P4 HOLD (`score_section24.py`). **Attempt 1 is §24's result; no re-run** (clarification of the re-run rule, registered 2026-11-10, approved by Raymond in the main PC chat: an arm-level block is not an attempt-level NOT SCOREABLE). Clocks reset (210 MHz), power 220 W. Ambient unmeasured before launch (Elitech started ~14:30, mid-run). Imported to `data/frequency-sweeps/rtx3070-s24-20261110/`. N=1 card |
