"""Generate a CHECK of the DRAFT section 25 slot witnesses on the RTX 3070: not session data, not an attempt.

Written 2026-11-11 for docs/agents/DRAFT-3070-section25-numbers.md, item E2, modelled on build_section24_witcheck.py.
R2's 1575 MHz witness has never been read at its exact lock, and section 24 confirmed every witness live before its
numbers block was registered.

- The numbers are the DRAFT's (NUMBERS below), passed to build_section25.build() explicitly.
  build_section25.NUMBERS was unset when this check ran; it now holds the numbers registered 2026-11-11, which
  equal these (a test pins that).
- R3 and R4 are dropped (2026-11-10) and never run here. As run on 2026-11-11 the builder still required witnesses
  for all five roles, so these numbers carried PLACEHOLDERS (stock's bands) for them, never executed. The registered
  numbers block added dropped_arms, which the builder now requires and which forbids witnesses for dropped arms, so
  the placeholders were removed after the check ran. The generated list is unchanged (pinned by test).
- Runs: preflight (hash gate, P1, 220 W, quiet, HWiNFO, stock's two witnesses), then R1 and R2, each applied and
  witnessed exactly as the session's dense runs do it, then cleanup (P1 and its two witnesses again).
- Labels start `rtx3070-s25witcheck-`, which score_section25.py does not read. Never offered by the window
  (checkOnly); start it with Start-BenchUnattended.ps1 -CatalogPath. Needs Raymond's go in the 3070 PC chat.
- Voltage witnesses confirm diagnostic bands on this day; live-curve separately compares the slot's stored offsets,
  power limit and memory offset with what Afterburner holds. Neither reads the driver's applied V/F table.
"""
import importlib.util
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location("build_section25", HERE / "build_section25.py")
b = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(b)

PREFIX = "rtx3070-s25witcheck-"
RETAINED = ("R1", "R2")
DROP = ["R3"]  # R4 follows under the registered rule


def w(clock, low, high):
    return dict(clock=clock, coreBand=[clock - 15, clock + 15], voltageBand=[low, high], workload="gemm", iterations=400)


STOCK = [w(1290, 0.728, 0.753), w(1470, 0.775, 0.830)]
# DRAFT bands, docs/agents/DRAFT-3070-section25-numbers.md table C; not registered.
NUMBERS = {
    "slots": dict(b.REGISTERED_SLOTS),
    "witnesses": {"stock": STOCK,
                  "R1": [w(1440, 0.728, 0.756), w(1575, 0.816, 0.875)],
                  "R2": [w(1440, 0.728, 0.756), w(1575, 0.741, 0.766)]},
    "dropped_arms": ["R3", "R4"],
    "store_hash": "DE13A9ADF108DF6C",
    "hash_sections": ["Profile1", "Profile2", "Profile3", "Profile4", "Profile5"],
    "card_uuid": "GPU-RTX3070-UNIT1",
    "memory_band": [6700, 7100],
    "revert_core_band": [1500, 2100],
    "power_max_w": 264,
}


def build_plan():
    session = json.loads(json.dumps(b.build(NUMBERS, drop=DROP)).replace(b.PREFIX, PREFIX))
    by_id = {r["id"]: r for r in session["runs"]}
    plan = dict(session)
    plan["title"] = "RTX 3070 section 25: CHECK ONLY, the draft slot witnesses, not session data"
    plan["checkOnly"] = True
    arms = []
    for role in RETAINED:
        dense = by_id[role.lower() + "-dense"]
        witness_steps = [s for s in dense["steps"]
                         if s["type"] in ("apply-profile", "live-curve", "hwinfo-start", "witness", "hwinfo-stop")][:6]
        arms.append(b.s23.run(role.lower() + "-witness", f"{role} slot witnesses only, as its dense run applies them",
                              "Confirm the draft witness bands live before the numbers block is registered.", 5,
                              witness_steps, ["preflight"], group=None))
    plan["runs"] = [by_id["preflight"]] + arms + [by_id["cleanup"]]
    return plan


if __name__ == "__main__":
    (HERE / "section25-rtx3070-witcheck.json").write_text(json.dumps(build_plan(), indent=2) + "\n", encoding="utf-8")
