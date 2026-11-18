# A second RTX 3070, on its owner's PC, stock protocol, 2026-11-14: 11a UNDECIDABLE

<!-- dataset-grade: yes -->

The registered stock protocol (REGISTERED-PREDICTIONS §11, RTX 3070 amendment of 2026-10-25) on a second RTX 3070,
a friend's card in the friend's own PC, under CLAUDE.md's safety invariant as narrowed on 2026-10-25: stock only,
run from the USB kit, attended by Raymond, nothing installed. Catalog `newcard-rtx3070.json`, 0 customizations.
**N = 1 card, one session. With Raymond's EVGA RTX 3070 this makes two units, not a distribution, and the boards,
BIOSes, drivers and whole PCs differ.**

## The card and the PC

| field | value |
|---|---|
| GPU | NVIDIA GeForce RTX 3070 |
| identifier | `GPU-RTX3070-UNIT2` |
| board | an OEM Lenovo card (from Raymond; the model was not read off the board) |
| VBIOS | 94.04.3a.00.83 |
| driver | 621.24 (Raymond's card was on 621.01 for all of its sessions to date) |
| power limit | 220 W = default; maximum 240 W. Checked by the bench before the run and at cleanup |
| memory clock under load | 6801 MHz, recorded, not compared against a stock figure |
| PC | AMD Ryzen 7 7700X, 31.1 GB RAM, Windows 11 Home build 26200. Described by its parts, not its owner |
| HWiNFO | the kit's `HWiNFO64.exe`, Sensors only, 500 ms. Raw logs are in the gitignored `data/HWiNFO-Data/rtx3070-unit2-20261114/`; hashes in `IMPORT.json` |
| kit | `KIT-COMMIT.txt` = `e77e0ca0`, synced on the main PC at 17:30 the same day |

**Stock state rests on the operator's assertion and a photograph, not on a measurement.** Afterburner is installed
on this PC. Before the run its curve editor showed a smooth curve with no flat shelf, levelling near 1950 MHz
(photographed by Raymond). The suite's peak sustained clocks are 1560–1956 MHz by workload. Nothing in
`nvidia-smi` can confirm that no curve was applied.

## Session

`bench-session-20261114-175732`, 17:57:34 → 19:17:04 local (UTC−08:00), **PASS, 14 of 14 steps**, no earlier
attempts. Every measured step's desktop-load check is `quiet`. Final state: clocks reset and read back at 210 MHz,
logging stopped and verified, no workload processes left, no cleanup warnings.

Row check on all 14 CSVs (206 rows): every row has finite, positive power, throughput, achieved clock and energy
counter, `bench_ok` and a windowed power figure; no overshoot; 45 rows undershot their target at the top of the
range, as on Raymond's card.

## Score (`python analysis/score_new_card.py data/frequency-sweeps/rtx3070-unit2-20261114`, output verbatim)

```
New-card scorer (REGISTERED-PREDICTIONS 11) | NVIDIA GeForce RTX 3070 | driver 621.24
Import: bench session bench-session-20261114-175732.json on GPU-RTX3070-UNIT2; 3 accepted steps, all quiet and hash-matched; 0 earlier attempts listed and not scored.
Dense ascending: NON_MONOTONIC; floor 0.713 V; floor end - MHz
Dense descending: NON_MONOTONIC; floor 0.713 V; floor end - MHz
11b direction (floor ends within one dense step, 30 MHz): NOT_SCORED
Suite optima: copy=945, reduce=1050, softmax=1260, layernorm=1155, bgemm32=1260, bgemm64=1260, bgemm128=1155, bgemm256=1155, bgemm1024=1260, attention=1260, conv=1260, gemm=1155
Median suite optimum 1207.5 MHz; suite grid median spacing 105 MHz.
11a rule (median optimum within half a grid step of the floor end): UNDECIDABLE
11d (descriptive, RTX 3070 (cut-down GA104: 46 of 48 SMs, GDDR6; the 3070 Ti reference is the full GA104 with GDDR6X at 290 W, on another board)): floor 0.713/0.713 V against the 3070 Ti's 0.812/0.819 V; floor end (None, None) against 1500 MHz; borrowing 1500 MHz predicts 1470 MHz, -262.5 MHz from this card's median optimum.
11f (voltage readings on a 6.25 mV grid, odd-count targets only, 19 of them): HOLDS; ascending HOLDS; descending HOLDS.
n = 1 card; twelve workloads are repeated outcomes on it. Stock rests on the default power limit and no tuning tool installed, or every tuning tool reset and closed (RTX 3070 amendment).
```

## What this says, and what it does not

- **11a is UNDECIDABLE, a registered outcome, not a failure of the kit.** The lowest voltage this card reports,
  0.713 V, is not held from the bottom of the dense range. Ascending, 840–870 MHz read 0.725 V and 915–1185 MHz
  read 0.719 V, with 0.713 V only at 1230–1290 MHz. Descending, 0.713 V holds from 1290 down to 945 MHz, then
  915 MHz reads 0.716 V and 870–840 MHz read 0.719 V. The scorer requires the floor to start at the lowest target,
  so it locates no floor end. Why the lowest clocks read one or two codes higher is not established.
- **Descriptively, in both directions 1290 MHz is the last target at 0.713 V and 1335 MHz is the first above
  it** (0.725 V ascending, 0.719 V descending). That is not a scored floor end and must not be quoted as one.
- **The median suite optimum is 1207.5 MHz**, a six–six split between 1155 and 1260 MHz. Raymond's card's
  registered stock median is also 1207.5 MHz, with a floor at 0.744 V ending at 1290 MHz. Two units agreeing on a
  median is two units; the driver, board, BIOS and PC all differ, and no cause is attributed.
- **11f HOLDS:** the readings sit on a 6.25 mV grid, as on the other Ampere cards measured here.
- Which power figure is right is unknown; neither is a shunt. The optima above use sampled power, as registered.
- "No failure observed" in 1 h 20 min; nothing here is a stability claim.

## Consent and stock state, as Raymond reported them on 2026-11-14 after the run

- **Consent:** Raymond states he holds the owner's full consent, including release of this data in the public
  dataset. The message itself is kept by Raymond and is not in the repository.
- **Afterburner:** Raymond reports it was fully stock (no offsets, default curve and power limit). The curve
  editor photograph above agrees. Whether it was closed for the whole run was not recorded here; every
  desktop-load check was quiet.
- **Not recorded here:** the separate read-only `-Status` offset check and the manual read-back before leaving.
  The bench's own cleanup gate verified the power limit at the default and the clocks unlocked.

## Privacy check before release

No owner name, Windows username or PC name appears in any imported file (grep for `Users\`, `DESKTOP-`, `LAPTOP-`,
host and computer name fields: no match). The session files record the card under the identifier in the table above, and the consent
message names the card by its UUID; from v1.3.0 the public dataset shows a fixed label in place of the UUID. Raw HWiNFO logs
stay out of the repository.

## Files

- `bench-session-20261114-175732.json`, `bench-plan-20261114-175732.json`, `IMPORT.json`.
- `bench-session-20261114-175732-newcard-dense-asc/`, `…-dense-des/`: the dense gemm sweeps, with voltage extracts.
- `20261114-182038_newcard-suite/`: the twelve-workload suite, with voltage extracts and `machine-info.txt`.
