# RTX 3070 profile store, §23 curves as built, 2026-11-04

**A verbatim copy** of `C:\Program Files (x86)\MSI Afterburner\Profiles\` on the RTX 3070 PC
(`PC-RTX3070`; GA104, `DEV_2484`, `SUBSYS_37513842`). Claude copied it at about 16:53 local time
(UTC−08:00) on 2026-11-04, after Raymond confirmed in chat that editing was finished and Profile 3 was
saved. It was taken **before any edited sweep, suite, session or stability run**: nothing has been
collected on E1 or E2. This is the snapshot that `docs/agents/DRAFT-3070-section23-B2.md` §B step 1 asks
for. **N = 1 card.**

Afterburner 4.6.7 Beta 2 was reinstalled on this PC on 2026-11-04, after the stock protocol had been
collected (`data/frequency-sweeps/rtx3070-20261103/`), under the updated brief rule 1. Driver 621.01,
frozen.

## Files and hashes

SHA-256 of each file as Afterburner wrote it. The curve file has **CRLF line endings** (48 CRLF), and the
copy matched the live store byte for byte when it was taken.

| file | bytes | written | SHA-256 |
|---|---:|---|---|
| `VEN_10DE&DEV_2484&SUBSYS_37513842&REV_A1&BUS_8&DEV_0&FN_0.cfg` (the curves) | 19994 | 16:51:26 | `b23d9958f041a8d9e663d7b4b165f4396652b022e27b7af0c6989615027996b9` |
| `MSIAfterburner.cfg` | 125 | 16:49:50 | `1d70ef0ca65c0026a1f8b30642641aa8a5078769fe88f720d195f471c540b522` |
| `Profile1.cfg`, `Profile2.cfg`, `Profile3.cfg` (each `[Settings] ProfileContents=1`) | 31 | 16:43:41 / 16:46:20 / 16:51:26 | `cade1b0da7d80656613e78583dafaf9aeb0cee9f09b18ccfeb383a97bb99373b` |

Git stores these with LF endings, so a checkout's whole-file hash can differ. Compare against the CRLF
form.

**Section hashes** (`tools/bench-app/Profile-Hash.ps1`, `Get-ProfileSectionHash`). These don't depend on
line endings or on sections Afterburner rewrites by itself:

| sections | hash |
|---|---|
| `Profile1, Profile2, Profile3` | `45EC70378DC399F032992AFBE66A55C7D695F2412CF2F82D2B651B2B06DF4BCA` |
| `Profile1` | `48DD82805EF766187C251A88C6A9CF241FF10131BF1994B13F5A3A5B816DAF2A` |
| `Profile2` | `B9FBC2EAA9C86702762DC962B16439D3E78D90A8C9FB8CECFBB69FC2230806EB` |
| `Profile3` | `0B177D358B81C4A6A6140B86EE7BC41E3A80A0172DC09A8393AEEC80C4A21D84` |

P1 and P2 hash the same here as in a read-only copy taken at about 16:50, before P3 was saved. Saving P3
did not change them.

## Slots

| slot | contents (Raymond's description) | PowerLimit | MemClkBoost | CoreClkBoost |
|---|---|---:|---:|---:|
| P1 | **stock**, saved before any edit | 100 | 0 | 0 |
| P2 | **E1**, the manipulation | 100 | 0 | −502296 |
| P3 | **E2 trial**, the control | 100 | 0 | **−315000** |
| P4, P5 | empty, no section in the store | | | |

`[Startup]` is empty (every key blank), so nothing is applied at boot. Power limit default and memory +0
in every slot. `CoreClkBoost −502296` is the same unexplained value that the 5060 Ti and 3070 Ti edited
profiles carry (CLAUDE.md). P3's `−315000` matches its −315 MHz offset in kHz. That is an observation,
not a decode of the field.

## Decoded curves

Decoded with `python tools/afterburner/decode_profiles.py <this dir> --lenient` (`--json` for every
field). The default strict mode refuses the store, because it has three slots, not five. Each slot has
127 points, from 450 to 1237.5 mV on a 6.25 mV grid; all three grids are identical. Clocks are in MHz.
"Stored" means `base + offset` of one record. "Next" means `base[i] + offset[i+1]`, the one-record-lag
pairing that matched the curve editor on the 3070 Ti and the 5060 Ti (CLAUDE.md, rung B). **Where the
two disagree, the applied clock is UNRESOLVED from the file.** Flagged points are marked.
**The curve editor has been read for P2 only, from one screenshot, by eye** (see "P2 in the curve
editor" below). There are no tooltip readings, and no screenshot of P1, P3 or P4 yet. The draft's step 4
asks for both readings.

**P1 (stock):** every offset is 0, no point is flagged, and the curve tops out at 1965 MHz from 1112.5 mV.

### P2 (E1) against P1: 13 stored records differ, 700–775 mV

| mV | P1 | P2 base | P2 offset | P2 stored | P2 next | |
|---|---:|---:|---:|---:|---:|---|
| 693.75 | 1110 | 1110 | 0 | 1110 | 1110 | |
| 700.00 | 1140 | 3910 | 0 | 3910 | 1110 | |
| 706.25 | 1155 | 3910 | −2800 | 1110 | 1110 | |
| 712.50 | 1185 | 3910 | −2800 | 1110 | 1110 | |
| 718.75 | 1200 | 3910 | −2800 | 1110 | 1110 | |
| 725.00 | 1230 | 3910 | −2800 | 1110 | 1110 | |
| 731.25 | 1245 | 3910 | −2800 | 1110 | 1110 | |
| 737.50 | 1260 | 3910 | −2800 | 1110 | 1110 | |
| 743.75 | 1290 | 3910 | −2800 | 1110 | 1110 | |
| 750.00 | 1305 | 1460 | −2800 | −1340 | 1140 | |
| 756.25 | 1320 | 1462 | −320 | 1142 | 1200 | |
| 762.50 | 1350 | 1346 | −262 | 1084 | 1260 | |
| 768.75 | 1365 | 1385 | −86 | 1299 | 1320 | |
| 775.00 | 1380 | 1380 | −65 | 1315 | 1380 | |
| 781.25 | 1395 | 1395 | 0 | 1395 | 1395 | |
| 787.50 → 1237.5 | stock | = P1 | 0 | = P1 | = P1 | |

- The stored reading is impossible at 700 mV (3910) and at 750 mV (−1340). The next-record reading gives
  a clean shape: the floor band, **700–743.75 mV, is flat at 1110 MHz**, then a ramp of
  **1140 / 1200 / 1260 / 1320** at 750–768.75 mV, rejoining stock at **775 mV (1380 MHz)**.
- Raymond described the ramp as "about +60 MHz per point over about 750–787.5 mV, rejoining stock at
  about 793.75 mV (1440)". Under the next-record reading, the file rejoins stock at **775 mV**, two codes
  lower, and the 750 mV step is +30 MHz (1110 → 1140), not +60. Under the stored reading, it rejoins at
  781.25. The editor screenshot below supports the next-record reading.
- The block 700–743.75 mV uses a sentinel base (3910) with offset −2800, the store shape the 5060 Ti's
  P1/P4/P5 plateaus use.
- **F′ as designed:** 1110 MHz across the floor band, against the stock floor end F = 1290 MHz
  (`rtx3070-20261103`, dense sweeps). That is F − 180 MHz. Whether the floor under load ends there, or on
  the ramp, is something only a measurement can say.

#### P2 in the curve editor

`docs/figures/rtx3070-vfcurve-p2-e1-20261104.png`, Raymond's screenshot of the Voltage/Frequency curve
editor, 700–1250 mV. Raymond confirmed in chat that it shows **P2**, applied to the card when the
screenshot was taken. It shows the curve at screenshot time, and the stock base is known to shift
between saves (below), so it is not proof of the 16:46 save byte for byte.

**Read by eye from the pixels, about ±10 MHz, with no tooltips:**

| mV | squares (the editor's curve) | P2 next | P2 stored | thin line | P2 base |
|---|---:|---:|---:|---:|---:|
| 700–743.75 | ~1110, flat | 1110 | 3910 at 700, then 1110 | off the top of the chart (>3500) | 3910 |
| 750 | ~1140 | 1140 | −1340 | ~1455 | 1460 |
| 756.25 | ~1200 | 1200 | 1142 | ~1455 | 1462 |
| 762.5 | ~1255 | 1260 | 1084 | ~1350 (the dip) | 1346 |
| 768.75 | ~1320 | 1320 | 1299 | ~1385 | 1385 |
| 775 | ~1380 | 1380 | 1315 | joins the squares | 1380 |
| 781.25 | ~1395 | 1395 | 1395 | joins | 1395 |
| top, from ~1112 | ~1965 | 1965 | 1965 | | |

- **The squares match the next-record pairing at every flagged point**, and rule out the stored pairing
  where the two differ by more than the reading error: 750 (−1340), 762.5 (1084) and 700 (3910).
- **The thin line matches the stored BASE field**, including the 3910 sentinel block, the 1460/1462
  shoulder and the 1346 dip at 762.5. The reading that it draws the base curve is an inference from that
  match; the editor does not label it.
- The top at ~1965 is P1's stock top, not P4's 1950.
- So the ramp rejoins stock at **775 mV**, as the next-record reading says, not at ~793.75 mV.

### P3 (E2 trial) against P1: 84 stored records differ, 537.5–1237.5 mV

Two kinds of difference:

**(a) ±15 MHz changes to the BASE field at 14 points at or below 793.75 mV, with offset 0.** P1 and P2
are identical at all 14.

| mV | 537.5 | 543.75 | 550 | 556.25 | 568.75 | 575 | 587.5 | 593.75 | 606.25 | 612.5 | 656.25 | 662.5 | **762.5** | **793.75** |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| P1 | 240 | 285 | 330 | 375 | 450 | 495 | 570 | 600 | 675 | 705 | 915 | 945 | 1350 | 1440 |
| P3 | 255 | 300 | 345 | 390 | 465 | 510 | 585 | 615 | 690 | 720 | 930 | 960 | **1335** | **1425** |

The floor band, 700–743.75 mV, is **identical to stock** in P3. Twelve of these points sit below it (all
+15) and two sit above it (both −15). **762.5 mV is inside E1's changed region.** The changes are in the base field, not the offset. **Settled by the P4 test slot below:** an untouched
stock curve saved again at 17:01 carries the same 14 values, so they are a difference between two STOCK
saves and not part of the E2 edit. (Written before the test: "a shift in the driver-reported base curve
between saves would explain them; so would an accidental drag in the editor." The test rules out the
drag.)

**(b) The −315 MHz edit, from 806.25 mV up.** Offset −315 from 812.5 mV. From 806.25 to 931.25 mV the
base field is raised to 1770, so the curve sits **flat at 1455 MHz from 800 to 943.75 mV**:

| mV | P1 | P3 base | P3 offset | P3 stored | P3 next | P3 − P1 (next) | |
|---|---:|---:|---:|---:|---:|---:|---|
| 793.75 | 1440 | 1425 | 0 | 1425 | 1425 | −15 | |
| 800.00 | 1455 | 1455 | 0 | 1455 | 1455 | 0 | |
| 806.25 | 1470 | 1770 | 0 | 1770 | 1455 | −15 | |
| 812.50 | 1485 | 1770 | −315 | 1455 | 1455 | −30 | |
| 818.75 → 931.25, every 6.25 mV | 1500 → 1755 | 1770 | −315 | 1455 | 1455 | −45 → −300, in 15 MHz steps (912.5: −255, as 906.25) | |
| 937.50 / 943.75 | 1770 | 1770 | −315 | 1455 | 1455 | −315 | |
| 950.00 → 1237.5 | 1785 → 1965 | P1 base or 15 below | −315 | 1470 → 1650 | same | **−315 or −330** | |

- The stored reading at 806.25 mV (1770) is impossible; the next-record reading gives 1455.
- **The dose is not ≥ 300 MHz everywhere above 800 mV.** It is 0 at 800, −15 to −300 across
  806.25–931.25 mV, and −315 to −330 only from 937.5 mV. The flat 1455 MHz region is where the
  −315-shifted points would have fallen below the stock value at 800 mV.
- 20 of the 47 points from 950 mV up (956.25–1137.5 mV) are −330, not −315, because their base is 15 MHz below P1's (the same kind of
  base change as (a)).
- Top of the curve: 1650 MHz (P1: 1965), from 1143.75 mV.

### The draft's step 4 disjointness check, applied mechanically to the stored records

- E1's changed codes: 700–775 mV (13 records).
- E2's changed codes: 537.5–1237.5 mV (84 records), including **762.5 mV, which is in E1's set**, and 12
  at or below the floor band plus one code (≤ 750 mV): the points 537.5–662.5 mV listed in (a).
- **So as stored, the check fails on both clauses**, and the draft says to rebuild before collecting if it
  fails. Every failing point is a ±15 MHz change to the base field. Whether they are edits or base-curve
  drift is for Raymond to decide from the curve editor; this README does not decide it.
- **The P4 test below shows they are drift between stock saves.** Measured against the later stock save
  (P4), E2 changes nothing below 806.25 mV, so both clauses hold against P4 and fail against P1. **Which
  stock save §23 counts as "stock" is a design decision and is not made here.**

## Two later saves, 2026-11-04 (tests only, no GPU run)

Both were asked for by the Headroom PC session to explain the ±15 MHz base changes in P3. Raymond did
the steps in Afterburner and described them in chat; Claude copied the store each time. Nothing was
applied from P2, P3 or P4, and no sweep, suite or stability run happened.

### P3 re-saved at 16:59: byte-identical

Raymond's stated steps: apply P1, let the card idle a few minutes, lower 806.25 mV and up by 315 MHz,
save to P3. Afterburner rewrote the curve file at 16:59:09 (`Profile3.cfg` at 16:59:06), and its SHA-256
was still `b23d9958…996b9`, the same bytes as the first snapshot. All three section hashes were
unchanged too. So rebuilding E2 from stock this way reproduces P3 exactly, including the 14 base-field
changes and the flat 1455 MHz region. Because the bytes are identical, the copy taken at 16:59:52 is not
committed separately. N = 1 rebuild.

### P4 test slot, 17:01: stock saved a second time

Raymond's stated steps: apply P1, change nothing, save to the empty P4. **P4 is a test slot, not a
§23 curve.** The store was copied verbatim at 17:01:20 into `p4-test-1701/`. P1–P3 are unchanged in it.

| file in `p4-test-1701/` | bytes | SHA-256 (as written, CRLF) |
|---|---:|---|
| `VEN_10DE&DEV_2484&SUBSYS_37513842&REV_A1&BUS_8&DEV_0&FN_0.cfg` (written 17:01:07) | 26604 | `97c08bae1484828f93f274a715cd02aa30a6604b0f3db311ada99864ea583bad` |
| `MSIAfterburner.cfg` (16:58:42) | 124 | `defa130668c5023c20f96d40bde20f7c28a754a912fafe7cc3055a854c2e68fb` |
| `Profile1.cfg` … `Profile4.cfg` (P4 at 17:01:05) | 31 | `cade1b0da7d80656613e78583dafaf9aeb0cee9f09b18ccfeb383a97bb99373b` |

Section hashes: P1, P2 and P3 as above (P1+P2+P3 still `45EC7037…DF4BCA`); **P4
`218B777E4DD8D544EE8954E6F85823CFA89CD3FA57E772EF3AA399C1F856171A`**. P4: PowerLimit 100,
CoreClkBoost 0, MemClkBoost 0, every offset 0, no point flagged.

**Result: two untouched stock saves, 18 minutes apart, differ at 38 of 127 points, each by exactly
15 MHz in the base field.** P4 carries the same values as P3 at all 14 points below 800 mV, so P3's 14
changes are this difference, not part of the E2 edit. P4 is also 15 MHz lower at 24 points above 800 mV,
including the top of the curve (1965 → 1950 MHz up to 1137.5 mV). **The cause is not established.**
This shows the stored stock base changed between 16:43 and 17:01; it does not show why, or whether the
driver applies a different curve as a result. N = 1 pair of saves, one card.

**So "stock, code for code" has no single reference on this card.** E2's dose and the disjointness
check depend on which stock save is the reference; both are given below. The choice belongs in the §23
amendment, not here.

#### P4 (stock, saved again) against P1

| mV | P1 base | P4 base | P4 − P1 |
|---:|---:|---:|---:|
| 537.5 | 240 | 255 | +15 |
| 543.75 | 285 | 300 | +15 |
| 550 | 330 | 345 | +15 |
| 556.25 | 375 | 390 | +15 |
| 568.75 | 450 | 465 | +15 |
| 575 | 495 | 510 | +15 |
| 587.5 | 570 | 585 | +15 |
| 593.75 | 600 | 615 | +15 |
| 606.25 | 675 | 690 | +15 |
| 612.5 | 705 | 720 | +15 |
| 656.25 | 915 | 930 | +15 |
| 662.5 | 945 | 960 | +15 |
| 762.5 | 1350 | 1335 | −15 |
| 793.75 | 1440 | 1425 | −15 |
| 900 | 1695 | 1680 | −15 |
| 906.25 | 1710 | 1695 | −15 |
| 931.25 | 1755 | 1740 | −15 |
| 937.5 | 1770 | 1755 | −15 |
| 956.25 | 1800 | 1785 | −15 |
| 975 | 1830 | 1815 | −15 |
| 987.5 | 1845 | 1830 | −15 |
| 1000 | 1860 | 1845 | −15 |
| 1006.25 | 1875 | 1860 | −15 |
| 1012.5 | 1875 | 1860 | −15 |
| 1018.75 | 1890 | 1875 | −15 |
| 1025 | 1890 | 1875 | −15 |
| 1031.25 | 1905 | 1890 | −15 |
| 1037.5 | 1905 | 1890 | −15 |
| 1050 | 1920 | 1905 | −15 |
| 1062.5 | 1935 | 1920 | −15 |
| 1068.75 | 1935 | 1920 | −15 |
| 1087.5 | 1950 | 1935 | −15 |
| 1093.75 | 1950 | 1935 | −15 |
| 1112.5 | 1965 | 1950 | −15 |
| 1118.75 | 1965 | 1950 | −15 |
| 1125 | 1965 | 1950 | −15 |
| 1131.25 | 1965 | 1950 | −15 |
| 1137.5 | 1965 | 1950 | −15 |

38 records differ. Every offset is 0 in both slots, and the other 89 records are identical.

#### P3 against P4: base-field differences

| mV | P4 base | P3 base | P3 offset |
|---:|---:|---:|---:|
| 806.25 | 1470 | 1770 | 0 |
| 812.5 | 1485 | 1770 | −315 |
| 818.75 | 1500 | 1770 | −315 |
| 825 | 1515 | 1770 | −315 |
| 831.25 | 1530 | 1770 | −315 |
| 837.5 | 1545 | 1770 | −315 |
| 843.75 | 1560 | 1770 | −315 |
| 850 | 1575 | 1770 | −315 |
| 856.25 | 1590 | 1770 | −315 |
| 862.5 | 1605 | 1770 | −315 |
| 868.75 | 1620 | 1770 | −315 |
| 875 | 1635 | 1770 | −315 |
| 881.25 | 1650 | 1770 | −315 |
| 887.5 | 1665 | 1770 | −315 |
| 893.75 | 1680 | 1770 | −315 |
| 900 | 1680 | 1770 | −315 |
| 906.25 | 1695 | 1770 | −315 |
| 912.5 | 1710 | 1770 | −315 |
| 918.75 | 1725 | 1770 | −315 |
| 925 | 1740 | 1770 | −315 |
| 931.25 | 1740 | 1770 | −315 |
| 937.5 | 1755 | 1770 | −315 |

22 records. P3's offset is −315 from 812.5 mV up and 0 below. Everywhere else its base matches P4's, including all 14 points ≤ 793.75 mV where P1 differs.

#### E2 dose per point, next-record pairing, against P1 and against P4

Only rows where either dose is nonzero. marks a point the decoder flags in P3, where the file cannot resolve the applied clock. 1237.5 mV, the last record, has no next-record value; its stored sum is 1650 in P3, against 1965 in P1 and 1950 in P4.

| mV | P1 | P4 | P3 | P3 − P1 | P3 − P4 |
|---:|---:|---:|---:|---:|---:|
| 537.5 | 240 | 255 | 255 | +15 | +0 |
| 543.75 | 285 | 300 | 300 | +15 | +0 |
| 550 | 330 | 345 | 345 | +15 | +0 |
| 556.25 | 375 | 390 | 390 | +15 | +0 |
| 568.75 | 450 | 465 | 465 | +15 | +0 |
| 575 | 495 | 510 | 510 | +15 | +0 |
| 587.5 | 570 | 585 | 585 | +15 | +0 |
| 593.75 | 600 | 615 | 615 | +15 | +0 |
| 606.25 | 675 | 690 | 690 | +15 | +0 |
| 612.5 | 705 | 720 | 720 | +15 | +0 |
| 656.25 | 915 | 930 | 930 | +15 | +0 |
| 662.5 | 945 | 960 | 960 | +15 | +0 |
| 762.5 | 1350 | 1335 | 1335 | −15 | +0 |
| 793.75 | 1440 | 1425 | 1425 | −15 | +0 |
| 806.25 | 1470 | 1470 | 1455 | −15 | −15 |
| 812.5 | 1485 | 1485 | 1455 | −30 | −30 |
| 818.75 | 1500 | 1500 | 1455 | −45 | −45 |
| 825 | 1515 | 1515 | 1455 | −60 | −60 |
| 831.25 | 1530 | 1530 | 1455 | −75 | −75 |
| 837.5 | 1545 | 1545 | 1455 | −90 | −90 |
| 843.75 | 1560 | 1560 | 1455 | −105 | −105 |
| 850 | 1575 | 1575 | 1455 | −120 | −120 |
| 856.25 | 1590 | 1590 | 1455 | −135 | −135 |
| 862.5 | 1605 | 1605 | 1455 | −150 | −150 |
| 868.75 | 1620 | 1620 | 1455 | −165 | −165 |
| 875 | 1635 | 1635 | 1455 | −180 | −180 |
| 881.25 | 1650 | 1650 | 1455 | −195 | −195 |
| 887.5 | 1665 | 1665 | 1455 | −210 | −210 |
| 893.75 | 1680 | 1680 | 1455 | −225 | −225 |
| 900 | 1695 | 1680 | 1455 | −240 | −225 |
| 906.25 | 1710 | 1695 | 1455 | −255 | −240 |
| 912.5 | 1710 | 1710 | 1455 | −255 | −255 |
| 918.75 | 1725 | 1725 | 1455 | −270 | −270 |
| 925 | 1740 | 1740 | 1455 | −285 | −285 |
| 931.25 | 1755 | 1740 | 1455 | −300 | −285 |
| 937.5 | 1770 | 1755 | 1455 | −315 | −300 |
| 943.75 | 1770 | 1770 | 1455 | −315 | −315 |
| 950 | 1785 | 1785 | 1470 | −315 | −315 |
| 956.25 | 1800 | 1785 | 1470 | −330 | −315 |
| 962.5 | 1800 | 1800 | 1485 | −315 | −315 |
| 968.75 | 1815 | 1815 | 1500 | −315 | −315 |
| 975 | 1830 | 1815 | 1500 | −330 | −315 |
| 981.25 | 1830 | 1830 | 1515 | −315 | −315 |
| 987.5 | 1845 | 1830 | 1515 | −330 | −315 |
| 993.75 | 1845 | 1845 | 1530 | −315 | −315 |
| 1000 | 1860 | 1845 | 1530 | −330 | −315 |
| 1006.25 | 1875 | 1860 | 1545 | −330 | −315 |
| 1012.5 | 1875 | 1860 | 1545 | −330 | −315 |
| 1018.75 | 1890 | 1875 | 1560 | −330 | −315 |
| 1025 | 1890 | 1875 | 1560 | −330 | −315 |
| 1031.25 | 1905 | 1890 | 1575 | −330 | −315 |
| 1037.5 | 1905 | 1890 | 1575 | −330 | −315 |
| 1043.75 | 1905 | 1905 | 1590 | −315 | −315 |
| 1050 | 1920 | 1905 | 1590 | −330 | −315 |
| 1056.25 | 1920 | 1920 | 1605 | −315 | −315 |
| 1062.5 | 1935 | 1920 | 1605 | −330 | −315 |
| 1068.75 | 1935 | 1920 | 1605 | −330 | −315 |
| 1075 | 1935 | 1935 | 1620 | −315 | −315 |
| 1081.25 | 1935 | 1935 | 1620 | −315 | −315 |
| 1087.5 | 1950 | 1935 | 1620 | −330 | −315 |
| 1093.75 | 1950 | 1935 | 1620 | −330 | −315 |
| 1100 | 1950 | 1950 | 1635 | −315 | −315 |
| 1106.25 | 1950 | 1950 | 1635 | −315 | −315 |
| 1112.5 | 1965 | 1950 | 1635 | −330 | −315 |
| 1118.75 | 1965 | 1950 | 1635 | −330 | −315 |
| 1125 | 1965 | 1950 | 1635 | −330 | −315 |
| 1131.25 | 1965 | 1950 | 1635 | −330 | −315 |
| 1137.5 | 1965 | 1950 | 1635 | −330 | −315 |
| 1143.75 | 1965 | 1965 | 1650 | −315 | −315 |
| 1150 | 1965 | 1965 | 1650 | −315 | −315 |
| 1156.25 | 1965 | 1965 | 1650 | −315 | −315 |
| 1162.5 | 1965 | 1965 | 1650 | −315 | −315 |
| 1168.75 | 1965 | 1965 | 1650 | −315 | −315 |
| 1175 | 1965 | 1965 | 1650 | −315 | −315 |
| 1181.25 | 1965 | 1965 | 1650 | −315 | −315 |
| 1187.5 | 1965 | 1965 | 1650 | −315 | −315 |
| 1193.75 | 1965 | 1965 | 1650 | −315 | −315 |
| 1200 | 1965 | 1965 | 1650 | −315 | −315 |
| 1206.25 | 1965 | 1965 | 1650 | −315 | −315 |
| 1212.5 | 1965 | 1965 | 1650 | −315 | −315 |
| 1218.75 | 1965 | 1965 | 1650 | −315 | −315 |
| 1225 | 1965 | 1965 | 1650 | −315 | −315 |
| 1231.25 | 1965 | 1965 | 1650 | −315 | −315 |

83 rows.

## What this snapshot does not show

- The applied curve at any point. The decode reads the file, not the GPU.
- Any voltage the card actually runs at. Curve voltages are VID codes, not rail measurements.
- Whether the driver accepts these curves as stored. Nothing has been applied from P2, P3 or P4 on this PC.
