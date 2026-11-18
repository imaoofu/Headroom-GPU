"""Build the registered section 25 run list (RTX 3070 edge and deeper ladder) from its registered numbers.

NUMBERS holds the numbers block registered 2026-11-11, before any section 25 session data
(docs/REGISTERED-PREDICTIONS.md, section 25, Numbers; full text docs/agents/DRAFT-3070-section25-numbers.md).
build() refuses any numbers with an unset field, and refuses a drop list that differs from the registered
dropped_arms, so the CLI cannot drift from the numbers. Tests supply explicitly fake numbers to exercise it.
"""
import argparse
import importlib.util
import json
import sys
from contextlib import contextmanager
from pathlib import Path

HERE = Path(__file__).resolve().parent
# Reuse section 24's live-curve and slot-witness construction.
_spec = importlib.util.spec_from_file_location("build_section24", HERE / "build_section24.py")
s24 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(s24)
s23 = s24.s23
step, run, witness, suite_run, logged = s23.step, s23.run, s23.witness, s23.suite_run, s23.logged
WORKLOADS, ITERATIONS, SUITE_TARGETS = s23.WORKLOADS, s23.ITERATIONS, s23.SUITE_TARGETS

PREFIX = "rtx3070-s25-"
CURVE_GPU = "DEV_2484"
STORE_PATH = "C:/Program Files (x86)/MSI Afterburner/Profiles/VEN_10DE*.cfg"
AIMS = {"R1": 1470, "R2": 1470, "R3": 1680, "R4": 1785}
REGISTERED_SLOTS = {"stock": 1, "R1": 2, "R2": 3, "R3": 4, "R4": 5}
ORDER = ("stock-1", "r1-dense", "r1", "r2-dense", "r2", "r3-dense", "r3", "r4-dense", "r4", "stock-last")



def _witness(clock, low, high):
    return dict(clock=clock, coreBand=[clock - 15, clock + 15], voltageBand=[low, high], workload="gemm", iterations=400)


# Registered 2026-11-11 (Raymond, 3070 PC chat: "Approve the block"), after the R1/R2 soaks and the live witness
# check bench-session-20261111-172147, before any section 25 session data. R3 failed its build check twice
# (driver resets at 1830 MHz) and was dropped 2026-11-10; R4 is dropped with it under the registered rule.
NUMBERS = {
    "slots": dict(REGISTERED_SLOTS),
    "dropped_arms": ["R3", "R4"],
    "witnesses": {"stock": [_witness(1290, 0.728, 0.753), _witness(1470, 0.775, 0.830)],
                  "R1": [_witness(1440, 0.728, 0.756), _witness(1575, 0.816, 0.875)],
                  "R2": [_witness(1440, 0.728, 0.756), _witness(1575, 0.741, 0.766)]},
    "store_hash": "DE13A9ADF108DF6C",
    "hash_sections": ["Profile1", "Profile2", "Profile3", "Profile4", "Profile5"],
    "card_uuid": "GPU-RTX3070-UNIT1",
    "memory_band": [6700, 7100],
    "revert_core_band": [1500, 2100],
    "power_max_w": 264,
}
REQUIRED = ("slots", "dropped_arms", "witnesses", "store_hash", "hash_sections",
            "card_uuid", "memory_band", "revert_core_band", "power_max_w")


def validate_numbers(numbers):
    def unset(value):
        if value is None:
            return True
        if isinstance(value, str):
            return not value.strip()
        if isinstance(value, dict):
            return not value or any(unset(v) for v in value.values())
        if isinstance(value, (list, tuple)):
            return not value or any(unset(v) for v in value)
        return False
    # An empty dropped_arms list is a registered value (no drops), not an unset one.
    missing = [k for k in REQUIRED if k not in numbers
               or (numbers[k] is None if k == "dropped_arms" else unset(numbers[k]))]
    if missing:
        raise ValueError("The section 25 run list cannot be written because registered numbers are unset: "
                         + ", ".join(missing) + ".")
    dropped = numbers["dropped_arms"]
    if not isinstance(dropped, list) or registered_drops(dropped) != dropped:
        raise ValueError("The registered dropped_arms must be a sorted list of R1-R4 names, with R4 beside R3.")
    roles = {"stock", *AIMS} - set(dropped)
    if set(numbers["slots"]) != {"stock", *AIMS}:
        raise ValueError("The registered slots must cover stock, R1, R2, R3 and R4 exactly.")
    if set(numbers["witnesses"]) != roles:
        raise ValueError("The registered witnesses must cover stock and every retained arm exactly, "
                         "and no dropped arm.")
    if numbers["slots"] != REGISTERED_SLOTS:
        raise ValueError("Section 25 fixes stock=P1, R1=P2, R2=P3, R3=P4, R4=P5; the numbers block cannot change them.")
    for role in roles:
        ws = numbers["witnesses"][role]
        if len(ws) != 2 or len({w.get("clock") for w in ws}) != 2:
            raise ValueError(f"The registered {role} profile needs two distinct locked voltage witnesses.")
        for w in ws:
            if set(w) != {"clock", "coreBand", "voltageBand", "workload", "iterations"}:
                raise ValueError(f"The registered {role} witness has missing or unknown fields.")
            if w["clock"] <= 0 or w["iterations"] <= 0 or w["workload"] not in ("gemm", "copy"):
                raise ValueError(f"The registered {role} witness needs a positive lock and iterations, using gemm or copy.")
            for field in ("coreBand", "voltageBand"):
                if len(w[field]) != 2 or not 0 < w[field][0] <= w[field][1]:
                    raise ValueError(f"The registered {role} witness needs an ordered positive {field}.")
    return numbers


live_curve = s24.live_curve
slot_steps = s24.slot_steps


@contextmanager
def helpers(numbers):
    # suite_run and witness consult s23 globals. Override only within this serial build,
    # including apply_and_witness, whose s23 implementation has fixed identities.
    replacements = {"PREFIX": PREFIX, "MEMORY": numbers["memory_band"],
                    "SETTINGS": {name: "REGISTERED-PREDICTIONS section 25; registered store " + numbers["store_hash"]
                                 + "; power default 220 W; memory unchanged" for name in ORDER},
                    "apply_and_witness": lambda role, label: slot_steps(numbers, role, label)}
    old = {k: getattr(s23, k) for k in replacements}
    try:
        for k, v in replacements.items():
            setattr(s23, k, v)
        yield
    finally:
        for k, v in old.items():
            setattr(s23, k, v)


def registered_drops(drop=()):
    if isinstance(drop, str):
        raise ValueError("Pass dropped arms as a list of R1, R2, R3, R4 names.")
    dropped = set(drop or ())
    if dropped - set(AIMS):
        raise ValueError("Only R1, R2, R3 and R4 may be dropped.")
    if "R3" in dropped:
        dropped.add("R4")
    if dropped == set(AIMS):
        raise ValueError("Refusing a section 25 plan with every arm dropped.")
    return sorted(dropped)


def build(numbers=None, drop=()):
    dropped = registered_drops(drop)
    numbers = validate_numbers(NUMBERS if numbers is None else numbers)
    if dropped != numbers["dropped_arms"]:
        raise ValueError("The requested drops (" + (", ".join(dropped) or "none") + ") differ from the registered "
                         "dropped_arms (" + (", ".join(numbers["dropped_arms"]) or "none") + "); refusing.")
    if "R3" in dropped:
        print("Dropping R3 also drops R4 under the registered safety rule.")
    with helpers(numbers):
        stock_slot = numbers["slots"]["stock"]
        preflight = run("preflight", "Verify the registered store and stock", "Check the card before collecting.", 3, [
            step("profile-hash", "gate-hash", "Verify the registered profile store",
                 path=STORE_PATH,
                 prefix=numbers["store_hash"], sections=numbers["hash_sections"]),
            step("profile", "apply-profile", "Apply registered stock profile", slot=stock_slot),
            live_curve(stock_slot),
            step("power", "gate-power", "Verify the default 220 W power limit", limit=220, default=220, max=numbers["power_max_w"]),
            step("quiet", "gate-quiet", "Verify a quiet card", maxUtil=5),
            step("sensors", "human", "Confirm HWiNFO Sensors", launchHwinfo=True,
                 instruction="Open Sensors only and close any update popup.")]
            + slot_steps(numbers, "stock", PREFIX + "preflight")[2:], [], group=None)
        runs = [preflight]
        previous = "preflight"
        for identifier in ORDER:
            role = identifier.split("-")[0].upper() if not identifier.startswith("stock") else "stock"
            if role in dropped:
                continue
            if identifier.endswith("-dense"):
                # The runner accepts ascending targets with direction=descending.
                # R2 extends to 150 MHz above its 1590 MHz shelf end.
                targets = list(range(AIMS[role] - 150, (1740 if role == "R2" else AIMS[role] + 150) + 1, 30))
                label = PREFIX + identifier
                collect = step("sweep", "sweep", f"Measure {role}'s floor end with descending gemm",
                               label=label, workload="gemm", iterations=ITERATIONS[WORKLOADS.index("gemm")],
                               points=len(targets), direction="descending", targetsMhz=targets,
                               output="kit:/results/{session}-" + label, settings=s23.SETTINGS[identifier])
                item = run(identifier, f"{role} dense floor sweep", "Measure the floor before its suite.", 15,
                           slot_steps(numbers, role, label) + logged(label, collect), [previous], group="section25")
            else:
                item = suite_run(identifier, role, identifier + " suite", "Collect the registered twelve workloads.", [previous])
                item["group"] = "section25"
            runs.append(item)
            previous = identifier
        runs[-1]["steps"].append(step("stock-return", "gate-drift", "Check the closing stock return",
                                     firstRun="stock-1", lastRun="stock-last", workloads=WORKLOADS,
                                     maxMedianAbsPct=1.5, blocking=False))
        runs.append(run("cleanup", "Verify return to stock", "Read back stock before finishing.", 2,
                        slot_steps(numbers, "stock", PREFIX + "cleanup") + [
                            step("power", "gate-power", "Verify the default power limit", limit=220, default=220, max=numbers["power_max_w"])],
                        ["preflight"], group=None))
        core, memory = numbers["revert_core_band"], numbers["memory_band"]
        return dict(schemaVersion=1, title="RTX 3070 section 25: registered edge and deeper ladder", volumeLabel="ESD-USB",
                    minimizeKnownRenderers=["claude"],
                    droppedArms=dropped,
                    card=dict(name="NVIDIA GeForce RTX 3070", uuid=numbers["card_uuid"], minClockMhz=405, maxClockMhz=2100),
                    revert=dict(slot=stock_slot, liveCurve=dict(gpu=CURVE_GPU, path=STORE_PATH), witness=dict(workload="gemm", iterations=400,
                                coreMin=core[0], coreMax=core[1], memoryMin=memory[0], memoryMax=memory[1])), runs=runs)


def write_plan(path, numbers=None, drop=()):
    plan = build(numbers, drop=drop)  # Refuse before opening, truncating, or creating the output.
    Path(path).write_text(json.dumps(plan, indent=2) + "\n", encoding="utf-8")
    return plan


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--output", type=Path, default=HERE / "section25-rtx3070.json")
    parser.add_argument("--drop", action="append", choices=tuple(AIMS), default=[], metavar="ARM",
                        help="Omit a registered arm (repeatable); dropping R3 also drops R4")
    args = parser.parse_args(argv)
    try:
        write_plan(args.output, drop=args.drop)
    except ValueError as exc:
        print(str(exc))
        return 2
    print(f"The section 25 run list was written to {args.output}.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
