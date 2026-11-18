"""Build the registered section 24 run list (RTX 3070 floor ladder) from its registered numbers.

NUMBERS below is the numbers block registered 2026-11-09 with Amendment 3 (docs/REGISTERED-PREDICTIONS.md section 24,
Raymond in the 3070 PC chat: "Yes, register both"). It is not to be edited after any section 24 session data exists.
build() refuses any numbers with an unset field; tests supply explicitly fake numbers to exercise it.
"""
import argparse
import importlib.util
import json
import sys
from contextlib import contextmanager
from pathlib import Path

HERE = Path(__file__).resolve().parent
# Load the sibling section 23 builder by file location, as build_section23_p3check.py does, so the kit's
# dependency checker sees the import and no sys.path is changed. The scoped adapter below patches this
# module object's globals, which is what the imported helpers read.
_spec = importlib.util.spec_from_file_location("build_section23", HERE / "build_section23.py")
s23 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(s23)
step, run, witness, suite_run, logged = s23.step, s23.run, s23.witness, s23.suite_run, s23.logged
WORKLOADS, ITERATIONS, SUITE_TARGETS = s23.WORKLOADS, s23.ITERATIONS, s23.SUITE_TARGETS

PREFIX = "rtx3070-s24-"
CURVE_GPU = "DEV_2484"
STORE_PATH = "C:/Program Files (x86)/MSI Afterburner/Profiles/VEN_10DE*.cfg"
AIMS = {"L1": 1155, "L2": 1050, "U1": 1470, "U2": 1575}
ORDER = ("stock-1", "l1-dense", "l1", "l2-dense", "l2", "u1-dense", "u1", "u2-dense", "u2", "stock-last")

def _witness(clock, low, high):
    return dict(clock=clock, coreBand=[clock - 15, clock + 15], voltageBand=[low, high], workload="gemm", iterations=400)


# REGISTERED 2026-11-09 (section 24 numbers block, revision 3, with Amendment 3). Bands are Amendment 3's union bands.
# store_hash is the prefix of the Profile1-5 section hash 6FBC43F355D716AC36FBEFF7BE12D6605AC00598C587AEA0887759561BCFB076.
NUMBERS = {
    "slots": {"stock": 1, "L1": 2, "L2": 3, "U1": 4, "U2": 5},
    "witnesses": {"stock": [_witness(1290, 0.728, 0.753), _witness(1470, 0.775, 0.830)],
                  "L1": [_witness(1200, 0.728, 0.759), _witness(1290, 0.747, 0.772)],
                  "L2": [_witness(1200, 0.747, 0.772), _witness(1305, 0.759, 0.785)],
                  "U1": [_witness(1440, 0.728, 0.756), _witness(1575, 0.816, 0.875)],
                  "U2": [_witness(1440, 0.728, 0.756), _witness(1575, 0.728, 0.756)]},
    "store_hash": "6FBC43F355D716AC",
    "hash_sections": ["Profile1", "Profile2", "Profile3", "Profile4", "Profile5"],
    "card_uuid": "GPU-RTX3070-UNIT1",
    "memory_band": [6700, 7100],
    "revert_core_band": [1500, 2100],
    "power_max_w": 264,
}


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
    missing = [k for k in NUMBERS if k not in numbers or unset(numbers[k])]
    if missing:
        raise ValueError("The section 24 run list cannot be written because registered numbers are unset: "
                         + ", ".join(missing) + ".")
    roles = {"stock", *AIMS}
    if set(numbers["slots"]) != roles or set(numbers["witnesses"]) != roles:
        raise ValueError("The registered slots and witnesses must cover stock, L1, L2, U1 and U2 exactly.")
    if sorted(numbers["slots"].values()) != [1, 2, 3, 4, 5]:
        raise ValueError("The five registered profiles must occupy five distinct slots numbered 1 through 5.")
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


def live_curve(slot):
    return step("live-curve", "live-curve", f"Check Afterburner's live curve against P{slot}",
                slot=slot, gpu=CURVE_GPU, path=STORE_PATH)


def slot_steps(numbers, role, label):
    # The old voltage_witnesses hard-codes s23 slot identities and locks, so it cannot
    # be reused. The step and witness constructors themselves apply unchanged.
    slot = numbers["slots"][role]
    steps = [step("profile", "apply-profile", f"Apply registered {role} profile P{slot}", slot=slot),
             live_curve(slot),
             step("witness-log-start", "hwinfo-start", "Start slot witness voltage log",
                  path="kit:/results/hwinfo-{session}-" + label + "-witness.csv")]
    for w in numbers["witnesses"][role]:
        steps.append(dict(witness(f"Identify {role} at locked {w['clock']} MHz", w["coreBand"],
                                  lock=w["clock"], voltage=w["voltageBand"],
                                  workload=w["workload"], iterations=w["iterations"]),
                          id="witness-" + str(w["clock"])))
    return steps + [step("witness-log-stop", "hwinfo-stop", "Stop slot witness voltage log")]


@contextmanager
def helpers(numbers):
    # suite_run and witness consult s23 globals. Override only within this serial build,
    # including apply_and_witness, whose s23 implementation has fixed identities.
    replacements = {"PREFIX": PREFIX, "MEMORY": numbers["memory_band"],
                    "SETTINGS": {name: "REGISTERED-PREDICTIONS section 24; registered store " + numbers["store_hash"]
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


def build(numbers=None):
    numbers = validate_numbers(NUMBERS if numbers is None else numbers)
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
            if identifier.endswith("-dense"):
                # AMBIGUITY: "descending ... from ... -150 to +150" names endpoints
                # low-to-high. Honor descending, as section 23 does: the API expects
                # ascending explicit targets plus direction=descending,
                # as s23 does. The runner visits aim+150 down to aim-150, inclusive.
                targets = list(range(AIMS[role] - 150, AIMS[role] + 151, 30))
                label = PREFIX + identifier
                collect = step("sweep", "sweep", f"Measure {role}'s floor end with descending gemm",
                               label=label, workload="gemm", iterations=ITERATIONS[WORKLOADS.index("gemm")],
                               points=len(targets), direction="descending", targetsMhz=targets,
                               output="kit:/results/{session}-" + label, settings=s23.SETTINGS[identifier])
                item = run(identifier, f"{role} dense floor sweep", "Measure the floor before its suite.", 15,
                           slot_steps(numbers, role, label) + logged(label, collect), [previous], group="section24")
            else:
                item = suite_run(identifier, role, identifier + " suite", "Collect the registered twelve workloads.", [previous])
                item["group"] = "section24"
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
        return dict(schemaVersion=1, title="RTX 3070 section 24: registered floor ladder", volumeLabel="ESD-USB",
                    minimizeKnownRenderers=["claude"],
                    card=dict(name="NVIDIA GeForce RTX 3070", uuid=numbers["card_uuid"], minClockMhz=405, maxClockMhz=2100),
                    revert=dict(slot=stock_slot, liveCurve=dict(gpu=CURVE_GPU, path=STORE_PATH), witness=dict(workload="gemm", iterations=400,
                                coreMin=core[0], coreMax=core[1], memoryMin=memory[0], memoryMax=memory[1])), runs=runs)


def write_plan(path, numbers=None):
    plan = build(numbers)  # Refuse before opening, truncating, or creating the output.
    Path(path).write_text(json.dumps(plan, indent=2) + "\n", encoding="utf-8")
    return plan


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--output", type=Path, default=HERE / "section24-rtx3070.json")
    args = parser.parse_args(argv)
    try:
        write_plan(args.output)
    except ValueError as exc:
        print(str(exc))
        return 2
    print(f"The section 24 run list was written to {args.output}.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
