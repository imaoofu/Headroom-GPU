"""CPU-only builder tests using unmistakably fake numbers. The registered list is pinned in test_bench_app.py."""
import copy
import importlib.util
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))
spec = importlib.util.spec_from_file_location("section24_builder_under_test", ROOT / "tools/bench-app/catalog/build_section24.py")
b = importlib.util.module_from_spec(spec)
spec.loader.exec_module(b)


def fake_numbers():
    """FAKE TEST ONLY: no value is a slot assignment, band, hash or UUID for collection."""
    roles = ("stock", "L1", "L2", "U1", "U2")
    return {"slots": dict(zip(roles, (2, 5, 4, 3, 1))),
            "witnesses": {r: [{"clock": 900+i*30, "coreBand": [885+i*30, 915+i*30],
                              "voltageBand": [.701+i*.01, .709+i*.01], "workload": "gemm", "iterations": 321},
                             {"clock": 1605+i*30, "coreBand": [1590+i*30, 1620+i*30],
                              "voltageBand": [.801+i*.01, .809+i*.01], "workload": "copy", "iterations": 654}]
                          for i, r in enumerate(roles)},
            "store_hash": "0"*64, "hash_sections": ["Profile"+str(i) for i in range(1,6)],
            "card_uuid": "GPU-FIXTURE-UNIT1", "memory_band": [6001, 6999],
            "revert_core_band": [1001, 1999], "power_max_w": 265}


class BuilderTests(unittest.TestCase):
    def test_unset_refusal_before_write(self):
        """Unset numbers refuse creation and preserve any existing output bytes."""
        unset = {k: None for k in b.NUMBERS}
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "test.json"
            with self.assertRaisesRegex(ValueError, "cannot be written because registered numbers are unset"):
                b.write_plan(p, unset)
            self.assertFalse(p.exists())
            p.write_bytes(b"KEEP")
            with self.assertRaisesRegex(ValueError, "registered numbers are unset"):
                b.write_plan(p, unset)
            self.assertEqual(p.read_bytes(), b"KEEP")

    def test_each_missing_and_nested_none(self):
        """Every top-level or nested missing number blocks a build explicitly."""
        for key in b.NUMBERS:
            numbers = fake_numbers()
            numbers[key] = None
            with self.assertRaisesRegex(ValueError, key):
                b.build(numbers)
        numbers = fake_numbers()
        numbers["witnesses"]["U2"][0]["voltageBand"][0] = None
        with self.assertRaisesRegex(ValueError, "witnesses"):
            b.build(numbers)

    def test_order_and_dependencies(self):
        """The measured run order and predecessor dependencies match section 24."""
        p = b.build(fake_numbers())
        self.assertEqual([r["id"] for r in p["runs"]], ["preflight", *b.ORDER, "cleanup"])
        prior = "preflight"
        for r in p["runs"][1:-1]:
            self.assertEqual(r["requires"], [prior])
            self.assertEqual(r["group"], "section24")
            prior = r["id"]
        self.assertTrue(p["runs"][-1]["finalRun"])

    def test_dense_targets(self):
        """Each explicit dense grid spans aim minus 150 to plus 150 in 30 MHz steps."""
        import score_section24 as scorer
        for r in b.build(fake_numbers())["runs"]:
            if r["id"].endswith("-dense"):
                rung = r["id"].split("-")[0].upper()
                sweep = next(s for s in r["steps"] if s["type"] == "sweep")
                aim = {"L1":1155, "L2":1050, "U1":1470, "U2":1575}[rung]
                self.assertEqual(sweep["targetsMhz"], list(range(aim-150, aim+151, 30)))
                self.assertEqual(list(reversed(sweep["targetsMhz"])), list(scorer.dense_targets(rung)))
                self.assertEqual((sweep["points"], sweep["direction"], sweep["workload"], sweep["iterations"]),
                                 (11, "descending", "gemm", 120))

    def test_suite_targets_and_counts(self):
        """All six suites retain section 23's thirteen targets and calibrated iteration counts."""
        expected = [2988,3099,2495,1933,844,1934,2713,2086,558,123,377,120]
        found = 0
        for r in b.build(fake_numbers())["runs"]:
            for s in r["steps"]:
                if s["type"] == "suite":
                    found += 1
                    self.assertEqual(s["targetsMhz"], list(range(840,2101,105)))
                    self.assertEqual(s["iterations"], expected)
                    self.assertEqual(s["workloads"], b.WORKLOADS)
                    self.assertTrue(s["label"].startswith("rtx3070-s24-"))
        self.assertEqual(found, 6)

    def test_fake_witness_numbers_and_pins(self):
        """Only supplied fake identities, clocks and bands enter the generated test plan."""
        n = fake_numbers()
        p = b.build(n)
        self.assertEqual(p["card"]["uuid"], n["card_uuid"])
        self.assertEqual(p["revert"]["slot"], n["slots"]["stock"])
        gate = p["runs"][0]["steps"][0]
        self.assertEqual((gate["prefix"], gate["sections"]), (n["store_hash"], n["hash_sections"]))
        for r in p["runs"][1:-1]:
            role = "stock" if r["id"].startswith("stock") else r["id"].split("-")[0].upper()
            self.assertEqual(r["steps"][0]["slot"], n["slots"][role])
            witnesses = [(i,s) for i,s in enumerate(r["steps"]) if s["type"] == "witness"]
            collect = next(i for i,s in enumerate(r["steps"]) if s["type"] in ("suite","sweep"))
            self.assertEqual(len(witnesses), 2)
            for (i,s), w in zip(witnesses, n["witnesses"][role]):
                self.assertLess(i, collect)
                self.assertEqual((s["lockMhz"],s["voltageMin"],s["voltageMax"],s["workload"],s["iterations"]),
                                 (w["clock"],*w["voltageBand"],w["workload"],w["iterations"]))
                self.assertEqual((s["memoryMin"],s["memoryMax"]), tuple(n["memory_band"]))

    def test_roundtrip_and_scoring_witness_contract(self):
        """A fake plan round-trips and its witness ordering is accepted by the scorer."""
        import score_section24 as scorer
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp)/"FAKE-ONLY.json"
            plan = b.write_plan(p, fake_numbers())
            self.assertEqual(plan, json.loads(p.read_text()))
        actual = {"steps": [{"key": r["id"]+"/"+s["id"], "type":s["type"], "verdict":"PASS"}
                             for r in plan["runs"] for s in r["steps"]]}
        for g in scorer.witness_gates(actual, plan):
            self.assertEqual(g["status"], "SCOREABLE")
            self.assertIn("passed before its suite", g["reason"])

    def test_helpers_restore_on_return_and_error(self):
        """Shared section 23 helper configuration is restored after success and exception."""
        before = (b.s23.PREFIX, b.s23.MEMORY, b.s23.SETTINGS, b.s23.apply_and_witness)
        b.build(fake_numbers())
        self.assertEqual(before, (b.s23.PREFIX,b.s23.MEMORY,b.s23.SETTINGS,b.s23.apply_and_witness))
        with self.assertRaisesRegex(RuntimeError, "synthetic"):
            with b.helpers(fake_numbers()):
                raise RuntimeError("synthetic")
        self.assertEqual(before, (b.s23.PREFIX,b.s23.MEMORY,b.s23.SETTINGS,b.s23.apply_and_witness))

    def test_actual_catalog_validator(self):
        """The fake plan passes the real read-only PowerShell catalog validator."""
        shell = shutil.which("powershell") or shutil.which("pwsh")
        if not shell:
            self.skipTest("PowerShell is unavailable; no catalog runner is invoked.")
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "FAKE-TEST-ONLY.json"
            b.write_plan(path, fake_numbers())
            proc = subprocess.run([shell, "-NoProfile", "-ExecutionPolicy", "Bypass", "-File",
                                   str(ROOT / "tools/bench-app/Test-Plan.ps1"), "-PlanPath", str(path)],
                                  capture_output=True, text=True)
            self.assertEqual(proc.returncode, 0, proc.stdout+proc.stderr)
            self.assertIn("valid", proc.stdout.lower())


class SentenceResult(unittest.TextTestResult):
    def addSuccess(self, test):
        super().addSuccess(test)
        self.stream.writeln("[PASS] "+test.shortDescription())


if __name__ == "__main__":
    result = unittest.TextTestRunner(resultclass=SentenceResult, verbosity=0).run(unittest.defaultTestLoader.loadTestsFromTestCase(BuilderTests))
    sys.exit(0 if result.wasSuccessful() else 1)
