"""Exercise the proposal now and the same file after promotion; synthetic CPU-only data."""
import contextlib
import copy
import hashlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE / "fixtures_section24"))
import score_section24 as s
import make_session as f


class ScorerTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)

    def score(self, case="all_hold", edit=None, context=None):
        f.create(self.root, case)
        if edit:
            edit(self.root)
        return s.score(self.root, context or f.CONTEXT, require_import=False,
                       session_file=f.SESSION, ledger=self.root / "ATTEMPTS.md")

    def item(self, result, name):
        return next(v for v in result["gates"] + result["predictions"] if v["name"] == name)

    def assert_verdict(self, result, name, status, reason):
        item = self.item(result, name)
        self.assertEqual(item["status"], status)
        self.assertIn(reason, item["reason"])

    def test_all_hold(self):
        """Every prediction holds with an even split and non-target achieved clocks."""
        r = self.score()
        for p in r["predictions"]:
            self.assertEqual(p["status"], "HOLD", p)
            self.assertTrue(p["reason"].endswith("."))
        self.assert_verdict(r, "P1", "HOLD", "strictly U2 > U1 > S > L1 > L2")
        self.assert_verdict(r, "P3 L1", "HOLD", "52.5 MHz from")
        self.assertEqual(r["medians"]["stock-1"], 1207.5)
        self.assertEqual(r["medians"]["l1"], 1102.5)
        # Six witness gates, then one live-curve gate per run (12) and the revert's.
        self.assertEqual([v["name"].split()[0] for v in r["gates"]], ["G1"]+["G2"]*4+["G3"]*4+["G4"]*19)
        self.assertEqual(sum(v["name"].startswith("G4 live-curve") for v in r["gates"]), 13)

    def test_tie_only_upper_step(self):
        """A U2/U1 tie refutes P1 only at that step."""
        r = self.score("u2_u1_tie")
        self.assert_verdict(r, "P1", "FAIL", "u2 > u1 (1470 > 1470 MHz)")
        self.assertEqual(self.item(r, "P1")["reason"].count(" > "), 2)
        self.assertEqual(r["halves"], {"P1-down": True, "P1-up": False})

    def test_acceptance_window(self):
        """An outside L1 window blocks L1 and P1 while U1 stays scored."""
        r = self.score("outside_window")
        self.assert_verdict(r, "G3 L1", "NOT SCOREABLE", "1245 MHz")
        for name in ("P1", "P2 L1", "P3 L1", "P4 L1"):
            self.assert_verdict(r, name, "NOT SCOREABLE", "1102.5-1207.5")
        self.assert_verdict(r, "P2 U1", "HOLD", "8 of 8")

    def test_floor_check(self):
        """A hole below L2's floor end blocks its own predictions and P1."""
        r = self.score("broken_floor")
        self.assert_verdict(r, "G2 L2", "NOT SCOREABLE", "FLOOR_CHECK_FAILED")
        for name in ("P1", "P2 L2", "P3 L2", "P4 L2"):
            self.assert_verdict(r, name, "NOT SCOREABLE", "FLOOR_CHECK_FAILED")
        self.assert_verdict(r, "P4 U2", "HOLD", "8 of 8 compute-bound")

    def test_stock_return(self):
        """A 1.6 percent throughput drift blocks all predictions."""
        r = self.score("stock_return_failure")
        self.assert_verdict(r, "G1 stock return", "NOT SCOREABLE", "1.6%")
        for p in r["predictions"]:
            self.assertEqual(p["status"], "NOT SCOREABLE")
            self.assertIn("stock-return gate failed", p["reason"])

    def test_stock_median_gate(self):
        """A stock median change fails the gate even below the drift threshold."""
        def edit(root):
            for n in ("conv", "attention"):
                path = next(root.glob("*stock-last-"+n+"_sweep.csv"))
                path.write_bytes((HERE / "fixtures_section24/suite-1155.csv").read_bytes())
        r = self.score(edit=edit)
        self.assert_verdict(r, "G1 stock return", "NOT SCOREABLE", "1207.5 and 1155 MHz")
        self.assert_verdict(r, "P1", "NOT SCOREABLE", "stock-return gate failed")

    def test_undershot_peak_is_kept(self):
        """An undershot efficiency maximum remains eligible and is reported by target."""
        r = self.score("undershot_peak")
        self.assertEqual(r["optima"]["u2"]["gemm"], 2100)
        self.assertEqual(r["descriptive"]["U2"]["undershot"]["gemm"], [{"targetMhz": 2100, "achievedMhz": 1650.0}])
        self.assert_verdict(r, "P2 U2", "HOLD", "7 of 8")
        self.assert_verdict(r, "P1", "HOLD", "strictly")

    def test_memory_below_all_floors(self):
        """Memory-bound optima below every floor do not enter P2's denominator."""
        r = self.score("memory_below_every_floor")
        for rung in s.RUNGS:
            for n in f.WORKLOADS[:4]:
                self.assertLess(r["optima"][rung.lower()][n], r["floors"][rung]["measuredMhz"])
            self.assert_verdict(r, "P2 "+rung, "HOLD", "of 8 compute-bound")

    def test_fourth_attempt(self):
        """The scorer refuses a fourth attempt with A6's reason."""
        with self.assertRaisesRegex(ValueError, "attempt 4 is outside 1-3"):
            self.score("fourth_attempt")

    def test_ledger_missing_duplicate_and_absent(self):
        """A6 refuses missing ledgers, absent lines and duplicate session lines."""
        for text, expected in ((None, "does not exist"), ("", "found 0"),
                               (f"| 1 | {f.SESSION} |\n| 2 | {f.SESSION} |", "found 2")):
            path = self.root / "ledger.md"
            if text is not None:
                path.write_text(text, encoding="utf-8")
            with self.assertRaisesRegex(ValueError, expected):
                s.read_attempt(f.SESSION, path)

    def test_witness_before_suite(self):
        """A failed or late witness blocks the whole attempt explicitly."""
        for late in (False, True):
            root = self.root / str(late)
            f.create(root)
            path = root / f.SESSION
            rec = json.loads(path.read_text())
            ix = next(i for i, v in enumerate(rec["steps"]) if v["key"] == "u2/witness-900")
            if late:
                rec["steps"].append(rec["steps"].pop(ix))
            else:
                rec["steps"][ix]["verdict"] = "FAIL"
            path.write_text(json.dumps(rec), encoding="utf-8")
            r = s.score(root, f.CONTEXT, False, session_file=f.SESSION, ledger=root / "ATTEMPTS.md")
            self.assert_verdict(r, "G4 u2", "NOT SCOREABLE", "failed, is missing, duplicated or late")
            for p in r["predictions"]:
                self.assertEqual(p["status"], "NOT SCOREABLE")
                self.assertIn("G4 u2 failed", p["reason"])

    def edit_session(self, change):
        def edit(root):
            path = root / f.SESSION
            rec = json.loads(path.read_text())
            change(rec)
            path.write_text(json.dumps(rec), encoding="utf-8")
        return edit

    def assert_all_blocked(self, result, gate, reason):
        self.assert_verdict(result, gate, "NOT SCOREABLE", reason)
        for p in result["predictions"]:
            self.assertEqual(p["status"], "NOT SCOREABLE")
            self.assertIn(gate + " failed", p["reason"])

    @staticmethod
    def index(rec, key):
        return next(i for i, v in enumerate(rec["steps"]) if v["key"] == key)

    def test_live_curve_clean(self):
        """Every live-curve check passing leaves all thirteen gates SCOREABLE."""
        r = self.score()
        gates = [g for g in r["gates"] if g["name"].startswith("G4 live-curve")]
        self.assertEqual([g["name"].split()[-1] for g in gates],
                         ["preflight", "stock-1", "l1-dense", "l1", "l2-dense", "l2", "u1-dense", "u1",
                          "u2-dense", "u2", "stock-last", "cleanup", "revert"])
        self.assertTrue(all(g["status"] == "SCOREABLE" for g in gates))
        self.assert_verdict(r, "G4 live-curve u1", "SCOREABLE", "u1/live-curve (slot 4) passed once")
        self.assertEqual(len(r["liveCurveRecords"]), 13)

    def test_live_curve_suite_failure_missing_late_or_wrong(self):
        """A suite run's check that failed, is missing, is late or names another slot blocks every prediction."""
        def fail(rec):
            rec["steps"][self.index(rec, "u1/live-curve")]["verdict"] = "FAIL"
        def exit1(rec):
            rec["steps"][self.index(rec, "u1/live-curve")]["witness"]["exitCode"] = 1
        def missing(rec):
            rec["steps"].pop(self.index(rec, "u1/live-curve"))
        def late(rec):
            rec["steps"].append(rec["steps"].pop(self.index(rec, "u1/live-curve")))
        def wrong_slot(rec):
            rec["steps"][self.index(rec, "u1/live-curve")]["witness"]["slot"] = 2
        def boolean(rec):
            rec["steps"][self.index(rec, "u1/live-curve")]["witness"]["exitCode"] = False
        def no_payload(rec):
            rec["steps"][self.index(rec, "u1/live-curve")]["witness"] = None
        for change in (fail, exit1, missing, late, wrong_slot, boolean, no_payload):
            with self.subTest(change.__name__):
                root = self.root / change.__name__
                f.create(root)
                self.edit_session(change)(root)
                r = s.score(root, f.CONTEXT, False, session_file=f.SESSION, ledger=root / "ATTEMPTS.md")
                self.assert_all_blocked(r, "G4 live-curve u1", "exactly one PASS with exit 0 before the suite")

    def test_live_curve_resumed_suite_run(self):
        """C1: a suite run's FAIL that a resume replaced with a PASS still blocks the attempt."""
        def resumed(rec):
            # Run-Plan.ps1 keeps the FAIL in history and re-runs the whole interrupted run.
            ix = self.index(rec, "u1/profile")
            failed = [copy.deepcopy(rec["steps"][ix]), copy.deepcopy(rec["steps"][ix + 1])]
            failed[1].update(verdict="FAIL", witness=f.live_curve(4, 1), error="Live-curve Profile4 check exited 1.")
            rec["steps"][ix:ix] = failed
        r = self.score(edit=self.edit_session(resumed))
        self.assert_all_blocked(r, "G4 live-curve u1", "has 2 record(s)")
        statuses = [v["verdict"] for v in r["liveCurveRecords"] if v["key"] == "u1/live-curve"]
        self.assertEqual(statuses, ["FAIL", "PASS"])

    def test_live_curve_non_suite_failures(self):
        """C2: a failed check in a dense run, preflight or cleanup blocks; repeated passes do not."""
        for key in ("l2-dense/live-curve", "preflight/live-curve", "cleanup/live-curve"):
            run, slot = key.split("/")[0], f.SLOTS[key.split("/")[0].removesuffix("-dense")]
            def resumed(rec, key=key, slot=slot):
                ix = self.index(rec, key)
                failed = copy.deepcopy(rec["steps"][ix])
                failed.update(verdict="FAIL", witness=f.live_curve(slot, 2))
                rec["steps"].insert(ix, failed)
            with self.subTest(key):
                root = self.root / run
                f.create(root)
                self.edit_session(resumed)(root)
                r = s.score(root, f.CONTEXT, False, session_file=f.SESSION, ledger=root / "ATTEMPTS.md")
                self.assert_all_blocked(r, "G4 live-curve " + run, "1 not passing")
        def repeated(rec):
            ix = self.index(rec, "l2-dense/live-curve")
            rec["steps"].insert(ix, copy.deepcopy(rec["steps"][ix]))
        root = self.root / "repeated"
        f.create(root)
        self.edit_session(repeated)(root)
        r = s.score(root, f.CONTEXT, False, session_file=f.SESSION, ledger=root / "ATTEMPTS.md")
        self.assert_verdict(r, "G4 live-curve l2-dense", "SCOREABLE", "passed in all 2 record(s)")
        self.assert_verdict(r, "P1", "HOLD", "strictly")
        def missing(rec):
            rec["steps"].pop(self.index(rec, "cleanup/live-curve"))
        root = self.root / "missing"
        f.create(root)
        self.edit_session(missing)(root)
        r = s.score(root, f.CONTEXT, False, session_file=f.SESSION, ledger=root / "ATTEMPTS.md")
        self.assert_all_blocked(r, "G4 live-curve cleanup", "has 0 record(s)")

    def test_live_curve_revert(self):
        """C2: the revert's check must record exit 0 for the revert slot."""
        cases = {"exit1": f.live_curve(1, 1), "null": None, "wrong-slot": f.live_curve(2), "absent": "absent"}
        for name, payload in cases.items():
            def change(rec, payload=payload):
                if payload == "absent":
                    del rec["revertLiveCurve"]
                else:
                    rec["revertLiveCurve"] = payload
            with self.subTest(name):
                root = self.root / name
                f.create(root)
                self.edit_session(change)(root)
                r = s.score(root, f.CONTEXT, False, session_file=f.SESSION, ledger=root / "ATTEMPTS.md")
                self.assert_all_blocked(r, "G4 live-curve revert", "exit 0 for that slot is required")

    def test_live_curve_plan_structure(self):
        """A plan whose apply lacks its check, or whose revert lacks one, is refused."""
        def drop_check(plan):
            run = next(r for r in plan["runs"] if r["id"] == "l1")
            run["steps"] = [v for v in run["steps"] if v["type"] != "live-curve"]
        def other_slot(plan):
            next(r for r in plan["runs"] if r["id"] == "u2")["steps"][1]["slot"] = 4
        def no_revert(plan):
            del plan["revert"]["liveCurve"]
        for change, expected in ((drop_check, "run l1 applies a profile without"),
                                 (other_slot, "run u2 applies a profile without"),
                                 (no_revert, "revert has no A3-1")):
            with self.subTest(change.__name__):
                root = self.root / change.__name__
                f.create(root)
                path = root / "plan.json"
                plan = json.loads(path.read_text())
                change(plan)
                path.write_text(json.dumps(plan), encoding="utf-8")
                with self.assertRaisesRegex(ValueError, expected):
                    s.score(root, f.CONTEXT, False, session_file=f.SESSION, ledger=root / "ATTEMPTS.md")

    def test_threshold_counts(self):
        """P2 and P4 retain their exact 6/8 and 9/12 thresholds."""
        r = self.score()
        self.assert_verdict(r, "P2 L1", "HOLD", "6 of 8")
        self.assert_verdict(r, "P4 L1", "HOLD", "11 of 12")
        def replace_peak(root, run, names, optimum):
            for n in names:
                path = next(root.glob("*"+run+"-"+n+"_sweep.csv"))
                path.write_bytes((HERE / f"fixtures_section24/suite-{optimum}.csv").read_bytes())
        replace_peak(self.root, "l1", ["bgemm32"], 1050)
        r = s.score(self.root, f.CONTEXT, False, session_file=f.SESSION, ledger=self.root / "ATTEMPTS.md")
        self.assert_verdict(r, "P2 L1", "FAIL", "5 of 8")
        replace_peak(self.root, "l1", ["bgemm32", "bgemm64"], 1260)
        r = s.score(self.root, f.CONTEXT, False, session_file=f.SESSION, ledger=self.root / "ATTEMPTS.md")
        self.assert_verdict(r, "P4 L1", "HOLD", "9 of 12")
        replace_peak(self.root, "l1", ["bgemm256"], 1260)
        r = s.score(self.root, f.CONTEXT, False, session_file=f.SESSION, ledger=self.root / "ATTEMPTS.md")
        self.assert_verdict(r, "P4 L1", "FAIL", "8 of 12")

    def test_measured_not_decoded(self):
        """Moving decoded values or descriptive E1 never changes predictions."""
        r = self.score()
        context = copy.deepcopy(f.CONTEXT)
        context["decodedFloorEndMhz"] = {r: 2000 for r in s.RUNGS}
        context["section23E1"]["medianMhz"] = 1995
        other = s.score(self.root, context, False, session_file=f.SESSION, ledger=self.root / "ATTEMPTS.md")
        self.assertEqual(r["predictions"], other["predictions"])
        self.assert_verdict(other, "P3 L1", "HOLD", "52.5 MHz from")

    def test_upper_direction_and_proximity_thresholds(self):
        """Upward P2 and P4 hold at six of eight and fail at five of eight."""
        f.create(self.root)
        for count, expected in ((2, "HOLD"), (3, "FAIL")):
            for n in s.COMPUTE[:count]:
                path = next(self.root.glob("*u1-"+n+"_sweep.csv"))
                path.write_bytes((HERE / f"fixtures_section24/suite-{f.STOCK[n]}.csv").read_bytes())
            r = s.score(self.root, f.CONTEXT, False, session_file=f.SESSION, ledger=self.root / "ATTEMPTS.md")
            self.assert_verdict(r, "P2 U1", expected, f"{8-count} of 8")
            self.assert_verdict(r, "P4 U1", expected, f"{8-count} of 8 compute-bound")

    def test_p3_below_and_above(self):
        """P3 fails on either side of the measured floor rather than using a one-sided cap."""
        f.create(self.root)
        for optimum in (1260, 1575):
            for n in s.COMPUTE:
                path = next(self.root.glob("*u1-"+n+"_sweep.csv"))
                path.write_bytes((HERE / f"fixtures_section24/suite-{optimum}.csv").read_bytes())
            r = s.score(self.root, f.CONTEXT, False, session_file=f.SESSION, ledger=self.root / "ATTEMPTS.md")
            self.assert_verdict(r, "P3 U1", "FAIL", f"median optimum is {optimum} MHz")

    def test_floor_missing_unbounded_and_tolerance(self):
        """A missing floor or unlocated end blocks scoring while exact 3 mV passes."""
        f.create(self.root)
        path = next(self.root.glob("*l2-dense_sweep_voltage.csv"))
        original = f.load_rows(path)
        for kind, status in (("missing", "FLOOR_NOT_FOUND"), ("flat", "FLOOR_END_NOT_LOCATED"), ("edge", "PASS")):
            rows = copy.deepcopy(original)
            for row in rows:
                if kind == "missing":
                    row["voltage"] = .750
                elif kind == "flat":
                    row["voltage"] = .744
                elif int(row["target"]) <= 1050:
                    row["voltage"] = .747
            f.write_csv(path, rows)
            r = s.score(self.root, f.CONTEXT, False, session_file=f.SESSION, ledger=self.root / "ATTEMPTS.md")
            self.assert_verdict(r, "G2 L2", "SCOREABLE" if status == "PASS" else "NOT SCOREABLE", status)
            self.assert_verdict(r, "P2 L2", "HOLD" if status == "PASS" else "NOT SCOREABLE",
                                "8 of 8" if status == "PASS" else status)

    def test_floor_windows_between_grid_points_and_regret(self):
        """Dense floors between suite points use measured distances and lower-point tie regret."""
        f.create(self.root)
        path = next(self.root.glob("*l2-dense_sweep_voltage.csv"))
        rows = f.load_rows(path)
        for row in rows:
            row["voltage"] = .744 if int(row["target"]) <= 1080 else .756
        f.write_csv(path, rows)
        r = s.score(self.root, f.CONTEXT, False, session_file=f.SESSION, ledger=self.root / "ATTEMPTS.md")
        self.assert_verdict(r, "P3 L2", "HOLD", "30.0 MHz from")
        d = r["descriptive"]["L2"]
        self.assertEqual(d["regret"]["gridPointMhz"], 1050)
        self.assertGreater(d["regret"]["meanPct"], 0)
        self.assertEqual(s.nearest_grid_point(1102.5), 1050)

    def test_unknown_or_duplicate_prefix_files_refused(self):
        """Unknown and duplicate section 24 workload labels are refused explicitly."""
        f.create(self.root)
        source = next(self.root.glob("*l1-gemm_sweep.csv"))
        extra = self.root / "20990102_rtx3070-s24-l1-mystery_sweep.csv"
        extra.write_bytes(source.read_bytes())
        with self.assertRaisesRegex(ValueError, "unknown or duplicate"):
            s.score(self.root, f.CONTEXT, False, session_file=f.SESSION, ledger=self.root / "ATTEMPTS.md")
        extra.unlink()
        extra = self.root / "20990102_rtx3070-s24-l1-gemm_sweep.csv"
        extra.write_bytes(source.read_bytes())
        with self.assertRaisesRegex(ValueError, "unknown or duplicate"):
            s.score(self.root, f.CONTEXT, False, session_file=f.SESSION, ledger=self.root / "ATTEMPTS.md")

    def test_report(self):
        """Every printed verdict has N and descriptive halves remain REPORTED."""
        r = self.score()
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            s.report(r)
        text = buf.getvalue()
        for g in r["gates"] + r["predictions"]:
            line = next(line for line in text.splitlines() if line.startswith(g["name"]+" is "))
            self.assertIn("N = 1 card.", line)
            self.assertIn(g["reason"], line)
        for phrase in ("live-curve record u1/live-curve is REPORTED: slot 4, exit code 0, verdict PASS",
                       "live-curve record revertLiveCurve is REPORTED: slot 1",
                       "P1-down is REPORTED", "P1-up is REPORTED", "registered stock repeat 4 of 12",
                       "decoded floor end", "regret", "undershot suite rows", "excluded from P1"):
            self.assertIn(phrase, text)

    def test_malformed_grid_restores_s23(self):
        """A clipped dense sweep is refused and shared readers are restored."""
        old = s.s23.REGISTRATION
        def edit(root):
            path = next(root.glob("*l1-dense_sweep.csv"))
            path.write_text("\n".join(path.read_text().splitlines()[:-1])+"\n", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "descending, for section 24"):
            self.score(edit=edit)
        self.assertIs(s.s23.REGISTRATION, old)

    def test_other_prefix_ignored_and_above_refused(self):
        """Unrelated prefixes are ignored and above-lock rows cannot fill the grid."""
        def unrelated(root):
            (root / "20990101_rtx3070-s23-e1-gemm_sweep.csv").write_text("invalid", encoding="utf-8")
            (root / "20990101_rtx3070-s24check-l1-gemm_sweep.csv").write_text("invalid", encoding="utf-8")
        r = self.score(edit=unrelated)
        self.assert_verdict(r, "P1", "HOLD", "strictly")
        path = next(self.root.glob("*l1-gemm_sweep.csv"))
        rows = f.load_rows(path)
        rows[0]["lock_miss_direction"] = "above"
        f.write_csv(path, rows)
        with self.assertRaisesRegex(ValueError, "usable rows do not match"):
            s.score(self.root, f.CONTEXT, False, session_file=f.SESSION, ledger=self.root / "ATTEMPTS.md")

    def test_verified_import(self):
        """The default scorer verifies a full synthetic import and detects tampering."""
        f.create(self.root)
        from import_bench_session import SCHEMA
        digest = lambda p: hashlib.sha256(p.read_bytes()).hexdigest().upper()
        recpath = self.root / f.SESSION
        rec = json.loads(recpath.read_text())
        rec.update(status="PASS", gpuName=s.CFG.gpu_name, gpuUuid="GPU-SYNTHETIC",
                   planHash=digest(self.root / "plan.json"))
        recpath.write_text(json.dumps(rec), encoding="utf-8")
        session = dict(file=f.SESSION, sha256=digest(recpath), status="PASS", gpuName=s.CFG.gpu_name,
                       gpuUuid="GPU-SYNTHETIC", plan="plan.json", planSha256=digest(self.root / "plan.json"))
        accepted = []
        for p in self.root.glob("*_sweep.csv"):
            v = p.with_name(p.stem+"_voltage.csv")
            accepted.append(dict(key=p.stem, desktopLoad={"status": "quiet"},
                files={q.name: digest(q) for q in (p, p.with_suffix(".json"), v)},
                joins=[{"csv": p.name, "voltage": v.name}]))
        (self.root / "IMPORT.json").write_text(json.dumps(dict(schema=SCHEMA, session=session, accepted=accepted)), encoding="utf-8")
        r = s.score(self.root, f.CONTEXT, ledger=self.root / "ATTEMPTS.md")
        self.assert_verdict(r, "P1", "HOLD", "strictly")
        path = next(self.root.glob("*u2-gemm_sweep.csv"))
        path.write_text(path.read_text()+"\n", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "differs from IMPORT.json"):
            s.score(self.root, f.CONTEXT, ledger=self.root / "ATTEMPTS.md")

    def test_registered_measurement_order(self):
        """A reordered plan or a dense step after its suite is refused explicitly."""
        f.create(self.root)
        plan = json.loads((self.root / "plan.json").read_text())
        session = json.loads((self.root / f.SESSION).read_text())
        s.check_measurement_order(session, plan)
        reordered = copy.deepcopy(plan)
        reordered["runs"][1:3] = list(reversed(reordered["runs"][1:3]))
        with self.assertRaisesRegex(ValueError, "plan's measured runs do not follow"):
            s.check_measurement_order(session, reordered)
        (self.root / "plan.json").write_text(json.dumps(reordered), encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "plan's measured runs do not follow"):
            s.score(self.root, f.CONTEXT, False, session_file=f.SESSION, ledger=self.root / "ATTEMPTS.md")
        (self.root / "plan.json").write_text(json.dumps(plan), encoding="utf-8")
        reordered = copy.deepcopy(session)
        ix = next(i for i,v in enumerate(reordered["steps"]) if v["key"] == "l1-dense/sweep")
        reordered["steps"].append(reordered["steps"].pop(ix))
        with self.assertRaisesRegex(ValueError, "recorded measurements do not follow"):
            s.check_measurement_order(reordered, plan)
        (self.root / f.SESSION).write_text(json.dumps(reordered), encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "recorded measurements do not follow"):
            s.score(self.root, f.CONTEXT, False, session_file=f.SESSION, ledger=self.root / "ATTEMPTS.md")


class SentenceResult(unittest.TextTestResult):
    def addSuccess(self, test):
        super().addSuccess(test)
        self.stream.writeln("[PASS] " + test.shortDescription())


if __name__ == "__main__":
    result = unittest.TextTestRunner(resultclass=SentenceResult, verbosity=0).run(unittest.defaultTestLoader.loadTestsFromTestCase(ScorerTests))
    sys.exit(0 if result.wasSuccessful() else 1)
