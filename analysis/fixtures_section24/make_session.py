"""Materialize synthetic section 24 sessions; no hardware or measurement data is read.

The checked-in CSV templates use exactly test_score_section23.py's column layouts.
All achieved clocks differ from targets. Variant JSON names the required cases.
"""
import csv
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
WORKLOADS = "copy reduce softmax layernorm bgemm32 bgemm64 bgemm128 bgemm256 bgemm1024 attention conv gemm".split()
STOCK = dict(zip(WORKLOADS, (945, 840, 1050, 945, 1260, 1260, 1155, 1260, 1260, 1260, 1260, 1155)))
AIMS = {"L1": 1155, "L2": 1050, "U1": 1470, "U2": 1575}
SESSION = "bench-session-SYNTHETIC.json"
CONTEXT = {"decodedFloorEndMhz": AIMS, "section23E1": {"medianMhz": 945, "source": "SYNTHETIC different session"}}
SLOTS = {"preflight": 1, "stock-1": 1, "l1": 2, "l2": 3, "u1": 4, "u2": 5, "stock-last": 1, "cleanup": 1}


def live_curve(slot, exit_code=0):
    """A live-curve payload as Run-Plan.ps1 records it (exitCode, slot, output, startedAfterburner)."""
    return {"exitCode": exit_code, "slot": slot, "output": [f"Mock live-curve Profile{slot}: exit {exit_code}."],
            "startedAfterburner": False}


def write_csv(path, rows):
    with path.open("w", encoding="utf-8", newline="") as h:
        writer = csv.DictWriter(h, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def load_rows(path):
    with path.open(encoding="utf-8", newline="") as h:
        return list(csv.DictReader(h))


def create(root, case="all_hold"):
    root.mkdir(parents=True, exist_ok=True)
    variant = json.loads((HERE / "cases.json").read_text(encoding="utf-8"))[case]
    plans, recorded = [], []
    suites = ("stock-1", "l1", "l2", "u1", "u2", "stock-last")
    for run in suites:
        rung = run.upper()
        if rung in AIMS:
            dense_run = run+"-dense"
            plans.append({"id": dense_run, "steps": [{"id": "sweep", "type": "sweep"}]})
            recorded.append({"key": dense_run+"/sweep", "type": "sweep", "verdict": "PASS"})
        planned = [{"id": "witness-900", "type": "witness", "lockMhz": 900, "voltageMin": .7, "voltageMax": .8},
                   {"id": "witness-1600", "type": "witness", "lockMhz": 1600, "voltageMin": .7, "voltageMax": .9},
                   {"id": "collect", "type": "suite"}]
        plans.append({"id": run, "steps": planned})
        recorded.extend({"key": run+"/"+s["id"], "type": s["type"], "verdict": "PASS"} for s in planned)
        optima = dict(STOCK)
        if rung == "L1":
            optima = {n: (1050 if STOCK[n] == 1155 else 1155) if n in WORKLOADS[4:]
                      else 840 for n in WORKLOADS}
        elif rung == "L2":
            optima = {n: 1050 if n in WORKLOADS[4:] else 840 for n in WORKLOADS}
        elif rung in ("U1", "U2"):
            optima.update({n: AIMS[rung] for n in WORKLOADS[4:]})
        if variant.get("tie") and rung == "U2":
            optima.update({n: 1470 for n in WORKLOADS[4:]})
        for n in WORKLOADS:
            label = "rtx3070-s24-" + run + "-" + n
            path = root / ("20990101-000000_" + label + "_sweep.csv")
            rows = load_rows(HERE / f"suite-{optima[n]}.csv")
            if variant.get("drift") and run == "stock-last" and n == "gemm":
                for row in rows:
                    row["bench_throughput"] = float(row["bench_throughput"]) * .984
            if variant.get("undershot") and run == "u2" and n == "gemm":
                rows[-1]["lock_miss_direction"] = "below"
                rows[-1]["achieved_frequency_avg"] = 1650
                # Deliberately make an undershot point the efficiency peak: it must be retained.
                rows[-1]["bench_throughput"] = 1e15
            write_csv(path, rows)
            (path.with_suffix(".json")).write_text(json.dumps({
                "session_label": label, "gpu_name": "NVIDIA GeForce RTX 3070", "driver_version": "SYNTHETIC",
                "power_limit_enforced_w": "220.00", "power_limit_default_w": "220.00",
                "sweep_targets_explicit": True, "sweep_order": "ascending"}), encoding="utf-8")
            write_csv(path.with_name(path.stem + "_voltage.csv"), load_rows(HERE / "suite-voltage.csv"))
    for rung, aim in AIMS.items():
        label = "rtx3070-s24-" + rung.lower() + "-dense"
        path = root / ("20990101-000000_" + label + "_sweep.csv")
        write_csv(path, load_rows(HERE / (rung + "-dense.csv")))
        volts = load_rows(HERE / (rung + "-voltage.csv"))
        if variant.get("window") and rung == "L1":
            for row in volts:
                row["voltage"] = .744 if int(row["target"]) <= 1245 else .756
        if variant.get("floor") and rung == "L2":
            for row in volts:
                if row["target"] == "930":
                    row["voltage"] = .750
        write_csv(path.with_name(path.stem + "_voltage.csv"), volts)
        path.with_suffix(".json").write_text(json.dumps({
            "session_label": label, "gpu_name": "NVIDIA GeForce RTX 3070", "driver_version": "SYNTHETIC",
            "power_limit_enforced_w": "220.00", "power_limit_default_w": "220.00",
            "sweep_targets_explicit": True, "sweep_order": "descending"}), encoding="utf-8")
    # A3-1: every run starts with an apply and its live-curve check, as the registered run list
    # does, and the revert carries one too. Payloads take Run-Plan.ps1's shape.
    plans = [{"id": "preflight", "steps": []}] + plans + [{"id": "cleanup", "steps": []}]
    with_checks = []
    for run in plans:
        slot = SLOTS[run["id"].removesuffix("-dense")]
        added = [{"id": "profile", "type": "apply-profile", "slot": slot},
                 {"id": "live-curve", "type": "live-curve", "slot": slot}]
        run["steps"][:0] = added
        with_checks += [{"key": run["id"] + "/" + s["id"], "type": s["type"], "verdict": "PASS",
                         "witness": live_curve(slot) if s["type"] == "live-curve" else None} for s in added]
        with_checks += [v for v in recorded if v["key"].split("/")[0] == run["id"]]
    plan = {"runs": plans, "revert": {"slot": 1, "liveCurve": {"gpu": "SYNTHETIC", "path": "SYNTHETIC"}}}
    (root / "plan.json").write_text(json.dumps(plan), encoding="utf-8")
    (root / SESSION).write_text(json.dumps({"steps": with_checks, "revertLiveCurve": live_curve(1)}),
                                encoding="utf-8")
    (root / "ATTEMPTS.md").write_text(f"| {variant.get('attempt', 1)} | `{SESSION}` | SYNTHETIC |\n", encoding="utf-8")
    return root


def templates():
    """Regenerate the checked-in synthetic templates, only inside this fixture folder."""
    header = ("target_frequency_mhz", "achieved_frequency_avg", "bench_throughput", "power_avg_w",
              "power_window_applied", "bench_ok", "lock_miss_direction")
    for optimum in (840, 945, 1050, 1155, 1260, 1470, 1575):
        rows = [dict(zip(header, (t, t-7.25, 1e9*(5000-abs(t-optimum)), 100, "True", "True", "none")))
                for t in range(840, 2101, 105)]
        write_csv(HERE / f"suite-{optimum}.csv", rows)
    write_csv(HERE / "suite-voltage.csv", [{"target": t, "achieved": t-7.25, "voltage": .744, "sampleCount": 17}
                                          for t in range(840, 2101, 105)])
    for rung, aim in AIMS.items():
        targets = list(range(aim+150, aim-151, -30))
        write_csv(HERE / (rung + "-dense.csv"), [dict(zip(header, (t, t-4.5, 1e12, 120, "True", "True", "none"))) for t in targets])
        write_csv(HERE / (rung + "-voltage.csv"), [{"target": t, "achieved": t-4.5,
                  "voltage": .744 if t <= aim else .756, "sampleCount": 17} for t in targets])


if __name__ == "__main__":
    templates()
