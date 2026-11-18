"""Score the registered section 24 RTX 3070 floor ladder, on N = 1 card.

Proposal only. No ladder measurements were used. Run after promotion with:
  python analysis/score_section24.py SESSION --context CONTEXT.json
The context records decodedFloorEndMhz for L1/L2/U1/U2 and section23E1
{medianMhz, source}; a missing E1 result is explicitly descriptive/unavailable.
The default CLI requires a verified import and docs/section24/ATTEMPTS.md.
"""
import argparse
import csv
import json
import math
import statistics
import sys
from contextlib import contextmanager
from dataclasses import replace
from pathlib import Path
from threading import RLock

# Works both here in the mirrored proposal and after copying into analysis/.
REPO = next(p for p in Path(__file__).resolve().parents
            if (p / "analysis" / "score_section23.py").is_file())
sys.path.append(str(REPO / "analysis"))
import score_section23 as s23
from score_section23 import (read_metadata, read_suite_file, read_dense, find_files,
                            floor_end, stock_return, nearest_grid_point, code, median)
from import_bench_session import verify_import

PREFIX = "rtx3070-s24-"
RUNGS = ("L1", "L2", "U1", "U2")
SUITES = ("stock-1", "l1", "l2", "u1", "u2", "stock-last")
AIMS = {"L1": 1155, "L2": 1050, "U1": 1470, "U2": 1575}
WINDOWS = {"U2": (1522.5, 1627.5), "U1": (1417.5, 1522.5),
           "L1": (1102.5, 1207.5), "L2": (997.5, 1102.5)}
COMPUTE = ("bgemm32", "bgemm64", "bgemm128", "bgemm256", "bgemm1024", "attention", "conv", "gemm")
CFG = replace(s23.REGISTRATION, label_prefix=PREFIX, suites=SUITES)
ATTEMPTS = REPO / "docs" / "section24" / "ATTEMPTS.md"
_LOCK = RLock()


def dense_targets(rung):
    return tuple(range(AIMS[rung] + 150, AIMS[rung] - 151, -30))


@contextmanager
def readers(rung="L1"):
    """Parameterize imported readers without copying them; restore even on refusal.

    Section 23's helpers read their module's REGISTRATION. This scoped adapter follows
    check_section23_dense.py; do not concurrently call s23 outside this adapter.
    """
    with _LOCK:
        old = s23.REGISTRATION
        s23.REGISTRATION = replace(CFG, dense=rung.lower() + "-dense", dense_targets=dense_targets(rung))
        try:
            yield
        finally:
            s23.REGISTRATION = old


class SweepView:
    """A per-rung file view lets the unchanged one-dense find_files do its checks."""
    def __init__(self, paths):
        self.paths = paths

    def rglob(self, pattern):
        return iter(self.paths)


def ladder_files(directory):
    # Section 24 has four dense sweeps, whereas the imported finder expects one.
    paths = []
    for path in Path(directory).rglob("*_sweep.csv"):
        stem = path.stem.removesuffix("_sweep")
        label = stem[stem.index(PREFIX):] if PREFIX in stem else ""
        if label:
            # Other prefixes (including s24check) never enter a scoring view.
            if not (stem.startswith(PREFIX) or "_" + PREFIX in stem):
                continue
            paths.append((path, label))
    suites, dense = None, {}
    dense_labels = {PREFIX + r.lower() + "-dense" for r in RUNGS}
    for rung in RUNGS:
        chosen = PREFIX + rung.lower() + "-dense"
        view = SweepView([p for p, label in paths if label not in dense_labels or label == chosen])
        with readers(rung):
            found, dense[rung] = find_files(view)
        suites = found
    return suites, dense


def read_attempt(session_file, ledger=None):
    # Same A6 parser and 1..3 rule; only the ledger's destination changes.
    with readers():
        return s23.read_attempt(session_file, Path(ledger) if ledger is not None else ATTEMPTS)


def read_context(path):
    with Path(path).open(encoding="utf-8-sig") as handle:
        return check_context(json.load(handle))


def check_context(record):
    # Unlike section 23, four decodes and a cross-session descriptive E1 are needed.
    try:
        decoded = record["decodedFloorEndMhz"]
        if set(decoded) != set(RUNGS):
            raise ValueError
        decoded = {r: float(decoded[r]) for r in RUNGS}
        if not all(math.isfinite(v) and v > 0 for v in decoded.values()):
            raise ValueError
        e1 = record["section23E1"]
        # AMBIGUITY: section 24 names E1 from another session but specifies no input
        # artifact or selection algorithm. Accept a sourced descriptive median only;
        # null reports its absence, and neither value nor source enters P1.
        value = e1["medianMhz"]
        if value is not None:
            value = float(value)
            if not math.isfinite(value) or value <= 0 or not e1["source"]:
                raise ValueError
        if not isinstance(e1["source"], str):
            raise ValueError
    except (KeyError, TypeError, ValueError):
        raise ValueError("The context needs four finite positive decoded floor ends and section23E1 "
                         "with medianMhz (number or null) and source text.") from None
    return {"decodedFloorEndMhz": decoded, "section23E1": {"medianMhz": value, "source": e1["source"]}}


def witness_gates(session, plan):
    """Use the hash-verified bench record, not a hand-entered PASS in the context."""
    gates = []
    actual = session.get("steps", [])
    for run in SUITES:
        planned = [r for r in plan.get("runs", []) if r.get("id") == run]
        reason = "The plan does not contain exactly one suite run with two locked voltage witnesses."
        ok = False
        if len(planned) == 1:
            steps = planned[0].get("steps", [])
            collects = [i for i, s in enumerate(steps) if s.get("type") == "suite"]
            expected = [s for s in steps if s.get("type") == "witness"]
            valid = (len(collects) == 1 and len(expected) == 2
                     and len({s.get("lockMhz") for s in expected}) == 2
                     and all(s.get("lockMhz", 0) > 0 and "voltageMin" in s and "voltageMax" in s
                             and steps.index(s) < collects[0] for s in expected))
            if valid:
                collect_key = run + "/" + steps[collects[0]]["id"]
                ci = [i for i, s in enumerate(actual) if s.get("key") == collect_key]
                details = []
                ok = len(ci) == 1
                for item in expected:
                    key = run + "/" + item["id"]
                    matches = [(i, s) for i, s in enumerate(actual) if s.get("key") == key]
                    passed = (len(matches) == 1 and matches[0][1].get("type") == "witness"
                              and matches[0][1].get("verdict") == "PASS"
                              and len(ci) == 1 and matches[0][0] < ci[0])
                    ok = ok and passed
                    details.append(key + (" passed before its suite" if passed else " failed, is missing, duplicated or late"))
                reason = "; ".join(details) + "."
        gates.append(verdict("G4 " + run, "SCOREABLE" if ok else "NOT SCOREABLE", reason))
    return gates


def live_curve_passed(payload, slot):
    """A3-1: exit 0 (MATCH) passes, for the slot the plan applied. Booleans are not exit codes."""
    return (isinstance(payload, dict) and type(payload.get("exitCode")) is int
            and payload["exitCode"] == 0 and type(payload.get("slot")) is int
            and payload["slot"] == slot)


def planned_live_curves(plan):
    """Every apply is followed by its live-curve check (A3-1), the revert's included.

    Refuse a plan without that structure, as check_measurement_order refuses a
    reordered one: the registered run list always has it.
    """
    checks = []
    for run in plan.get("runs", []):
        steps = run.get("steps", [])
        for i, item in enumerate(steps):
            if item.get("type") != "apply-profile":
                continue
            after = steps[i + 1] if i + 1 < len(steps) else {}
            if (after.get("type") != "live-curve" or type(item.get("slot")) is not int
                    or after.get("slot") != item["slot"] or not after.get("id")):
                raise ValueError(f"The plan's run {run.get('id')} applies a profile without the A3-1 "
                                 "live-curve check of the same slot directly after it.")
            checks.append((run.get("id"), run.get("id") + "/" + after["id"], item["slot"]))
    for run in SUITES:
        if not any(r == run for r, _, _ in checks):
            raise ValueError(f"The plan's suite run {run} has no A3-1 live-curve check.")
    revert = plan.get("revert") or {}
    if not revert.get("liveCurve") or type(revert.get("slot")) is not int:
        raise ValueError("The plan's revert has no A3-1 live-curve check.")
    return checks, revert["slot"]


def live_curve_gates(session, plan):
    """A3-2 with the clarification of 2026-11-09 (C1, C2), from the hash-verified record.

    C1: a suite run's check passes only as exactly one recorded PASS before its
    suite, so a FAIL later replaced on resume does not count (as G4 treats witnesses).
    C2: every other check, the revert's included, blocks the attempt if any
    record of it failed or none exists. Repeated passes there are not failures.
    """
    checks, revert_slot = planned_live_curves(plan)
    actual = session.get("steps", [])
    gates = []
    for run in dict.fromkeys(r for r, _, _ in checks):
        details, ok = [], True
        for _, key, slot in (c for c in checks if c[0] == run):
            records = [(i, v) for i, v in enumerate(actual) if v.get("key") == key]
            good = [v.get("type") == "live-curve" and v.get("verdict") == "PASS"
                    and live_curve_passed(v.get("witness"), slot) for _, v in records]
            if run in SUITES:
                suite_key = [run + "/" + s["id"] for r in plan["runs"] if r.get("id") == run
                             for s in r.get("steps", []) if s.get("type") == "suite"]
                ci = [i for i, v in enumerate(actual) if len(suite_key) == 1 and v.get("key") == suite_key[0]]
                passed = len(records) == 1 and good[0] and len(ci) == 1 and records[0][0] < ci[0]
                details.append(f"{key} (slot {slot}) " + ("passed once before its suite" if passed else
                               f"has {len(records)} record(s); exactly one PASS with exit 0 before the suite is required"))
            else:
                passed = bool(records) and all(good)
                details.append(f"{key} (slot {slot}) " + (f"passed in all {len(records)} record(s)" if passed else
                               f"has {len(records)} record(s), {good.count(False)} not passing; "
                               "at least one record and no failure are required"))
            ok = ok and passed
        gates.append(verdict("G4 live-curve " + run, "SCOREABLE" if ok else "NOT SCOREABLE",
                             "; ".join(details) + "."))
    payload = session.get("revertLiveCurve")
    passed = live_curve_passed(payload, revert_slot)
    exit_code = payload.get("exitCode") if isinstance(payload, dict) else None
    gates.append(verdict("G4 live-curve revert", "SCOREABLE" if passed else "NOT SCOREABLE",
                         f"The revert's check (slot {revert_slot}) recorded exit code "
                         f"{exit_code if exit_code is not None else 'none'}; exit 0 for that slot is required."))
    return gates


def live_curve_records(session):
    """Every live-curve record in the history, in order, plus the revert's, for the report."""
    def fields(payload):
        return payload if isinstance(payload, dict) else {}
    rows = [{"key": v.get("key"), "slot": fields(v.get("witness")).get("slot"),
             "exitCode": fields(v.get("witness")).get("exitCode"), "verdict": v.get("verdict")}
            for v in session.get("steps", []) if v.get("type") == "live-curve"]
    payload = fields(session.get("revertLiveCurve"))
    rows.append({"key": "revertLiveCurve", "slot": payload.get("slot"), "exitCode": payload.get("exitCode"),
                 "verdict": "RECORDED" if payload else "MISSING"})
    return rows


def check_measurement_order(session, plan):
    # Section 23's importer verifies bytes, not section 24's longer registered design.
    # Refuse structurally different sessions before reporting prediction verdicts.
    expected = [("stock-1", "suite"), ("l1-dense", "sweep"), ("l1", "suite"),
                ("l2-dense", "sweep"), ("l2", "suite"), ("u1-dense", "sweep"),
                ("u1", "suite"), ("u2-dense", "sweep"), ("u2", "suite"), ("stock-last", "suite")]
    planned = [(r["id"], item["type"], r["id"]+"/"+item["id"])
               for r in plan.get("runs", []) for item in r.get("steps", [])
               if item.get("type") in ("suite", "sweep")]
    if [(r, kind) for r, kind, key in planned] != expected:
        raise ValueError("The plan's measured runs do not follow the registered section 24 stock/dense/suite order.")
    indices = []
    for run, kind, key in planned:
        matches = [(i, v) for i, v in enumerate(session.get("steps", [])) if v.get("key") == key]
        if len(matches) != 1 or matches[0][1].get("type") != kind or matches[0][1].get("verdict") != "PASS":
            raise ValueError(f"The measured step {key} needs exactly one recorded PASS of type {kind}.")
        indices.append(matches[0][0])
    if indices != sorted(indices):
        raise ValueError("The recorded measurements do not follow the registered section 24 stock/dense/suite order.")


def verdict(name, status, reason):
    return {"name": name, "status": status, "reason": reason}


def prediction(name, holds, reason, blockers):
    return verdict(name, "NOT SCOREABLE" if blockers else ("HOLD" if holds else "FAIL"),
                   "Blocked by " + "; ".join(blockers) + "." if blockers else reason)


def undershot(path):
    # loadSweep retains these rows but drops the diagnostic column; read it for reporting only.
    with path.open(encoding="utf-8-sig", newline="") as handle:
        return [{"targetMhz": int(float(r["target_frequency_mhz"])),
                 "achievedMhz": float(r["achieved_frequency_avg"])}
                for r in csv.DictReader(handle) if r.get("lock_miss_direction", "").strip().lower() == "below"]


def score(directory, context, require_import=True, *, session_file=None, ledger=None):
    directory = Path(directory)
    context = check_context(context)
    suites, dense = ladder_files(directory)
    all_paths = list(dense.values()) + [p for run in suites.values() for p in run.values()]
    imported = verify_import(directory, all_paths, {CFG.gpu_name}) if require_import else None
    if imported:
        session_file = imported["session"]
        manifest = json.loads((directory / "IMPORT.json").read_text(encoding="utf-8-sig"))
        plan_file = manifest["session"]["plan"]
    else:
        # Synthetic-only library path: still requires ledger, session and plan evidence.
        plan_file = "plan.json"
    attempt = read_attempt(session_file, ledger)
    session = json.loads((directory / session_file).read_text(encoding="utf-8-sig"))
    plan = json.loads((directory / plan_file).read_text(encoding="utf-8-sig"))
    check_measurement_order(session, plan)
    with readers():
        runs = {run: {n: read_suite_file(p, run, n) for n, p in files.items()}
                for run, files in suites.items()}
    dense_data = {}
    for rung, path in dense.items():
        with readers(rung):
            try:
                dense_data[rung] = read_dense(path)
            except ValueError as exc:
                if "dense targets" in str(exc):
                    raise ValueError(f"{path}: The dense targets must be {list(dense_targets(rung))}, "
                                     "descending, for section 24.") from None
                raise
    drivers = {v["driver"] for run in runs.values() for v in run.values()} | {d[2] for d in dense_data.values()}
    if len(drivers) != 1 or not next(iter(drivers)):
        raise ValueError("The driver is missing or changed during the session.")
    optima = {run: {n: v["optimum"] for n, v in files.items()} for run, files in runs.items()}
    medians = {run: median(v.values()) for run, v in optima.items()}
    drift = stock_return(runs["stock-1"], runs["stock-last"])
    stock_ok = (medians["stock-1"] == medians["stock-last"] and max(drift.values()) <= 1.5)
    gates = [verdict("G1 stock return", "SCOREABLE" if stock_ok else "NOT SCOREABLE",
                     f"The stock medians are {medians['stock-1']:g} and {medians['stock-last']:g} MHz; "
                     f"the largest workload median absolute matched-target throughput change is "
                     f"{max(drift.values()):.6g}% (at most 1.5% is required, with equal medians).")]
    floors, blocked = {}, {r: [] for r in RUNGS}
    for rung in RUNGS:
        status, measured = floor_end(dense_data[rung][0])
        floors[rung] = {"status": status, "measuredMhz": measured,
                        "decodedMhz": context["decodedFloorEndMhz"][rung]}
        reason = f"{rung}'s dense floor check is {status} against 0.744 V within 0.003 V."
        gates.append(verdict("G2 " + rung, "SCOREABLE" if status == "PASS" else "NOT SCOREABLE", reason))
        if status != "PASS":
            blocked[rung].append(reason.rstrip("."))
    for rung in RUNGS:
        measured = floors[rung]["measuredMhz"]
        low, high = WINDOWS[rung]
        # AMBIGUITY: "inside" does not say whether endpoints count. Use inclusive
        # bounds, as section 23's within-0.5-position comparison does.
        ok = measured is not None and low <= measured <= high
        reason = f"{rung}'s measured floor end is {measured} MHz; its inclusive acceptance window is {low:g}-{high:g} MHz."
        gates.append(verdict("G3 " + rung, "SCOREABLE" if ok else "NOT SCOREABLE", reason))
        if not ok:
            blocked[rung].append(reason.rstrip("."))
    witnesses = witness_gates(session, plan) + live_curve_gates(session, plan)
    gates.extend(witnesses)
    global_blocks = [] if stock_ok else ["the stock-return gate failed"]
    # AMBIGUITY: gate 4 does not assign predictions. The Design explicitly says a failed
    # witness makes the attempt NOT SCOREABLE however late it happens; block all predictions.
    # A3-2 says the same of a failed live-curve check.
    global_blocks += [g["name"] + " failed: " + g["reason"].rstrip(".")
                      for g in witnesses if g["status"] != "SCOREABLE"]
    order = ("u2", "u1", "stock-1", "l1", "l2")
    failures = [f"{a} > {b} ({medians[a]:g} > {medians[b]:g} MHz)"
                for a, b in zip(order, order[1:]) if medians[a] <= medians[b]]
    predictions = [prediction("P1", not failures,
                   "The medians are strictly U2 > U1 > S > L1 > L2." if not failures else
                   "The strict order fails at " + "; ".join(failures) + ".",
                   global_blocks + [b for r in RUNGS for b in blocked[r]])]
    stock = optima["stock-1"]
    repeat = sum(optima["stock-last"][n] != stock[n] for n in CFG.workloads)
    descriptive = {}
    for rung in RUNGS:
        run = rung.lower()
        measured = floors[rung]["measuredMhz"]
        near = [n for n in COMPUTE if measured is not None and abs(optima[run][n] - measured) <= 52.5]
        gap = abs(medians[run] - measured) if measured is not None else None
        direction = {k: [n for n in CFG.workloads if op(optima[run][n], stock[n])]
                     for k, op in (("above", lambda a,b: a>b), ("equal", lambda a,b: a==b), ("below", lambda a,b: a<b))}
        down = rung.startswith("L")
        count = len(direction["below"]) if down else sum(n in direction["above"] for n in COMPUTE)
        blocks = global_blocks + blocked[rung]
        predictions += [prediction(f"P2 {rung}", len(near) >= 6,
                          f"{len(near)} of 8 compute-bound optima are within 52.5 MHz (0.5 grid positions) of the measured floor end; at least 6 are required.", blocks),
                        prediction(f"P3 {rung}", gap is not None and gap <= 52.5,
                          f"The median optimum is {medians[run]:g} MHz, {gap} MHz from the measured floor end; at most 52.5 MHz is required.", blocks),
                        prediction(f"P4 {rung}", count >= (9 if down else 6),
                          f"{count} of {'12' if down else '8 compute-bound'} optima are strictly {'below' if down else 'above'} opening stock; at least {9 if down else 6} are required.", blocks)]
        regret = None
        if measured is not None:
            point = nearest_grid_point(measured)
            per = {n: 100 * (1 - next(row["efficiency"] for row in runs[run][n]["rows"] if row["target"] == point)
                            / runs[run][n]["best"]["efficiency"]) for n in CFG.workloads}
            regret = {"gridPointMhz": point, "perWorkloadPct": per, "meanPct": statistics.fmean(per.values()),
                      "worstPct": max(per.values()), "worstWorkload": max(per, key=per.get)}
        descriptive[rung] = {"vsStock": direction, "changed": 12-len(direction["equal"]), "stockStockChanged": repeat,
                             "registeredStockRepeatChanged": 4, "regret": regret,
                             "undershot": {n: undershot(suites[run][n]) for n in CFG.workloads},
                             "denseUndershot": undershot(dense[rung]),
                             "denseVolts": dense_data[rung][0], "denseTemperatures": dense_data[rung][1]}
    return {"attempt": attempt, "import": imported, "driver": next(iter(drivers)), "gates": gates,
            "liveCurveRecords": live_curve_records(session), "predictions": predictions, "optima": optima, "medians": medians, "floors": floors,
            "descriptive": descriptive, "stockReturnPct": drift, "section23E1": context["section23E1"],
            "halves": {"P1-down": medians['stock-1'] > medians['l1'] > medians['l2'],
                       "P1-up": medians['u2'] > medians['u1'] > medians['stock-1']}}


def report(result):
    print(f"Section 24 scores the RTX 3070 on driver {result['driver']}, attempt {result['attempt']} of 3; N = 1 card.")
    for row in result["liveCurveRecords"]:
        print(f"The live-curve record {row['key']} is REPORTED: slot {row['slot']}, exit code {row['exitCode']}, "
              f"verdict {row['verdict']}. A MATCH identifies the slot Afterburner holds, not what the driver applies.")
    for g in result["gates"] + result["predictions"]:
        print(f"{g['name']} is {g['status']}: {g['reason']} N = 1 card.")
    for name, holds in result["halves"].items():
        print(f"{name} is REPORTED: its strict order is {'observed' if holds else 'not observed'}; this is descriptive only. N = 1 card.")
    for run, opts in result["optima"].items():
        print(f"For {run}, the median optimum is {result['medians'][run]:g} MHz; per-workload target optima are {opts}.")
    for rung, d in result["descriptive"].items():
        f = result["floors"][rung]
        print(f"For {rung}, optima above/equal/below opening stock number "
              f"{len(d['vsStock']['above'])}/{len(d['vsStock']['equal'])}/{len(d['vsStock']['below'])}; "
              f"the changed count is {d['changed']} of 12 beside this session's stock-stock {d['stockStockChanged']} of 12 "
              "and the registered stock repeat 4 of 12.")
        print(f"For {rung}, the decoded floor end is {f['decodedMhz']:g} MHz and the measured floor end is {f['measuredMhz']} MHz.")
        print(f"For {rung}, regret at the grid point nearest the measured floor end is {d['regret'] if d['regret'] is not None else 'unavailable because the floor end was not located'}.")
        print(f"For {rung}, undershot suite rows by workload (targetMhz and achievedMhz) are {d['undershot']}; dense gemm undershot rows are {d['denseUndershot']}.")
        print(f"For {rung}, dense target voltages, VID codes and die temperatures are " + ", ".join(
              f"{t} MHz: {v:.3f} V, code {code(v)}, {d['denseTemperatures'].get(t)} C"
              for t, v in d['denseVolts'].items()) + ".")
    e1 = result["section23E1"]
    print(f"Section 23's E1 median is REPORTED as {e1['medianMhz'] if e1['medianMhz'] is not None else 'unavailable'} MHz "
          f"from {e1['source'] or 'no supplied source'}; it is descriptive and excluded from P1. N = 1 card.")
    print("The twelve workloads are repeated outcomes on one card. Import hashes and recorded witness verdicts "
          "do not prove a clean run or stability. The A6 parser does not enforce prior-attempt history or prove a pre-launch push.")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("directory", type=Path)
    parser.add_argument("--context", type=Path, required=True)
    parser.add_argument("--ledger", type=Path)
    args = parser.parse_args(argv)
    try:
        result = score(args.directory, read_context(args.context), ledger=args.ledger)
    except (ValueError, OSError, KeyError, TypeError, AttributeError) as exc:
        print(f"The session is NOT SCOREABLE: {exc} N = 1 card.")
        return 2
    report(result)
    return 0


if __name__ == "__main__":
    sys.exit(main())
