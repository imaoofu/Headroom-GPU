"""Offline writer: patch stored V/F frequency offsets in a copy of an Afterburner store, preserving all other bytes.

Promoted 2026-11-08 from docs/gpt-findings/main-20261107-profile-writer/ (GPT, ebb1f69) after its first live apply
was accepted on the RTX 3070 (docs/section24/live-apply-20261108/, N = 1 card, one apply). It never applies a profile.
"""

import argparse
import configparser
import hashlib
import json
import math
from pathlib import Path
import re
import struct
import sys

REPO = Path(__file__).resolve().parents[2]
# decode_profiles sits beside this file; a script run puts this directory on the path, and the tests in
# analysis/ add it themselves, as test_decode_profiles.py does.
import decode_profiles as decoder

TAIL = 8 + decoder.RECORD_COUNT * decoder.RECORD_SIZE
NOTICE = (
    "This offline writer writes per-point frequency offsets, never voltage; the driver chooses voltage. "
    "It never starts Afterburner, applies profiles, touches NVML or the GPU, or writes shared memory. "
    "Applying its output changes GPU tuning state. Use it only on machines Raymond owns; a friend's PC "
    "may run only the stock protocol. Every generated curve needs OCCT GPU:3D Adaptive, error detection "
    "on, for 10 minutes before measurement, plus any registered checks. "
    "Absolute targets use this BASE file's clocks; live bases drift. Offset boundaries need curve-editor "
    "or live-state readings, never computed applied clocks. One live apply was accepted (RTX 3070, 2026-11-08); file integrity is still unproven."
)


def number(value):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError("Every range and frequency value must be a finite number.")
    try:
        result = float(value)
    except OverflowError as exc:
        raise ValueError("Every range and frequency value must fit a finite number.") from exc
    if not math.isfinite(result):
        raise ValueError("Every range and frequency value must be a finite number.")
    return result


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"The JSON repeats key {key!r}.")
        result[key] = value
    return result


def read_spec(path):
    return json.loads(Path(path).read_text(encoding="utf-8-sig"), object_pairs_hook=unique_object)


def curve_span(data, slot):
    """Find one contiguous hex value without reserializing any INI text."""
    if type(slot) is not int or not 1 <= slot <= 5:
        raise ValueError("The slot must be an integer from 1 to 5.")
    parser = configparser.ConfigParser(interpolation=None, strict=True)
    parser.optionxform = str
    parser.read_string(data.decode("utf-8-sig"))
    name = f"Profile{slot}"
    # ConfigParser.has_option includes DEFAULT inheritance. That is not an explicit slot curve.
    if not parser.has_section(name) or "VFCurve" not in parser._sections[name]:
        raise ValueError(f"The store has no explicit {name} curve.")
    current, found = None, []
    # BOM is part of the original byte stream and is never removed from the output.
    for match in re.finditer(rb"[^\r\n]+", data):
        line = match.group().removeprefix(b"\xef\xbb\xbf")
        section = re.fullmatch(rb"\s*\[([^\]]+)\]\s*", line)
        if section:
            current = section[1].decode("ascii")
        elif current == name:
            value = re.fullmatch(rb"([ \t]*VFCurve[ \t]*=[ \t]*)([0-9A-Fa-f]+)[ \t]*", line)
            if value:
                start = match.start() + len(match.group()) - len(line) + value.start(2)
                found.append((start, start + len(value[2])))
    if len(found) != 1:
        raise ValueError("Exactly one single-line contiguous VFCurve hex value is required.")
    start, end = found[0]
    if parser.get(name, "VFCurve", raw=True) != data[start:end].decode("ascii"):
        raise ValueError("The located curve bytes disagree with the INI parser's explicit option.")
    blob = bytes.fromhex(data[start:end].decode("ascii"))
    points = decoder.decode_hex(blob.hex(), allow_tail=True)
    if blob[TAIL:TAIL + 4] != blob[TAIL - 12:TAIL - 8]:
        raise ValueError("The first tail slot must repeat the last stored offset byte for byte.")
    return start, end, blob, points


def section_body(data, slot):
    """Byte span of one ProfileN section's body: from after its header line to the next header line.

    Added 2026-11-08 for section 24, whose rungs must be stock P1 with only offsets changed, while the slots
    being overwritten carry another curve's bases and scalars (CoreClkBoost -502296 or -315000).
    """
    if type(slot) is not int or not 1 <= slot <= 5:
        raise ValueError("The slot must be an integer from 1 to 5.")
    name = f"Profile{slot}".encode("ascii")
    headers = [(m.start(), m.end(), m.group(1)) for m in
               re.finditer(rb"(?m)^(?:\xef\xbb\xbf)?[ \t]*\[([^\]\r\n]+)\][ \t]*\r?\n", data)]
    found = [i for i, h in enumerate(headers) if h[2] == name]
    if len(found) != 1:
        raise ValueError(f"The store must contain exactly one [Profile{slot}] header line.")
    i = found[0]
    start = headers[i][1]
    end = headers[i + 1][0] if i + 1 < len(headers) else len(data)
    return start, end


def copy_slot(data, from_slot, to_slot):
    """Replace slot to_slot's body with a byte copy of slot from_slot's body. Nothing else changes."""
    if from_slot == to_slot:
        raise ValueError("The source and target slots must differ.")
    src_start, src_end = section_body(data, from_slot)
    dst_start, dst_end = section_body(data, to_slot)
    return data[:dst_start] + data[src_start:src_end] + data[dst_end:]


def verify_copy(original, copied, from_slot, to_slot):
    """Independent check of copy_slot: every byte outside the target body is unchanged, and the target
    body now equals the source body, which itself is unchanged."""
    o_start, o_end = section_body(original, to_slot)
    c_start, c_end = section_body(copied, to_slot)
    if original[:o_start] + original[o_end:] != copied[:c_start] + copied[c_end:]:
        raise ValueError("Bytes outside the target slot's body changed during the slot copy.")
    s_start, s_end = section_body(original, from_slot)
    cs_start, cs_end = section_body(copied, from_slot)
    if original[s_start:s_end] != copied[cs_start:cs_end] or copied[c_start:c_end] != original[s_start:s_end]:
        raise ValueError("The target slot's body is not an exact copy of the unchanged source slot's body.")
    if curve_span(copied, to_slot)[3] != curve_span(original, from_slot)[3]:
        raise ValueError("The copied slot does not decode to the source slot's points.")


def load(source, slot):
    source = Path(source)
    if source.is_dir():
        candidates = list(source.glob("VEN_10DE*.cfg"))
        if len(candidates) != 1:
            raise ValueError("The snapshot must contain exactly one VEN_10DE cfg.")
        source = candidates[0]
    if not source.name.startswith("VEN_10DE") or source.suffix.lower() != ".cfg":
        raise ValueError("The input must be an NVIDIA VEN_10DE cfg or snapshot directory.")
    data = source.read_bytes()
    curve_span(data, slot)
    return source.resolve(), data


def compile_edits(points, spec):
    """Ranges address STORED records. Never silently shift to the next-record model."""
    if not isinstance(spec, dict) or set(spec) != {"edits"}:
        raise ValueError("The spec must contain only an edits list.")
    if not isinstance(spec["edits"], list) or not spec["edits"]:
        raise ValueError("The edits list must be nonempty.")
    ranges, expected = [], {}
    for edit in spec["edits"]:
        if not isinstance(edit, dict):
            raise ValueError("Each edit must be an object.")
        mode = edit.get("mode")
        field = "offset_mhz" if mode == "set_offset" else "target_mhz"
        if mode not in ("set_offset", "target_clock", "flat_top") or set(edit) != {"mode", "lo_mv", "hi_mv", field}:
            raise ValueError("An edit needs a known mode, explicit lo_mv and hi_mv, and its frequency value only.")
        lo, hi, value = number(edit["lo_mv"]), number(edit["hi_mv"]), number(edit[field])
        if lo > hi or any(max(lo, a) <= min(hi, b) for a, b in ranges):
            raise ValueError("Edit ranges must be ordered internally and must not overlap, including endpoints.")
        if mode == "flat_top" and hi < points[-1].voltage_mv:
            raise ValueError("A flat_top range must include every point at or above lo_mv through the last voltage.")
        selected = [p for p in points if lo <= p.voltage_mv <= hi]
        if not selected:
            raise ValueError("Every edit range must match at least one stored point.")
        for point in selected:
            offset = value if mode == "set_offset" else value - point.base_mhz
            try:
                packed = struct.pack("<f", offset)
            except (OverflowError, struct.error) as exc:
                raise ValueError("The computed offset does not fit float32.") from exc
            if not math.isfinite(struct.unpack("<f", packed)[0]):
                raise ValueError("The computed offset is nonfinite in float32.")
            expected[point.index] = packed
        ranges.append((lo, hi))
    return expected


def render(data, slot, spec):
    start, _, blob, points = curve_span(data, slot)
    expected = compile_edits(points, spec)
    patched = bytearray(data)
    for index, packed in expected.items():
        positions = [8 + index * 12]
        if index == decoder.RECORD_COUNT - 1:
            positions.append(TAIL)
        for position in positions:
            # Preserve the spelling of every untouched hex byte, including letter case.
            for j in range(4):
                if blob[position + j] != packed[j]:
                    location = start + 2 * (position + j)
                    old = data[location:location + 2]
                    digits = f"{packed[j]:02x}".encode("ascii")
                    if old.isupper():
                        digits = digits.upper()
                    patched[location:location + 2] = digits
    return bytes(patched)


def verify(original, candidate, slot, spec):
    """Independent postcondition check; does not call render or trust a writer's change list."""
    start, end, before, old = curve_span(original, slot)
    new_start, new_end, after, new = curve_span(candidate, slot)
    if len(original) != len(candidate) or (start, end) != (new_start, new_end):
        raise ValueError("The store length or curve location changed.")
    expected = compile_edits(old, spec)
    allowed = set()
    for index, packed in expected.items():
        position = 8 + index * 12
        if after[position:position + 4] != packed:
            raise ValueError(f"The requested offset was not written at {old[index].voltage_mv:g} mV.")
        allowed.update(range(start + 2 * position, start + 2 * (position + 4)))
    if decoder.RECORD_COUNT - 1 in expected:
        allowed.update(range(start + 2 * TAIL, start + 2 * (TAIL + 4)))
    outside = [i for i, (a, b) in enumerate(zip(original, candidate)) if a != b and i not in allowed]
    if outside:
        raise ValueError(f"Bytes outside the specified offset fields changed, first file byte {outside[0]}.")
    changes = [{"index": a.index, "voltage_mv": a.voltage_mv,
                "old_offset_mhz": a.offset_mhz, "new_offset_mhz": b.offset_mhz}
               for a, b in zip(old, new) if a.offset_mhz != b.offset_mhz]
    edges = lambda ps: {(a.voltage_mv, b.voltage_mv) for a, b in zip(ps, ps[1:]) if a.offset_mhz != b.offset_mhz}
    before_next, after_next = decoder.next_record_pairing(old), decoder.next_record_pairing(new)
    model_outside = [p.voltage_mv for p, a, b in zip(old, before_next, after_next)
                     if a != b and p.index not in expected]
    return {"changes": changes, "selected_count": len(expected),
            "changed_file_bytes": sum(a != b for a, b in zip(original, candidate)),
            "outside_spec_changed": False,
            "tail_slot_changed": before[TAIL:TAIL + 4] != after[TAIL:TAIL + 4],
            "created_boundaries_mv": sorted(edges(new) - edges(old)),
            "all_boundaries_mv": sorted(edges(new)),
            "next_pair_changes_outside_spec_mv": model_outside}


def destination(source, output):
    # A colon below the drive anchor names an NTFS alternate data stream, not a new file.
    raw_output = Path(output)
    if any(":" in part for part in raw_output.parts if part != raw_output.anchor):
        raise ValueError("Alternate data streams and colons below the drive anchor are forbidden.")
    source, output = Path(source).resolve(), Path(output).resolve()
    if any(":" in part for part in output.parts if part != output.anchor):
        raise ValueError("The resolved output must be an ordinary file, not an alternate data stream.")
    parts = {p.casefold() for p in output.parts}
    main_checkout = REPO.resolve()  # whichever checkout this tool runs from, on either PC
    if output == source or output.exists():
        raise ValueError("The output must be a new file, never the input or an existing file.")
    if (parts & {"profiles", "msi afterburner", "program files", "program files (x86)", "data"}
            or output.is_relative_to(main_checkout)):
        raise ValueError("Output into data, the main checkout, install directories, or Profiles folders is forbidden.")
    if not output.name.startswith("VEN_10DE") or output.suffix.lower() != ".cfg":
        raise ValueError("The new output must have a VEN_10DE*.cfg filename for round-trip decoding.")
    if not output.parent.is_dir():
        raise ValueError("Create an offline output directory before running the writer.")
    return output


def write(source, slot, spec, output, from_slot=None):
    source, original = load(source, slot)
    output = destination(source, output)
    copied_from = None
    if from_slot is not None:
        copied = copy_slot(original, from_slot, slot)
        verify_copy(original, copied, from_slot, slot)
        copied_from = {"from_slot": from_slot,
                       "input_sha256": hashlib.sha256(original).hexdigest(),
                       "after_copy_sha256": hashlib.sha256(copied).hexdigest()}
        # From here on the edit is checked against the copied store, so verify() still proves that only
        # offset fields changed relative to an exact copy of the source slot.
        original = copied
    candidate = render(original, slot, spec)
    verify(original, candidate, slot, spec)
    # Exclusive creation also prevents overwriting through existing symlinks or hard links.
    created = False
    try:
        with output.open("xb") as stream:
            created = True
            stream.write(candidate)
        actual = output.read_bytes()
        if actual != candidate:
            raise ValueError("Read-back bytes differ from the verified candidate.")
        report = verify(original, actual, slot, spec)
        _, decoded = decoder.load_profiles(output, allow_partial=True, allow_tail=True)
        if (f"Profile{slot}" not in decoded
                or decoded[f"Profile{slot}"].points != curve_span(actual, slot)[3]):
            raise ValueError("The existing decoder did not recover every verified output point exactly.")
    except Exception:
        if created:
            output.unlink()
        raise
    report["sha256"] = hashlib.sha256(actual).hexdigest()
    report["copied_from"] = copied_from
    return report


def overlap_report(base, first, second, threshold=0, protected_through=None):
    """Compare already decoded tuples on identical grids; no tolerance for offsets or records."""
    threshold = number(threshold)
    if threshold < 0:
        raise ValueError("The clock-change threshold must be nonnegative.")
    if protected_through is not None:
        protected_through = number(protected_through)
    grid = tuple(p.voltage_mv for p in base)
    if any(tuple(p.voltage_mv for p in ps) != grid for ps in (first, second)):
        raise ValueError("All three profiles must have the same voltage grid.")
    report = {}
    for metric in ("stored_offsets", "stored_records", "next_record_clock"):
        def changed(ps):
            if metric == "next_record_clock":
                return {v for v, a, b in zip(grid, decoder.next_record_pairing(base), decoder.next_record_pairing(ps))
                        if a is not None and b is not None and abs(a - b) > threshold}
            if metric == "stored_offsets":
                return {v for v, a, b in zip(grid, base, ps) if a.offset_mhz != b.offset_mhz}
            return {v for v, a, b in zip(grid, base, ps)
                    if (a.offset_mhz, a.base_mhz) != (b.offset_mhz, b.base_mhz)}
        a, b = changed(first), changed(second)
        report[metric] = {"first_changed_mv": sorted(a), "second_changed_mv": sorted(b),
                          "overlap_mv": sorted(a & b), "disjoint": not bool(a & b),
                          "second_protected_changes_mv": sorted(v for v in b if protected_through is not None and v <= protected_through)}
    report["next_record_threshold_mhz"] = threshold
    report["next_record_omitted_last_mv"] = grid[-1]
    return report


def print_report(report):
    copied = report.get("copied_from")
    if copied:
        print(f"Before editing, the target slot's whole body was replaced by an exact byte copy of Profile{copied['from_slot']}'s "
              f"body (curve, bases and scalars, including CoreClkBoost). Every other byte of the store is unchanged. "
              f"The offset changes below are counted against that copy, not against the target slot's old contents.")
    changes = report["changes"]
    if changes:
        print(f"Changed {len(changes)} stored offset points from {changes[0]['voltage_mv']:g} to {changes[-1]['voltage_mv']:g} mV.")
    else:
        print("Changed zero stored offset points.")
    for point in changes:
        print(f"At {point['voltage_mv']:g} mV (record {point['index']}), the offset changed from "
              f"{point['old_offset_mhz']:+g} to {point['new_offset_mhz']:+g} MHz.")
    print(f"Selected {report['selected_count']} stored records; {report['changed_file_bytes']} file bytes changed. "
          "Every byte outside the specified offset fields and the tied tail slot is identical to the input.")
    print(f"The tied tail offset slot {'changed' if report['tail_slot_changed'] else 'did not change'}.")
    created = report["created_boundaries_mv"]
    print(f"The edit created {len(created)} offset boundaries.")
    for left, right in report["all_boundaries_mv"]:
        kind = "new" if (left, right) in created else "existing"
        print(f"The {kind} boundary is between {left:g} and {right:g} mV; both sides are flagged by the decoder. "
              "Read applied clocks from the curve editor or live state, never compute them here.")
    print(f"Under the observed next-record pairing, changed clock points outside the stored-record ranges are "
          f"{report['next_pair_changes_outside_spec_mv']} mV. Stored-byte isolation does not certify live-region isolation.")
    print(f"The existing decoder recovered the written file. Its exact-byte SHA-256 is {report['sha256']}.")


def main(argv=None):
    print(NOTICE)
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    writer = commands.add_parser("write")
    writer.add_argument("source", type=Path)
    writer.add_argument("--slot", type=int, required=True)
    writer.add_argument("--spec", type=Path, required=True)
    writer.add_argument("--output", type=Path, required=True)
    writer.add_argument("--from-slot", type=int,
                        help="first replace the target slot's body with an exact copy of this slot's body")
    compare = commands.add_parser("compare")
    compare.add_argument("base", type=Path)
    compare.add_argument("--slot", type=int, required=True)
    for label in ("first", "second"):
        compare.add_argument(f"--{label}", type=Path, required=True)
        compare.add_argument(f"--{label}-slot", type=int, required=True)
    compare.add_argument("--threshold-mhz", type=float, default=0)
    compare.add_argument("--protected-through-mv", type=float)
    args = parser.parse_args(argv)
    try:
        if args.command == "write":
            print_report(write(args.source, args.slot, read_spec(args.spec), args.output, args.from_slot))
        else:
            points = lambda path, slot: curve_span(load(path, slot)[1], slot)[3]
            report = overlap_report(points(args.base, args.slot), points(args.first, args.first_slot),
                                    points(args.second, args.second_slot), args.threshold_mhz, args.protected_through_mv)
            for metric in ("stored_offsets", "stored_records", "next_record_clock"):
                row = report[metric]
                print(f"For {metric}, the first curve changes {len(row['first_changed_mv'])} points and the second "
                      f"changes {len(row['second_changed_mv'])} points; overlap is {row['overlap_mv']} mV "
                      f"and disjointness is {row['disjoint']}.")
                print(f"The second curve's changed points through the protected voltage are {row['second_protected_changes_mv']} mV.")
            print(f"The next-record clock report uses a strict greater-than {args.threshold_mhz:g} MHz threshold, "
                  f"omits the last point at {report['next_record_omitted_last_mv']:g} mV, and is a file model, "
                  "not a measurement of applied clocks or an A5b live check.")
        return 0
    except (OSError, ValueError, configparser.Error) as exc:
        print(f"The offline operation failed: {exc}")
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
