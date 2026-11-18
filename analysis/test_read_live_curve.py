"""Checks for tools/afterburner/read_live_curve.py, on a real capture and synthetic edge cases. No GPU.

The fixture is Afterburner's control shared memory read on the 5060 Ti PC on 2026-11-04 with Profile 4
applied: two entries (the AMD iGPU, then the 5060 Ti).
"""

import struct
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "tools" / "afterburner"))
import read_live_curve as live  # noqa: E402

FIXTURE = REPO / "tools" / "afterburner" / "fixtures" / "macm-5060ti-p4-20261104.bin"
STORE = REPO / "data" / "afterburner-profiles" / "5060ti-profiles-20260926-curve3"


def check(condition, message):
    if not condition:
        print(f"[FAIL] {message}")
        raise AssertionError(message)
    print(f"[PASS] {message}")


def refused(function, expect):
    try:
        function()
    except ValueError as exc:
        return expect in str(exc)
    return False


def main():
    data = FIXTURE.read_bytes()
    parsed = live.parse(data)
    gpu = live.pick(parsed, "DEV_2D04")
    check(parsed["version"] == 0x20003 and len(parsed["gpus"]) == 2 and gpu["index"] == 1
          and parsed["gpus"][0]["gpuId"].startswith("VEN_1002"),
          "the capture holds two entries, the AMD iGPU first, and the 5060 Ti is found by its ID, not its position")
    check(len(gpu["points"]) == 127 and gpu["powerLimitPct"] == {"cur": 111, "min": 83, "max": 111, "def": 100}
          and gpu["memoryBoostKhz"]["cur"] == 2500000 and gpu["coreBoostKhz"]["min"] == -502296,
          "the SDK layout reads P4's 111% power limit, +2500 MHz memory, and a core-boost MINIMUM of -502296 kHz")
    at720 = next(p for p in gpu["points"] if p["voltage_mv"] == 720)
    check(at720["base_mhz"] + at720["offset_mhz"] == 2002,
          "P4's 0.720 V point reads 2002 MHz, the full tune's documented floor end")

    points4, settings4 = live.stored_profile(STORE, 4)
    points1, settings1 = live.stored_profile(STORE, 1)
    check(not live.compare(gpu["points"], points4) and not live.compare_settings(gpu, settings4),
          "the live curve matches the stored Profile 4 under the next-record pairing, curve and settings")
    naive = {round(p["voltage_mv"], 3): p for p in points4}
    lagged = sorted(p["voltage_mv"] for p in gpu["points"]
                    if p["offset_mhz"] != naive[round(p["voltage_mv"], 3)]["offset_mhz"])
    check(lagged == [695.0, 925.0, 935.0],
          "read with the STORED pairing, live and file differ only where the offset changes: the one-record lag")
    check(not live.compare(gpu["points"], points1)
          and live.compare_settings(gpu, settings1) == ["memory boost 2500000 kHz live, 0 kHz stored"],
          "Profile 1 shares P4's curve, and the memory offset is what tells them apart")
    points3, _ = live.stored_profile(STORE, 3)
    check(len(live.compare(gpu["points"], points3)) > 50, "stock Profile 3 is a clear mismatch")

    check(live.base_drift(gpu["points"], points4) == (0, 0), "P4's live base equals the stored base on the capture")
    drifted = [dict(p) for p in points4]
    for p in drifted[:96]:
        p["base_mhz"] -= 45
    check(not live.compare(gpu["points"], drifted) and live.base_drift(gpu["points"], drifted) == (96, 45),
          "a 45 MHz base shift at 96 points (the RTX 3070's, 2026-11-04) is reported as drift, never a mismatch")
    offset_changed = [dict(p) for p in points4]
    offset_changed[40]["offset_mhz"] += 15
    check(len(live.compare(gpu["points"], offset_changed)) == 1, "a 15 MHz OFFSET difference is a mismatch")
    shifted = live.next_record_offsets([{"voltage_mv": v, "base_mhz": 0, "offset_mhz": o}
                                        for v, o in ((1, 0), (2, 5), (3, 7))])
    check([p["offset_mhz"] for p in shifted] == [5, 7, 7], "next-record offsets: each from the next point, the last its own")

    check(refused(lambda: live.parse(b"XXXX" + data[4:]), "signature"), "a wrong signature is refused")
    old = bytearray(data)
    struct.pack_into("<I", old, 4, 0x20002)
    check(refused(lambda: live.parse(bytes(old)), "v2.3"), "a layout older than v2.3 is refused")
    check(refused(lambda: live.parse(data[:4000]), "shorter"), "a truncated copy is refused")
    many = bytearray(data)
    struct.pack_into("<I", many, 36 + 3760 + live.VF_POINTS, 300)
    check(refused(lambda: live.parse(bytes(many)), "more than"), "more than 256 curve points is refused")
    check(refused(lambda: live.pick(parsed, "DEV_9999"), "0 GPU entries") and
          refused(lambda: live.pick(parsed, "VEN_"), "2 GPU entries") and
          refused(lambda: live.pick(parsed, "VEN_1002"), "no curve"),
          "no match, two matches, and a GPU with no curve are all refused")

    source = (REPO / "tools" / "afterburner" / "read_live_curve.py").read_text(encoding="utf-8")
    check(source.count("access=mmap.ACCESS_READ") == 2 and "ACCESS_WRITE" not in source
          and "ACCESS_COPY" not in source and "pack_into" not in source,
          "the tool opens the mapping read-only both times and has no write path (its COMMAND field applies settings)")


if __name__ == "__main__":
    main()
