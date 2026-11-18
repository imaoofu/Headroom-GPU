"""Score REGISTERED-PREDICTIONS §23 on the RTX 3070: the floor manipulation (E1) and its control (E2).

Usage:
  python analysis/score_section23.py PATH_TO_THE_IMPORTED_SESSION --curves PATH_TO_CURVES_JSON

WRITTEN 2026-11-04, BEFORE ANY EDITED DATA EXISTS, and before either curve has been built. Three
scorers in this project were written after their data (GPT Jobs 98-99) and the paper discloses it;
this one is committed first so that cannot happen here. UPDATED 2026-11-05 to §23 Amendments 1-3
(registered 2026-11-04 23:54, 2026-11-05 17:40 and 18:58), still before any session data: no suite
has run on an edited curve. Build checks (dense sweep, A5c, soaks) exist; they are not session data.

What it reads:
- the session directory, imported with analysis/import_bench_session.py (IMPORT.json required): four
  12-workload suites, stock-1 -> e1-2 -> e2-3 -> stock-4, and E1's dense descending gemm sweep, each
  CSV with its JSON and its HWiNFO _sweep_voltage.csv extract;
- the curves record (--curves), written before collection: whether E1's and E2's changed voltage codes
  are disjoint under Amendment 1's A1 (a point is changed only if it differs from P1 by MORE than
  15 MHz), E1's floor end as decoded, and the outcome of each pre-session check (A5b, A5c as replaced
  by Amendment 2's A5c', and A7 / Amendment 3's A7' for E1 and for E2), each "PASS" or not;
- docs/section23/ATTEMPTS.md (on the command-line path): the attempt number of this bench session.
  A6: only a NOT SCOREABLE attempt is re-run, at most three attempts, the first scoreable one counts.

The rules, from §23 B1 (registered 2026-10-25), Amendments 1-3, and B2's numbers (§23 B2, drafted
2026-11-01, filled from rtx3070-20261103). Every threshold below is quoted from one of them:
- optimum = analyze_sweep.efficiencyPeak per workload on the TARGET grid;
- gate: the two stock suites have the same median optimum, and no workload's median absolute
  matched-target throughput change between them exceeds 1.5%; otherwise EVERY prediction is NOT
  SCOREABLE, which is not a failure;
- E1's floor check, on its dense sweep: every target at or below the measured floor end F' reads
  within 0.003 V of the stock floor voltage, and no target above F' does;
- M1 (primary): E1's median optimum within 0.5 grid positions of the MEASURED F' (11a's rule);
- M2: at least 9 of 12 E1 optima strictly below the opening stock suite's optimum for that workload;
- C: E2's median optimum equals the opening stock median;
- E1's dense sweep runs on the exact targets 1440 down to 750 MHz, 30 MHz apart (Amendment 1, A2);
- E2's measured check, REPLACING B1's dose rule (Amendment 1, A4/A5): every target at or below 1365 MHz
  reads within one code (0.00625 V) of the opening stock suite at the same target, median across the
  twelve workloads, and the 1575 MHz target reads at least 0.05 V above stock there; otherwise C is NOT
  SCOREABLE;
- overlap of E1's and E2's changed codes: NOT SCOREABLE;
- a pre-session check that did not PASS blocks the predictions about the curve it checked.

HOW EACH SCOREABILITY CONDITION IS APPLIED, a reading of B1 and the amendments stated here so B2's
approval covers it: the gate and an overlap block all three predictions; a failed or unlocated E1 floor,
or a failed A5c or E1 soak, blocks M1 and M2 (they are about E1) and leaves C; a failed E2 voltage check,
A5b or E2 soak blocks C only.
E2's voltage check, read precisely: each workload's voltage at a target is turned into a code
(round(V / 0.00625)), so HWiNFO's three-decimal rounding of 6.25 mV steps cannot read as a difference;
the per-workload difference E2 minus stock-1 is taken in codes at targets <= 1365 (|median| <= 1 code) and
in volts at 1575 (median >= 0.05 V).

Reported always, as B1 requires: E2's changed-workload count against stock-1 beside the stock-stock
repeat count (this session's stock-1 against stock-4, and the registered 4 of 12 from the stock
protocol), E1's optima above / equal / below stock, F' decoded against measured, regret at the grid
point nearest F', and (Amendment 2) the average temperature beside every voltage on E1's dense sweep and
at E2's checked targets. N = 1 card; the twelve workloads are repeated outcomes on it.
"""

import argparse
import csv
import json
import math
import statistics
import sys
from dataclasses import dataclass
from pathlib import Path

from analyze_sweep import efficiencyPeak, loadSweep
from import_bench_session import verify_import
from score_new_card import grid_position, rule_11a
from score_session_d import read_voltage


@dataclass(frozen=True)
class Section23Registration:
    workloads: tuple = ("copy", "reduce", "softmax", "layernorm", "bgemm32", "bgemm64", "bgemm128",
                        "bgemm256", "bgemm1024", "attention", "conv", "gemm")
    # B2 A: "840, 945, 1050, 1155, 1260, 1365, 1470, 1575, 1680, 1785, 1890, 1995, 2100 MHz (both sessions)".
    targets: tuple = tuple(range(840, 2101, 105))
    # B2 A: "F, the stock floor end ... 1290 MHz in both directions".
    stock_floor_end_mhz: int = 1290
    # B2 A: "stock floor voltage, ascending and descending ... 0.744 / 0.744 V".
    stock_floor_v: float = 0.744
    # B1 floor check: "within 0.003 V of the stock floor voltage".
    floor_tolerance_v: float = 0.003
    # B1 E1: "F' <= F - 300 MHz (at least two suite grid steps lower)". A design bound, reported.
    edit1_design_shortening_mhz: int = 300
    # Amendment 1, A2: the dense sweep "runs 1440 down to 750 MHz, 30 MHz apart (24 targets)".
    dense_targets: tuple = tuple(range(1440, 749, -30))
    # Amendment 1, A5: "every target at or below 1365 MHz reads within one code (0.00625 V) of the
    # opening stock suite at the same target"; "the 1575 MHz target reads at least 0.05 V above stock".
    vid_step_v: float = 0.00625
    e2_unchanged_up_to_mhz: int = 1365
    e2_unchanged_max_codes: float = 1
    e2_dose_target_mhz: int = 1575
    e2_dose_min_v: float = 0.05
    # Pre-session checks and the predictions a failure blocks (Amendments 1-3).
    pre_session_e1: tuple = ("A5c", "A7-E1")
    pre_session_e2: tuple = ("A5b", "A7-E2")
    # Amendment 1, A6: "At most two re-runs, three attempts in all."
    max_attempts: int = 3
    # B1 gate: "no workload's median absolute matched-target throughput change ... exceeds 1.5%".
    stock_return_tolerance_pct: float = 1.5
    # B1 M1: "within 0.5 grid positions of the measured F' (11a's rule)".
    m1_window_positions: float = 0.5
    # B1 M2: "at least 9 of 12".
    m2_min_below: int = 9
    # B2 A: "same-card stock-stock repeat count: 4 of 12".
    registered_repeat_changed: int = 4
    # B1 safety 1: "Power limit stays at the default" (220 W, B2 A).
    power_default_w: float = 220.0
    gpu_name: str = "NVIDIA GeForce RTX 3070"
    # The run labels build_section23.py writes; every file's session_label must match one.
    label_prefix: str = "rtx3070-s23-"
    suites: tuple = ("stock-1", "e1-2", "e2-3", "stock-4")
    dense: str = "e1-dense"


REGISTRATION = Section23Registration()
REPO = Path(__file__).resolve().parents[1]
ATTEMPTS = REPO / "docs" / "section23" / "ATTEMPTS.md"


def median(values):
    return statistics.median(values)


def read_metadata(csv_path, label):
    json_path = csv_path.with_suffix(".json")
    if not json_path.is_file():
        raise ValueError(f"missing companion file: {json_path}")
    with json_path.open(encoding="utf-8-sig") as handle:
        metadata = json.load(handle)
    cfg = REGISTRATION
    if metadata.get("session_label") != label:
        raise ValueError(f"{json_path}: session_label {metadata.get('session_label')!r} is not {label!r}")
    if metadata.get("gpu_name") != cfg.gpu_name:
        raise ValueError(f"{json_path}: GPU {metadata.get('gpu_name')!r} is not {cfg.gpu_name!r}")
    for field in ("power_limit_enforced_w", "power_limit_default_w"):
        try:
            value = float(metadata[field])
        except (KeyError, TypeError, ValueError):
            raise ValueError(f"{json_path}: {field} not recorded") from None
        if value != cfg.power_default_w:
            raise ValueError(f"{json_path}: {field} is {value:g} W, not the registered default "
                             f"{cfg.power_default_w:g} W (safety 1)")
    if str(metadata.get("sweep_targets_explicit")).lower() != "true":
        raise ValueError(f"{json_path}: the targets were derived from the clock table, not stated "
                         f"(a profile run must name them exactly)")
    return metadata


def read_temperatures(csv_path):
    """{target: average die temperature, or None} from the sweep CSV, for the report (Amendment 2)."""
    out = {}
    with csv_path.open(encoding="utf-8-sig", newline="") as handle:
        for row in csv.DictReader(handle):
            try:
                target = int(float(row["target_frequency_mhz"]))
            except (KeyError, TypeError, ValueError):
                continue
            try:
                out[target] = float(row.get("temperature_avg_c"))
            except (TypeError, ValueError):
                out[target] = None
    return out


def read_suite_file(csv_path, run, workload):
    cfg = REGISTRATION
    metadata = read_metadata(csv_path, f"{cfg.label_prefix}{run}-{workload}")
    try:
        rows = loadSweep(csv_path)
    except (ValueError, ZeroDivisionError, OverflowError) as exc:
        raise ValueError(f"{csv_path}: invalid sweep row: {exc}") from exc
    if sorted(row["target"] for row in rows) != list(cfg.targets):
        raise ValueError(f"{csv_path}: usable rows do not match the registered {len(cfg.targets)}-point grid")
    for row in rows:
        if not row["windowed"] or not all(math.isfinite(row[k]) and row[k] > 0
                                          for k in ("mhz", "throughput", "power", "efficiency")):
            raise ValueError(f"{csv_path}: target {row['target']}: unwindowed, nonpositive or nonfinite")
    volts = read_voltage(csv_path.with_name(csv_path.stem + "_voltage.csv"), cfg.targets)
    best = efficiencyPeak(rows)
    return {"rows": rows, "volts": volts, "best": best, "optimum": best["target"],
            "temps": read_temperatures(csv_path), "driver": metadata.get("driver_version", "")}


def read_dense(csv_path):
    """E1's dense descending gemm sweep: {target: voltage}, after the same row checks as 11's."""
    cfg = REGISTRATION
    metadata = read_metadata(csv_path, cfg.label_prefix + cfg.dense)
    if metadata.get("sweep_order") != "descending":
        raise ValueError(f"{csv_path}: sweep_order is {metadata.get('sweep_order')!r}, not 'descending' (B1)")
    with csv_path.open(encoding="utf-8-sig", newline="") as handle:
        rows = list(csv.DictReader(handle))
    targets = [int(float(row["target_frequency_mhz"])) for row in rows]
    if targets != list(cfg.dense_targets):
        raise ValueError(f"{csv_path}: the dense targets are not the registered 1440 down to 750 MHz, "
                         f"30 MHz apart, in that order (Amendment 1, A2)")
    for row in rows:
        where = f"{csv_path}: target {row['target_frequency_mhz']}"
        if str(row.get("bench_ok")).strip().lower() != "true":
            raise ValueError(f"{where}: the benchmark did not report ok")
        if str(row.get("lock_miss_direction")).strip().lower() == "above":
            raise ValueError(f"{where}: the clock ran above its lock")
    volts = read_voltage(csv_path.with_name(csv_path.stem + "_voltage.csv"), targets)
    return ({t: volts[t]["voltage"] for t in targets}, read_temperatures(csv_path),
            metadata.get("driver_version", ""))


def find_files(directory):
    cfg = REGISTRATION
    suites = {run: {} for run in cfg.suites}
    dense = []
    for path in sorted(directory.rglob("*_sweep.csv")):
        stem = path.stem.removesuffix("_sweep")
        if stem.endswith(cfg.label_prefix + cfg.dense):
            dense.append(path)
            continue
        for run in cfg.suites:
            marker = f"{cfg.label_prefix}{run}-"
            if marker in stem:
                workload = stem.split(marker, 1)[1]
                if workload not in cfg.workloads or workload in suites[run]:
                    raise ValueError(f"{path}: unknown or duplicate {run} workload {workload!r}")
                suites[run][workload] = path
                break
        else:
            raise ValueError(f"{path}: not a section 23 sweep")
    for run in cfg.suites:
        missing = set(cfg.workloads) - set(suites[run])
        if missing:
            raise ValueError(f"{run}: missing workload sweeps: {', '.join(sorted(missing))}")
    if len(dense) != 1:
        raise ValueError(f"expected one {cfg.dense} sweep, found {len(dense)}")
    return suites, dense[0]


def floor_end(volts):
    """B1's floor check on E1's dense sweep. Returns (status, F' or None).

    On the floor = within floor_tolerance_v of the STOCK floor voltage. F' is the highest such target.
    PASS needs the lowest target on the floor, every target up to F' on it, and something above F'."""
    cfg = REGISTRATION
    targets = sorted(volts)
    on = [abs(volts[t] - cfg.stock_floor_v) <= cfg.floor_tolerance_v + 1e-9 for t in targets]
    if not any(on):
        return "FLOOR_NOT_FOUND", None
    last = max(i for i, flag in enumerate(on) if flag)
    if not all(on[: last + 1]):
        return "FLOOR_CHECK_FAILED", targets[last]
    if last == len(targets) - 1:
        return "FLOOR_END_NOT_LOCATED", None
    return "PASS", targets[last]


def stock_return(first, last):
    cfg = REGISTRATION
    change = {}
    for name in cfg.workloads:
        a = {row["target"]: row["throughput"] for row in first[name]["rows"]}
        b = {row["target"]: row["throughput"] for row in last[name]["rows"]}
        change[name] = median(abs(100 * (b[t] / a[t] - 1)) for t in cfg.targets)
    return change


def nearest_grid_point(mhz):
    """Nearest suite target to mhz; a tie goes to the LOWER point (fixed before any data)."""
    return min(REGISTRATION.targets, key=lambda t: (abs(t - mhz), t))


def code(volts):
    return round(volts / REGISTRATION.vid_step_v)


def e2_voltage_check(stock, e2):
    """Amendment 1, A5: E2 unchanged up to 1365 MHz (median code difference within one code) and at
    least 0.05 V above stock at 1575 MHz (median volt difference). Returns (ok, detail)."""
    cfg = REGISTRATION
    detail = {}
    ok = True
    for target in cfg.targets:
        if target > cfg.e2_unchanged_up_to_mhz:
            continue
        diff = median(code(e2[n]["volts"][target]["voltage"]) - code(stock[n]["volts"][target]["voltage"])
                      for n in cfg.workloads)
        passed = abs(diff) <= cfg.e2_unchanged_max_codes
        detail[target] = {"medianCodeDifference": diff, "pass": passed}
        ok = ok and passed
    t = cfg.e2_dose_target_mhz
    dose = median(e2[n]["volts"][t]["voltage"] - stock[n]["volts"][t]["voltage"] for n in cfg.workloads)
    dose_pass = dose >= cfg.e2_dose_min_v - 1e-9
    temps = {name: {"stock-1": stock[name]["temps"].get(t), "e2-3": e2[name]["temps"].get(t)}
             for name in cfg.workloads}
    detail[t] = {"medianVoltDifference": dose, "pass": dose_pass, "temperatures": temps}
    return ok and dose_pass, detail


def read_curves(path):
    try:
        with Path(path).open(encoding="utf-8-sig") as handle:
            record = json.load(handle)
    except (OSError, json.JSONDecodeError) as exc:
        raise ValueError(f"{path}: the curves record cannot be read: {exc}") from None
    return check_curves(record, path)


def check_curves(record, where="the curves record"):
    cfg = REGISTRATION
    try:
        disjoint = record["disjoint"]
        decoded = float(record["e1DecodedFloorEndMhz"])
        checks = record["preSession"]
    except (KeyError, TypeError, ValueError):
        raise ValueError(f"{where}: the curves record needs disjoint, e1DecodedFloorEndMhz and "
                         f"preSession") from None
    if not isinstance(disjoint, bool) or not math.isfinite(decoded):
        raise ValueError(f"{where}: disjoint must be true or false and the MHz value finite")
    names = set(cfg.pre_session_e1) | set(cfg.pre_session_e2)
    if not isinstance(checks, dict) or set(checks) != names or not all(isinstance(v, str) for v in checks.values()):
        raise ValueError(f"{where}: preSession must give exactly {', '.join(sorted(names))}, each as text")
    return {"disjoint": disjoint, "e1DecodedFloorEndMhz": decoded, "preSession": dict(checks)}


def read_attempt(session_file, ledger=None):
    """A6: this bench session's attempt number from docs/section23/ATTEMPTS.md. The line names the
    bench session file and is pushed before launch; at most three attempts."""
    ledger = Path(ledger) if ledger else ATTEMPTS
    if not ledger.is_file():
        raise ValueError(f"{ledger} does not exist (A6 needs an attempt line pushed before launch)")
    found = []
    for line in ledger.read_text(encoding="utf-8").splitlines():
        cells = [c.strip().strip("`") for c in line.strip().strip("|").split("|")]
        if len(cells) >= 2 and cells[0].isdigit() and session_file and session_file in cells[1]:
            found.append(int(cells[0]))
    if len(found) != 1:
        raise ValueError(f"{ledger}: expected exactly one attempt line naming {session_file}, found {len(found)}")
    if not 1 <= found[0] <= REGISTRATION.max_attempts:
        raise ValueError(f"attempt {found[0]} is outside 1-{REGISTRATION.max_attempts} (A6)")
    return found[0]


def score(directory, curves, require_import=True):
    cfg = REGISTRATION
    directory = Path(directory)
    suite_paths, dense_path = find_files(directory)
    imported = None
    attempt = None
    if require_import:
        paths = [dense_path] + [p for run in suite_paths.values() for p in run.values()]
        imported = verify_import(directory, paths, {cfg.gpu_name})
        attempt = read_attempt(imported["session"])
    runs = {run: {name: read_suite_file(suite_paths[run][name], run, name) for name in cfg.workloads}
            for run in cfg.suites}
    dense_volts, dense_temps, dense_driver = read_dense(dense_path)
    drivers = {item["driver"] for suite in runs.values() for item in suite.values()} | {dense_driver}
    if len(drivers) != 1 or not next(iter(drivers)):
        raise ValueError(f"the driver is missing or changed during the session: {sorted(drivers)}")

    optima = {run: {name: runs[run][name]["optimum"] for name in cfg.workloads} for run in cfg.suites}
    medians = {run: median(optima[run].values()) for run in cfg.suites}
    drift = stock_return(runs["stock-1"], runs["stock-4"])
    gate = medians["stock-1"] == medians["stock-4"] and max(drift.values()) <= cfg.stock_return_tolerance_pct
    floor_status, measured = floor_end(dense_volts)
    e2_ok, e2_detail = e2_voltage_check(runs["stock-1"], runs["e2-3"])
    pre = curves["preSession"]

    blocked_all = []
    if not gate:
        blocked_all.append("GATE")
    if not curves["disjoint"]:
        blocked_all.append("OVERLAP")
    e1_blocked = (blocked_all + ([floor_status] if floor_status != "PASS" else [])
                  + [name for name in cfg.pre_session_e1 if pre[name] != "PASS"])
    if measured is not None and not cfg.targets[0] <= measured <= cfg.targets[-1]:
        e1_blocked.append("F_PRIME_OFF_GRID")  # 11a's rule measures in grid positions, inside the grid
    c_blocked = (blocked_all + ([] if e2_ok else ["E2_VOLTAGE_CHECK"])
                 + [name for name in cfg.pre_session_e2 if pre[name] != "PASS"])

    stock = optima["stock-1"]
    below = [n for n in cfg.workloads if optima["e1-2"][n] < stock[n]]
    equal = [n for n in cfg.workloads if optima["e1-2"][n] == stock[n]]
    above = [n for n in cfg.workloads if optima["e1-2"][n] > stock[n]]
    if e1_blocked:
        m1 = m2 = "NOT_SCOREABLE"
        m1_gap = None
    else:
        m1, m1_gap = rule_11a(cfg.targets, medians["e1-2"], measured)
        m2 = "HOLDS" if len(below) >= cfg.m2_min_below else "FAILS"
    c = "NOT_SCOREABLE" if c_blocked else ("HOLDS" if medians["e2-3"] == medians["stock-1"] else "FAILS")

    regret = None
    if measured is not None:
        point = nearest_grid_point(measured)
        per = {n: 100 * (1 - {r["target"]: r["efficiency"] for r in runs["e1-2"][n]["rows"]}[point]
                         / runs["e1-2"][n]["best"]["efficiency"]) for n in cfg.workloads}
        regret = {"gridPointMhz": point, "meanPct": statistics.fmean(per.values()),
                  "worstPct": max(per.values()), "worstWorkload": max(per, key=per.get)}
    return {
        "driver": next(iter(drivers)), "import": imported, "attempt": attempt,
        "optima": optima, "medians": medians,
        "stockReturnPct": drift, "gate": gate,
        "e1Floor": {"status": floor_status, "measuredMhz": measured,
                    "decodedMhz": curves["e1DecodedFloorEndMhz"],
                    "designBoundMhz": cfg.stock_floor_end_mhz - cfg.edit1_design_shortening_mhz,
                    "positionOnGrid": (grid_position(cfg.targets, measured)
                                       if measured is not None and cfg.targets[0] <= measured <= cfg.targets[-1]
                                       else None)},
        "curves": curves,
        "e1DenseTemperatures": dense_temps, "e1DenseVolts": dense_volts,
        "e2VoltageCheck": {"pass": e2_ok, "byTarget": e2_detail},
        "M1": m1, "M1GapPositions": m1_gap, "M2": m2, "C": c,
        "blocked": {"M1": e1_blocked, "M2": e1_blocked, "C": c_blocked},
        "e1VsStock": {"below": below, "equal": equal, "above": above},
        "changedCounts": {"e2VsStock1": sum(optima["e2-3"][n] != stock[n] for n in cfg.workloads),
                          "stock4VsStock1": sum(optima["stock-4"][n] != stock[n] for n in cfg.workloads),
                          "registeredStockRepeat": cfg.registered_repeat_changed},
        "regretAtNearestGridPoint": regret,
    }


def report(result):
    cfg = REGISTRATION
    print(f"REGISTERED-PREDICTIONS section 23, RTX 3070 | driver {result['driver']} | N = 1 card")
    if result["import"]:
        i = result["import"]
        print(f"Import: bench session {i['session']} on {i['uuid']}, every scored file hash-matched "
              f"(line endings {i.get('lineEndings')}). Attempt {result['attempt']} of at most "
              f"{cfg.max_attempts} (A6).")
    for run in cfg.suites:
        print(f"{run}: median optimum {result['medians'][run]:g} MHz; "
              + ", ".join(f"{n}={result['optima'][run][n]}" for n in cfg.workloads))
    worst = max(result["stockReturnPct"], key=result["stockReturnPct"].get)
    print(f"Gate (stock-1 against stock-4): medians {result['medians']['stock-1']:g} and "
          f"{result['medians']['stock-4']:g} MHz; largest median matched-target throughput change "
          f"{result['stockReturnPct'][worst]:.2f}% ({worst}) against {cfg.stock_return_tolerance_pct}%: "
          f"{'PASS' if result['gate'] else 'FAIL, so every prediction is NOT SCOREABLE'}.")
    f = result["e1Floor"]
    print(f"E1 floor check: {f['status']}; F' measured {f['measuredMhz']} MHz, decoded "
          f"{f['decodedMhz']:g} MHz, design bound {f['designBoundMhz']} MHz (F - 300).")
    if f["measuredMhz"] is not None and f["measuredMhz"] > f["designBoundMhz"]:
        print("  Warning: the measured F' is above the design bound, so E1 shortened the floor less than designed.")
    print("E1 dense sweep, voltage and average die temperature (Amendment 2): " + ", ".join(
        f"{t} {result['e1DenseVolts'][t]:.3f} V"
        + (f" {result['e1DenseTemperatures'][t]:.1f} C" if result["e1DenseTemperatures"].get(t) is not None else "")
        for t in cfg.dense_targets))
    cv = result["curves"]
    print(f"Curves (decoded, before collection): changed codes "
          f"{'disjoint' if cv['disjoint'] else 'OVERLAP'} (A1: changed = more than 15 MHz from P1). "
          f"Pre-session checks: " + ", ".join(f"{k} {v}" for k, v in sorted(cv["preSession"].items())) + ".")
    e2 = result["e2VoltageCheck"]
    low = [f"{t} {d['medianCodeDifference']:+g}" for t, d in sorted(e2["byTarget"].items())
           if t <= cfg.e2_unchanged_up_to_mhz]
    dose = e2["byTarget"][cfg.e2_dose_target_mhz]
    temps = [v["e2-3"] for v in dose["temperatures"].values() if v["e2-3"] is not None]
    print(f"E2 voltage check (A5): {'PASS' if e2['pass'] else 'FAIL, so C is NOT SCOREABLE'}; median code "
          f"difference from stock-1 at targets up to {cfg.e2_unchanged_up_to_mhz} MHz: {', '.join(low)} "
          f"(within {cfg.e2_unchanged_max_codes:g} needed); at {cfg.e2_dose_target_mhz} MHz "
          f"{dose['medianVoltDifference']:+.4f} V (at least +{cfg.e2_dose_min_v} needed)"
          + (f", E2 die temperature there {min(temps):.1f}-{max(temps):.1f} C" if temps else "") + ".")
    gap = result["M1GapPositions"]
    print(f"M1: {result['M1']}" + (f" (median {gap:+.2f} grid positions from F')" if gap is not None else "")
          + (f"; blocked by {', '.join(result['blocked']['M1'])}" if result["blocked"]["M1"] else ""))
    e = result["e1VsStock"]
    print(f"M2: {result['M2']}; E1 optima below stock {len(e['below'])}, equal {len(e['equal'])}, "
          f"above {len(e['above'])} (needs {cfg.m2_min_below} of 12 below)")
    print(f"C: {result['C']}; E2 median {result['medians']['e2-3']:g} against stock-1 "
          f"{result['medians']['stock-1']:g} MHz"
          + (f"; blocked by {', '.join(result['blocked']['C'])}" if result["blocked"]["C"] else ""))
    k = result["changedCounts"]
    print(f"Changed optima against stock-1: E2 {k['e2VsStock1']} of 12, beside stock-4 "
          f"{k['stock4VsStock1']} of 12 in this session and the registered stock repeat "
          f"{k['registeredStockRepeat']} of 12.")
    r = result["regretAtNearestGridPoint"]
    if r:
        print(f"E1 regret at {r['gridPointMhz']} MHz (nearest grid point to F'): mean {r['meanPct']:.3f}%, "
              f"worst {r['worstPct']:.3f}% ({r['worstWorkload']}).")
    print("A verdict here is about one card. A quiet desktop-load screen does not prove a clean run.")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("directory", type=Path)
    parser.add_argument("--curves", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        result = score(args.directory, read_curves(args.curves))
    except ValueError as exc:
        print(f"Cannot score: {exc}")
        return 2
    report(result)
    return 0


if __name__ == "__main__":
    sys.exit(main())
