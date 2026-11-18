"""Create small CPU-only section 25 fixtures in each test's temporary directory.

No hardware, measurements or section 24 fixtures are read. Every achieved clock
differs from its target. CSVs and bench records reproduce the readers' schemas.
"""
import copy
import csv
import json
from pathlib import Path

WORKLOADS = ("copy", "reduce", "softmax", "layernorm", "bgemm32", "bgemm64", "bgemm128",
             "bgemm256", "bgemm1024", "attention", "conv", "gemm")
COMPUTE = WORKLOADS[4:]
AIMS = {"R1": 1470, "R2": 1470, "R3": 1680, "R4": 1785}
SESSION = "bench-session-SYNTHETIC-section25.json"
CONTEXT = {"decodedFloorEndMhz": AIMS, "droppedArms": {},
           "section24U2": {"medianMhz": 1575, "source": "SYNTHETIC other session, descriptive only"}}
FIELDS = ("target_frequency_mhz", "achieved_frequency_avg", "bench_throughput", "power_avg_w",
          "power_window_applied", "bench_ok", "lock_miss_direction")
TARGETS = tuple(range(840, 2101, 105))


def context(case="all_hold"):
    record = copy.deepcopy(CONTEXT)
    if case in ("r4_dropped", "r3_dropped", "r2_dropped", "r1_dropped", "all_dropped"):
        arms = {"r4_dropped": ("R4",), "r3_dropped": ("R3", "R4"), "r2_dropped": ("R2",),
                "r1_dropped": ("R1",), "all_dropped": tuple(AIMS)}[case]
        record["droppedArms"] = {r: "SYNTHETIC pre-session registered drop, no failure observed is not assumed" for r in arms}
        if case == "r3_dropped":
            record["droppedArms"] = {"R3": "SYNTHETIC instability: the card would not hold a deeper floor",
                                     "R4": "SYNTHETIC required drop with R3"}
    return record


def write_csv(path, rows):
    with Path(path).open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def read_csv(path):
    with Path(path).open(encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle))


def live_curve(slot, exit_code=0):
    return {"exitCode": exit_code, "slot": slot, "output": ["SYNTHETIC offline record"], "startedAfterburner": False}


def metadata(path, label, order):
    path.with_suffix(".json").write_text(json.dumps({"session_label": label,
        "gpu_name": "NVIDIA GeForce RTX 3070", "driver_version": "SYNTHETIC",
        "power_limit_enforced_w": "220.00", "power_limit_default_w": "220.00",
        "sweep_targets_explicit": True, "sweep_order": order}), encoding="utf-8")


def write_suite(path, optimum, drift=1):
    rows = [dict(zip(FIELDS, (t, t - 7.25, 1e9 * (5000 - abs(t - optimum)) * drift,
                              100, "True", "True", "none"))) for t in TARGETS]
    for row in rows:
        # Amendment 2's REPORTED counter figure: equal to sampled power unless a test edits it.
        row.update({"energy_avg_power_w": 100, "energy_window_seconds": 9.5, "bench_wall_seconds": 9.5})
    write_csv(path, rows)
    write_csv(path.with_name(path.stem + "_voltage.csv"),
              [{"target": t, "achieved": t - 7.25, "voltage": .744, "sampleCount": 17} for t in TARGETS])


def create(root, case="all_hold"):
    root = Path(root)
    root.mkdir(parents=True, exist_ok=True)
    ctx = context(case)
    arms = tuple(r for r in AIMS if r not in ctx["droppedArms"])
    suites = ("stock-1",) + tuple(r.lower() for r in arms) + ("stock-last",)
    plan_runs, actual = [], []

    def add_run(run, slot, collect=None):
        steps = [{"id": "profile", "type": "apply-profile", "slot": slot},
                 {"id": "live-curve", "type": "live-curve", "slot": slot}]
        if collect == "suite":
            steps += [{"id": "witness-1290", "type": "witness", "lockMhz": 1290, "voltageMin": .7, "voltageMax": .9},
                      {"id": "witness-1575", "type": "witness", "lockMhz": 1575, "voltageMin": .7, "voltageMax": .95}]
        if collect:
            steps += [{"id": "collect", "type": collect}]
        plan_runs.append({"id": run, "steps": steps})
        actual.extend({"key": run + "/" + step["id"], "type": step["type"], "verdict": "PASS",
                       "witness": live_curve(slot) if step["type"] == "live-curve" else None} for step in steps)

    add_run("preflight", 1)
    for run in suites:
        rung = run.upper()
        slot = list(AIMS).index(rung) + 2 if rung in AIMS else 1
        if rung in AIMS:
            add_run(run + "-dense", slot, "sweep")
        add_run(run, slot, "suite")
        opts = dict(zip(WORKLOADS, (945, 840, 1050, 945) + (1260,) * 8))
        if rung in AIMS:
            peaks = {"R1": (1470,) * 8, "R2": (1575,) * 6 + (1470,) * 2,
                     "R3": (1680,) * 6 + (1575,) * 2, "R4": (1785,) * 6 + (1680,) * 2}[rung]
            opts.update(zip(COMPUTE, peaks))
        if case == "q1_fail" and rung == "R2":
            opts.update(dict.fromkeys(COMPUTE, 1470))
        if case == "q1_count_fail" and rung == "R2":
            opts.update(zip(COMPUTE, (1575,) * 5 + (1470,) * 3))
        if case == "q1_tie_with_count" and rung == "R1":
            opts.update(zip(COMPUTE, (1575,) * 6 + (1470,) * 2))
        if case == "median_between" and rung in ("R1", "R2"):
            opts.update(zip(COMPUTE, ((1365,) * 4 + (1470,) * 4) if rung == "R1" else ((1470,) * 4 + (1575,) * 4)))
        if case == "saturates" and rung == "R4":
            opts.update(dict.fromkeys(COMPUTE, 1680))
        if case == "memory_moves" and rung == "R2":
            opts["copy"] = 1155
        if case in ("compute_stock_changes", "all_stock_changes"):
            # A broad flat optimum makes small throughput changes move the argmax
            # without violating the registered 1.5% matched-target drift threshold.
            opts = dict.fromkeys(WORKLOADS, 1260)
            if case == "compute_stock_changes":
                opts.update(dict.fromkeys(WORKLOADS[:4], 1365))
                opts.update(zip(COMPUTE, (1260,) * 4 + (1365,) * 4))
                if run == "stock-last":
                    opts.update(dict.fromkeys(COMPUTE, 1365))
            else:
                opts.update(zip(COMPUTE, (1260,) * 4 + (1470,) * 4))
                if run == "stock-last":
                    opts.update(dict.fromkeys(WORKLOADS[:4], 1470))
        for n in WORKLOADS:
            label = "rtx3070-s25-" + run + "-" + n
            path = root / ("20990101-000000_" + label + "_sweep.csv")
            write_suite(path, opts[n], .984 if case == "stock_drift" and run == "stock-last" and n == "gemm" else 1)
            if case in ("compute_stock_changes", "all_stock_changes"):
                rows = read_csv(path)
                for row in rows:
                    row["bench_throughput"] = 1e12 * (1.001 if int(row["target_frequency_mhz"]) == opts[n] else 1)
                write_csv(path, rows)
            if case == "undershot_peak" and run == "r2" and n == "gemm":
                rows = read_csv(path)
                rows[-1].update(lock_miss_direction="below", achieved_frequency_avg=1650, bench_throughput=1e15)
                write_csv(path, rows)
            if case == "clipped_bin" and run == "r2" and n == "gemm":
                rows = read_csv(path)
                rows[-1]["lock_miss_direction"] = "above"
                write_csv(path, rows)
            metadata(path, label, "ascending")
    for rung in arms:
        aim = AIMS[rung]
        targets = tuple(range(1740, 1319, -30)) if rung == "R2" else tuple(range(aim + 150, aim - 151, -30))
        label = "rtx3070-s25-" + rung.lower() + "-dense"
        path = root / ("20990101-000000_" + label + "_sweep.csv")
        rows = [dict(zip(FIELDS, (t, t - 4.5, 1e12, 120, "True", "True", "none"))) for t in targets]
        if case == "undershot_peak" and rung == "R2":
            rows[0].update(lock_miss_direction="below", achieved_frequency_avg=1600)
        write_csv(path, rows)
        volts = [{"target": t, "achieved": t - 4.5, "voltage": .744 if t <= aim else .756, "sampleCount": 17} for t in targets]
        if case == "r2_shelf_failure" and rung == "R2":
            next(v for v in volts if v["target"] == 1590)["voltage"] = .744
        if case == "r2_shelf_all_floor" and rung == "R2":
            for v in volts:
                v["voltage"] = .744 if v["target"] <= 1590 else .756
        if case == "r3_floor_failure" and rung == "R3":
            next(v for v in volts if v["target"] == 1590)["voltage"] = .750
        if case == "r4_floor_failure" and rung == "R4":
            next(v for v in volts if v["target"] == 1695)["voltage"] = .750
        if case == "outside_window" and rung == "R1":
            for v in volts:
                v["voltage"] = .744 if v["target"] <= 1560 else .756
        write_csv(path.with_name(path.stem + "_voltage.csv"), volts)
        metadata(path, label, "descending")
    add_run("cleanup", 1)
    plan = {"runs": plan_runs, "revert": {"slot": 1, "liveCurve": {"gpu": "SYNTHETIC", "path": "SYNTHETIC"}}}
    (root / "plan.json").write_text(json.dumps(plan), encoding="utf-8")
    (root / SESSION).write_text(json.dumps({"steps": actual, "revertLiveCurve": live_curve(1)}), encoding="utf-8")
    (root / "ATTEMPTS.md").write_text(f"| 1 | `{SESSION}` | SYNTHETIC |\n", encoding="utf-8")
    return ctx
