"""Registered section 25 scoring on synthetic CPU-only temporary sessions."""
import contextlib
import copy
import hashlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import score_section25 as s
from fixtures_section25 import make_session as f


class Section25Tests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)

    def score(self, case="all_hold", edit=None, context=None, root=None):
        root = root or self.root
        generated = f.create(root, case)
        if edit:
            edit(root)
        return s.score(root, context or generated, require_import=False,
                       session_file=f.SESSION, ledger=root / "ATTEMPTS.md")

    def item(self, result, name):
        return next(v for v in result["gates"] + result["predictions"] if v["name"] == name)

    def assert_status(self, result, name, status, reason=""):
        item = self.item(result, name)
        self.assertEqual(item["status"], status, item)
        self.assertIn(reason, item["reason"])

    def test_all_hold_exact_thresholds_and_target_optima(self):
        r = self.score()
        self.assertEqual(r["attemptStatus"], "SCOREABLE")
        self.assertEqual([p["status"] for p in r["predictions"]], ["HOLD"] * 5)
        self.assert_status(r, "Q1", "HOLD", "6 of 8")
        self.assert_status(r, "Q2", "HOLD", "8 of 8")
        self.assert_status(r, "Q3 R3", "HOLD", "R3 has 6 of 8")
        self.assert_status(r, "Q3 R4", "HOLD", "R4 has 6 of 8")
        self.assert_status(r, "Q3 order", "HOLD", "R1 < R3 < R4")
        self.assertEqual(r["medians"]["r1"], 1470)
        self.assertEqual(r["medians"]["r2"], 1575)
        self.assertEqual(r["allWorkloadMedians"]["r2"], 1522.5)
        self.assertEqual(r["optima"]["r2"]["bgemm32"], 1575)
        self.assertEqual(r["r1R2Movement"]["memory"]["equal"], list(s.MEMORY))
        self.assertEqual(r["descriptive"]["R2"]["nearFloorCompute"], ["conv", "gemm"])
        self.assertEqual(list(r["descriptive"]["R2"]["denseVolts"]), list(range(1740, 1319, -30)))
        self.assertEqual(r["floors"]["R4"]["measuredMhz"], 1785)
        self.assertEqual(len(r["liveCurveRecords"]), 13)

    def test_q1_can_fail_without_reclassifying_attempt(self):
        r = self.score("q1_fail")
        self.assert_status(r, "Q1", "FAIL", "0 of 8")
        self.assertEqual(r["attemptStatus"], "SCOREABLE")
        self.assert_status(r, "Q2", "HOLD")
        for name in ("Q3 R3", "Q3 R4", "Q3 order"):
            self.assert_status(r, name, "HOLD")

    def test_q1_requires_both_strict_order_and_six_at_threshold(self):
        for case, reason in (("q1_count_fail", "5 of 8"), ("q1_tie_with_count", "6 of 8")):
            with self.subTest(case=case):
                r = self.score(case, root=self.root / case)
                self.assert_status(r, "Q1", "FAIL", reason)
                self.assertEqual(r["attemptStatus"], "SCOREABLE")

    def test_even_compute_median_between_grid_points(self):
        r = self.score("median_between")
        self.assertEqual(r["medians"]["r1"], 1417.5)
        self.assertEqual(r["medians"]["r2"], 1522.5)
        self.assert_status(r, "Q1", "FAIL", "4 of 8")
        self.assert_status(r, "Q2", "FAIL", "4 of 8")

    def test_q2_six_then_five_measured_near_floor(self):
        def peaks(count):
            def edit(root):
                for name in s.COMPUTE[count:]:
                    f.write_suite(next(root.glob("*r1-" + name + "_sweep.csv")), 1575)
            return edit
        r = self.score(edit=peaks(6))
        self.assert_status(r, "Q2", "HOLD", "6 of 8")
        r = self.score(edit=peaks(5), root=self.root / "five")
        self.assert_status(r, "Q2", "FAIL", "5 of 8")

    def test_r2_shelf_failure_blocks_only_q1(self):
        for case, gate in (("r2_shelf_failure", "G4 floor R2"), ("r2_shelf_all_floor", "G5 window R2")):
            with self.subTest(case=case):
                r = self.score(case, root=self.root / case)
                self.assertEqual(r["attemptStatus"], "SCOREABLE")
                self.assert_status(r, gate, "NOT SCOREABLE")
                self.assert_status(r, "Q1", "NOT SCOREABLE", "R2")
                self.assert_status(r, "Q2", "HOLD")
                for name in ("Q3 R3", "Q3 R4", "Q3 order"):
                    self.assert_status(r, name, "HOLD")

    def test_arm_blocks_do_not_trigger_attempt_rerun(self):
        r = self.score("r3_floor_failure")
        self.assertEqual(r["attemptStatus"], "SCOREABLE")
        self.assert_status(r, "Q3 R3", "NOT SCOREABLE", "R3")
        self.assert_status(r, "Q3 R4", "HOLD")
        self.assert_status(r, "Q3 order", "HOLD", "R1 < R4")
        self.assert_status(r, "Q1", "HOLD")
        self.assert_status(r, "Q2", "HOLD")
        r = self.score("outside_window", root=self.root / "window")
        self.assertEqual(r["attemptStatus"], "SCOREABLE")
        for name in ("Q1", "Q2"):
            self.assert_status(r, name, "NOT SCOREABLE", "1417.5-1522.5")
        self.assert_status(r, "Q3 R3", "HOLD")
        self.assert_status(r, "Q3 R4", "HOLD")
        self.assert_status(r, "Q3 order", "HOLD", "Order scored over R3 < R4")
        self.assertEqual(r["q3OrderArms"], ["R3", "R4"])

    def test_drops_are_explicit_and_have_registered_scope(self):
        for case, expected in (("r4_dropped", ("HOLD", "HOLD", "HOLD", "NOT SCOREABLE", "HOLD")),
                               ("r3_dropped", ("HOLD", "HOLD", "NOT SCOREABLE", "NOT SCOREABLE", "NOT SCOREABLE")),
                               ("r2_dropped", ("NOT SCOREABLE", "HOLD", "HOLD", "HOLD", "HOLD")),
                               ("r1_dropped", ("NOT SCOREABLE", "NOT SCOREABLE", "HOLD", "HOLD", "HOLD")),
                               ("all_dropped", ("NOT SCOREABLE",) * 5)):
            with self.subTest(case=case):
                r = self.score(case, root=self.root / case)
                self.assertEqual(r["attemptStatus"], "SCOREABLE")
                self.assertEqual(tuple(p["status"] for p in r["predictions"]), expected)
                for rung in f.context(case)["droppedArms"]:
                    self.assertEqual(r["floors"][rung]["status"], "DROPPED")
                    self.assertIn("dropped", r["descriptive"][rung])
                if case == "r4_dropped":
                    self.assert_status(r, "Q3 order", "HOLD", "R1 < R3")
                    self.assertNotIn("R4=", self.item(r, "Q3 order")["reason"])
                if case == "r3_dropped":
                    self.assert_status(r, "Q3 order", "NOT SCOREABLE", "would not hold a deeper floor")

    def test_saturation_is_fail_and_keeps_numeric_order_reported(self):
        r = self.score("saturates")
        self.assertEqual(r["medians"]["r3"], r["medians"]["r4"])
        self.assert_status(r, "Q3 R3", "HOLD")
        self.assert_status(r, "Q3 R4", "FAIL")
        self.assert_status(r, "Q3 order", "FAIL", "R4=1680.0 MHz")
        self.assertEqual(r["attemptStatus"], "SCOREABLE")

    def test_memory_four_movement_reported_without_affecting_q1(self):
        r = self.score("memory_moves")
        self.assert_status(r, "Q1", "HOLD")
        self.assertEqual(r["r1R2Movement"]["memory"]["above"], ["copy"])
        self.assertEqual(r["r1R2Movement"]["perWorkloadMhz"]["copy"], 210)

    def test_undershot_peak_retained_and_reported_by_target(self):
        r = self.score("undershot_peak")
        self.assertEqual(r["optima"]["r2"]["gemm"], 2100)
        self.assertEqual(r["descriptive"]["R2"]["undershot"]["gemm"], [{"targetMhz": 2100, "achievedMhz": 1650.0}])
        self.assertEqual(r["descriptive"]["R2"]["denseUndershot"], [{"targetMhz": 1740, "achievedMhz": 1600.0}])
        self.assert_status(r, "Q1", "HOLD", "7 of 8")

    def test_clipped_bin_refused_by_reused_reader(self):
        with self.assertRaisesRegex(ValueError, "usable rows do not match"):
            self.score("clipped_bin")

    def test_stock_drift_blocks_whole_attempt(self):
        r = self.score("stock_drift")
        self.assert_status(r, "G1 stock return", "NOT SCOREABLE", "1.6%")
        self.assertEqual(r["attemptStatus"], "NOT SCOREABLE")
        self.assertTrue(all(p["status"] == "NOT SCOREABLE" for p in r["predictions"]))

    def test_stock_gate_uses_all_twelve_not_compute_eight(self):
        r = self.score("compute_stock_changes")
        self.assertEqual(r["allWorkloadMedians"]["stock-1"], r["allWorkloadMedians"]["stock-last"])
        self.assertNotEqual(r["medians"]["stock-1"], r["medians"]["stock-last"])
        self.assertLess(max(r["stockReturnPct"].values()), 1.5)
        self.assertEqual(r["attemptStatus"], "SCOREABLE")
        self.assert_status(r, "G1 stock return", "SCOREABLE", "twelve-workload stock medians")
        self.assertIn("Descriptive compute-eight stock medians", self.item(r, "G1 stock return")["reason"])
        r = self.score("all_stock_changes", root=self.root / "reverse")
        self.assertEqual(r["medians"]["stock-1"], r["medians"]["stock-last"])
        self.assertNotEqual(r["allWorkloadMedians"]["stock-1"], r["allWorkloadMedians"]["stock-last"])
        self.assertEqual(r["attemptStatus"], "NOT SCOREABLE")
        self.assert_status(r, "G1 stock return", "NOT SCOREABLE")

    def edit_record(self, filename, change):
        def edit(root):
            path = root / filename
            obj = json.loads(path.read_text(encoding="utf-8"))
            change(obj)
            path.write_text(json.dumps(obj), encoding="utf-8")
        return edit

    @staticmethod
    def index(record, key):
        return next(i for i, row in enumerate(record["steps"]) if row["key"] == key)

    def test_witness_failed_missing_duplicated_or_late_blocks_attempt(self):
        for action in ("fail", "missing", "duplicate", "late"):
            def change(record, action=action):
                ix = self.index(record, "r2/witness-1290")
                if action == "fail":
                    record["steps"][ix]["verdict"] = "FAIL"
                elif action == "missing":
                    record["steps"].pop(ix)
                elif action == "duplicate":
                    record["steps"].insert(ix, copy.deepcopy(record["steps"][ix]))
                else:
                    record["steps"].append(record["steps"].pop(ix))
            with self.subTest(action=action):
                r = self.score(edit=self.edit_record(f.SESSION, change), root=self.root / action)
                self.assert_status(r, "G2 r2", "NOT SCOREABLE")
                self.assertEqual(r["attemptStatus"], "NOT SCOREABLE")
                self.assertTrue(all(p["status"] == "NOT SCOREABLE" for p in r["predictions"]))

    def test_live_curve_suite_c1_and_other_checks_c2(self):
        cases = (("r1/live-curve", "duplicate", False), ("r1/live-curve", "failed_then_pass", False),
                 ("r1/live-curve", "late", False), ("r1/live-curve", "wrong_slot", False),
                 ("r2-dense/live-curve", "duplicate", True), ("r2-dense/live-curve", "failed_then_pass", False),
                 ("preflight/live-curve", "missing", False), ("cleanup/live-curve", "exit_one", False))
        for key, action, passes in cases:
            def change(record, key=key, action=action):
                ix = self.index(record, key)
                if action in ("duplicate", "failed_then_pass"):
                    extra = copy.deepcopy(record["steps"][ix])
                    if action == "failed_then_pass":
                        extra["verdict"] = "FAIL"
                        extra["witness"]["exitCode"] = 1
                    record["steps"].insert(ix, extra)
                elif action == "missing":
                    record["steps"].pop(ix)
                elif action == "late":
                    record["steps"].append(record["steps"].pop(ix))
                elif action == "wrong_slot":
                    record["steps"][ix]["witness"]["slot"] = 5
                else:
                    record["steps"][ix]["witness"]["exitCode"] = 1
            with self.subTest(key=key, action=action):
                r = self.score(edit=self.edit_record(f.SESSION, change), root=self.root / (key.replace("/", "-") + action))
                self.assertEqual(r["attemptStatus"], "SCOREABLE" if passes else "NOT SCOREABLE")
                self.assert_status(r, "G3 live-curve " + key.split("/")[0], "SCOREABLE" if passes else "NOT SCOREABLE")
                if not passes:
                    self.assertTrue(all(p["status"] == "NOT SCOREABLE" for p in r["predictions"]))

    def test_revert_requires_exit_zero_correct_slot(self):
        for case, payload in enumerate((None, f.live_curve(1, 1), f.live_curve(2), f.live_curve(1, False))):
            def change(record, payload=payload):
                record["revertLiveCurve"] = payload
            r = self.score(edit=self.edit_record(f.SESSION, change), root=self.root / str(case))
            self.assertEqual(r["attemptStatus"], "NOT SCOREABLE")
            self.assert_status(r, "G3 live-curve revert", "NOT SCOREABLE")

    def test_registered_order_and_targets_are_required(self):
        def wrong_order(plan):
            plan["runs"][2], plan["runs"][3] = plan["runs"][3], plan["runs"][2]
        with self.assertRaisesRegex(ValueError, "registered|section 25"):
            self.score(edit=self.edit_record("plan.json", wrong_order))
        def wrong_dense(root):
            path = next(root.glob("*r2-dense_sweep.csv"))
            f.write_csv(path, f.read_csv(path)[1:])
        with self.assertRaisesRegex(ValueError, "section 25 dense targets"):
            self.score(edit=wrong_dense, root=self.root / "dense")

    def test_missing_live_curve_plan_refused(self):
        def change(plan):
            run = next(r for r in plan["runs"] if r["id"] == "r3")
            run["steps"].pop(1)
        with self.assertRaisesRegex(ValueError, "applies a profile without"):
            self.score(edit=self.edit_record("plan.json", change))

    def test_context_cannot_override_windows_and_drop_files_are_refused(self):
        ctx = copy.deepcopy(f.CONTEXT)
        ctx["decodedFloorEndMhz"]["R1"] = 1500
        r = self.score(context=ctx)
        self.assertEqual(r["floors"]["R1"]["decodedMhz"], 1500)
        self.assertEqual(r["floors"]["R1"]["measuredMhz"], 1470)
        self.assert_status(r, "Q2", "HOLD", "8 of 8")
        ctx = f.context("r4_dropped")
        with self.assertRaisesRegex(ValueError, "not a section 23 sweep"):
            self.score(context=ctx, root=self.root / "extra_drop_files")
        for changes in ({"droppedArms": {"unknown": "drop"}}, {"droppedArms": {"R2": ""}},
                        {"droppedArms": {"R3": "SYNTHETIC unstable"}},
                        {"decodedFloorEndMhz": {"R1": float("nan")}}, {"section24U2": {"medianMhz": 1575, "source": ""}}):
            ctx = copy.deepcopy(f.CONTEXT)
            ctx.update(changes)
            with self.assertRaises(ValueError):
                s.check_context(ctx)

    def test_attempt_ledger_and_import_requirement(self):
        f.create(self.root)
        (self.root / "ATTEMPTS.md").write_text(f"| 4 | {f.SESSION} |\n", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "attempt 4 is outside 1-3"):
            s.score(self.root, f.CONTEXT, False, session_file=f.SESSION, ledger=self.root / "ATTEMPTS.md")
        with patch.object(s.s24, "verify_import", side_effect=ValueError("verified import required")) as verify:
            with self.assertRaisesRegex(ValueError, "verified import required"):
                s.score(self.root, f.CONTEXT)
            verify.assert_called_once()

    def test_default_verified_import_path_and_tampering(self):
        """Exercise the actual default verifier, not the synthetic bypass."""
        f.create(self.root)
        from import_bench_session import SCHEMA
        def digest(path):
            return hashlib.sha256(path.read_bytes()).hexdigest().upper()
        record_path = self.root / f.SESSION
        record = json.loads(record_path.read_text(encoding="utf-8"))
        record.update(status="PASS", gpuName=s.CFG.gpu_name, gpuUuid="GPU-SYNTHETIC",
                      planHash=digest(self.root / "plan.json"))
        record_path.write_text(json.dumps(record), encoding="utf-8")
        session = dict(file=f.SESSION, sha256=digest(record_path), status="PASS", gpuName=s.CFG.gpu_name,
                       gpuUuid="GPU-SYNTHETIC", plan="plan.json", planSha256=digest(self.root / "plan.json"))
        accepted = []
        for path in self.root.glob("*_sweep.csv"):
            voltage = path.with_name(path.stem + "_voltage.csv")
            accepted.append(dict(key=path.stem, desktopLoad={"status": "quiet"},
                files={p.name: digest(p) for p in (path, path.with_suffix(".json"), voltage)},
                joins=[{"csv": path.name, "voltage": voltage.name}]))
        (self.root / "IMPORT.json").write_text(json.dumps(dict(schema=SCHEMA, session=session, accepted=accepted)), encoding="utf-8")
        result = s.score(self.root, f.CONTEXT, ledger=self.root / "ATTEMPTS.md")
        self.assertEqual([p["status"] for p in result["predictions"]], ["HOLD"] * 5)
        path = next(self.root.glob("*r2-gemm_sweep.csv"))
        path.write_bytes(path.read_bytes() + b"\n")
        with self.assertRaisesRegex(ValueError, "differs from IMPORT.json"):
            s.score(self.root, f.CONTEXT, ledger=self.root / "ATTEMPTS.md")

    def test_report_contains_required_descriptions_ascii_and_sample_size(self):
        r = self.score("r4_dropped")
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            s.report(r)
        text = output.getvalue()
        text.encode("ascii")
        for expected in ("N = 1 card", "R4 is DROPPED", "stock-stock", "regret", "undershot", "VID codes",
                         "R1 to R2 movement", "memory-four", "another session, descriptive only", "never a reason to re-run"):
            self.assertIn(expected, text)

    def test_scoped_readers_restore_section24_and_section23_on_error(self):
        original = (s.s24.CFG, s.s24.SUITES, s.s24.s23.REGISTRATION)
        with self.assertRaisesRegex(RuntimeError, "synthetic"):
            with s.readers(("R1", "R3"), "R3"):
                self.assertEqual(s.s24.SUITES, ("stock-1", "r1", "r3", "stock-last"))
                raise RuntimeError("synthetic")
        self.assertEqual((s.s24.CFG, s.s24.SUITES, s.s24.s23.REGISTRATION), original)

    def test_exact_stock_drift_boundary_both_signs(self):
        for ratio, expected in ((.985, "SCOREABLE"), (1.015, "SCOREABLE"),
                                (.984999999, "NOT SCOREABLE"), (1.015000001, "NOT SCOREABLE")):
            def edit(root, ratio=ratio):
                path = next(root.glob("*stock-last-gemm_sweep.csv"))
                rows = f.read_csv(path)
                for row in rows:
                    row["bench_throughput"] = float(row["bench_throughput"]) * ratio
                f.write_csv(path, rows)
            with self.subTest(ratio=ratio):
                r = self.score(edit=edit, root=self.root / str(ratio))
                self.assertEqual(r["attemptStatus"], expected)

    def test_q3_order_fails_with_both_deeper_nearness_counts_passing(self):
        def edit(root):
            for name in s.COMPUTE:
                f.write_suite(next(root.glob("*r1-" + name + "_sweep.csv")), 1680)
        r = self.score(edit=edit)
        self.assertEqual([len(r["descriptive"][arm]["nearFloorCompute"]) for arm in ("R3", "R4")], [6, 6])
        self.assert_status(r, "Q3 R3", "HOLD")
        self.assert_status(r, "Q3 R4", "HOLD")
        self.assert_status(r, "Q3 order", "FAIL", "Strict increase")

    def test_q3_five_near_deeper_arm_fails_despite_strict_medians(self):
        def edit(root):
            f.write_suite(next(root.glob("*r3-attention_sweep.csv")), 1575)
        r = self.score(edit=edit)
        self.assertEqual(len(r["descriptive"]["R3"]["nearFloorCompute"]), 5)
        self.assertLess(r["medians"]["r1"], r["medians"]["r3"])
        self.assertLess(r["medians"]["r3"], r["medians"]["r4"])
        self.assert_status(r, "Q3 R3", "FAIL", "R3 has 5 of 8")
        self.assert_status(r, "Q3 R4", "HOLD")
        self.assert_status(r, "Q3 order", "HOLD")

    def test_r4_only_floor_and_window_blocks(self):
        for case in ("hole", "window"):
            def edit(root, case=case):
                path = next(root.glob("*r4-dense_sweep_voltage.csv"))
                rows = f.read_csv(path)
                for row in rows:
                    target = float(row["target"])
                    if case == "hole" and target == 1695:
                        row["voltage"] = .750
                    elif case == "window":
                        row["voltage"] = .744 if target <= 1845 else .756
                f.write_csv(path, rows)
            r = self.score(edit=edit, root=self.root / case)
            self.assertEqual(r["attemptStatus"], "SCOREABLE")
            self.assertEqual([p["status"] for p in r["predictions"]], ["HOLD", "HOLD", "HOLD", "NOT SCOREABLE", "HOLD"])
            self.assert_status(r, "Q3 order", "HOLD", "Order scored over R1 < R3")
            self.assertEqual(r["q3OrderArms"], ["R1", "R3"])

    def set_dense_volts(self, arm, reads):
        def edit(root):
            path = next(root.glob("*" + arm + "-dense_sweep_voltage.csv"))
            rows = f.read_csv(path)
            for row in rows:
                if float(row["target"]) in reads:
                    row["voltage"] = reads[float(row["target"])]
            f.write_csv(path, rows)
        return edit

    def test_amendment1c_one_code_low_inside_r1_and_r2_floor_passes(self):
        """Amendment 1 C: one target one code low inside R1's or R2's floor passes gate 4 and is reported"""
        for arm in ("r1", "r2"):
            r = self.score(edit=self.set_dense_volts(arm, {1380: .738}), root=self.root / ("c-" + arm))
            name = "G4 floor " + arm.upper()
            self.assert_status(r, name, "SCOREABLE", "PASS under Amendment 1 C: one target, 1380 MHz, read 0.738 V")
            self.assertEqual(r["floors"][arm.upper()]["amendment1C"], {"targetMhz": 1380.0, "volts": .738})
            self.assertEqual(r["floors"][arm.upper()]["measuredMhz"], 1470)
            self.assert_status(r, "Q1", "HOLD")

    def test_amendment1c_refuses_everything_outside_its_one_case(self):
        """Amendment 1 C passes nothing else: two low targets, two codes low, the lowest target low, or R3"""
        cases = {
            "two-low": ("r1", {1380: .738, 1410: .738}, "G4 floor R1"),
            "two-codes": ("r1", {1380: .731}, "G4 floor R1"),
            "lowest": ("r2", {1320: .738}, "G4 floor R2"),
            "r3": ("r3", {1590: .738}, "G4 floor R3"),
        }
        for label, (arm, reads, gate) in cases.items():
            r = self.score(edit=self.set_dense_volts(arm, reads), root=self.root / label)
            self.assert_status(r, gate, "NOT SCOREABLE", "FLOOR_CHECK_FAILED")
            self.assertIsNone(r["floors"][arm.upper()]["amendment1C"])
            self.assertEqual(r["attemptStatus"], "SCOREABLE")

    def test_named_r4_floor_fixture_reports_the_shortened_order(self):
        r = self.score("r4_floor_failure")
        self.assert_status(r, "Q3 R3", "HOLD")
        self.assert_status(r, "Q3 R4", "NOT SCOREABLE")
        self.assert_status(r, "Q3 order", "HOLD", "Order scored over R1 < R3")
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            s.report(r)
        self.assertIn("Q3 order is HOLD: Order scored over R1 < R3.", output.getvalue())

    def test_q3_order_needs_two_arms_including_a_deeper_arm(self):
        def edit(root, block_r1=True):
            for arm, hole in ((("r1", 1380), ("r4", 1695)) if block_r1 else (("r4", 1695),)):
                path = next(root.glob("*" + arm + "-dense_sweep_voltage.csv"))
                rows = f.read_csv(path)
                next(row for row in rows if float(row["target"]) == hole)["voltage"] = .750
                f.write_csv(path, rows)
        r = self.score("r3_floor_failure", edit=edit)
        self.assertEqual(r["q3OrderArms"], [])
        self.assert_status(r, "Q3 order", "NOT SCOREABLE", "at least two unblocked arms")
        r = self.score("r3_floor_failure", root=self.root / "one",
                       edit=lambda root: edit(root, block_r1=False))
        self.assertEqual(r["q3OrderArms"], ["R1"])
        self.assert_status(r, "Q3 order", "NOT SCOREABLE", "including a deeper arm")
        def block_r3(root):
            path = next(root.glob("*r3-dense_sweep_voltage.csv"))
            rows = f.read_csv(path)
            next(row for row in rows if float(row["target"]) == 1590)["voltage"] = .750
            f.write_csv(path, rows)
        r = self.score("outside_window", edit=block_r3, root=self.root / "deeper_only")
        self.assertEqual(r["q3OrderArms"], ["R4"])
        self.assert_status(r, "Q3 R4", "HOLD")
        self.assert_status(r, "Q3 order", "NOT SCOREABLE", "at least two unblocked arms")

    def test_measured_floor_off_aim_and_floor_tolerance_boundaries(self):
        for case, floor_status in (("off_aim", "PASS"), ("tolerance", "PASS"),
                                   ("missing", "FLOOR_NOT_FOUND"), ("unlocated", "FLOOR_END_NOT_LOCATED")):
            def edit(root, case=case):
                path = next(root.glob("*r1-dense_sweep_voltage.csv"))
                rows = f.read_csv(path)
                for row in rows:
                    t = float(row["target"])
                    if case == "off_aim":
                        row["voltage"] = .744 if t <= 1500 else .756
                    elif case == "tolerance":
                        row["voltage"] = .741 if t <= 1470 else .756
                    else:
                        row["voltage"] = .756 if case == "missing" else .744
                f.write_csv(path, rows)
            r = self.score(edit=edit, root=self.root / case)
            self.assertEqual(r["floors"]["R1"]["status"], floor_status)
            if case == "off_aim":
                self.assertEqual(r["floors"]["R1"]["measuredMhz"], 1500)
                self.assertEqual(r["floors"]["R1"]["decodedMhz"], 1470)
                self.assert_status(r, "Q2", "HOLD")
            self.assertEqual(r["attemptStatus"], "SCOREABLE")


class Amendment2CounterTests(unittest.TestCase):
    """Amendment 2: a REPORTED energy-counter pass that decides nothing and leaves registered lines alone."""

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)

    def score(self, root, edit=None):
        generated = f.create(root, "all_hold")
        if edit:
            edit(root)
        return s.score(root, generated, require_import=False, session_file=f.SESSION, ledger=root / "ATTEMPTS.md")

    @staticmethod
    def set_counter(path, change):
        rows = f.read_csv(path)
        for row in rows:
            change(row)
        f.write_csv(path, rows)

    @staticmethod
    def text(result):
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            s.report(result)
        return output.getvalue()

    @staticmethod
    def registered(result):
        return {k: v for k, v in result.items() if k != "counterReported"}

    def test_equal_counter_reproduces_registered_optima_and_agrees(self):
        r = self.score(self.root)
        c = r["counterReported"]
        self.assertEqual(c["optima"], r["optima"])
        self.assertEqual(c["medians"], r["medians"])
        self.assertEqual(c["allWorkloadMedians"], r["allWorkloadMedians"])
        self.assertEqual(c["stockStockChanged"], r["stockStockChanged"])
        self.assertEqual(set(c["agreement"]), {"G1", "Q1", "Q2", "Q3 R3", "Q3 R4", "Q3 order"})
        self.assertTrue(all(c["agreement"].values()), c["agreement"])
        self.assertAlmostEqual(c["arms"]["R1"]["regret"]["meanPct"], r["descriptive"]["R1"]["regret"]["meanPct"])

    def test_counter_disagreement_changes_no_registered_value_or_line(self):
        plain = self.score(self.root / "plain")

        def edit(root):
            for name in f.COMPUTE:
                self.set_counter(next(root.glob("*r2-" + name + "_sweep.csv")), lambda row: row.update(
                    energy_avg_power_w=110 if row["target_frequency_mhz"] == "1575" else row["energy_avg_power_w"]))
        moved = self.score(self.root / "moved", edit)
        self.assertEqual(self.registered(moved), self.registered(plain))
        c = moved["counterReported"]
        self.assertEqual(c["medians"]["r2"], 1470)
        self.assertIs(c["conditions"]["Q1"], False)
        self.assertIs(c["registeredConditions"]["Q1"], True)
        self.assertIs(c["agreement"]["Q1"], False)
        self.assertEqual(self.item(moved, "Q1")["status"], "HOLD")
        caveat = "identifies the slot Afterburner holds, not what the driver applies. N = 1 card.\n"
        before, after = (self.text(v).split(caveat) for v in (plain, moved))
        self.assertEqual(before[0], after[0])
        self.assertIn("REPORTED agreement for Q1: the registered figure's condition is met, the counter figure's is "
                      "not met; DISAGREE: the result depends on the power estimator.", after[1])
        self.assertTrue(after[1].startswith("Amendment 2 REPORTED pass"))
        (before[1] + after[1]).encode("ascii")

    def item(self, result, name):
        return next(v for v in result["gates"] + result["predictions"] if v["name"] == name)

    def test_counter_validation_window_value_and_column(self):
        cases = {"window-at-limit": lambda row: row.update(energy_window_seconds=9.51),
                 "window-over": lambda row: row.update(energy_window_seconds=9.52),
                 "zero": lambda row: row.update(energy_avg_power_w=0),
                 "blank": lambda row: row.update(energy_avg_power_w=""),
                 "missing": lambda row: row.pop("energy_avg_power_w")}
        for case, change in cases.items():
            with self.subTest(case):
                def edit(root):
                    self.set_counter(next(root.glob("*stock-1-copy_sweep.csv")), change)
                r = self.score(self.root / case, edit)
                c = r["counterReported"]
                self.assertEqual(r["attemptStatus"], "SCOREABLE")
                if case == "window-at-limit":
                    self.assertEqual(c["unavailable"]["stock-1"], [])
                    self.assertIs(c["conditions"]["G1"], True)
                    continue
                self.assertEqual(c["unavailable"]["stock-1"], ["copy"])
                self.assertIsNone(c["optima"]["stock-1"]["copy"])
                self.assertIsNone(c["allWorkloadMedians"]["stock-1"])
                self.assertEqual(c["medians"]["stock-1"], r["medians"]["stock-1"])
                self.assertIsNone(c["conditions"]["G1"])
                self.assertIsNone(c["agreement"]["G1"])
                self.assertEqual(c["stockStockCompared"], 11)
                self.assertIn("unavailable workloads ['copy']", self.text(r))


class SentenceResult(unittest.TextTestResult):
    def addSuccess(self, test):
        super().addSuccess(test)
        self.stream.writeln("[PASS] " + (test.shortDescription() or test.id().rsplit(".", 1)[-1].replace("_", " ")))


if __name__ == "__main__":
    result = unittest.TextTestRunner(resultclass=SentenceResult, verbosity=0).run(
        unittest.defaultTestLoader.loadTestsFromModule(sys.modules[__name__]))
    sys.exit(0 if result.wasSuccessful() else 1)
