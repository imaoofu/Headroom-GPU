"""Section 24 scored twice: on sampled power (registered) and on NVML's energy counter.

POST HOC and DESCRIPTIVE. Section 25 Amendment 2 B permits this report for the paper's limits.
It re-scores nothing: section 24's result stands as registered, on sampled power.
The registered scorer is called unchanged; only its suite reader is wrapped for the second pass.

Usage: python analysis/section24_counter_sensitivity.py
"""
import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parent))
import score_section24 as s24
import score_section25 as s25

DIRECTORY = s24.REPO / "data" / "frequency-sweeps" / "rtx3070-s24-20261110"
CONTEXT = s24.REPO / "docs" / "section24" / "scorer-context.json"


def counter_reader(original):
    def read(path, run, workload):
        suite = original(path, run, workload)
        watts = s25.read_counter(path, suite["rows"])
        if watts is None:
            raise ValueError(f"{path}: a row has no valid energy-counter value.")
        rows = [dict(row, power=watts[row["target"]], efficiency=row["throughput"] / watts[row["target"]])
                for row in suite["rows"]]
        best = max(rows, key=lambda row: row["efficiency"])  # same tie order as efficiencyPeak
        return dict(suite, rows=rows, best=best, optimum=best["target"])
    return read


def both():
    context = s24.read_context(CONTEXT)
    sampled = s24.score(DIRECTORY, context)
    original = s24.read_suite_file
    s24.read_suite_file = counter_reader(original)
    try:
        counter = s24.score(DIRECTORY, context)
    finally:
        s24.read_suite_file = original
    return sampled, counter


def main():
    sampled, counter = both()
    print("This is a post hoc, descriptive sensitivity report. Section 24's result stands as registered, on "
          "sampled power. Which power figure is right is unknown; neither is a shunt. N = 1 card.")
    for run in sampled["medians"]:
        changed = [n for n in sampled["optima"][run] if sampled["optima"][run][n] != counter["optima"][run][n]]
        print(f"For {run}, the twelve-workload median optimum is {sampled['medians'][run]:g} MHz on sampled power "
              f"and {counter['medians'][run]:g} MHz on the counter; {len(changed)} of 12 optima differ: {changed}.")
    # Only the stock-return gate and the predictions read power; floor, window and witness gates cannot differ.
    rows = [(a, b) for a, b in zip(sampled["gates"] + sampled["predictions"],
                                   counter["gates"] + counter["predictions"]) if a["name"].startswith(("G1", "P"))]
    differing = [a["name"] for a, b in rows if a["status"] != b["status"]]
    for a, b in rows:
        print(f"{a['name']} is {a['status']} on sampled power and {b['status']} on the counter.")
        if a["reason"] != b["reason"]:
            print(f"    Sampled power: {a['reason']}")
            print(f"    Counter:       {b['reason']}")
    for rung in sampled["descriptive"]:
        a, b = sampled["descriptive"][rung], counter["descriptive"][rung]
        print(f"For {rung}, the changed count against opening stock is {a['changed']} of 12 on sampled power and "
              f"{b['changed']} of 12 on the counter, beside stock-stock {a['stockStockChanged']} and "
              f"{b['stockStockChanged']} of 12; mean regret at the floor-end grid point is "
              f"{a['regret']['meanPct']:.3f}% and {b['regret']['meanPct']:.3f}%.")
    print(f"{len(rows) - len(differing)} of {len(rows)} power-dependent statuses (the stock-return gate and thirteen predictions) are the same on both figures"
          + (f"; these differ: {differing}." if differing else "."))
    print("Equal statuses do not show that the result is independent of the power figure in general: this is "
          "one session on one card, and the per-workload optima above do differ. N = 1 card.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
