# RTX 3070, stock protocol, 2026-11-16 (REPEAT session, driver 621.24)

A second collection of the RTX 3070 stock protocol, straight after the primary, on the same card and PC.
It used the same catalog (`newcard-rtx3070.json`, 0 customizations), the same kit (`e77e0ca`) and the same
driver (621.24). **N = 1 chip. This is a repeat of one configuration, not a second card.**

The card, the stock condition, the §11 caveat and the comparison with 2026-11-03 are in
`../rtx3070-20261116/README.md` and apply here unchanged. **That session is the primary and this one the
repeat. That was fixed in the mailbox (`88a6f0b`) before either ran.** This session is reported beside the
primary, never instead of it. Like the primary, it is descriptive only and not scoreable under 11a/11b,
because Afterburner is installed on this PC.

## Grade

**Dataset-grade: every check passed as recorded at run time.** All three measured steps were checked `quiet`
by the bench app itself, and no re-check was used. HWiNFO was not restarted between the sessions, so the
second fan's columns were already present when this session's logs began.

## The session

- `bench-session-20261116-170858`: **PASS, 14 of 14 steps**, 17:09:00 → 18:33:05. It was launched
  automatically once the primary had ended with PASS.
- Before launch: 0% utilization, 210 MHz, 220 W = default, driver 621.24. No tuning tool, ChatGPT or Codex
  process was running. The Claude desktop app was minimized.
- Final state verified by the bench: clocks reset (210 MHz read back), logging stopped, no surviving processes,
  no cleanup warnings. After the session `nvidia-smi` read 210 MHz, 220 W, default 220 W.
- Raw HWiNFO logs: gitignored `data/HWiNFO-Data/rtx3070-20261116-repeat/`, hashes in `IMPORT.json`.

## Row checks

All 14 CSVs (206 rows) have finite positive power, throughput and achieved clock, `bench_ok`, and a windowed
power figure. Every dense point held its lock. Points below target appear only at the top of the suite grid
(35 rows), where the card sits at its 220 W limit. Every voltage join has at least 17 HWiNFO samples per point.
The highest per-point maximum temperature is 62.7 °C.

## Score (`python analysis/score_new_card.py data/frequency-sweeps/rtx3070-20261116-repeat`, exit 0)

| test | result |
|---|---|
| dense ascending | FLAT_FLOOR, floor 0.744 V, floor end 1290 MHz |
| dense descending | FLAT_FLOOR, floor 0.744 V, floor end 1290 MHz |
| 11b direction | AGREE |
| suite optima | copy 840, reduce 945, softmax 1050, layernorm 1260, bgemm32 1260, bgemm64 1260, bgemm128 1050, bgemm256 1155, bgemm1024 1260, attention 1260, conv 1260, gemm 1155 |
| median optimum | 1207.5 MHz |
| 11a rule | FAIL_BELOW (−0.79 grid steps from F = 1290) |
| regret at the grid point nearest F | mean 1.253%, worst 4.291% (`copy`) |
| 11f (6.25 mV grid) | HOLDS on 29 odd-count targets; both directions hold |

## Against the primary (same card, same configuration, same day)

**5 of 12 per-workload optima differ:** reduce 840 → 945, softmax 945 → 1050, layernorm 1155 → 1260,
bgemm128 1155 → 1050, bgemm256 1260 → 1155. Three moved up and two down, each by one grid step. The floor
voltage, both floor ends and the median optimum agree exactly. This is the same-card repeat count on driver
621.24. The 2026-11-03 pair gave 4 of 12. Quote a changed-workload count on this card only beside these.
n = 1 pair per date.
