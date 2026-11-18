"""CPU-only section 25 builder tests using fake numbers; the registered list is pinned in test_bench_app.py."""
import copy
import contextlib
import importlib.util
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))
spec = importlib.util.spec_from_file_location("section25_builder_under_test", ROOT / "tools/bench-app/catalog/build_section25.py")
b = importlib.util.module_from_spec(spec)
spec.loader.exec_module(b)


def fake_numbers(dropped=()):
    """FAKE TEST ONLY: slot rules are registered; bands, hash and UUID are invented."""
    roles = ("stock", "R1", "R2", "R3", "R4")
    numbers = {"slots": dict(zip(roles, (1, 2, 3, 4, 5))), "dropped_arms": sorted(dropped),
            "witnesses": {r: [{"clock": 900+i*30, "coreBand": [885+i*30, 915+i*30],
                              "voltageBand": [.701+i*.01, .709+i*.01], "workload": "gemm", "iterations": 321},
                             {"clock": 1605+i*30, "coreBand": [1590+i*30, 1620+i*30],
                              "voltageBand": [.801+i*.01, .809+i*.01], "workload": "copy", "iterations": 654}]
                          for i, r in enumerate(roles)},
            "store_hash": "0"*64, "hash_sections": ["Profile"+str(i) for i in range(1,6)],
            "card_uuid": "GPU-FIXTURE-UNIT1", "memory_band": [6001, 6999],
            "revert_core_band": [1001, 1999], "power_max_w": 265}
    for arm in dropped:
        del numbers["witnesses"][arm]
    return numbers


class BuilderTests(unittest.TestCase):
    def test_registered_slot_mapping_cannot_be_reassigned(self):
        """A later numbers block cannot change the registered slot table."""
        numbers = fake_numbers()
        numbers["slots"]["R1"], numbers["slots"]["R2"] = 3, 2
        with self.assertRaisesRegex(ValueError, "numbers block cannot change"):
            b.build(numbers)

    def test_unset_refusal_before_write(self):
        """Unset numbers refuse creation and preserve any existing output bytes."""
        unset = {key: None for key in b.REQUIRED}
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
        for key in b.REQUIRED:
            numbers = fake_numbers()
            numbers[key] = None
            with self.assertRaisesRegex(ValueError, key):
                b.build(numbers)
        numbers = fake_numbers()
        numbers["witnesses"]["R4"][0]["voltageBand"][0] = None
        with self.assertRaisesRegex(ValueError, "witnesses"):
            b.build(numbers)

    def test_order_and_dependencies(self):
        """The measured run order and predecessor dependencies match section 25."""
        p = b.build(fake_numbers())
        self.assertEqual([r["id"] for r in p["runs"]], ["preflight", *b.ORDER, "cleanup"])
        prior = "preflight"
        for r in p["runs"][1:-1]:
            self.assertEqual(r["requires"], [prior])
            self.assertEqual(r["group"], "section25")
            prior = r["id"]
        self.assertTrue(p["runs"][-1]["finalRun"])

    def test_dense_targets(self):
        """Each dense grid matches its registered endpoints in 30 MHz steps."""
        for r in b.build(fake_numbers())["runs"]:
            if r["id"].endswith("-dense"):
                rung = r["id"].split("-")[0].upper()
                sweep = next(s for s in r["steps"] if s["type"] == "sweep")
                expected = {"R1": (1320, 1620), "R2": (1320, 1740), "R3": (1530, 1830), "R4": (1635, 1935)}[rung]
                self.assertEqual(sweep["targetsMhz"], list(range(expected[0], expected[1]+1, 30)))
                self.assertEqual((sweep["points"], sweep["direction"], sweep["workload"], sweep["iterations"]),
                                 (15 if rung == "R2" else 11, "descending", "gemm", 120))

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
                    self.assertTrue(s["label"].startswith("rtx3070-s25-"))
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
            self.assertEqual((r["steps"][1]["type"], r["steps"][1]["slot"]),
                             ("live-curve", n["slots"][role]))
            witnesses = [(i,s) for i,s in enumerate(r["steps"]) if s["type"] == "witness"]
            collect = next(i for i,s in enumerate(r["steps"]) if s["type"] in ("suite","sweep"))
            self.assertEqual(len(witnesses), 2)
            for (i,s), w in zip(witnesses, n["witnesses"][role]):
                self.assertLess(i, collect)
                self.assertEqual((s["lockMhz"],s["voltageMin"],s["voltageMax"],s["workload"],s["iterations"]),
                                 (w["clock"],*w["voltageBand"],w["workload"],w["iterations"]))
                self.assertEqual((s["memoryMin"],s["memoryMax"]), tuple(n["memory_band"]))

    def test_roundtrip_and_drop_r4(self):
        """A fake dropped-R4 plan records the drop and maintains run dependencies."""
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "FAKE-ONLY.json"
            plan = b.write_plan(p, fake_numbers(["R4"]), drop=["R4"])
            self.assertEqual(plan, json.loads(p.read_text(encoding="utf-8")))
        self.assertEqual(plan["droppedArms"], ["R4"])
        ids = [r["id"] for r in plan["runs"]]
        self.assertNotIn("r4-dense", ids)
        self.assertNotIn("r4", ids)
        self.assertEqual(ids[-2:], ["stock-last", "cleanup"])
        self.assertEqual(plan["runs"][-2]["requires"], ["r3"])
        self.assertEqual(b.build(fake_numbers())["droppedArms"], [])

    def test_all_registered_drop_options_and_scorer_order(self):
        """Every requested drop plan keeps order and passes the scorer's actual order check."""
        import score_section25 as scorer
        from fixtures_section25 import make_session as fixtures
        for requested, expected in ((["R2"], ["R2"]), (["R3"], ["R3", "R4"]),
                                    (["R2", "R1", "R2"], ["R1", "R2"]),
                                    (["R1", "R3"], ["R1", "R3", "R4"])):
            with self.subTest(drop=requested):
                output = io.StringIO()
                with contextlib.redirect_stdout(output):
                    plan = b.build(fake_numbers(expected), drop=requested)
                self.assertEqual(plan["droppedArms"], expected)
                if "R3" in requested:
                    self.assertIn("Dropping R3 also drops R4", output.getvalue())
                retained = [name for name in b.ORDER if name.split("-")[0].upper() not in expected]
                self.assertEqual([r["id"] for r in plan["runs"]], ["preflight", *retained, "cleanup"])
                prior = "preflight"
                for run in plan["runs"][1:-1]:
                    self.assertEqual(run["requires"], [prior])
                    prior = run["id"]
                context = copy.deepcopy(fixtures.CONTEXT)
                context["droppedArms"] = {arm: "SYNTHETIC pre-registered drop" for arm in expected}
                context = scorer.check_context(context)
                active = tuple(r for r in scorer.RUNGS if r not in context["droppedArms"])
                session = {"steps": [{"key": r["id"] + "/" + step["id"], "type": step["type"], "verdict": "PASS"}
                                      for r in plan["runs"] for step in r["steps"]
                                      if step["type"] in ("sweep", "suite")]}
                scorer.check_measurement_order(session, plan, active)
                with self.assertRaisesRegex(ValueError, "retained stock/dense/suite order"):
                    scorer.check_measurement_order(session, plan, scorer.RUNGS)

    def test_cli_repeatable_drop_and_implied_drop_output(self):
        """The repeatable CLI option records normalized drops and explains the R3 implication."""
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "FAKE-CLI-ONLY.json"
            output = io.StringIO()
            with patch.object(b, "NUMBERS", fake_numbers(["R1", "R3", "R4"])), contextlib.redirect_stdout(output):
                result = b.main(["--drop", "R3", "--drop", "R1", "--output", str(path)])
            self.assertEqual(result, 0)
            self.assertEqual(json.loads(path.read_text(encoding="utf-8"))["droppedArms"], ["R1", "R3", "R4"])
            self.assertIn("Dropping R3 also drops R4", output.getvalue())

    def test_all_dropped_or_invalid_arm_refused_before_write(self):
        """Invalid drops and an empty experiment refuse without changing the destination."""
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "KEEP.json"
            for arms in (["R1", "R2", "R3", "R4"], ["R1", "R2", "R3"], ["invalid"], "R1"):
                with self.subTest(drop=arms):
                    with self.assertRaises(ValueError):
                        b.write_plan(path, fake_numbers(), drop=arms)
                    self.assertFalse(path.exists())
                    path.write_bytes(b"KEEP")
                    with self.assertRaises(ValueError):
                        b.write_plan(path, fake_numbers(), drop=arms)
                    self.assertEqual(path.read_bytes(), b"KEEP")
                    path.unlink()

    def test_drop_list_must_equal_registered_dropped_arms(self):
        """A drop list that differs from the registered dropped_arms refuses, in both directions."""
        for registered, requested in (([], ["R4"]), (["R3", "R4"], []), (["R3", "R4"], ["R1", "R3"]), (["R4"], [])):
            with self.subTest(registered=registered, requested=requested):
                with self.assertRaisesRegex(ValueError, "differ from the registered dropped_arms"):
                    b.build(fake_numbers(registered), drop=requested)

    def test_dropped_arms_shape_and_witness_coverage(self):
        """dropped_arms must be sorted, closed under R3 implies R4, and witnesses must match the retained arms."""
        for bad in (["R3"], ["R4", "R3"], ["R5"], "R3"):
            with self.subTest(dropped=bad):
                numbers = fake_numbers()
                numbers["dropped_arms"] = bad
                with self.assertRaises(ValueError):
                    b.build(numbers, drop=["R3"])
        numbers = fake_numbers(["R3", "R4"])
        numbers["witnesses"]["R3"] = fake_numbers()["witnesses"]["R3"]
        with self.assertRaisesRegex(ValueError, "no dropped arm"):
            b.build(numbers, drop=["R3"])
        numbers = fake_numbers()
        del numbers["witnesses"]["R2"]
        with self.assertRaisesRegex(ValueError, "every retained arm"):
            b.build(numbers)

    def test_registered_numbers_build_the_registered_drop(self):
        """The registered NUMBERS drop R3 and R4 and build only with --drop R3; the bare CLI refuses."""
        self.assertEqual(b.NUMBERS["dropped_arms"], ["R3", "R4"])
        self.assertEqual(set(b.NUMBERS["witnesses"]), {"stock", "R1", "R2"})
        with contextlib.redirect_stdout(io.StringIO()):
            plan = b.build(drop=["R3"])
        self.assertEqual(plan["droppedArms"], ["R3", "R4"])
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "REFUSED.json"
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(b.main(["--output", str(path)]), 2)
            self.assertFalse(path.exists())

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
