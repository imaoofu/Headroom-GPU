"""Re-run the closed-log desktop-load re-check on an ARCHIVED import, from its raw HWiNFO logs.

Usage:
  python analysis/recheck_archived_import.py data/frequency-sweeps/<dir> [--raw-root data/HWiNFO-Data]

WHY (GPT Job 121, 2026-11-04). The RTX 3070 primary's ascending dense step was accepted through
`import_bench_session.py --recheck-closed-log`. Job 121 could not recompute that re-check, because the
raw HWiNFO logs are gitignored and were absent, and it found three gaps in the eligibility rule, all
fixed in the importer the same day: windows unchecked for another cause, windows the run read that
read differently later, and an unrecorded helper fingerprint. This applies the CURRENT rule to the
archived files, on whichever machine holds the raw logs, and reports per step:

- whether the import verifies (every file hash-checked, any line-ending convention);
- whether each raw log matches the SHA-256 IMPORT.json recorded for it;
- for each step accepted through the re-check, whether the current rule accepts it, and whether
  its windows match the ones the import recorded (count, checked, flagged).

It writes nothing. Exit 0 when every re-checked step passes, 1 when one fails, 2 when the archive
cannot be read (missing raw log, failed verification).
"""

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from import_bench_session import (REPO, load_json, recheck_desktop_load, text_hash_convention,  # noqa: E402
                                  verify_import)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("directory", type=Path)
    parser.add_argument("--raw-root", type=Path, default=REPO / "data" / "HWiNFO-Data")
    args = parser.parse_args(argv)
    directory = args.directory
    try:
        summary = verify_import(directory, sorted(directory.rglob("*_sweep.csv")))
    except ValueError as exc:
        print(f"The import does not verify, so nothing was re-checked: {exc}")
        return 2
    print(f"Import verified: {summary['accepted']} accepted steps, line endings {summary['lineEndings']}.")
    manifest = load_json(directory / "IMPORT.json")
    session = load_json(directory / manifest["session"]["file"])
    steps = {}
    for step in session.get("steps") or []:
        steps[step.get("key")] = step  # the last attempt per key, the bench app's own rule
    failed = 0
    rechecked = 0
    for item in manifest["accepted"]:
        record = item["desktopLoad"].get("recheckedOnClosedLog")
        if not record:
            print(f"{item['key']}: quiet at run time, nothing to re-check.")
            continue
        rechecked += 1
        log = args.raw_root / directory.name / item["log"]["name"]
        if text_hash_convention(log, item["log"]["sha256"]) is None:
            print(f"{item['key']}: the raw log {log} is missing or is not the one IMPORT.json recorded.")
            return 2
        load = dict(steps[item["key"]]["desktopLoad"])
        csvs = [directory / join["csv"] for join in item["joins"]]
        try:
            again = recheck_desktop_load(item["key"], load, csvs, log)["recheckedOnClosedLog"]
        except ValueError as exc:
            failed += 1
            print(f"{item['key']}: REFUSED under the current rule: {exc}")
            continue
        same = all(again["recheck"].get(k) == record["recheck"].get(k)
                   for k in ("status", "checked", "flagged", "unchecked", "appendedColumns"))
        windows = again["recheckWindows"]
        fps = [w["fpsMedian"] for w in windows if w["fpsMedian"] is not None]
        samples = [w["fpsSamples"] for w in windows]
        print(f"{item['key']}: ACCEPTED under the current rule; {len(windows)} windows, framerate median "
              f"{min(fps):g}-{max(fps):g} fps against a {again['thresholds']['FPS_LIMIT']:g} fps limit, "
              f"{min(samples)}-{max(samples)} samples per window. "
              + ("Matches the verdict IMPORT.json recorded." if same else
                 "DIFFERS from the verdict IMPORT.json recorded."))
        failed += not same
    if not rechecked:
        print("No step in this import was accepted through the closed-log re-check.")
    print("This re-checks desktop load only. A quiet verdict does not prove a clean run.")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
