"""Read the V/F curve MSI Afterburner currently holds, from its control shared memory. READ-ONLY.

Usage:
  python tools/afterburner/read_live_curve.py [--gpu DEV_2484] [--json]
  python tools/afterburner/read_live_curve.py --gpu DEV_2484 --compare SNAPSHOT_DIR_OR_VEN_CFG --profile 2

WHY (2026-11-04). On the RTX 3070 PC, the only evidence of which Afterburner profile was in force was the
operator's word, because NVML does not see Afterburner curves. The RTX 3070 PC's Claude session found that
Afterburner publishes its current settings in a named shared mapping, `MACMSharedMemory`; the layout was
then read here from the vendor's own SDK header, installed with Afterburner
(`SDK/Include/MACMSharedMemory.h`), and checked on both cards. Per GPU it holds:
- each curve point as (voltage in µV, "current frequency in KHz (may change with temperature)", frequency
  offset in kHz). The header's own words for the middle field are why two unchanged stock saves can
  differ by 15 MHz;
- the power limit, core clock boost and memory clock boost, each as (current, minimum, maximum, default).
  The core boost minimum is -502296 kHz on both cards, which is the -502 that curve-edited profiles store
  as CoreClkBoost.

WHAT IT IS AND IS NOT. It reports the settings AFTERBURNER holds as current, which the header says it
refreshes after applying settings. It is not a read of the driver's V/F table, not a voltage measurement,
and the stored one-record offset lag that `decode_profiles.py` flags may apply here too (not checked).
The mapping also has a COMMAND field that makes Afterburner apply settings when written. This tool opens
the mapping with read access only (mmap.ACCESS_READ) and never writes.

--compare checks the live curve against one slot of a profile store, point by point:
- the OFFSETS must be identical, taking each stored offset from the NEXT record. Afterburner's live
  memory pairs each point with the file's next offset, which is the one-record lag decode_profiles.py
  flags (see next_record_offsets). Offsets are what a profile sets, and they do not drift;
- the base clocks are NOT compared, only reported. They are the driver's, not the profile's: two
  unchanged stock saves differed by 15 MHz (RTX 3070, 38 points), and one applied profile's live base rose
  by up to 45 MHz in seven minutes (RTX 3070, 96 points), both 2026-11-04. A 15 MHz tolerance, used until
  that evening, reported the second as a mismatch.
Exit codes: 0 match (or a plain read), 1 mismatch, 2 the mapping or GPU cannot be read.
"""

import argparse
import json
import mmap
import struct
import sys
from pathlib import Path

NAME = "MACMSharedMemory"
SIGNATURE = b"MCAM"            # 'MACM' as a little-endian DWORD
HEADER = struct.Struct("<4s8I")  # signature, version, header size, entries, entry size, master, flags, time32, command
# Offsets inside one MACM_SHARED_MEMORY_GPU_ENTRY (v2.3+), from the SDK header's field order:
# 69 DWORDs of controls, then the VF curve (version, flags, points, 256 points of 3 DWORDs, lock index,
# 4 power and 4 thermal tuples of 4 DWORDs), then szGpuId[MAX_PATH].
POWER_LIMIT = 43 * 4           # dwPowerLimitCur/Min/Max/Def
CORE_BOOST = 47 * 4            # dwCoreClockBoostCur/Min/Max/Def
MEMORY_BOOST = 51 * 4          # dwMemoryClockBoostCur/Min/Max/Def
VF_POINTS = 69 * 4 + 8         # dwPoints, after vfCurve.dwVersion and dwFlags
VF_FIRST = VF_POINTS + 4
VF_MAX = 256
GPU_ID = VF_FIRST + VF_MAX * 12 + 4 + 4 + 64 + 4 + 64
GPU_ID_LENGTH = 260


def parse(buffer):
    """Every GPU entry in a copy of the mapping. Raises ValueError on anything malformed."""
    if len(buffer) < HEADER.size:
        raise ValueError("the shared memory is shorter than its header")
    signature, version, header_size, entries, entry_size, *_ = HEADER.unpack_from(buffer, 0)
    if signature != SIGNATURE:
        raise ValueError(f"signature {signature!r} is not Afterburner's control memory (it may be shutting down)")
    if version < 0x20003:
        raise ValueError(f"version {version:#x} predates the V/F curve fields (v2.3)")
    if entry_size < GPU_ID + GPU_ID_LENGTH or len(buffer) < header_size + entries * entry_size:
        raise ValueError("the GPU entries are shorter than the layout this tool reads")
    gpus = []
    for index in range(entries):
        base = header_size + index * entry_size
        count = struct.unpack_from("<I", buffer, base + VF_POINTS)[0]
        if count > VF_MAX:
            raise ValueError(f"entry {index}: {count} curve points, more than the {VF_MAX} the layout allows")
        points = [struct.unpack_from("<IIi", buffer, base + VF_FIRST + 12 * i) for i in range(count)]
        raw_id = buffer[base + GPU_ID: base + GPU_ID + GPU_ID_LENGTH].split(b"\0")[0]
        gpus.append({
            "index": index,
            "gpuId": raw_id.decode("ascii", "replace"),
            "powerLimitPct": dict(zip(("cur", "min", "max", "def"), struct.unpack_from("<4i", buffer, base + POWER_LIMIT))),
            "coreBoostKhz": dict(zip(("cur", "min", "max", "def"), struct.unpack_from("<4i", buffer, base + CORE_BOOST))),
            "memoryBoostKhz": dict(zip(("cur", "min", "max", "def"), struct.unpack_from("<4i", buffer, base + MEMORY_BOOST))),
            "points": [{"voltage_mv": v / 1000, "base_mhz": f / 1000, "offset_mhz": o / 1000} for v, f, o in points],
        })
    return {"version": version, "gpus": gpus}


def read_live():
    """Copy the mapping with read access only. Raises OSError if Afterburner is not running.

    With Afterburner closed the mapping does not exist, and Windows reports that as WinError 87
    ("The parameter is incorrect"), checked on the RTX 3070 PC 2026-11-04; the message says so."""
    try:
        head = mmap.mmap(-1, HEADER.size, tagname=NAME, access=mmap.ACCESS_READ)
    except OSError as exc:
        raise OSError(f"there is no {NAME} shared memory, so Afterburner is not running "
                      f"(or is starting or shutting down); Windows said: {exc}") from exc
    with head:
        _, _, header_size, entries, entry_size, *_ = HEADER.unpack(head[:HEADER.size])
    size = header_size + entries * entry_size
    with mmap.mmap(-1, size, tagname=NAME, access=mmap.ACCESS_READ) as view:
        return bytes(view[:size])


def pick(parsed, gpu):
    matches = [g for g in parsed["gpus"] if gpu.upper() in g["gpuId"].upper()]
    if len(matches) != 1:
        ids = [g["gpuId"] for g in parsed["gpus"]]
        raise ValueError(f"{len(matches)} GPU entries match {gpu!r}; entries are {ids}")
    if not matches[0]["points"]:
        raise ValueError(f"{matches[0]['gpuId']}: Afterburner publishes no curve for this GPU")
    return matches[0]


def next_record_offsets(stored_points):
    """The stored points with each offset taken from the NEXT record (the last keeps its own).

    Afterburner's live memory pairs base[i] with the file's offset[i+1]: checked 2026-11-04 on the
    5060 Ti's Profile 4, where live and file differ at exactly the three points where the offset
    changes (695, 925, 935 mV), each by the next record's offset. That is the one-record lag
    decode_profiles.py flags, seen from Afterburner's own side."""
    shifted = []
    for index, point in enumerate(stored_points):
        following = stored_points[index + 1] if index + 1 < len(stored_points) else point
        shifted.append(dict(point, offset_mhz=following["offset_mhz"]))
    return shifted


def compare(live_points, stored_points):
    """Point-by-point differences against the stored slot under the next-record pairing: the voltage
    points must be the same and every offset identical. The base clock is NOT compared, because it is the
    driver's and moves with card state (see base_drift)."""
    stored = {round(p["voltage_mv"], 3): p for p in next_record_offsets(stored_points)}
    problems = []
    for point in live_points:
        key = round(point["voltage_mv"], 3)
        other = stored.get(key)
        if other is None:
            problems.append(f"{key} mV is in the live curve but not in the stored one")
            continue
        if point["offset_mhz"] != other["offset_mhz"]:
            problems.append(f"{key} mV: offset {point['offset_mhz']:g} live, {other['offset_mhz']:g} stored")
    missing = set(stored) - {round(p["voltage_mv"], 3) for p in live_points}
    problems += [f"{v} mV is in the stored curve but not in the live one" for v in sorted(missing)]
    return problems


def base_drift(live_points, stored_points):
    """How far the live base clocks sit from the stored ones: (points that differ, largest signed
    difference in MHz). Reported, never a mismatch. The base is the driver's "current frequency (may
    change with temperature)" in the SDK header's words, not something a profile sets: two unchanged
    stock saves differed by 15 MHz at 38 points, and on the RTX 3070 the live base of one applied profile
    rose by up to 45 MHz at 96 points between two reads seven minutes apart, a short gemm between them
    (2026-11-04, N = 1)."""
    stored = {round(p["voltage_mv"], 3): p["base_mhz"] for p in stored_points}
    diffs = [p["base_mhz"] - stored[round(p["voltage_mv"], 3)] for p in live_points
             if round(p["voltage_mv"], 3) in stored]
    nonzero = [d for d in diffs if d]
    return len(nonzero), (max(nonzero, key=abs) if nonzero else 0)


def stored_profile(source, slot):
    """One slot's stored triples and settings, as decode_profiles.py reads them, leniently."""
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import decode_profiles
    _, profiles = decode_profiles.load_profiles(Path(source), allow_partial=True, allow_tail=True)
    name = f"Profile{slot}"
    if name not in profiles:
        raise ValueError(f"{source}: no {name} with a curve in the store")
    profile = profiles[name]
    points = [{"voltage_mv": p.voltage_mv, "base_mhz": p.base_mhz, "offset_mhz": p.offset_mhz}
              for p in profile.points]
    return points, {"powerLimitPct": int(float(profile.power_limit_pct)),
                    "memoryBoostKhz": int(float(profile.mem_clk_boost_khz)),
                    "coreBoostKhz": int(float(profile.core_clk_boost_khz))}


def compare_settings(gpu, settings):
    """The slot's power limit and memory offset against the live values. Two slots can share a curve and
    differ only here (the 5060 Ti's P1 and P4, 2026-09-26). Core boost is NOT compared: the 5060 Ti's P4
    stores -502296 kHz, the documented slider minimum, while the live value reads -2500000 kHz, and the
    RTX 3070's P2 stores -502296 while live reads -2800000 (2026-11-04). Both live values equal the
    profile's sentinel curve offset, so the live field is not the stored CoreClkBoost and says nothing
    about whether a stored value is applied on top of the curve."""
    problems = []
    if gpu["powerLimitPct"]["cur"] != settings["powerLimitPct"]:
        problems.append(f"power limit {gpu['powerLimitPct']['cur']}% live, {settings['powerLimitPct']}% stored")
    if gpu["memoryBoostKhz"]["cur"] != settings["memoryBoostKhz"]:
        problems.append(f"memory boost {gpu['memoryBoostKhz']['cur']} kHz live, {settings['memoryBoostKhz']} kHz stored")
    return problems


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--gpu", default="VEN_10DE", help="substring of the GPU ID, e.g. DEV_2484 (RTX 3070)")
    parser.add_argument("--compare", type=Path, help="a profile store directory or VEN cfg")
    parser.add_argument("--profile", type=int, help="the slot to compare against (1-5)")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    try:
        gpu = pick(parse(read_live()), args.gpu)
    except (OSError, ValueError) as exc:
        print(f"Cannot read Afterburner's current curve: {exc}")
        return 2
    if args.json:
        print(json.dumps(gpu, indent=1))
    else:
        offsets = sum(1 for p in gpu["points"] if p["offset_mhz"])
        print(f"{gpu['gpuId']}: {len(gpu['points'])} curve points, {offsets} with a nonzero offset; power limit "
              f"{gpu['powerLimitPct']['cur']}% (default {gpu['powerLimitPct']['def']}%), core boost "
              f"{gpu['coreBoostKhz']['cur'] / 1000:g} MHz, memory boost {gpu['memoryBoostKhz']['cur'] / 1000:g} MHz.")
    if args.compare is None:
        print("This is the curve Afterburner holds as current, read-only. It is not the driver's table and not a voltage.")
        return 0
    if args.profile is None:
        print("--compare needs --profile")
        return 2
    try:
        points, settings = stored_profile(args.compare, args.profile)
        problems = compare_settings(gpu, settings) + compare(gpu["points"], points)
    except (OSError, ValueError) as exc:
        print(f"Cannot read the stored profile: {exc}")
        return 2
    count, largest = base_drift(gpu["points"], points)
    drift = (f"The live base clock differs from the stored one at {count} points, by up to {largest:+g} MHz; "
             f"that is the driver's base moving with card state and is not compared." if count else
             "The live base clocks equal the stored ones.")
    if problems:
        print(f"MISMATCH against Profile{args.profile}: {len(problems)} differences, first {problems[:5]}")
        print(drift)
        return 1
    print(f"MATCH: the live curve has Profile{args.profile}'s offsets at every point, and its power limit and "
          f"memory offset are the slot's. That shows what Afterburner holds, not what the driver applies; "
          f"core boost is not compared.")
    print(drift)
    return 0


if __name__ == "__main__":
    sys.exit(main())
