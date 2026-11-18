"""Checks for score_section23.py, written 2026-11-04 before any §23 data exists, updated 2026-11-05 to
Amendments 1-3, still before any session data. Synthetic only.

The fixtures are deliberately awkward (§23 B2 draft, part D): an F' between grid points, a tie at
exactly 9 of 12, a dose of 199 MHz, overlapping codes, a failed stock return, and floors that are
broken or never end.
"""

import json
import tempfile
from pathlib import Path

import score_section23 as s23

CFG = s23.REGISTRATION
GRID = list(CFG.targets)
# The primary stock session's per-workload optima (rtx3070-20261103), median 1207.5.
STOCK = dict(copy=945, reduce=840, softmax=1050, layernorm=945, bgemm32=1260, bgemm64=1260,
             bgemm128=1155, bgemm256=1260, bgemm1024=1260, attention=1260, conv=1260, gemm=1155)
def with_(base, changes):
    out = dict(base)
    out.update(changes)
    return out


DENSE = list(range(1440, 749, -30))  # Amendment 1, A2: 1440 down to 750 MHz, 30 MHz apart
# Stock suite voltages: the floor up to F = 1290, then rising; 1575 MHz at stock's 850 mV point.
STOCK_V = {t: (0.744 if t <= 1290 else round(0.744 + 0.00625 * (1 + (t - 1290) // 50), 5)) for t in GRID}
STOCK_V[1575] = 0.85
E2_V = with_(STOCK_V, {1470: 0.95, 1575: 1.031, 1680: 1.031, 1785: 1.031, 1890: 1.031, 1995: 1.031,
                        2100: 1.031})


def check(condition, message):
    if not condition:
        print(f"[FAIL] {message}")
        raise AssertionError(message)
    print(f"[PASS] {message}")


def write_json(path, label, **overrides):
    meta = {"session_label": label, "gpu_name": CFG.gpu_name, "driver_version": "621.01",
            "power_limit_enforced_w": "220.00", "power_limit_default_w": "220.00",
            "sweep_targets_explicit": True, "sweep_order": "ascending"}
    meta.update(overrides)
    path.write_text(json.dumps(meta), encoding="utf-8")


def write_csv(path, rows):
    header = ["target_frequency_mhz", "achieved_frequency_avg", "bench_throughput", "power_avg_w",
              "power_window_applied", "bench_ok", "lock_miss_direction"]
    lines = [",".join(header)] + [",".join(str(v) for v in row) for row in rows]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def write_voltage(path, volts):
    lines = ["target,achieved,voltage,sampleCount"] + [f"{t},{t},{v},17" for t, v in volts.items()]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def write_suite(root, run, optima, scale=None, volts=None):
    folder = root / f"{CFG.label_prefix}{run}"
    folder.mkdir(parents=True)
    for name in CFG.workloads:
        label = f"{CFG.label_prefix}{run}-{name}"
        csv_path = folder / f"20261110-120000_{label}_sweep.csv"
        factor = (scale or {}).get(name, 1.0)
        # Throughput peaks per watt at the workload's optimum; power is flat, so efficiency does too.
        write_csv(csv_path, [(t, t, factor * 1e9 * (5000 - abs(t - optima[name])), 100, "True", "True", "none")
                             for t in GRID])
        write_json(csv_path.with_suffix(".json"), label)
        per = volts(name) if callable(volts) else (volts or STOCK_V)
        write_voltage(csv_path.with_name(csv_path.stem + "_voltage.csv"), per)


def write_dense(root, volts, **meta):
    folder = root / f"{CFG.label_prefix}{CFG.dense}"
    folder.mkdir(parents=True)
    label = CFG.label_prefix + CFG.dense
    csv_path = folder / f"20261110-110000_{label}_sweep.csv"
    write_csv(csv_path, [(t, t, 1e12, 120, "True", "True", "none") for t in volts])
    write_json(csv_path.with_suffix(".json"), label, **dict({"sweep_order": "descending"}, **meta))
    write_voltage(csv_path.with_name(csv_path.stem + "_voltage.csv"), volts)


def floor_volts(end, targets=DENSE):
    """0.744 V up to and including `end`, then one 6.25 mV code per point above it."""
    return {t: 0.744 if t <= end else round(0.744 + 0.00625 * (1 + (t - end) // 30), 5) for t in targets}


def e1_optima(below=11):
    """E1 optima for the first `below` workloads (reduce excluded: its stock optimum is already the
    grid's lowest point, which caps M2 at 11 of 12) strictly below stock, at 945 MHz or, when stock is
    945 already, at 840; every other workload equal to stock."""
    movable = [n for n in CFG.workloads if n != "reduce"]
    out = dict(STOCK)
    for name in movable[:below]:
        out[name] = 945 if STOCK[name] > 945 else 840
    return out


PRE = {"A5b": "PASS", "A5c": "PASS", "A7-E1": "PASS", "A7-E2": "PASS"}
CURVES = {"disjoint": True, "e1DecodedFloorEndMhz": 915.0, "preSession": PRE}


def session(root, e1=None, e2=None, stock4=None, stock4_scale=None, dense=None, dense_meta=None,
            e2_volts=None):
    write_suite(root, "stock-1", STOCK)
    write_suite(root, "e1-2", e1 or e1_optima())
    write_suite(root, "e2-3", e2 or STOCK, volts=e2_volts or E2_V)
    write_suite(root, "stock-4", stock4 or STOCK, scale=stock4_scale)
    write_dense(root, dense or floor_volts(990), **(dense_meta or {}))
    return root


def scored(curves=CURVES, **kwargs):
    with tempfile.TemporaryDirectory() as temporary:
        root = session(Path(temporary), **kwargs)
        return s23.score(root, curves, require_import=False)


def refused(expect, curves=CURVES, require_import=False, edit=None, **kwargs):
    with tempfile.TemporaryDirectory() as temporary:
        root = session(Path(temporary), **kwargs)
        if edit:
            edit(root)
        try:
            s23.score(root, curves, require_import=require_import)
        except ValueError as exc:
            return expect in str(exc)
        return False


def main():
    good = scored()
    check(good["medians"]["stock-1"] == 1207.5 and good["gate"] and good["e1Floor"]["status"] == "PASS"
          and good["e1Floor"]["measuredMhz"] == 990,
          "the fixture reproduces the stock median 1207.5 and a floor ending at 990 MHz")
    check(good["medians"]["e1-2"] == 945 and good["M1"] == "PASS"
          and abs(good["M1GapPositions"] - (1 - (1 + 45 / 105))) < 1e-9,
          "M1 with F' = 990 BETWEEN grid points 945 and 1050: median 945 is 0.43 grid positions below, PASS")
    check(good["M2"] == "HOLDS" and good["C"] == "HOLDS" and good["changedCounts"]["e2VsStock1"] == 0
          and good["changedCounts"]["registeredStockRepeat"] == 4,
          "M2 and C hold; E2's changed count is reported beside the registered stock repeat of 4")

    late = scored(e1={n: 1155 for n in CFG.workloads})
    check(late["M1"] == "FAIL_ABOVE" and late["M2"] == "FAILS",
          "an E1 median at 1155 MHz is FAIL_ABOVE, and nothing below stock fails M2")

    tie = scored(e1=e1_optima(below=9))
    eight = scored(e1=e1_optima(below=8))
    check(tie["M2"] == "HOLDS" and len(tie["e1VsStock"]["below"]) == 9
          and eight["M2"] == "FAILS" and len(eight["e1VsStock"]["below"]) == 8,
          "M2 at exactly 9 of 12 HOLDS, at 8 of 12 FAILS")
    check(len(tie["e1VsStock"]["equal"]) == 3 and not tie["e1VsStock"]["above"]
          and len(good["e1VsStock"]["below"]) == 11 and good["e1VsStock"]["equal"] == ["reduce"],
          "E1's optima are reported above, equal to and below stock")

    check(good["e2VoltageCheck"]["pass"]
          and abs(good["e2VoltageCheck"]["byTarget"][1575]["medianVoltDifference"] - 0.181) < 1e-9,
          "E2's voltage check (A5) passes: unchanged up to 1365 MHz, +0.181 V at 1575 MHz")
    weak = scored(e2_volts=with_(E2_V, {1575: 0.89}))
    edge = scored(e2_volts=with_(E2_V, {1575: 0.90}))
    check(weak["C"] == "NOT_SCOREABLE" and weak["blocked"]["C"] == ["E2_VOLTAGE_CHECK"] and weak["M1"] == "PASS",
          "E2 only +0.04 V at 1575 MHz makes C NOT SCOREABLE and leaves M1 scored (A5 replaces the dose rule)")
    check(edge["C"] == "HOLDS", "exactly +0.05 V at 1575 MHz passes (the rule is 'at least 0.05 V')")
    warm = scored(e2_volts=with_(E2_V, {t: 0.75 for t in GRID if t <= 1290}))
    check(warm["C"] == "HOLDS" and warm["e2VoltageCheck"]["byTarget"][840]["medianCodeDifference"] == 1,
          "E2 one code high at the floor (0.750 against 0.744, the cool-card step) is within one code")
    moved = scored(e2_volts=with_(E2_V, {1260: 0.756}))
    check(moved["C"] == "NOT_SCOREABLE" and moved["e2VoltageCheck"]["byTarget"][1260]["medianCodeDifference"] == 2,
          "E2 two codes above stock at 1260 MHz fails A5, because E2 changed the region it must leave alone")
    check(s23.code(0.763) - s23.code(0.756) == 1 and s23.code(0.744) == 119 and s23.code(0.750) == 120,
          "volts become 6.25 mV codes, so HWiNFO's three-decimal 0.756 and 0.763 are one code apart, not 0.007 V")
    half = scored(e2_volts=lambda name: with_(E2_V, ({1260: 0.756} if name in CFG.workloads[:6] else {})))
    check(half["e2VoltageCheck"]["byTarget"][1260]["medianCodeDifference"] == 1 and half["C"] == "HOLDS",
          "six of twelve workloads two codes up gives a median of one code, which passes")

    for name, blocks in (("A5c", "M1"), ("A7-E1", "M1"), ("A5b", "C"), ("A7-E2", "C")):
        res = scored(curves=dict(CURVES, preSession=dict(PRE, **{name: "FAIL"})))
        other = "C" if blocks == "M1" else "M1"
        check(res[blocks] == "NOT_SCOREABLE" and name in res["blocked"][blocks] and res[other] != "NOT_SCOREABLE",
              f"a pre-session {name} that did not pass blocks {blocks} only")

    overlap = scored(curves=dict(CURVES, disjoint=False))
    check(all(overlap[k] == "NOT_SCOREABLE" for k in ("M1", "M2", "C")) and "OVERLAP" in overlap["blocked"]["C"],
          "overlapping changed codes make every prediction NOT SCOREABLE")

    drift = scored(stock4_scale={"gemm": 0.984})
    near = scored(stock4_scale={"gemm": 0.986})
    check(not drift["gate"] and all(drift[k] == "NOT_SCOREABLE" for k in ("M1", "M2", "C"))
          and abs(drift["stockReturnPct"]["gemm"] - 1.6) < 1e-6,
          "a 1.6% stock return on one workload fails the gate and blocks every prediction")
    check(near["gate"] and near["M1"] == "PASS", "a 1.4% stock return passes the gate")
    moved = dict(STOCK, conv=1155, attention=1155)
    returned = scored(stock4=moved)
    check(not returned["gate"] and returned["medians"]["stock-4"] == 1155,
          "stock-4 with a different median fails the gate even with every throughput unchanged")

    gap = floor_volts(990)
    gap[900] = 0.75
    broken = scored(dense=gap)
    check(broken["e1Floor"]["status"] == "FLOOR_CHECK_FAILED" and broken["M1"] == "NOT_SCOREABLE"
          and broken["M2"] == "NOT_SCOREABLE" and broken["C"] == "HOLDS",
          "a target below F' reading off the floor fails the floor check; M1 and M2 blocked, C still scored")
    flat = scored(dense={t: 0.744 for t in DENSE})
    check(flat["e1Floor"]["status"] == "FLOOR_END_NOT_LOCATED" and flat["M1"] == "NOT_SCOREABLE",
          "a floor that never ends in the dense sweep is NOT SCOREABLE")
    off = scored(dense={t: 0.7525 for t in DENSE})
    check(off["e1Floor"]["status"] == "FLOOR_NOT_FOUND",
          "a dense sweep never within 3 mV of the stock floor voltage finds no floor")
    tolerant = floor_volts(990)
    tolerant[870] = 0.7465
    check(scored(dense=tolerant)["e1Floor"]["status"] == "PASS",
          "a reading 2.5 mV off the stock floor still counts as on it (tolerance 0.003 V)")
    import contextlib
    import io
    printed = io.StringIO()
    with contextlib.redirect_stdout(printed):
        s23.report(scored(dense=floor_volts(1200)))
    check("above the design bound" in printed.getvalue() and "M1: FAIL_BELOW" in printed.getvalue(),
          "the report prints every verdict and warns when the measured F' is above F - 300")
    late_floor = scored(dense=floor_volts(1200))
    check(late_floor["e1Floor"]["measuredMhz"] == 1200 and late_floor["M1"] == "FAIL_BELOW",
          "M1 is scored against the MEASURED F' (1200), not the decoded or designed one")

    check(s23.nearest_grid_point(997.5) == 945 and s23.nearest_grid_point(1000) == 1050
          and s23.nearest_grid_point(990) == 945,
          "the nearest grid point to F' breaks a tie toward the lower point")
    check(good["regretAtNearestGridPoint"]["gridPointMhz"] == 945
          and good["regretAtNearestGridPoint"]["worstPct"] > 0,
          "regret is reported at the grid point nearest the measured F'")

    def power(root):
        meta = next(root.rglob(f"*{CFG.label_prefix}e2-3-gemm_sweep.json"))
        data = json.loads(meta.read_text(encoding="utf-8"))
        data["power_limit_enforced_w"] = "240.00"
        meta.write_text(json.dumps(data), encoding="utf-8")
    check(refused("safety 1", edit=power), "a suite above the default power limit is refused")

    def derived(root):
        meta = next(root.rglob(f"*{CFG.label_prefix}e1-2-copy_sweep.json"))
        data = json.loads(meta.read_text(encoding="utf-8"))
        data["sweep_targets_explicit"] = False
        meta.write_text(json.dumps(data), encoding="utf-8")
    check(refused("derived from the clock table", edit=derived), "a suite on a derived grid is refused")
    check(refused("descending", dense_meta={"sweep_order": "ascending"}), "an ascending E1 dense sweep is refused")
    check(refused("1440 down to 750", dense=floor_volts(990, list(range(1440, 839, -30)))),
          "a dense sweep on any targets but 1440 down to 750 MHz, 30 MHz apart, is refused (A2)")
    p5 = scored(dense=floor_volts(930))
    check(p5["e1Floor"]["measuredMhz"] == 930 and p5["M1"] == "PASS" and p5["e1Floor"]["designBoundMhz"] == 990,
          "a floor ending at 930 MHz, as P5's build check measured, puts median 945 within 0.5 grid positions")

    def driver(root):
        meta = next(root.rglob(f"*{CFG.label_prefix}stock-4-conv_sweep.json"))
        data = json.loads(meta.read_text(encoding="utf-8"))
        data["driver_version"] = "622.00"
        meta.write_text(json.dumps(data), encoding="utf-8")
    check(refused("driver", edit=driver), "a driver change inside the session is refused")
    check(refused("missing workload", edit=lambda r: next(r.rglob("*e2-3-softmax_sweep.csv")).unlink()),
          "a missing suite workload is refused")

    def short(root):
        path = next(root.rglob("*e1-2-bgemm64_sweep.csv"))
        path.write_text("\n".join(path.read_text(encoding="utf-8").splitlines()[:-1]) + "\n", encoding="utf-8")
    check(refused("grid", edit=short), "a suite missing one grid point is refused")
    check(refused("IMPORT.json", require_import=True), "the command-line path requires an import")

    with tempfile.TemporaryDirectory() as temporary:
        path = Path(temporary) / "curves.json"

        def rejects(record):
            path.write_text(json.dumps(record), encoding="utf-8")
            try:
                s23.read_curves(path)
            except ValueError:
                return True
            return False
        check(rejects(dict(CURVES, disjoint="yes"))
              and rejects({k: v for k, v in CURVES.items() if k != "preSession"})
              and rejects(dict(CURVES, preSession={"A5b": "PASS"})),
              "the curves record needs disjoint as true or false and all four pre-session checks")
        path.write_text(json.dumps(CURVES), encoding="utf-8")
        check(s23.read_curves(path) == CURVES, "a complete curves record reads back unchanged")

        ledger = Path(temporary) / "ATTEMPTS.md"
        ledger.write_text("| # | Bench session | Outcome |\n|---|---|---|\n"
                          "| 1 | `bench-session-20261106-090000.json` | NOT SCOREABLE |\n"
                          "| 2 | `bench-session-20261107-090000.json` | - |\n"
                          "| 4 | `bench-session-20261109-090000.json` | - |\n", encoding="utf-8")

        def attempt_refused(name):
            try:
                s23.read_attempt(name, ledger)
            except ValueError:
                return True
            return False
        check(s23.read_attempt("bench-session-20261107-090000.json", ledger) == 2
              and attempt_refused("bench-session-20261108-090000.json")
              and attempt_refused("bench-session-20261109-090000.json"),
              "A6: the attempt number comes from a pushed ledger line; no line, or a fourth attempt, is refused")

    # The pre-session check run (check_section23_dense.py): the scorer's own dense reader under the
    # check label, which the scorer itself never reads; the registration is restored afterwards.
    import check_section23_dense as dense_check
    with tempfile.TemporaryDirectory() as temporary:
        root = Path(temporary)
        folder = root / "rtx3070-s23check-e1-dense"
        folder.mkdir()
        csv_path = folder / "20261106-110000_rtx3070-s23check-e1-dense_sweep.csv"
        volts = floor_volts(930)
        write_csv(csv_path, [(t, t, 1e12, 120, "True", "True", "none") for t in volts])
        write_json(csv_path.with_suffix(".json"), "rtx3070-s23check-e1-dense", sweep_order="descending")
        write_voltage(csv_path.with_name(csv_path.stem + "_voltage.csv"), volts)
        result = dense_check.check(root, require_import=False)
        check(result["status"] == "PASS" and result["measured"] == 930 and s23.REGISTRATION.label_prefix == "rtx3070-s23-",
              "the check run's dense sweep reads through the scorer's own reader under its own label, F' 930")
        check(dense_check.main([str(root)]) == 1, "the command-line check refuses a check sweep with no IMPORT.json")
        try:
            s23.find_files(root)
            leaked = True
        except ValueError:
            leaked = False
        check(not leaked, "the scorer itself does not read a check sweep as session data")


if __name__ == "__main__":
    main()
