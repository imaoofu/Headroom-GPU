"""Score registered section 25 offline, on N = 1 RTX 3070 card.

Usage: python analysis/score_section25.py SESSION --context CONTEXT.json
Context: decodedFloorEndMhz (R1-R4), droppedArms ({arm: registered reason}),
and section24U2 ({medianMhz: number or null, source: text}). No context value
can change a registered window, target, threshold or prediction.
The CLI requires a verified import and docs/section25/ATTEMPTS.md.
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

sys.path.append(str(Path(__file__).resolve().parent))
import score_section24 as s24
from analyze_sweep import EXCLUDE_DIRECTIONS

REPO = s24.REPO
PREFIX = "rtx3070-s25-"
RUNGS = ("R1", "R2", "R3", "R4")
AIMS = {"R1": 1470, "R2": 1470, "R3": 1680, "R4": 1785}
WINDOWS = {"R1": (1417.5, 1522.5), "R2": (1417.5, 1522.5),
           "R3": (1627.5, 1732.5), "R4": (1732.5, 1837.5)}
COMPUTE = s24.COMPUTE
MEMORY = ("copy", "reduce", "softmax", "layernorm")
CFG = replace(s24.CFG, label_prefix=PREFIX)
ATTEMPTS = REPO / "docs" / "section25" / "ATTEMPTS.md"


# Amendment 1 C (registered 2026-11-11, before any section 25 session data): R1 and R2 only.
ONE_CODE_LOW_ARMS = ("R1", "R2")


def one_code_low(volts):
    """Amendment 1 C. Called only after section 24's floor check returned FLOOR_CHECK_FAILED.

    Passes when exactly one target below the measured floor end is off the floor, that target is not the
    lowest, and it reads within the floor tolerance of ONE code below 0.744 V. The lowest target must be on
    the floor and something above the floor end must exist (section 24's other failure statuses are never
    reached here). Returns {targetMhz, volts} or None."""
    targets = sorted(volts)
    def on(t, centre):
        return abs(volts[t] - centre) <= CFG.floor_tolerance_v + 1e-9
    flags = [on(t, CFG.stock_floor_v) for t in targets]
    last = max(i for i, flag in enumerate(flags) if flag)
    off = [t for t, flag in zip(targets[: last + 1], flags[: last + 1]) if not flag]
    if (len(off) != 1 or off[0] == targets[0] or last == len(targets) - 1
            or not on(off[0], CFG.stock_floor_v - CFG.vid_step_v)):
        return None
    return {"targetMhz": off[0], "volts": volts[off[0]]}


def dense_targets(rung):
    return tuple(range(1740, 1319, -30)) if rung == "R2" else tuple(
        range(AIMS[rung] + 150, AIMS[rung] - 151, -30))


def suite_names(active):
    return ("stock-1",) + tuple(r.lower() for r in active) + ("stock-last",)


@contextmanager
def readers(active=RUNGS, rung="R1"):
    """Reuse section 24's imported readers and gates, with scoped registration.

    The same lock as section 24 protects both module registrations. Do not call
    section 23's global readers concurrently outside these scoped adapters.
    """
    with s24._LOCK:
        old_cfg, old_suites, old_reg = s24.CFG, s24.SUITES, s24.s23.REGISTRATION
        suites = suite_names(active)
        s24.CFG, s24.SUITES = replace(CFG, suites=suites), suites
        s24.s23.REGISTRATION = replace(CFG, suites=suites, dense=rung.lower() + "-dense",
                                       dense_targets=dense_targets(rung))
        try:
            yield
        finally:
            s24.CFG, s24.SUITES, s24.s23.REGISTRATION = old_cfg, old_suites, old_reg


def check_context(record):
    try:
        decoded = record["decodedFloorEndMhz"]
        if set(decoded) != set(RUNGS):
            raise ValueError
        decoded = {r: float(decoded[r]) for r in RUNGS}
        if not all(math.isfinite(v) and v > 0 for v in decoded.values()):
            raise ValueError
        drops = record["droppedArms"]
        if (not isinstance(drops, dict) or set(drops) - set(RUNGS)
                or any(not isinstance(v, str) or not v.strip() for v in drops.values())):
            raise ValueError
        if "R3" in drops and "R4" not in drops:
            raise ValueError
        prior = record["section24U2"]
        value, source = prior["medianMhz"], prior["source"]
        if not isinstance(source, str):
            raise ValueError
        if value is not None:
            value = float(value)
            if not math.isfinite(value) or value <= 0 or not source.strip():
                raise ValueError
    except (KeyError, TypeError, ValueError):
        raise ValueError("The context needs four finite positive decoded floor ends, droppedArms "
                         "with reasons (dropping R3 also requires R4), and sourced section24U2 "
                         "{medianMhz: number or null, source: text}.") from None
    return {"decodedFloorEndMhz": decoded, "droppedArms": dict(drops),
            "section24U2": {"medianMhz": value, "source": source}}


def read_context(path):
    return check_context(json.loads(Path(path).read_text(encoding="utf-8-sig")))


def ladder_files(directory, active):
    paths = []
    for path in Path(directory).rglob("*_sweep.csv"):
        stem = path.stem.removesuffix("_sweep")
        if stem.startswith(PREFIX) or "_" + PREFIX in stem:
            paths.append((path, stem[stem.index(PREFIX):]))
    dense_labels = {PREFIX + r.lower() + "-dense" for r in active}
    suites, dense = None, {}
    for rung in active:
        chosen = PREFIX + rung.lower() + "-dense"
        view = s24.SweepView([p for p, label in paths if label not in dense_labels or label == chosen])
        with readers(active, rung):
            suites, dense[rung] = s24.find_files(view)
    if suites is None:
        # All arms may be dropped before collection; keep the two stock suites reportable.
        suites = {run: {} for run in suite_names(active)}
        for path, label in paths:
            for run in suites:
                marker = PREFIX + run + "-"
                if label.startswith(marker):
                    workload = label[len(marker):]
                    if workload not in CFG.workloads or workload in suites[run]:
                        raise ValueError(f"{path}: unknown or duplicate workload.")
                    suites[run][workload] = path
                    break
            else:
                raise ValueError(f"{path}: not a retained section 25 suite.")
        if any(set(v) != set(CFG.workloads) for v in suites.values()):
            raise ValueError("The two stock suites need all twelve workloads.")
    return suites, dense


def check_measurement_order(session, plan, active):
    expected = [("stock-1", "suite")]
    for rung in active:
        expected += [(rung.lower() + "-dense", "sweep"), (rung.lower(), "suite")]
    expected += [("stock-last", "suite")]
    planned = [(r["id"], v["type"], r["id"] + "/" + v["id"])
               for r in plan.get("runs", []) for v in r.get("steps", [])
               if v.get("type") in ("suite", "sweep")]
    if [(r, kind) for r, kind, _ in planned] != expected:
        raise ValueError("The plan does not follow section 25's retained stock/dense/suite order.")
    positions = []
    for _, kind, key in planned:
        matches = [(i, v) for i, v in enumerate(session.get("steps", [])) if v.get("key") == key]
        if len(matches) != 1 or matches[0][1].get("type") != kind or matches[0][1].get("verdict") != "PASS":
            raise ValueError(f"The measured step {key} needs exactly one recorded PASS of type {kind}.")
        positions.append(matches[0][0])
    if positions != sorted(positions):
        raise ValueError("The recorded measurements do not follow section 25's registered order.")


def score(directory, context, require_import=True, *, session_file=None, ledger=None):
    directory, context = Path(directory), check_context(context)
    drops = context["droppedArms"]
    active = tuple(r for r in RUNGS if r not in drops)
    suites, dense = ladder_files(directory, active)
    paths = list(dense.values()) + [p for v in suites.values() for p in v.values()]
    imported = s24.verify_import(directory, paths, {CFG.gpu_name}) if require_import else None
    if imported:
        session_file = imported["session"]
        plan_file = json.loads((directory / "IMPORT.json").read_text(encoding="utf-8-sig"))["session"]["plan"]
    else:
        plan_file = "plan.json"  # Synthetic-only path still requires plan, session and ledger.
    with readers(active):
        attempt = s24.s23.read_attempt(session_file, Path(ledger) if ledger is not None else ATTEMPTS)
    session = json.loads((directory / session_file).read_text(encoding="utf-8-sig"))
    plan = json.loads((directory / plan_file).read_text(encoding="utf-8-sig"))
    check_measurement_order(session, plan, active)
    with readers(active):
        runs = {run: {n: s24.read_suite_file(p, run, n) for n, p in files.items()}
                for run, files in suites.items()}
        witnesses = s24.witness_gates(session, plan) + s24.live_curve_gates(session, plan)
    dense_data = {}
    for rung, path in dense.items():
        with readers(active, rung):
            try:
                dense_data[rung] = s24.read_dense(path)
            except ValueError as exc:
                if "dense targets" in str(exc):
                    raise ValueError(f"{path}: section 25 dense targets must be {list(dense_targets(rung))}, descending.") from None
                raise
    drivers = {v["driver"] for run in runs.values() for v in run.values()} | {v[2] for v in dense_data.values()}
    if len(drivers) != 1 or not next(iter(drivers)):
        raise ValueError("The driver is missing or changed during the session.")
    optima = {run: {n: v["optimum"] for n, v in files.items()} for run, files in runs.items()}
    medians = {run: s24.median(v[n] for n in COMPUTE) for run, v in optima.items()}
    all_medians = {run: s24.median(v.values()) for run, v in optima.items()}
    with readers(active):
        drift = s24.stock_return(runs["stock-1"], runs["stock-last"])
    # Gate 1 explicitly incorporates section 24's twelve-workload stock median.
    # Compute-eight medians govern predictions and remain descriptive for stock.
    largest_drift = max(drift.values())
    # Float division/subtraction can put exactly 1.5% a few ulps above the limit.
    # This tolerance is in percentage points, confined to arithmetic roundoff.
    drift_ok = largest_drift <= 1.5 or math.isclose(largest_drift, 1.5, rel_tol=0, abs_tol=1e-12)
    stock_ok = all_medians["stock-1"] == all_medians["stock-last"] and drift_ok
    gates = [s24.verdict("G1 stock return", "SCOREABLE" if stock_ok else "NOT SCOREABLE",
             f"The twelve-workload stock medians are {all_medians['stock-1']:g} and {all_medians['stock-last']:g} MHz; "
             f"the largest median absolute matched-target throughput change is {max(drift.values()):.6g}% "
             "(equal medians and at most 1.5% are required). "
             f"Descriptive compute-eight stock medians are {medians['stock-1']:g} and {medians['stock-last']:g} MHz.")]
    floors, blocked = {}, {r: [f"{r} dropped: {drops[r]}"] if r in drops else [] for r in RUNGS}
    for rung in RUNGS:
        if rung in drops:
            floors[rung] = {"status": "DROPPED", "measuredMhz": None, "decodedMhz": context["decodedFloorEndMhz"][rung]}
            continue
        with readers(active, rung):
            status, measured = s24.floor_end(dense_data[rung][0])
        low_read = None
        if status == "FLOOR_CHECK_FAILED" and rung in ONE_CODE_LOW_ARMS:
            low_read = one_code_low(dense_data[rung][0])
            if low_read is not None:
                status = "PASS"
        floors[rung] = {"status": status, "measuredMhz": measured, "decodedMhz": context["decodedFloorEndMhz"][rung],
                        "amendment1C": low_read}
        reason = f"{rung}'s dense floor check is {status} against 0.744 V within 0.003 V."
        if low_read is not None:
            reason = (f"{rung}'s dense floor check is PASS under Amendment 1 C: one target, {low_read['targetMhz']:g} MHz, "
                      f"read {low_read['volts']:.3f} V, one code low, inside the floor; every other target up to "
                      f"{measured:g} MHz read 0.744 V within 0.003 V.")
        gates.append(s24.verdict("G4 floor " + rung, "SCOREABLE" if status == "PASS" else "NOT SCOREABLE", reason))
        if status != "PASS":
            blocked[rung].append(reason.rstrip("."))
        low, high = WINDOWS[rung]
        ok = measured is not None and low <= measured <= high
        reason = f"{rung}'s measured floor end is {measured} MHz; its inclusive acceptance window is {low:g}-{high:g} MHz."
        gates.append(s24.verdict("G5 window " + rung, "SCOREABLE" if ok else "NOT SCOREABLE", reason))
        if not ok:
            blocked[rung].append(reason.rstrip("."))
    # Preserve section 24's human-readable witness/live-curve reasons, renumber gates for section 25.
    for gate in witnesses:
        gate["name"] = gate["name"].replace("G4 live-curve", "G3 live-curve").replace("G4 ", "G2 ")
    gates += witnesses
    global_blocks = [] if stock_ok else ["the stock-return gate failed"]
    global_blocks += [g["name"] + " failed: " + g["reason"].rstrip(".") for g in witnesses if g["status"] != "SCOREABLE"]
    repeat = sum(optima["stock-last"][n] != optima["stock-1"][n] for n in CFG.workloads)
    descriptive, near = {}, {}
    for rung in RUNGS:
        if rung in drops:
            descriptive[rung] = {"dropped": drops[rung]}
            near[rung] = []
            continue
        run, measured = rung.lower(), floors[rung]["measuredMhz"]
        near[rung] = [n for n in COMPUTE if measured is not None and abs(optima[run][n] - measured) <= 52.5]
        direction = directions(optima["stock-1"], optima[run])
        regret = None
        if measured is not None:
            with readers(active):
                point = s24.nearest_grid_point(measured)
            per = {n: 100 * (1 - next(row["efficiency"] for row in runs[run][n]["rows"] if row["target"] == point)
                            / runs[run][n]["best"]["efficiency"]) for n in CFG.workloads}
            regret = {"gridPointMhz": point, "perWorkloadPct": per, "meanPct": statistics.fmean(per.values()),
                      "worstPct": max(per.values()), "worstWorkload": max(per, key=per.get)}
        descriptive[rung] = {"vsStock": direction, "changed": 12 - len(direction["equal"]), "stockStockChanged": repeat,
                "nearFloorCompute": near[rung], "regret": regret,
                "undershot": {n: s24.undershot(suites[run][n]) for n in CFG.workloads},
                "denseUndershot": s24.undershot(dense[rung]), "denseVolts": dense_data[rung][0],
                "denseTemperatures": dense_data[rung][1]}
    enough = [n for n in COMPUTE if "R2" in active and optima["r2"][n] >= 1575]
    q1_holds = "R1" in active and "R2" in active and medians["r2"] > medians["r1"] and len(enough) >= 6
    q1_reason = (f"R2's compute-eight median is {medians.get('r2')} MHz against R1's {medians.get('r1')} MHz; "
                 f"{len(enough)} of 8 R2 optima are at or above 1575 MHz. Strictly above and at least 6 are required.")
    order = tuple(r for r in ("R1", "R3", "R4") if not blocked[r])
    order_holds = all(medians[a.lower()] < medians[b.lower()] for a, b in zip(order, order[1:]))
    order_blocks = list(global_blocks)
    if len(order) < 2 or not any(r in order for r in ("R3", "R4")):
        order_blocks.append("Q3 order needs at least two unblocked arms, including a deeper arm")
    if "R3" in drops:
        order_blocks.append("R3 and R4 were dropped: the card would not hold a deeper floor")
    order_reason = ("Order scored over " + (" < ".join(order) or "no eligible arms") + ". "
                    "The compute-eight medians are " +
                    (", ".join(f"{r}={medians[r.lower()]} MHz" for r in order) or "unavailable") +
                    ". Strict increase is required; dropped or arm-blocked arms are excluded.")
    predictions = [s24.prediction("Q1", q1_holds, q1_reason, global_blocks + blocked["R1"] + blocked["R2"]),
                   s24.prediction("Q2", len(near["R1"]) >= 6,
                       f"R1 has {len(near['R1'])} of 8 compute-bound optima within 52.5 MHz (0.5 grid positions) of its measured floor end; at least 6 are required.",
                       global_blocks + blocked["R1"])]
    for rung in ("R3", "R4"):
        predictions.append(s24.prediction("Q3 " + rung, len(near[rung]) >= 6,
            f"{rung} has {len(near[rung])} of 8 compute-bound optima within 52.5 MHz "
            "of its measured floor end; at least 6 are required.", global_blocks + blocked[rung]))
    predictions.append(s24.prediction("Q3 order", order_holds, order_reason, order_blocks))
    registered_conditions = {"G1": stock_ok, "Q1": q1_holds, "Q2": len(near["R1"]) >= 6,
                             "Q3 order": order_holds if len(order) >= 2 else None}
    registered_conditions.update({"Q3 " + r: len(near[r]) >= 6 for r in ("R3", "R4") if r in active})
    counter = counter_report(runs, suites, active, floors, drift_ok, order, registered_conditions)
    movement = None if "R1" in drops or "R2" in drops else {
        "compute": directions(optima["r1"], optima["r2"], COMPUTE),
        "memory": directions(optima["r1"], optima["r2"], MEMORY),
        "perWorkloadMhz": {n: optima["r2"][n] - optima["r1"][n] for n in CFG.workloads}}
    return {"attempt": attempt, "attemptStatus": "NOT SCOREABLE" if global_blocks else "SCOREABLE",
            "import": imported, "driver": next(iter(drivers)), "gates": gates, "predictions": predictions,
            "optima": optima, "medians": medians, "allWorkloadMedians": all_medians, "floors": floors,
            "droppedArms": drops, "q3OrderArms": list(order), "descriptive": descriptive, "r1R2Movement": movement,
            "stockStockChanged": repeat, "stockReturnPct": drift, "section24U2": context["section24U2"],
            "liveCurveRecords": s24.live_curve_records(session), "counterReported": counter}


# Amendment 2 (registered 2026-11-12, after attempt 1's data; disclosed post hoc). Everything below is a
# REPORTED second pass with NVML's integrated energy counter in place of sampled power. It decides nothing:
# no status, gate, verdict or re-run rule above reads it, and the registered output lines are unchanged.
COUNTER_WINDOW_TOLERANCE_S = 0.01


def read_counter(csv_path, rows):
    """{target: energy_avg_power_w} for every row the registered reader kept, or None when any kept row
    lacks a valid counter value: absent, nonfinite, non-positive, or an energy window more than 0.01 s
    from bench_wall_seconds. The same row filter as analyze_sweep.loadSweep is applied first."""
    kept, found = {row["target"] for row in rows}, {}
    with Path(csv_path).open(encoding="utf-8-sig", newline="") as handle:
        for raw in csv.DictReader(handle):
            if (not raw.get("bench_throughput") or raw.get("bench_ok") not in ("True", "true", None)
                    or raw.get("lock_miss_direction") in EXCLUDE_DIRECTIONS):
                continue
            if not raw.get("target_frequency_mhz"):
                return None
            target = int(float(raw["target_frequency_mhz"]))
            try:
                watts, window, wall = (float(raw[k]) for k in
                                       ("energy_avg_power_w", "energy_window_seconds", "bench_wall_seconds"))
            except (KeyError, TypeError, ValueError):
                return None
            if (target not in kept or target in found or not all(map(math.isfinite, (watts, window, wall)))
                    or watts <= 0 or abs(window - wall) > COUNTER_WINDOW_TOLERANCE_S + 1e-9):
                return None
            found[target] = watts
    return found if set(found) == kept else None


def counter_report(runs, suites, active, floors, drift_ok, order, registered):
    """Amendment 2 A: the same optima, medians, G1, changed counts, directions, regret and Q values on the
    counter figure. A workload without a valid counter figure is unavailable; a median needing it is None."""
    eff = {run: {n: None if (w := read_counter(suites[run][n], v["rows"])) is None
                 else {row["target"]: row["throughput"] / w[row["target"]] for row in v["rows"]}
                 for n, v in files.items()} for run, files in runs.items()}
    # Rows are in the registered reader's order, so max() breaks ties exactly as efficiencyPeak does.
    optima = {run: {n: None if e is None else max((row["target"] for row in runs[run][n]["rows"]), key=e.get)
                    for n, e in files.items()} for run, files in eff.items()}
    unavailable = {run: [n for n, v in files.items() if v is None] for run, files in optima.items()}

    def med(run, names):
        values = [optima[run][n] for n in names]
        return None if None in values else s24.median(values)

    medians = {run: med(run, COMPUTE) for run in optima}
    all_medians = {run: med(run, CFG.workloads) for run in optima}
    both = [n for n in CFG.workloads if None not in (optima["stock-1"][n], optima["stock-last"][n])]
    g1 = (None if None in (all_medians["stock-1"], all_medians["stock-last"])
          else all_medians["stock-1"] == all_medians["stock-last"] and drift_ok)
    conditions, per_arm = {"G1": g1}, {}
    for rung in active:
        run, measured = rung.lower(), floors[rung]["measuredMhz"]
        near = None if measured is None else [n for n in COMPUTE if optima[run][n] is not None
                                              and abs(optima[run][n] - measured) <= 52.5]
        shared = [n for n in CFG.workloads if None not in (optima["stock-1"][n], optima[run][n])]
        direction = directions(optima["stock-1"], optima[run], shared)
        regret = None
        if measured is not None:
            with readers(active):
                point = s24.nearest_grid_point(measured)
            per = {n: 100 * (1 - e[point] / max(e.values())) for n, e in eff[run].items() if e is not None}
            regret = {"gridPointMhz": point, "perWorkloadPct": per,
                      "meanPct": statistics.fmean(per.values()) if per else None,
                      "worstPct": max(per.values()) if per else None,
                      "worstWorkload": max(per, key=per.get) if per else None}
        per_arm[rung] = {"nearFloorCompute": near, "vsStock": direction, "compared": len(shared),
                         "changed": len(shared) - len(direction["equal"]), "regret": regret}
        if rung in ("R3", "R4"):
            conditions["Q3 " + rung] = None if near is None or unavailable[run] else len(near) >= 6
    if "R1" in active and "R2" in active:
        enough = [n for n in COMPUTE if optima["r2"][n] is not None and optima["r2"][n] >= 1575]
        conditions["Q1"] = (None if None in (medians["r1"], medians["r2"])
                            else medians["r2"] > medians["r1"] and len(enough) >= 6)
    else:
        enough, conditions["Q1"] = None, None
    r1_near = per_arm.get("R1", {}).get("nearFloorCompute")
    conditions["Q2"] = None if r1_near is None or unavailable["r1"] else len(r1_near) >= 6
    order_medians = [medians[a.lower()] for a in order]
    conditions["Q3 order"] = (None if len(order) < 2 or None in order_medians
                              else all(a < b for a, b in zip(order_medians, order_medians[1:])))
    agreement = {name: (None if conditions.get(name) is None or registered.get(name) is None
                        else conditions[name] == registered[name]) for name in registered}
    return {"optima": optima, "medians": medians, "allWorkloadMedians": all_medians, "unavailable": unavailable,
            "stockStockChanged": sum(optima["stock-1"][n] != optima["stock-last"][n] for n in both),
            "stockStockCompared": len(both), "arms": per_arm, "q1AtOrAbove1575": enough,
            "conditions": conditions, "registeredConditions": registered, "agreement": agreement}


def counter_lines(result):
    """Amendment 2's REPORTED lines, printed only after every registered line."""
    c = result["counterReported"]
    word = {True: "met", False: "not met", None: "not computable"}
    mhz = lambda v: "unavailable" if v is None else f"{v:g} MHz"
    agree = {True: "AGREE", False: "DISAGREE: the result depends on the power estimator", None: "not comparable"}
    lines = ["Amendment 2 REPORTED pass: every value below uses NVML's integrated energy counter "
             "(energy_avg_power_w) in place of sampled power (power_avg_w). It decides nothing; the registered "
             "figure above alone decides every status. Which figure is right is unknown; neither is a shunt."]
    for run, opts in c["optima"].items():
        missing = c["unavailable"][run]
        lines.append(f"REPORTED counter figure: for {run}, the compute-eight median is {mhz(c['medians'][run])} and "
                     f"the twelve-workload median is {mhz(c['allWorkloadMedians'][run])}; target optima are {opts}"
                     + (f"; unavailable workloads {missing}." if missing else "."))
    lines.append(f"REPORTED counter figure: the stock-stock changed count is {c['stockStockChanged']} of "
                 f"{c['stockStockCompared']} (registered figure {result['stockStockChanged']} of 12).")
    for rung, arm in c["arms"].items():
        d, regret = arm["vsStock"], arm["regret"]
        lines.append(f"REPORTED counter figure: for {rung}, above/equal/below opening stock counts are "
                     f"{len(d['above'])}/{len(d['equal'])}/{len(d['below'])}; {arm['changed']} of {arm['compared']} "
                     f"changed; compute optima within 52.5 MHz of the measured floor end are {arm['nearFloorCompute']}.")
        if regret is not None and regret["meanPct"] is not None:
            lines.append(f"REPORTED counter figure: for {rung}, regret at {regret['gridPointMhz']} MHz is "
                         f"{regret['meanPct']:.3f}% mean, worst {regret['worstPct']:.3f}% ({regret['worstWorkload']}).")
    for name, registered in c["registeredConditions"].items():
        lines.append(f"REPORTED agreement for {name}: the registered figure's condition is {word[registered]}, "
                     f"the counter figure's is {word[c['conditions'].get(name)]}; {agree[c['agreement'][name]]}.")
    lines.append("The counter figures above are REPORTED under Amendment 2 and never change a status, verdict or "
                 "the re-run rule. N = 1 card.")
    return lines


def directions(before, after, names=CFG.workloads):
    return {key: [n for n in names if op(after[n], before[n])]
            for key, op in (("above", lambda a, b: a > b), ("equal", lambda a, b: a == b), ("below", lambda a, b: a < b))}


def report(result):
    print(f"Section 25 attempt {result['attempt']} of 3 is {result['attemptStatus']} on driver {result['driver']}; N = 1 card.")
    for row in result["liveCurveRecords"]:
        print(f"The live-curve record {row['key']} is REPORTED: slot {row['slot']}, exit code {row['exitCode']}, verdict {row['verdict']}.")
    for row in result["gates"] + result["predictions"]:
        print(f"{row['name']} is {row['status']}: {row['reason']} N = 1 card.")
    for run, opts in result["optima"].items():
        print(f"For {run}, the compute-eight median is {result['medians'][run]:g} MHz; target optima are {opts}.")
    print(f"The stock-stock changed count is {result['stockStockChanged']} of 12.")
    print(f"R1 to R2 movement is REPORTED as {result['r1R2Movement']}; the memory-four no-movement prediction is reported separately from Q1.")
    for rung, detail in result["descriptive"].items():
        floor = result["floors"][rung]
        print(f"For {rung}, the decoded floor end is {floor['decodedMhz']:g} MHz and measured floor end is {floor['measuredMhz']} MHz.")
        if "dropped" in detail:
            print(f"{rung} is DROPPED: {detail['dropped']}; its affected predictions are NOT SCOREABLE, never FAIL.")
            continue
        print(f"For {rung}, above/equal/below opening stock counts are "
              f"{len(detail['vsStock']['above'])}/{len(detail['vsStock']['equal'])}/{len(detail['vsStock']['below'])}; "
              f"{detail['changed']} of 12 changed beside stock-stock {result['stockStockChanged']} of 12.")
        print(f"For {rung}, regret at the nearest measured-floor grid point is {detail['regret']}.")
        print(f"For {rung}, undershot suite rows by workload are {detail['undershot']}; dense undershot rows are {detail['denseUndershot']}.")
        print(f"For {rung}, dense target voltages, VID codes and die temperatures are " + ", ".join(
              f"{t} MHz: {v:.3f} V, code {s24.code(v)}, {detail['denseTemperatures'].get(t)} C"
              for t, v in detail["denseVolts"].items()) + ".")
    prior = result["section24U2"]
    print(f"Section 24 U2 is REPORTED as {prior['medianMhz']} MHz from {prior['source'] or 'no supplied source'}; another session, descriptive only, excluded from Q3.")
    print("The first SCOREABLE attempt is the result; a FAIL or arm-level block is never a reason to re-run. "
          "Twelve workloads are repeated outcomes on one card. The ledger parser does not enforce prior-attempt "
          "history or prove pre-launch registration of drops or context. Build checks are not session scores. "
          "Import hashes and recorded witnesses do not prove cleanliness or stability. A live-curve MATCH "
          "identifies the slot Afterburner holds, not what the driver applies. N = 1 card.")
    for line in counter_lines(result):
        print(line)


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
