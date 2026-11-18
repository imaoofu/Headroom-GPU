"""Read the section 23 CHECK run's E1 dense sweep with the scorer's own code, before the session.

Usage:
  python analysis/check_section23_dense.py PATH_TO_THE_IMPORTED_CHECK_DIRECTORY

WHY (2026-11-05). B2 records that the import -> score path had never seen a section 23-shaped bench
session: import_bench_session.py refuses dry runs, and score_section23.py's fixtures are synthetic. The
check list (tools/bench-app/catalog/section23-rtx3070-check.json) runs preflight, the E1 dense sweep and
cleanup live. This takes its import and runs, unchanged, the scorer's own pieces on it:
- verify_import (IMPORT.json, every hash, the GPU name);
- read_dense (session label, GPU, the 220 W default, explicit targets, descending order, the exact 24
  targets, bench_ok, no clock above its lock, the voltage extract);
- floor_end (B1's floor check, F').

The ONLY change is the label prefix: the check writes rtx3070-s23check-, which the scorer itself never
reads, so a check can never be scored as session data. This is a build check, like the 2026-11-05 dense
build check (51c51ef); its F' is reported, and M1 uses the session's own dense sweep.
"""

import dataclasses
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import score_section23 as scoring  # noqa: E402
from import_bench_session import verify_import  # noqa: E402

CHECK_PREFIX = "rtx3070-s23check-"


def check(directory, require_import=True):
    """require_import=False is for the synthetic test only; the command line always verifies."""
    directory = Path(directory)
    registered = scoring.REGISTRATION
    scoring.REGISTRATION = dataclasses.replace(registered, label_prefix=CHECK_PREFIX)
    try:
        cfg = scoring.REGISTRATION
        dense = [p for p in sorted(directory.rglob("*_sweep.csv"))
                 if p.stem.removesuffix("_sweep").endswith(cfg.label_prefix + cfg.dense)]
        if len(dense) != 1:
            raise ValueError(f"expected one {cfg.label_prefix}{cfg.dense} sweep under {directory}, found {len(dense)}")
        imported = verify_import(directory, dense, {cfg.gpu_name}) if require_import else None
        volts, temps, driver = scoring.read_dense(dense[0])
        status, measured = scoring.floor_end(volts)
    finally:
        scoring.REGISTRATION = registered
    return dict(file=dense[0], imported=imported, volts=volts, temps=temps, driver=driver,
                status=status, measured=measured)


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if len(argv) != 1:
        print(__doc__)
        return 2
    try:
        result = check(argv[0])
    except ValueError as exc:
        print(f"The check sweep did not pass the scorer's reader: {exc}")
        return 1
    print(f"The check sweep passed the import verification and the scorer's dense reader: {result['file']}")
    print(f"Driver {result['driver']}. Voltage and average die temperature at each target, descending:")
    for target in sorted(result["volts"], reverse=True):
        temp = result["temps"].get(target)
        print(f"  {target} MHz  {result['volts'][target]:.3f} V  "
              + (f"{temp:.1f} C" if temp is not None else "temperature not recorded"))
    print(f"B1's floor check gives {result['status']}"
          + (f", F' = {result['measured']} MHz." if result["measured"] else "."))
    print("This is a build check, not session data: M1 uses the session's own dense sweep. N = 1 card.")
    return 0 if result["status"] == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
