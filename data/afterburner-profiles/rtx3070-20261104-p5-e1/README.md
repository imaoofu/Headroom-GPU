# RTX 3070 profile store with the P5 E1 candidate, 2026-11-04

**A verbatim copy** of `C:\Program Files (x86)\MSI Afterburner\Profiles\` on the RTX 3070 PC
(`PC-RTX3070`; GA104, `DEV_2484`, `SUBSYS_37513842`). Claude copied it at 23:00:43 local time
(UTC−08:00) on 2026-11-04, after Raymond saved a new E1 candidate to Profile 5. Read-only: nothing was
applied or measured to take it. The earlier snapshot, `../rtx3070-20261104/`, is untouched. **N = 1 card.**

Afterburner 4.6.7 Beta 2, driver 621.01 (frozen).

## Files and hashes

SHA-256 of each file as Afterburner wrote it. Each copy matched the live file byte for byte when taken. The
curve file has CRLF line endings (86 CR bytes).

| file | bytes | written | SHA-256 |
|---|---:|---|---|
| `VEN_10DE&DEV_2484&SUBSYS_37513842&REV_A1&BUS_8&DEV_0&FN_0.cfg` (the curves) | 39861 | 23:00:00 | `61554317ef1e2cfae24f5884a1041293b60072306cb9e9f878bcfb7dfaece23e` |
| `MSIAfterburner.cfg` | 3169 | 23:00:05 | `2d13a352ea1db6d2db6e081e86e5594a494a2bbe998848e1ee92d305eb64843b` |
| `Profile1.cfg` … `Profile5.cfg` (each `[Settings] ProfileContents=1`) | 31 | 16:43:41 / 16:46:20 / 16:59:06 / 17:01:05 / 23:00:00 | `cade1b0da7d80656613e78583dafaf9aeb0cee9f09b18ccfeb383a97bb99373b` |

Git stores these with LF endings, so a checkout's whole-file hash can differ. Compare against the CRLF
form. `MSIAfterburner.cfg` is now 3169 bytes against 125 in the earlier snapshot: Afterburner wrote its
full global settings section (window positions, hotkeys, capture and fan-control defaults). `StartWithWindows=0`
and `UnlockVoltageControl=0` there.

**Section hashes** (`tools/bench-app/Profile-Hash.ps1`, `Get-ProfileSectionHash`):

| sections | hash |
|---|---|
| `Profile1, Profile2, Profile3` | `45EC70378DC399F032992AFBE66A55C7D695F2412CF2F82D2B651B2B06DF4BCA` |
| `Profile1` | `48DD82805EF766187C251A88C6A9CF241FF10131BF1994B13F5A3A5B816DAF2A` |
| `Profile2` | `B9FBC2EAA9C86702762DC962B16439D3E78D90A8C9FB8CECFBB69FC2230806EB` |
| `Profile3` | `0B177D358B81C4A6A6140B86EE7BC41E3A80A0172DC09A8393AEEC80C4A21D84` |
| `Profile4` | `218B777E4DD8D544EE8954E6F85823CFA89CD3FA57E772EF3AA399C1F856171A` |
| `Profile5` | `EF7569F3E2AE62E78A60C6BFD145A534CE0E6A6313BA630607FC318F26A6A21C` |
| `Profile1` … `Profile5` | `DC2C45C54707ED3173ECD66663966D0091C67840D568CBA8FCA51660C844F3F5` |

**P1 to P4 hash exactly as before** (`../rtx3070-20261104/` and its `p4-test-1701/`), so saving P5 did not
change them.

## Slots

| slot | contents (Raymond's description) | PowerLimit | MemClkBoost | CoreClkBoost |
|---|---|---:|---:|---:|
| P1 | stock, saved before any edit | 100 | 0 | 0 |
| P2 | E1 with the floor band at 1110 MHz | 100 | 0 | −502296 |
| P3 | E2 trial, the control | 100 | 0 | −315000 |
| P4 | stock re-save, the 17:01 drift test | 100 | 0 | 0 |
| **P5** | **E1 candidate** (below) | **100** | **0** | **−502296** |

**How P5 was built, as Raymond described it** (relayed by the main Headroom chat): Core −345 MHz applied,
then the range from 750 mV up raised back to stock, a ramp built, and the floor band dragged down.

P5's `CoreClkBoost` is −502296, the slider minimum (`dwCoreClockBoostMin`) that the other curve-edited
slots carry, not −345000. Power limit 100% (220 W default) and memory +0, as in every slot.

## P5 decoded

`python tools/afterburner/decode_profiles.py <this dir> --lenient` (`--json` for every field). 127 points,
450–1237.5 mV on the 6.25 mV grid. "Next" is `base[i] + offset[i+1]`, the pairing the P2 editor screenshot
and Afterburner's live memory support (`../rtx3070-20261104/README.md`). The decoder flags 15 P5 points as
offset boundaries, where "stored" (`base + offset` of one record) is not to be trusted.

| mV | base | offset | stored | **next** | P1 next | P5 − P1 |
|---:|---:|---:|---:|---:|---:|---:|
| 675 | 1005 | −345 | 660 | **660** | 1005 | −345 |
| 681.25 | 1035 | −345 | 690 | **690** | 1035 | −345 |
| 687.5 | 1080 | −345 | 735 | **735** | 1080 | −345 |
| 693.75 | 1110 | −345 | 765 | **765** | 1110 | −345 |
| 700 | 1140 | −345 | 795 | **795** | 1140 | −345 |
| 706.25 | 1155 | −345 | 810 | **810** | 1155 | −345 |
| 712.5 | 1185 | −345 | 840 | **840** | 1185 | −345 |
| 718.75 | 1200 | −345 | 855 | **855** | 1200 | −345 |
| 725 | 1230 | −345 | 885 | **885** | 1230 | −345 |
| 731.25 | 1590 | −345 | 1245 | **885** | 1245 | −360 |
| 737.5 | 1925 | −705 | 1220 | **885** | 1260 | −375 |
| 743.75 | 2465 | −1040 | 1425 | **915** | 1290 | −375 |
| 750 | 1681 | −1550 | 131 | **975** | 1305 | −330 |
| 756.25 | 1343 | −706 | 637 | **1035** | 1320 | −285 |
| 762.5 | 1430 | −308 | 1122 | **1095** | 1350 | −255 |
| 768.75 | 1392 | −335 | 1057 | **1155** | 1365 | −210 |
| 775 | 1455 | −237 | 1218 | **1215** | 1380 | −165 |
| 781.25 | 1383 | −240 | 1143 | **1275** | 1395 | −120 |
| 787.5 | 1449 | −108 | 1341 | **1335** | 1410 | −75 |
| 793.75 | 1485 | −114 | 1371 | **1395** | 1440 | −45 |
| 800 | 1455 | −90 | 1365 | **1455** | 1455 | 0 |
| 806.25 | 1470 | 0 | 1470 | **1470** | 1470 | 0 |
| 812.5 | 1485 | 0 | 1485 | **1485** | 1485 | 0 |

Read under the next-record pairing:

- **Below 725 mV the whole curve is P1 − 345 MHz.** The offset is −345 at every point from 456.25 to
  731.25 mV, and the next-paired clock is P1 − 345 at most points (−330 to −360 where the stored base differs
  from P1's by ±15, the drift seen between the two untouched stock saves). From 450 to 550 mV the next-paired
  clock is 15–30 MHz: P5's stored base there is 360, not P1's 210, minus 345.
- **The floor band is 885 MHz at 725–737.5 mV, then 915 at 743.75.** It is a plateau of three points, not one
  clock across the whole band: the points below 725 follow stock − 345.
- **The ramp is +60 MHz per point** from 743.75 to 800 mV (915, 975, 1035, … 1395, 1455), nine steps over ten points.
- **From 800 mV up P5 equals P1** at 67 of 70 points and is 15 MHz below it at three (the base fields differ
  by −15 there, the same drift). Offset 0 from 806.25 mV.
- **56 of 127 points differ from P1 by more than 15 MHz, all at or below 793.75 mV.**

**The stored base fields in the edited band are not a stock curve.** At 731.25, 737.5 and 743.75 mV they
read 1590, 1925 and 2465 MHz (up to 1175 MHz above P1's base), and 1343–1681 from 750 to 800 mV. Their
offsets compensate under the next-record pairing, which gives the smooth table above. Under the stored
pairing the same records give 131 MHz at 750 mV and 1425 at 743.75, which is not a curve the editor would
draw. That is the case for the next-record reading, not proof of what the driver applies; the live
read-back (`tools/afterburner/read_live_curve.py`) is what checks it.

## Live read-back, 23:20 (no load)

Raymond gave his go in chat. Read with
`python tools/afterburner/read_live_curve.py --gpu DEV_2484 --compare <this dir> --profile N`, Afterburner
running, GPU idle (1% utilisation, 23.6 W before).

1. **Before anything was applied, Afterburner did not hold P1.** Compared against P1 it read MISMATCH, with
   56 nonzero offsets (−345 from 450 mV up) and core boost −1550 MHz. That is P5's state, left in Afterburner
   after Raymond built and saved P5. Whether the driver was applying it is not known.
2. **`MSIAfterburner.exe -profile5`, 23:20:28: MATCH** against P5, offsets at every point, power limit and
   memory offset the slot's. Live base clocks equal the stored ones at every point. Afterburner's own core
   boost read −1550 MHz (not compared by the tool; the file stores −502296 kHz).
3. **`-profile1`, 23:20:42: MATCH** against P1, 0 nonzero offsets, core boost 0. The live base differs from
   the stored one at 4 points, by up to +15 MHz (base drift, not compared). Afterwards: 210 MHz, 18.9 W,
   220 W limit.

The match shows what Afterburner holds, not what the driver applies. The live base matching P5's odd stored
base fields exactly (1590, 1925, 2465 … in the edited band) means those fields are what Afterburner itself
holds, not a decode artifact.

Not yet done: P5 has not been measured under load. No editor screenshot of P5 is in the repository.
