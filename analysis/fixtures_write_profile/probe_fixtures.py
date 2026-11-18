"""Recompute historical reproduction and bounded format evidence. No live access."""

import argparse
import configparser
import hashlib
import json
from pathlib import Path
import struct
import tempfile

import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools" / "afterburner"))
import write_profile as writer  # noqa: E402

HERE = Path(__file__).resolve().parent
SNAPSHOTS = writer.REPO / "data" / "afterburner-profiles"
RTX = SNAPSHOTS / "rtx3070-20261104-p5-e1"


def sha(data):
    return hashlib.sha256(data).hexdigest()


def reproduce():
    source, base = writer.load(RTX, 1)
    result = {}
    with tempfile.TemporaryDirectory() as tmp:
        for slot, name in ((5, "p5"), (3, "p3")):
            spec = writer.read_spec(HERE / f"historical-{name}-offsets.json")
            output = Path(tmp) / f"VEN_10DE_{name}.cfg"
            verification = writer.write(source, 1, spec, output)
            generated = output.read_bytes()
            _, _, actual, points = writer.curve_span(generated, 1)
            _, _, expected, reference = writer.curve_span(base, slot)
            fields = []
            for p, r in zip(points, reference):
                for field, position in (("offset_mhz", 0), ("voltage_mv", 4), ("base_mhz", 8)):
                    a, b = getattr(p, field), getattr(r, field)
                    if a != b:
                        fields.append({"index": p.index, "voltage_mv": p.voltage_mv, "field": field,
                                       "blob_byte_offset": 8 + 12 * p.index + position,
                                       "generated": a, "committed": b, "delta": b - a})
            parser = configparser.ConfigParser(interpolation=None)
            parser.optionxform = str
            parser.read_string(base.decode("utf-8-sig"))
            scalar = {key: {"generated": value, "committed": parser[f"Profile{slot}"][key]}
                      for key, value in parser["Profile1"].items()
                      if key != "VFCurve" and value != parser[f"Profile{slot}"].get(key)}
            result[name] = {
                "source": str(source.relative_to(writer.REPO)), "base_slot": 1, "historical_slot": slot,
                "spec": f"historical-{name}-offsets.json", "base_exact_sha256": sha(base),
                "generated_curve_sha256": sha(actual), "committed_curve_sha256": sha(expected),
                "curve_byte_identical": actual == expected,
                "different_blob_bytes": [i for i, (a, b) in enumerate(zip(actual, expected)) if a != b],
                "different_fields": fields, "scalar_differences": scalar,
                "offsets_all_identical": all(a.offset_mhz == b.offset_mhz for a, b in zip(points, reference)),
                "tail_after_repeat_identical": actual[writer.TAIL + 4:] == expected[writer.TAIL + 4:],
                "verification": verification,
                "limit": "This recipe transcribes historical stored offsets, not a new E2 dose or an independent derivation of editor normalization. Bases and scalar controls are deliberately not transplanted."
            }
    points = lambda slot: writer.curve_span(base, slot)[3]
    result["historical_overlap_threshold_15"] = writer.overlap_report(points(1), points(5), points(3), 15, 800)
    return result


def integrity():
    stores = []
    for path in sorted(SNAPSHOTS.rglob("VEN_10DE*.cfg")):
        data = path.read_bytes()
        parser = configparser.ConfigParser(interpolation=None)
        parser.optionxform = str
        parser.read_string(data.decode("utf-8-sig"))
        curves = []
        for section in parser.sections():
            if not parser[section].get("VFCurve", "").strip():
                continue
            blob = bytes.fromhex(parser[section]["VFCurve"])
            count = struct.unpack_from("<I", blob, 4)[0]
            row = {"section": section, "bytes": len(blob), "header_hex": blob[:8].hex(), "declared_count": count}
            if count == 127:
                row.update({"repeat_matches_last_offset": blob[writer.TAIL:writer.TAIL + 4] == blob[writer.TAIL - 12:writer.TAIL - 8],
                            "nonzero_tail_bytes_after_repeat": sum(b != 0 for b in blob[writer.TAIL + 4:]),
                            "nonzero_tail_positions": [i for i in range(writer.TAIL + 4, len(blob)) if blob[i]],
                            "last_64_bytes_hex": blob[-64:].hex()})
            curves.append(row)
        candidates = {s: [k for k in parser[s] if any(word in k.lower() for word in ("checksum", "crc", "hash", "length", "size"))]
                      for s in parser.sections()}
        stores.append({"path": str(path.relative_to(writer.REPO)), "exact_sha256": sha(data), "curves": curves,
                       "named_integrity_candidates": {s: keys for s, keys in candidates.items() if keys}})
    return {"stores": stores,
            "conclusion": "The fixtures show fixed 3224-byte blobs, a declared count, and the repeated tail offset. No named checksum/length field was found. Nonzero later tail data is opaque and preserved. These observations cannot exclude a checksum or application validation inside opaque data; only Raymond's first controlled live apply can test acceptance."}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    report = {"reproduction": reproduce(), "integrity": integrity()}
    text = json.dumps(report, indent=2) + "\n"
    if args.output:
        # Probe artifacts are restricted to this proposal directory, never snapshots or live stores.
        output = args.output.resolve()
        if not output.is_relative_to(HERE) or output.exists():
            raise ValueError("Use a new probe-output path under this proposal directory.")
        with output.open("x", encoding="utf-8", newline="\n") as stream:
            stream.write(text)
    else:
        print(text, end="")


if __name__ == "__main__":
    main()
