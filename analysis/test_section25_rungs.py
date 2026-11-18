"""Offline envelope and independent-store checks for the section 25 designs."""
import copy
import dataclasses
import importlib.util
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
HERE = ROOT / "docs/section25/rung-specs"


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


specs = load("section25_rung_specs", HERE / "make_rung_specs.py")
with mock.patch.dict(sys.modules, {"make_rung_specs": specs}):
    build = load("section25_rung_build", HERE / "build_rungs.py")
live = load("section25_live_rung", HERE / "check_live_rung.py")


class RungTests(unittest.TestCase):
    def setUp(self):
        self.points = specs.stock_points()

    def design(self, name):
        stock, target = specs.targets(self.points, name)
        return stock, target, specs.s24.offsets(self.points, stock, target)

    def test_all_registered_floor_ends_ramps_and_maximum(self):
        for name, floor in specs.RUNGS.items():
            stock, target, spec = self.design(name)
            curve, _, ramp = specs.check(name, self.points, stock, spec)
            self.assertEqual(curve, target)
            self.assertEqual(dict(zip([p.voltage_mv for p in self.points], curve))[743.75], floor)
            self.assertEqual(max(curve), 1965)
            self.assertEqual(len(ramp), {"R1": 4, "R2": 4, "R3": 11, "R4": 14}[name])
            for i in ramp:
                self.assertEqual(curve[i + 1] - curve[i], 60)

    def test_shelf_and_r1_identity_outside_exit(self):
        _, r1, _ = self.design("R1")
        stock, r2, spec = self.design("R2")
        specs.check("R2", self.points, stock, spec)
        for i, point in enumerate(self.points):
            if point.voltage_mv <= 743.75 or point.voltage_mv >= 856.25:
                self.assertEqual(r1[i], r2[i])
            if point.voltage_mv == 750:
                self.assertEqual(r2[i], 1530)
            if 756.25 <= point.voltage_mv <= 856.25:
                self.assertEqual(r2[i], 1590)

    def test_bad_shelf_and_outside_band_fail(self):
        for voltage in (750, 800, 862.5):
            stock, target, _ = self.design("R2")
            i = next(i for i, p in enumerate(self.points) if p.voltage_mv == voltage)
            target[i] += 15
            bad = specs.s24.offsets(self.points, stock, target)
            with self.assertRaisesRegex(ValueError, "registered targets"):
                specs.check("R2", self.points, stock, bad)

    def test_duplicate_or_non_offset_spec_fails(self):
        stock, _, spec = self.design("R1")
        bad = copy.deepcopy(spec)
        bad["edits"].append(copy.deepcopy(bad["edits"][0]))
        with self.assertRaisesRegex(ValueError, "repeated"):
            specs.check("R1", self.points, stock, bad)
        spec["edits"][0]["mode"] = "voltage"
        with self.assertRaisesRegex(ValueError, "only single-record frequency offsets"):
            specs.check("R1", self.points, stock, spec)

    def test_final_store_matches_independent_decode_and_p1_bytes(self):
        import json
        designs = json.loads((HERE / "rungs-decoded.json").read_text(encoding="utf-8"))
        decoded = build.verify(HERE / build.STORE, designs)
        self.assertEqual(set(decoded), {"stock", "R1", "R2", "R3", "R4"})
        old, new = build.BASE_STORE.read_bytes(), (HERE / build.STORE).read_bytes()
        a, b = build.writer.section_body(old, 1), build.writer.section_body(new, 1)
        self.assertEqual(old[a[0]:a[1]], new[b[0]:b[1]])

    def test_base_guard_rejects_different_snapshot_points(self):
        build.check_base()
        points = list(self.points)
        points[0] = dataclasses.replace(points[0], base_mhz=points[0].base_mhz + 15)
        with mock.patch.object(specs, "stock_points", return_value=points):
            with self.assertRaisesRegex(ValueError, "Profile1 points differ"):
                build.check_base()

    def test_scratch_must_be_external_and_empty(self):
        with self.assertRaisesRegex(ValueError, "outside the repository"):
            build.build(ROOT / "unsafe-scratch")
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / "existing").write_text("KEEP", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "empty"):
                build.build(tmp)

    def test_live_comparison_detects_shelf_mismatch_with_drift(self):
        stock, target, _ = self.design("R2")
        codes = [p.voltage_mv for p in self.points]
        p1 = dict(zip(codes, stock))
        design = dict(zip(codes, target))
        rung = {v: c + (0 if c == 210 else 30) for v, c in design.items()}
        self.assertFalse(live.compare(p1, rung, design, p1)["flagged"])
        rung[800] += 30
        self.assertIn((800, 30), live.compare(p1, rung, design, p1)["flagged"])


class SentenceResult(unittest.TextTestResult):
    def addSuccess(self, test):
        super().addSuccess(test)
        self.stream.writeln("[PASS] " + (test.shortDescription() or test.id().rsplit(".", 1)[-1].replace("_", " ")))


if __name__ == "__main__":
    result = unittest.TextTestRunner(resultclass=SentenceResult, verbosity=0).run(
        unittest.defaultTestLoader.loadTestsFromModule(sys.modules[__name__]))
    sys.exit(0 if result.wasSuccessful() else 1)
