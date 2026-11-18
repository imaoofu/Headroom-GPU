"""Offline regression and mutation tests. All writes use TemporaryDirectory."""

import contextlib
import io
import os
from pathlib import Path
import struct
import tempfile
import sys
import unittest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "tools" / "afterburner"))
sys.path.insert(0, str(HERE / "fixtures_write_profile"))
import write_profile as writer  # noqa: E402

SNAPSHOTS = writer.REPO / "data" / "afterburner-profiles"
RTX = SNAPSHOTS / "rtx3070-20261104-p5-e1"
BLACKWELL = SNAPSHOTS / "5060ti-profiles-20260926-curve3"


def edit(mode="set_offset", lo=700, hi=743.75, value=-123.25):
    return {"edits": [{"mode": mode, "lo_mv": lo, "hi_mv": hi,
                       "offset_mhz" if mode == "set_offset" else "target_mhz": value}]}


class WriterTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source, cls.data = writer.load(RTX, 1)

    def test_inclusive_fractional_range_and_byte_diff(self):
        spec = edit()
        output = writer.render(self.data, 1, spec)
        start, _, old, points = writer.curve_span(self.data, 1)
        _, _, new, after = writer.curve_span(output, 1)
        selected = [p.index for p in points if 700 <= p.voltage_mv <= 743.75]
        self.assertEqual(len(selected), 8)
        for p in after:
            self.assertEqual(p.offset_mhz, -123.25 if p.index in selected else 0)
        allowed = {i for j in selected for i in range(start + 2 * (8 + j * 12), start + 2 * (12 + j * 12))}
        self.assertTrue({i for i, (a, b) in enumerate(zip(self.data, output)) if a != b} <= allowed)
        self.assertEqual(len(output), len(self.data))
        for p in points:
            pos = 8 + p.index * 12
            self.assertEqual(old[pos + 4:pos + 12], new[pos + 4:pos + 12])
        self.assertEqual(old[writer.TAIL:], new[writer.TAIL:])
        report = writer.verify(self.data, output, 1, spec)
        self.assertEqual(report["created_boundaries_mv"], [(693.75, 700), (743.75, 750)])
        self.assertEqual(report["next_pair_changes_outside_spec_mv"], [693.75])
        self.assertTrue(all(p.applied_mhz is None for p in after if p.offset_boundary))

    def test_absolute_targets_use_original_bases_and_float32(self):
        spec = edit("target_clock", 700, 712.5, 999.1)
        output = writer.render(self.data, 1, spec)
        old = writer.curve_span(self.data, 1)[3]
        new = writer.curve_span(output, 1)[3]
        for a, b in zip(old, new):
            if 700 <= a.voltage_mv <= 712.5:
                expected = struct.unpack("<f", struct.pack("<f", 999.1 - a.base_mhz))[0]
                self.assertEqual(b.offset_mhz, expected)
                self.assertEqual(a.base_mhz, b.base_mhz)
                self.assertLess(abs(b.raw_sum_mhz - 999.1), 0.0001)

    def test_flat_top_and_tied_tail(self):
        spec = edit("flat_top", 1200, 1237.5, 1600)
        output = writer.render(self.data, 1, spec)
        _, _, blob, points = writer.curve_span(output, 1)
        self.assertTrue(all(p.raw_sum_mhz == 1600 for p in points if p.voltage_mv >= 1200))
        self.assertEqual(blob[writer.TAIL:writer.TAIL + 4], blob[writer.TAIL - 12:writer.TAIL - 8])
        self.assertEqual(blob[writer.TAIL + 4:], writer.curve_span(self.data, 1)[2][writer.TAIL + 4:])
        self.assertTrue(writer.verify(self.data, output, 1, spec)["tail_slot_changed"])

    def test_schema_and_awkward_range_rejections(self):
        bad = [edit(lo=700, hi=699), edit(lo=700.1, hi=700.2), edit(value=float("nan")),
               edit(value=True), edit(value=1e100), edit(value=10**500), edit("unknown"), edit("flat_top", 700, 800, 900),
               {"edits": []}, {"edits": [dict(edit()["edits"][0], typo=1)]}]
        bad.append({"edits": [edit(lo=700, hi=710)["edits"][0], edit(lo=710, hi=720)["edits"][0]]})
        # Overlapping continuous ranges are rejected even if the overlap has no grid point.
        bad.append({"edits": [edit(lo=700, hi=704)["edits"][0], edit(lo=703, hi=706.25)["edits"][0]]})
        for spec in bad:
            with self.subTest(spec=spec), self.assertRaises(ValueError):
                writer.render(self.data, 1, spec)
        good = {"edits": [edit(lo=706.25, hi=706.25)["edits"][0], edit(lo=700, hi=700)["edits"][0]]}
        self.assertEqual(len(writer.verify(self.data, writer.render(self.data, 1, good), 1, good)["changes"]), 2)

    def test_preserves_bom_comments_crlf_other_slots_and_hex_case(self):
        data = b"\xef\xbb\xbf; preserve me\r\n" + self.data.replace(b"\r\n", b"\n").replace(b"\n", b"\r\n")
        start, end, _, _ = writer.curve_span(data, 1)
        data = data[:start] + data[start:end].upper() + data[end:]
        result = writer.render(data, 1, edit())
        writer.verify(data, result, 1, edit())
        self.assertEqual(data[:start], result[:start])
        self.assertEqual(data[end:], result[end:])
        self.assertEqual(data.count(b"\r\n"), result.count(b"\r\n"))

    def test_malformed_input_and_unknown_header_are_rejected(self):
        start, end, _, _ = writer.curve_span(self.data, 1)
        variants = [self.data[:start] + b"F" + self.data[start + 1:],
                    self.data[:end - 2] + self.data[end:],
                    self.data + b"\n[Profile1]\nVFCurve=00\n"]
        # Wrong tail, NaN fields and nonascending voltages.
        for offset, value in ((writer.TAIL, 7), (8, float("nan")), (8 + 12 + 4, 450)):
            data = bytearray(self.data)
            at = start + 2 * offset
            data[at:at + 8] = struct.pack("<f", value).hex().encode()
            variants.append(bytes(data))
        for data in variants:
            with self.subTest(length=len(data)), self.assertRaises((ValueError, writer.configparser.Error)):
                writer.curve_span(data, 1)

    def test_new_file_roundtrip_and_no_overwrite(self):
        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp) / "VEN_10DE_proposal.cfg"
            report = writer.write(RTX, 1, edit(), output)
            self.assertEqual(len(report["changes"]), 8)
            self.assertEqual(writer.decoder.load_profiles(output, allow_partial=True, allow_tail=True)[1]["Profile1"].at(700).offset_mhz, -123.25)
            with self.assertRaises(ValueError):
                writer.write(RTX, 1, edit(), output)
            with self.assertRaises(ValueError):
                writer.write(RTX, 1, edit(), self.source)
        self.assertEqual(self.source.read_bytes(), self.data)

    def test_forbidden_destinations_and_existing_aliases(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for folder in ("Profiles", "profiles", "MSI Afterburner", "Program Files (x86)", "data"):
                path = root / folder / "VEN_10DE.cfg"
                path.parent.mkdir(exist_ok=True)
                with self.subTest(folder=folder), self.assertRaises(ValueError):
                    writer.destination(self.source, path)
                self.assertFalse(path.exists())
            existing = root / "VEN_10DE.cfg"
            existing.write_bytes(b"do not replace")
            with self.assertRaises(ValueError):
                writer.destination(self.source, existing)
            self.assertEqual(existing.read_bytes(), b"do not replace")

    def test_json_bom_and_duplicate_keys(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "spec.json"
            path.write_bytes(b'\xef\xbb\xbf{"edits": [], "edits": []}')
            with self.assertRaises(ValueError):
                writer.read_spec(path)
            path.write_bytes(b'\xef\xbb\xbf{"edits": []}')
            self.assertEqual(writer.read_spec(path), {"edits": []})

    def test_ini_inheritance_and_continuation_cannot_fool_roundtrip(self):
        hex_value = writer.curve_span(self.data, 1)[2].hex().encode()
        cases = [b"[DEFAULT]\nVFCurve=" + hex_value + b"\n[Profile1]\nPowerLimit=100\nCoreClkBoost=0\nMemClkBoost=0\nFoo=ignored\n    VFCurve=" + hex_value,
                 b"[Profile1]\nPowerLimit=100\nCoreClkBoost=0\nMemClkBoost=0\nVFCurve=" + hex_value + b"\n    ABCD"]
        for data in cases:
            with self.assertRaises(ValueError):
                writer.curve_span(data, 1)

    @unittest.skipUnless(os.name == "nt", "NTFS alternate streams are a Windows path hazard")
    def test_windows_alternate_stream_is_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp) / "VEN_10DE_base.cfg"
            base.write_bytes(self.data)
            ads = str(base) + ":VEN_10DE.cfg"
            with self.assertRaises(ValueError):
                writer.write(base, 1, edit(), ads)
            self.assertFalse(Path(ads).exists())
            self.assertEqual(base.read_bytes(), self.data)

    def test_5060_fixture_and_noop(self):
        _, data = writer.load(BLACKWELL, 3)
        output = writer.render(data, 3, edit(lo=700, hi=800, value=0))
        self.assertEqual(data, output)
        self.assertEqual(writer.verify(data, output, 3, edit(lo=700, hi=800, value=0))["changes"], [])
        for slot in range(1, 6):
            _, data = writer.load(BLACKWELL, slot)
            spec = edit(lo=1240, hi=1240, value=-137.5)
            writer.verify(data, writer.render(data, slot, spec), slot, spec)

    def test_disjointness_uses_named_metrics_and_strict_threshold(self):
        points = lambda slot: writer.curve_span(self.data, slot)[3]
        report = writer.overlap_report(points(1), points(5), points(3), 15, 800)
        row = report["next_record_clock"]
        self.assertEqual((len(row["first_changed_mv"]), len(row["second_changed_mv"])), (56, 68))
        self.assertTrue(row["disjoint"])
        self.assertEqual(row["second_protected_changes_mv"], [])
        self.assertFalse(report["stored_records"]["disjoint"])
        overlap = writer.overlap_report(points(1), points(5), points(5), 15)
        self.assertFalse(overlap["stored_offsets"]["disjoint"])
        self.assertEqual(len(overlap["next_record_clock"]["overlap_mv"]), 56)
        with self.assertRaises(ValueError):
            writer.overlap_report(points(1), points(5)[:-1], points(3))

    def test_cli_reports_complete_changes_and_boundaries(self):
        with tempfile.TemporaryDirectory() as tmp:
            spec = Path(tmp) / "spec.json"
            spec.write_text(writer.json.dumps(edit()), encoding="utf-8")
            output = Path(tmp) / "VEN_10DE.cfg"
            text = io.StringIO()
            with contextlib.redirect_stdout(text):
                status = writer.main(["write", str(RTX), "--slot", "1", "--spec", str(spec), "--output", str(output)])
            self.assertEqual(status, 0)
            self.assertIn("Changed 8 stored offset points", text.getvalue())
            self.assertIn("693.75 and 700", text.getvalue())
            self.assertIn("never voltage", text.getvalue())
            self.assertIn("outside", text.getvalue())
            text.getvalue().encode("ascii")

    def test_historical_reproduction_is_a_recorded_failure(self):
        import probe_fixtures
        report = probe_fixtures.reproduce()
        for name, count in (("p5", 32), ("p3", 55)):
            row = report[name]
            self.assertFalse(row["curve_byte_identical"])
            self.assertTrue(row["offsets_all_identical"])
            self.assertTrue(row["tail_after_repeat_identical"])
            self.assertEqual(len(row["different_fields"]), count)
            self.assertTrue(all(p["field"] == "base_mhz" for p in row["different_fields"]))
        self.assertEqual(report["p5"]["different_fields"][0], {
            "index": 0, "voltage_mv": 450, "field": "base_mhz", "blob_byte_offset": 16,
            "generated": 210, "committed": 360, "delta": 150})
        self.assertEqual(report["p3"]["scalar_differences"], {
            "CoreClkBoost": {"generated": "0", "committed": "-315000"}})

    def test_mutation_proof_temporary_source_copies(self):
        source = Path(writer.__file__).read_text(encoding="utf-8")
        mutations = {
            "off-by-one upper endpoint": ("lo <= p.voltage_mv <= hi", "lo <= p.voltage_mv < hi", edit()),
            "wrong tail slot": ("positions.append(TAIL)", "positions.append(TAIL + 4)", edit(lo=1237.5, hi=1237.5)),
            "write outside spec": ("patched = bytearray(data)", "patched = bytearray(data)\n    patched[-1] ^= 1", edit()),
            "mis-ordered float fields": ("positions = [8 + index * 12]", "positions = [8 + index * 12 + 8]", edit()),
        }
        with tempfile.TemporaryDirectory() as tmp:
            for label, (old, new, spec) in mutations.items():
                self.assertEqual(source.count(old), 1)
                path = Path(tmp) / (label.replace(" ", "_") + ".py")
                path.write_text(source.replace(old, new), encoding="utf-8")
                namespace = {"__file__": writer.__file__, "__name__": "mutated_proposal"}
                exec(compile(path.read_text(encoding="utf-8"), str(path), "exec"), namespace)
                caught = False
                try:
                    result = namespace["render"](self.data, 1, spec)
                    # Use the mutant's own verifier as well: the endpoint defect changes both.
                    namespace["verify"](self.data, result, 1, spec)
                    # Independent oracle: the requested high endpoint must be set inclusively.
                    endpoint = writer.curve_span(result, 1)[3]
                    target = next(p for p in endpoint if p.voltage_mv == spec["edits"][0]["hi_mv"])
                    self.assertEqual(target.offset_mhz, spec["edits"][0]["offset_mhz"])
                except (ValueError, AssertionError, writer.configparser.Error):
                    caught = True
                self.assertTrue(caught, label)
                print(f"[PASS] The temporary {label} mutation was caught.")


class CopySlotTests(unittest.TestCase):
    """--from-slot (2026-11-08, section 24): the target slot becomes an exact copy of the source slot first."""

    @classmethod
    def setUpClass(cls):
        cls.source = next(RTX.glob("VEN_10DE*.cfg"))
        cls.data = cls.source.read_bytes()

    def scalars(self, data, slot):
        import configparser
        parser = configparser.ConfigParser(interpolation=None, strict=True)
        parser.optionxform = str
        parser.read_string(data.decode("utf-8-sig"))
        return dict(parser[f"Profile{slot}"])

    def test_copy_makes_target_identical_and_leaves_everything_else(self):
        for target in (2, 3, 4, 5):
            with self.subTest(target=target):
                copied = writer.copy_slot(self.data, 1, target)
                writer.verify_copy(self.data, copied, 1, target)
                self.assertEqual(self.scalars(copied, target), self.scalars(self.data, 1))
                for other in {1, 2, 3, 4, 5} - {target}:
                    self.assertEqual(self.scalars(copied, other), self.scalars(self.data, other))
                self.assertEqual(writer.curve_span(copied, target)[3], writer.curve_span(self.data, 1)[3])

    def test_the_rtx3070_store_really_needs_it(self):
        # The awkward case this option exists for: P5 and P2 carry the slider minimum, P3 -315000.
        self.assertEqual(self.scalars(self.data, 5)["CoreClkBoost"], "-502296")
        self.assertEqual(self.scalars(self.data, 3)["CoreClkBoost"], "-315000")
        self.assertEqual(self.scalars(self.data, 1)["CoreClkBoost"], "0")

    def test_verify_copy_catches_defects(self):
        good = writer.copy_slot(self.data, 1, 5)
        wrong_target = writer.copy_slot(self.data, 1, 4)
        with self.assertRaises(ValueError):
            writer.verify_copy(self.data, wrong_target, 1, 5)
        start, end = writer.section_body(good, 3)
        flipped = bytearray(good)
        flipped[start + 2] ^= 1
        with self.assertRaises(ValueError):
            writer.verify_copy(self.data, bytes(flipped), 1, 5)
        start, end = writer.section_body(good, 5)
        tampered = good[:end - 3] + (b"1" if good[end - 3:end - 2] != b"1" else b"2") + good[end - 2:]
        with self.assertRaises(ValueError):
            writer.verify_copy(self.data, tampered, 1, 5)
        with self.assertRaises(ValueError):
            writer.copy_slot(self.data, 2, 2)

    def test_write_from_slot_end_to_end(self):
        spec = {"edits": [{"mode": "set_offset", "lo_mv": 743.75, "hi_mv": 743.75, "offset_mhz": -105}]}
        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp) / "VEN_10DE_copy.cfg"
            report = writer.write(self.source, 5, spec, output, from_slot=1)
            written = output.read_bytes()
        self.assertEqual(report["copied_from"]["from_slot"], 1)
        self.assertEqual([c["voltage_mv"] for c in report["changes"]], [743.75])
        self.assertEqual(report["changes"][0]["old_offset_mhz"], 0)
        self.assertEqual(self.scalars(written, 5)["CoreClkBoost"], "0")
        new = writer.curve_span(written, 5)[3]
        stock = writer.curve_span(self.data, 1)[3]
        stored = lambda ps: [(p.voltage_mv, p.base_mhz, p.offset_mhz) for p in ps if p.voltage_mv != 743.75]
        self.assertEqual(stored(new), stored(stock))
        self.assertEqual(next(p for p in new if p.voltage_mv == 743.75).offset_mhz, -105)
        for other in (1, 2, 3, 4):
            self.assertEqual(self.scalars(written, other), self.scalars(self.data, other))


if __name__ == "__main__":
    unittest.main(verbosity=2)
