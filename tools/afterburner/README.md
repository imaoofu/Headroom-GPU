# tools/afterburner — read-only profile decoder

**It reads files only.** It never starts Afterburner, applies a profile, or touches NVML or the
GPU.

## `read_live_curve.py`: the curve Afterburner holds now (added 2026-11-04)

Reads Afterburner's control shared memory (`MACMSharedMemory`), **read-only**, using the layout in the vendor's
SDK header installed with Afterburner (`SDK/Include/MACMSharedMemory.h`). Found by the RTX 3070 PC's session.
`--compare <store> --profile N` checks the live state against a slot: offsets identical under the next-record
pairing, power limit and memory offset equal. **Base clocks are reported, not compared**: they are the driver's
and moved by up to +45 MHz at 96 points in seven minutes on the RTX 3070 (2026-11-04, N = 1), after a 15 MHz
tolerance had been set from two stock saves the same day. Core boost is reported but
not compared.

```
python tools/afterburner/read_live_curve.py --gpu DEV_2484
python tools/afterburner/read_live_curve.py --gpu DEV_2484 --compare data/afterburner-profiles/rtx3070-20261104 --profile 1
```

**The mapping has a COMMAND field that makes Afterburner apply settings when written.** The tool opens it with
`mmap.ACCESS_READ` only, and `analysis/test_read_live_curve.py` fails if a write path appears. It reports what
Afterburner holds, which is not a read of the driver's table and not a voltage.

Two things it showed on the 5060 Ti's Profile 4: live and file differ, under the stored pairing, only where the
offset changes (695, 925, 935 mV), so Afterburner's own state uses the next-record pairing; and P1 and P4 share a
curve, so the memory offset is what tells them apart.

**The apply test on the RTX 3070, 2026-11-04** (that PC's session, no load):
- **While Afterburner runs, live memory follows `-profileN`, with or without `-q`.** `-profile2` gave a MATCH
  against P2 and a 23-difference MISMATCH against P1. `-profile1 -q` sent to a running Afterburner left it
  running, and live memory then matched P1.
- **With Afterburner closed there is no mapping** (Windows reports WinError 87; the tool now says
  "Afterburner is not running"). So a `-q` apply from a closed state cannot be witnessed when it is
  applied. Starting Afterburner afterwards read P2, the profile applied while closed. That fits the apply
  having reached the driver, but Afterburner may simply restore its own last state, and the two were not
  told apart. **To witness an apply, keep Afterburner running.**
- **The live core boost is the profile's sentinel curve offset, not its stored `CoreClkBoost`:** −2800 MHz
  under the 3070's P2 (stored −502296 kHz), as −2500 under the 5060 Ti's P4. It does not show whether a
  stored core boost is applied on top of the curve.

`decode_profiles.py` decodes the `VFCurve` hex in an NVIDIA `VEN_*.cfg` profile store, or in a
snapshot directory under `data/afterburner-profiles/`. The format is in
`docs/AFTERBURNER-PROFILES.md`: an 8-byte header, 127 real (offset, voltage mV, base MHz) float32
records, then a tail whose first slot repeats the last offset.

```
python tools/afterburner/decode_profiles.py <snapshot dir or VEN cfg>
python tools/afterburner/decode_profiles.py <snapshot dir> --verify-rung B   # or C
python tools/afterburner/decode_profiles.py <snapshot dir or VEN cfg> --json
```

**Where the stored offset changes value, `base + offset` is not the applied clock.** Rung B's
845 mV point is stored as (+176, 2362), which sums to 2538, while the curve editor shows 2362. So
the decoder flags both sides of every offset change and sets `applied_mhz` to null there. The raw
sum stays in `raw_sum_mhz`. **At a flagged point, trust the curve editor, not this tool.**

**`--verify-rung` runs the five pre-run checks from `REGISTERED-PREDICTIONS.md` §1** and prints
each verdict. **Check 3 fails at 650–690 mV for any raised rung.** That comes from how the
check was registered (P4 is stock there), not from the build. So the command exits nonzero even for
a correctly built rung: read the five lines rather than the exit code. Check 5 needs a snapshot
README with a matching hash, so **snapshot the profile store first, then verify the snapshot**.

**Limits:** it reports what the file stores, not what the driver runs. The rung B README records
a runtime disagreement at 845–860 mV that no file decode can resolve. It measures nothing about
voltage on the rail.

Tests: `analysis/test_decode_profiles.py`, run by `python run_tests.py`. Written by GPT (Job 11);
reviewed 2026-09-22.
