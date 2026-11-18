"""Generate a CHECK of the DRAFT section 24 slot witnesses on the RTX 3070: not session data, not an attempt.

Written 2026-11-09, after GPT's review of the draft numbers block (docs/gpt-findings/3070-20261109-s24-numbers-review.md,
B2): five of the ten draft witnesses were never measured at their exact lock. This list runs all ten live, before the
block is registered, the way section 23's Amendment 4 check ran P3's new witness alone before attempt 3.

- The numbers are the DRAFT's (NUMBERS below), passed to build_section24.build() explicitly.
  build_section24.NUMBERS stays unset, so no registered run list can be written from them by accident.
- Runs: preflight (hash gate, P1, 220 W, quiet, HWiNFO, stock's two witnesses), then L1, L2, U1 and U2, each
  applied and witnessed exactly as the session's dense runs do it, then cleanup (P1 and its two witnesses again).
  Each rung can be selected independently with preflight; a failed step still stops that selected session.
- Labels start `rtx3070-s24witcheck-`, which score_section24.py does not read. Never offered by the window
  (checkOnly); start it with Start-BenchUnattended.ps1 -CatalogPath. Needs Raymond's go in the 3070 PC chat.
- Voltage witnesses confirm diagnostic bands on this day; live-curve separately compares the slot's stored offsets,
  power limit and memory offset with what Afterburner holds. Neither reads the driver's applied V/F table.
"""
import importlib.util
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location("build_section24", HERE / "build_section24.py")
b = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(b)

PREFIX = "rtx3070-s24witcheck-"

def w(clock, low, high):
    return dict(clock=clock, coreBand=[clock - 15, clock + 15], voltageBand=[low, high], workload="gemm", iterations=400)


# PROPOSAL Amendment 3 bands selected by Raymond on 2026-11-09; not registered. Kept here, not in the kit-less docs
# tree, so the kit copy of this builder runs. They become build_section24.NUMBERS only after registration.
NUMBERS = {
    "slots": {"stock": 1, "L1": 2, "L2": 3, "U1": 4, "U2": 5},
    "witnesses": {"stock": [w(1290, 0.728, 0.753), w(1470, 0.775, 0.830)],
                  "L1": [w(1200, 0.728, 0.759), w(1290, 0.747, 0.772)],
                  "L2": [w(1200, 0.747, 0.772), w(1305, 0.759, 0.785)],
                  "U1": [w(1440, 0.728, 0.756), w(1575, 0.816, 0.875)],
                  "U2": [w(1440, 0.728, 0.756), w(1575, 0.728, 0.756)]},
    "store_hash": "6FBC43F355D716AC",
    "hash_sections": ["Profile1", "Profile2", "Profile3", "Profile4", "Profile5"],
    "card_uuid": "GPU-RTX3070-UNIT1",
    "memory_band": [6700, 7100],
    "revert_core_band": [1500, 2100],
    "power_max_w": 264,
}

session = json.loads(json.dumps(b.build(NUMBERS)).replace(b.PREFIX, PREFIX))
by_id = {r["id"]: r for r in session["runs"]}
plan = dict(session)
plan["title"] = "RTX 3070 section 24: CHECK ONLY, the draft slot witnesses, not session data"
plan["checkOnly"] = True
rungs = []
for role in ("L1", "L2", "U1", "U2"):
    dense = by_id[role.lower() + "-dense"]
    witness_steps = [s for s in dense["steps"] if s["type"] in ("apply-profile", "live-curve", "hwinfo-start", "witness", "hwinfo-stop")][:6]
    rungs.append(b.s23.run(role.lower() + "-witness", f"{role} slot witnesses only, as its dense run applies them",
                           "Confirm the draft witness bands live before the numbers block is registered.", 5,
                           witness_steps, ["preflight"], group=None))
plan["runs"] = [by_id["preflight"]] + rungs + [by_id["cleanup"]]

if __name__ == "__main__":
    (HERE / "section24-rtx3070-witcheck.json").write_text(json.dumps(plan, indent=2) + "\n", encoding="utf-8")
