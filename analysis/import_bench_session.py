"""Import one Headroom Bench session from the USB kit into data/, accepted attempts only.

Usage:
  python analysis/import_bench_session.py --session <kit>/results/bench-session-<stamp>.json
      --plan <kit>/results/bench-plan-<stamp>.json --dest data/frequency-sweeps/<card>-newcard-<date>
      [--results-root <kit>/results] [--write]

Without --write it prints what it would do and changes nothing.

WHY THIS EXISTS (GPT Job 88, R4, 2026-10-12). The only import instruction was "copy the results
into data/ and join the voltage", so the operator chose files by name and date. A failed attempt and
its resumed replacement can sit side by side on the USB, a scorer PASS checked GPU name and driver
but not the physical card, and nothing carried the bench session's desktop-load verdicts or the UTC
offset the HWiNFO join needs. This reads the bench session itself and decides from it:

- the session must be live (not a dry run), finished PASS, on a recorded GPU UUID, with its plan's
  SHA-256 equal to the one the session recorded;
- for each step key, the LAST attempt is the accepted one (the bench app's own rule when it
  decides PASS); earlier attempts are listed in IMPORT.json as rejected and never copied;
- every accepted sweep or suite step must have passed and been checked QUIET by the desktop-load
  check. A step left "unchecked" is refused too: the import is for data that was checked;
- each sweep or suite CSV is joined to ITS OWN step's HWiNFO log, by time, with the UTC offset
  recorded when that log started (join_hwinfo_voltage.py otherwise uses this computer's zone).

It writes IMPORT.json into the destination with the SHA-256 of every file it copied or made, and
score_new_card.py refuses a directory without one (verify_import below). Raw HWiNFO logs go to
data/HWiNFO-Data/<destination name>/, which git ignores; their hashes are in IMPORT.json.

GPT Job 89 (2026-10-13) audited the first version; fixed here: paths are kept relative to results
instead of flattened to basenames (I1), the results folder is found above a nested session file
(I2), nothing is parsed before it is hash-checked (I3), the copied plan is verified (I4), and a
failed import is built in staging folders so it leaves nothing behind.

THE CLOSED-LOG RE-CHECK (`--recheck-closed-log`, added 2026-11-03 on the RTX 3070's stock session).
The bench app runs the desktop-load check at the end of a measured step, but HWiNFO writes the closing
header only when the NEXT step stops the log. When a sensor appears mid-log (there, the card's second
fan at 20:11:23, adding two columns), every later row is longer than the opening header, and the
checker reads a longer row only when a closing header proves the columns were appended. At check time
there is none, so 22 of 25 windows came back `unchecked` although nothing about the data was wrong.
With the flag, and ONLY for a step recorded `unchecked` with refused longer rows and nothing flagged,
the importer re-runs the same checker on the now-closed log and accepts the step only if every window
comes back quiet. Every other `unchecked` reason is still refused, judged per window since GPT Job
121 (2026-11-04): every window left unchecked must carry the no-samples reason refused rows produce,
the re-check must read the same windows in the same order, and every window the run itself read
must read identically again when the closed log is read as the run read it, opening-width rows
only. IMPORT.json keeps the verdict
recorded at run time beside the re-check, the SHA-256 of both the checker and the helper it takes
its thresholds from, those thresholds, every re-checked window, and the appended column names, so
the import never reads as if the run itself had said quiet. It is off by default: re-checking is a
decision the operator makes and the record shows.

LINE ENDINGS IN VERIFICATION (GPT Job 121, P2, 2026-11-04). IMPORT.json records the SHA-256 of the
bytes as copied, which on Windows are CRLF. Git stores these text files as LF and a checkout writes
them in the platform's convention, so on an LF checkout every recorded hash failed and nothing could
be scored, although no content had changed. `verify_import` therefore accepts a file whose bytes match
the recorded hash as they are, OR after its line endings are rewritten uniformly to CRLF or to LF,
and its summary says how many files needed which. No recorded hash is ever rewritten. What this
gives up, stated plainly: a change that touches ONLY line endings is not detected. Anything that
changes a byte of content still fails.

BENCHMARK WINDOWS ACROSS STEPS (GPT Job 121, P2, 2026-11-04). Every point of every accepted CSV must
have a finite benchmark window, and no two windows anywhere in the import may share time, so one
step's log samples can never count for another's. What is still NOT covered: the bench app records
no hash of a sweep CSV when it checks it, so a window left unchecked at run time cannot be shown to
come from unchanged rows; the windows-read-identically check covers only the windows the run read.
Recording source hashes at run time belongs in the bench app.
"""

import argparse
import csv
import hashlib
import importlib.util
import json
import math
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path, PureWindowsPath

REPO = Path(__file__).resolve().parents[1]
JOIN = REPO / "tools" / "frequency-sweep" / "join_hwinfo_voltage.py"
DESKTOP_CHECKER = REPO / "tools" / "bench-app" / "check_desktop_load.py"
SCHEMA = 1
MEASURED = ("sweep", "suite")
# The one per-window reason refused longer rows produce (tools/bench-app/check_desktop_load.py).
NO_SAMPLES_REASON = "No valid samples for an available column in the benchmark window."


def sha256(path):
    digest = hashlib.sha256()
    with Path(path).open("rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest().upper()


def text_hash_convention(path, expected):
    """Which line-ending form of the file has the recorded hash: "as-copied", "CRLF", "LF" or None.

    "CRLF" and "LF" are the file with EVERY line ending rewritten to that form, so a file that only
    differs from the import by its checkout's convention verifies (GPT Job 121, P2)."""
    path = Path(path)
    if not expected or not path.is_file():
        return None
    expected = str(expected).upper()
    if sha256(path) == expected:
        return "as-copied"
    raw = path.read_bytes()
    lf = raw.replace(b"\r\n", b"\n").replace(b"\r", b"\n")
    for name, form in (("CRLF", lf.replace(b"\n", b"\r\n")), ("LF", lf)):
        if hashlib.sha256(form).hexdigest().upper() == expected:
            return name
    return None


def load_json(path):
    with Path(path).open(encoding="utf-8-sig") as handle:
        return json.load(handle)


def kit_relative(recorded):
    """The part of a recorded kit path after its 'results' folder, e.g. ('x', 'y.csv')."""
    parts = PureWindowsPath(str(recorded)).parts
    lowered = [p.lower() for p in parts]
    if "results" not in lowered:
        raise ValueError(f"recorded path is not under the kit's results folder: {recorded}")
    index = len(lowered) - 1 - lowered[::-1].index("results")
    rest = parts[index + 1:]
    if not rest:
        raise ValueError(f"recorded path is the results folder itself: {recorded}")
    return rest


def find_results_root(session_path, results_root=None):
    """The kit's results folder: given, or the nearest parent of the session named 'results'.

    A live session may sit in a subfolder of results (Run-Plan.ps1 allows any path under it), while
    its outputs are recorded relative to results itself (GPT Job 89, I2)."""
    if results_root is not None:
        return Path(results_root)
    for parent in Path(session_path).parents:
        if parent.name.casefold() == "results":
            return parent
    raise ValueError("the session file is not inside a folder named 'results'; pass --results-root")


def inside(root, path):
    try:
        Path(path).resolve().relative_to(Path(root).resolve())
        return True
    except ValueError:
        return False


def recheck_desktop_load(key, load, csvs, log):
    """Re-run the bench app's own desktop-load checker on a closed log; see the module docstring.

    Returns the desktopLoad record for IMPORT.json, or raises ValueError. Only a step whose run-time
    check was left unchecked by refused longer rows, with nothing flagged, is eligible."""
    if not load.get("refusedLongerRows") or load.get("flagged"):
        raise ValueError(f"{key}: the desktop-load check says {load.get('status')!r}, not 'quiet', for a "
                         f"reason the closed-log re-check does not cover: {load.get('reason')!r}")
    # Per window, not per step (GPT Job 121, P3): every window left unchecked at run time must have
    # been left unchecked for the one reason refused longer rows produce, no samples read. A window
    # with any other cause, such as an invalid benchmark window, is not something closing the log
    # fixes, so the step is not eligible even if its source has been corrected since.
    recorded_windows = load.get("windows") or []
    other = sorted({w.get("reason") for w in recorded_windows
                    if w.get("status") != "quiet" and w.get("reason") != NO_SAMPLES_REASON}, key=str)
    if not recorded_windows or other:
        raise ValueError(f"{key}: the run-time check left windows unchecked for a reason the closed-log "
                         f"re-check does not cover: {other or ['no per-window record']}")
    spec = importlib.util.spec_from_file_location("headroom_bench_desktop_load", DESKTOP_CHECKER)
    checker = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(checker)
    again = checker.check_step([str(c) for c in csvs], str(log), load["utcOffset"])
    if (again.get("status") != "quiet" or again.get("flagged") or again.get("unchecked")
            or again.get("refusedLongerRows") or again.get("checked") != len(again.get("windows") or [])):
        raise ValueError(f"{key}: re-checked on the closed log, the desktop-load check says "
                         f"{again.get('status')!r} ({again.get('checked')} checked, {again.get('flagged')} "
                         f"flagged, {again.get('unchecked')} unchecked): {again.get('reason', '')}".rstrip(": "))
    # The same windows, in the same order, and every window the run already read reads identically
    # when the closed log is read the way the run read it: only rows no wider than the opening header.
    # ⛔ Until 2026-11-04 evening this compared the run's read with the FULL closed log, on the premise
    # that "closing a log only appends rows". False for a window that straddles the append: the run
    # read its opening-width rows only, the closed log adds its longer rows, and the sample count
    # differs with nothing changed. The RTX 3070 PC's session found it on the 915 MHz window of
    # rtx3070-20261103 (16 samples at run time, 32 closed, median 6.4 fps both), with the raw log's
    # SHA-256 matching IMPORT.json. Comparing like with like still catches a changed source.
    def window_id(w):
        return PureWindowsPath(str(w.get("sweep"))).name, str(w.get("targetMhz"))
    fields = ("fpsMedian", "busMedian", "fpsSamples", "busSamples")
    if [window_id(w) for w in recorded_windows] != [window_id(w) for w in again["windows"]]:
        raise ValueError(f"{key}: the re-check read different benchmark windows from the run-time check")
    as_read = opening_width_read(checker, csvs, log, load["utcOffset"])
    if [window_id(w) for w in recorded_windows] != [window_id(w) for w in as_read["windows"]]:
        raise ValueError(f"{key}: the opening-width replay read different benchmark windows")
    moved = [window_id(w) for w, a in zip(recorded_windows, as_read["windows"])
             if w.get("status") == "quiet" and any(w.get(f) != a.get(f) for f in fields)]
    if moved:
        raise ValueError(f"{key}: windows the run-time check read read differently on the closed log, so "
                         f"the sources changed between the checks: {moved}")
    # Both sources are fingerprinted, and the effective thresholds recorded, because the wrapper
    # takes its limits and parsing from the helper (GPT Job 121, P3).
    helper = Path(checker.SCREEN_PATH)
    return {"status": "quiet", "flagged": 0, "unchecked": 0,
            "recheckedOnClosedLog": {
                "recordedAtRun": {k: load.get(k) for k in ("status", "checked", "flagged", "unchecked",
                                                           "refusedLongerRows", "reason")},
                "recheck": {k: again.get(k) for k in ("status", "checked", "flagged", "unchecked",
                                                      "appendedColumns")},
                "recheckWindows": [{"sweep": window_id(a)[0], "targetMhz": window_id(a)[1],
                                    **{f: a.get(f) for f in fields}} for a in again["windows"]],
                "checker": DESKTOP_CHECKER.relative_to(REPO).as_posix(),
                "checkerSha256": sha256(DESKTOP_CHECKER),
                "helper": helper.relative_to(REPO).as_posix(),
                "helperSha256": sha256(helper),
                "thresholds": {name: getattr(checker.SCREEN, name)
                               for name in ("FPS_COLUMN", "FPS_LIMIT", "BUS_COLUMN", "BUS_LIMIT")}}}


def opening_width_read(checker, csvs, log, utc_offset):
    """Run the checker on a temporary copy of the log holding only the lines no wider than its opening
    header, which is what the run-time check could read before the closing header existed. Lines are
    copied byte for byte, never re-serialised; the copy is deleted afterwards."""
    raw = Path(log).read_bytes()
    lines = raw.splitlines(keepends=True)
    if not lines:
        raise ValueError(f"{log}: the HWiNFO log is empty")
    width = len(next(csv.reader([lines[0].decode("latin-1")])))
    kept = [line for line in lines
            if len(next(csv.reader([line.decode("latin-1")]), [])) <= width]
    with tempfile.TemporaryDirectory() as temporary:
        copy = Path(temporary) / Path(log).name
        copy.write_bytes(b"".join(kept))
        return checker.check_step([str(c) for c in csvs], str(copy), utc_offset)


def benchmark_windows(accepted):
    """Refuse an import whose benchmark windows are missing, inverted or overlapping, across ALL
    accepted CSVs (GPT Job 121, P2): a later step's windows sharing time with an earlier step's would
    let one step's log samples count for the other."""
    windows = []
    for item in accepted:
        for csv_path in item["csvs"]:
            with Path(csv_path).open(encoding="utf-8-sig", newline="") as handle:
                for row in csv.DictReader(handle):
                    try:
                        start, end = float(row["window_start_unix"]), float(row["window_end_unix"])
                    except (KeyError, TypeError, ValueError):
                        raise ValueError(f"{item['key']}: {Path(csv_path).name} has a point with no benchmark "
                                         f"window") from None
                    if not (math.isfinite(start) and math.isfinite(end)) or end < start:
                        raise ValueError(f"{item['key']}: {Path(csv_path).name} has an invalid benchmark window")
                    windows.append((start, end, item["key"], Path(csv_path).name, row.get("target_frequency_mhz")))
    windows.sort()
    for before, after in zip(windows, windows[1:]):
        if after[0] < before[1]:
            raise ValueError(f"benchmark windows overlap: {before[2]} {before[3]} at {before[4]} MHz and "
                             f"{after[2]} {after[3]} at {after[4]} MHz")
    return len(windows)


def plan_import(session_path, plan_path, results_root=None, recheck_closed_log=False):
    """Read the session and decide what to import. Raises ValueError on anything not importable."""
    session_path, plan_path = Path(session_path), Path(plan_path)
    session = load_json(session_path)
    results = find_results_root(session_path, results_root)
    problems = []
    if session.get("dryRun"):
        problems.append("the session is a dry run")
    if session.get("status") != "PASS":
        problems.append(f"the session finished {session.get('status')!r}, not 'PASS'")
    if not session.get("gpuUuid"):
        problems.append("the session recorded no GPU UUID")
    if not session.get("gpuName"):
        problems.append("the session recorded no GPU name")
    recorded_hash = str(session.get("planHash", "")).upper()
    if not recorded_hash or sha256(plan_path) != recorded_hash:
        problems.append("the plan file's SHA-256 is not the one the session recorded")
    final = session.get("finalState") or {}
    if not (final.get("clocks") or {}).get("verified"):
        problems.append("the session's final clock reset was not verified")
    if not (final.get("logging") or {}).get("stoppedVerified"):
        problems.append("the session's HWiNFO logging was not verified stopped")
    if problems:
        raise ValueError("; ".join(problems))

    attempts = {}
    for step in session.get("steps") or []:
        attempts.setdefault(step["key"], []).append(step)
    accepted, rejected = [], []
    for key, tries in attempts.items():
        for number, step in enumerate(tries[:-1], 1):
            rejected.append({"key": key, "attempt": number, "type": step.get("type"),
                             "verdict": step.get("verdict"), "start": step.get("start"),
                             "error": step.get("error"),
                             "desktopLoad": (step.get("desktopLoad") or {}).get("status")})
        last = tries[-1]
        if last.get("type") not in MEASURED:
            continue
        load = last.get("desktopLoad") or {}
        if last.get("verdict") != "PASS":
            raise ValueError(f"{key}: the accepted attempt's verdict is {last.get('verdict')!r}")
        recheck = load.get("status") == "unchecked" and recheck_closed_log
        if load.get("status") != "quiet" and not recheck:
            hint = (" (a step left unchecked by refused longer rows can be re-checked on the closed log "
                    "with --recheck-closed-log)" if load.get("status") == "unchecked"
                    and load.get("refusedLongerRows") and not load.get("flagged") else "")
            raise ValueError(f"{key}: the desktop-load check says {load.get('status')!r}, not 'quiet'{hint}")
        if not load.get("log") or not load.get("utcOffset"):
            raise ValueError(f"{key}: no HWiNFO log or UTC offset recorded with the step")
        witness = last.get("witness") or {}
        folder = witness.get("directory") if last["type"] == "suite" else witness.get("output")
        if not folder:
            raise ValueError(f"{key}: the step recorded no output folder")
        # Kept relative to results, never flattened to a basename: two logs called same.csv in
        # different folders are two logs (GPT Job 89, I1).
        folder_relative = Path(*kit_relative(folder))
        log_relative = Path(*kit_relative(load["log"]))
        source = results / folder_relative
        log = results / log_relative
        if not (inside(results, source) and inside(results, log)):
            raise ValueError(f"{key}: a recorded path leaves the results folder")
        if not source.is_dir():
            raise ValueError(f"{key}: output folder missing: {source}")
        if not log.is_file():
            raise ValueError(f"{key}: HWiNFO log missing: {log}")
        csvs = sorted(source.glob("*_sweep.csv"))
        checked = {PureWindowsPath(w["sweep"]).name for w in load.get("windows") or []}
        if not csvs or {c.name for c in csvs} != checked:
            raise ValueError(f"{key}: the sweep CSVs in {source.name} are not the ones the "
                             f"desktop-load check read")
        desktop = (recheck_desktop_load(key, load, csvs, log) if recheck
                   else {k: load.get(k) for k in ("status", "flagged", "unchecked")})
        accepted.append({"key": key, "type": last["type"], "start": last.get("start"),
                         "end": last.get("end"), "folder": source, "folderRelative": folder_relative,
                         "log": log, "logRelative": log_relative,
                         "utcOffset": load["utcOffset"], "csvs": csvs,
                         "desktopLoad": desktop})
    if not accepted:
        raise ValueError("the session has no accepted sweep or suite step")
    folders = [a["folderRelative"].as_posix().casefold() for a in accepted]
    if len(set(folders)) != len(folders):
        raise ValueError("two accepted steps write the same output folder")
    benchmark_windows(accepted)
    return session, accepted, rejected


def do_import(session_path, plan_path, dest, write=False, out=print, raw_root=REPO / "data" / "HWiNFO-Data",
              results_root=None, recheck_closed_log=False):
    session_path, plan_path, dest = Path(session_path), Path(plan_path), Path(dest)
    session, accepted, rejected = plan_import(session_path, plan_path, results_root, recheck_closed_log)
    raw = Path(raw_root) / dest.name
    out(f"Session {session_path.name}: {session.get('gpuName')} ({session.get('gpuUuid')}), "
        f"driver {session.get('driver')}, status {session.get('status')}.")
    for item in accepted:
        rechecked = item["desktopLoad"].get("recheckedOnClosedLog")
        how = ("desktop load quiet" if not rechecked else
               f"desktop load UNCHECKED at run time ({rechecked['recordedAtRun']['checked']} of "
               f"{rechecked['recheck']['checked']} windows read), quiet when re-checked on the closed log; "
               f"appended columns {rechecked['recheck'].get('appendedColumns')}")
        out(f"  accept {item['key']}: {item['folderRelative'].as_posix()} ({len(item['csvs'])} CSV), "
            f"log {item['logRelative'].as_posix()}, UTC offset {item['utcOffset']}, {how}")
    for item in rejected:
        out(f"  reject {item['key']} attempt {item['attempt']}: {item['verdict']} (kept out, listed)")
    if not write:
        out(f"Dry run: nothing written. Add --write to import into {dest}.")
        return None
    # Built in staging folders and renamed into place only once every join has succeeded, so a
    # failed import leaves nothing that blocks a retry (GPT Job 89). The staging folders hold only
    # copies this run made, so removing them on failure deletes no original.
    stage_dest = dest.with_name(dest.name + ".importing")
    stage_raw = raw.with_name(raw.name + ".importing")
    for path in (dest, raw, stage_dest, stage_raw):
        if path.exists():
            raise ValueError(f"refusing to write over an existing folder: {path}")
    created = []
    try:
        # Created inside the cleanup, so a failure making the second folder still removes the first
        # (GPT Job 93, R3). Only folders this call created are ever removed.
        for folder in (stage_dest, stage_raw):
            folder.mkdir(parents=True)
            created.append(folder)
        manifest = {"schema": SCHEMA, "tool": "analysis/import_bench_session.py",
                    "session": {"file": session_path.name, "sha256": sha256(session_path),
                                "plan": plan_path.name, "planSha256": sha256(plan_path),
                                "status": session.get("status"), "gpuName": session.get("gpuName"),
                                "gpuUuid": session.get("gpuUuid"), "driver": session.get("driver"),
                                "start": session.get("start"), "end": session.get("end")},
                    "accepted": [], "rejected": rejected}
        shutil.copy2(session_path, stage_dest / session_path.name)
        shutil.copy2(plan_path, stage_dest / plan_path.name)
        for item in accepted:
            target = stage_dest / item["folderRelative"]
            shutil.copytree(item["folder"], target)
            log_copy = stage_raw / item["logRelative"]
            log_copy.parent.mkdir(parents=True, exist_ok=True)
            if not log_copy.exists():
                shutil.copy2(item["log"], log_copy)
            elif sha256(log_copy) != sha256(item["log"]):
                raise ValueError(f"{item['key']}: two different logs map to {item['logRelative'].as_posix()}")
            joins = []
            for csv_path in item["csvs"]:
                copied = target / csv_path.name
                run = subprocess.run([sys.executable, str(JOIN), str(copied), str(log_copy), "--join-by", "time",
                                      f"--hwinfo-utc-offset={item['utcOffset']}"],
                                     capture_output=True, text=True)
                if run.returncode != 0:
                    raise ValueError(f"{item['key']}: the voltage join failed for {csv_path.name}: "
                                     f"{(run.stdout + run.stderr).strip()[-400:]}")
                voltage = copied.with_name(copied.stem + "_voltage.csv")
                joins.append({"csv": copied.relative_to(stage_dest).as_posix(),
                              "voltage": voltage.relative_to(stage_dest).as_posix(),
                              "voltageSha256": sha256(voltage)})
            files = sorted(p for p in target.rglob("*") if p.is_file())
            manifest["accepted"].append({
                "key": item["key"], "type": item["type"], "start": item["start"], "end": item["end"],
                "desktopLoad": item["desktopLoad"], "utcOffset": item["utcOffset"],
                "log": {"name": item["logRelative"].as_posix(), "sha256": sha256(log_copy)},
                "joins": joins,
                "files": {p.relative_to(stage_dest).as_posix(): sha256(p) for p in files}})
        (stage_dest / "IMPORT.json").write_text(json.dumps(manifest, indent=1) + "\n", encoding="utf-8")
    except BaseException:
        for folder in created:
            shutil.rmtree(folder, ignore_errors=True)
        raise
    stage_raw.rename(raw)
    stage_dest.rename(dest)
    out(f"Imported into {dest}; raw HWiNFO logs in {raw} (gitignored). Write the README, then score.")
    return manifest


def verify_import(directory, csv_paths, gpu_names=None):
    """Check the scored files against IMPORT.json. Returns a summary; raises ValueError otherwise.

    Every file is hash-checked BEFORE any of it is parsed (GPT Job 89, I3), and the GPU name is then
    read from the verified metadata, so a caller never has to read an unverified file to call this."""
    directory = Path(directory)
    csv_paths = [Path(p) for p in csv_paths]
    path = directory / "IMPORT.json"
    if not path.is_file():
        raise ValueError("no IMPORT.json: import with analysis/import_bench_session.py, which keeps "
                         "only the bench session's accepted, quiet attempts")
    manifest = load_json(path)
    session = manifest.get("session") or {}
    if manifest.get("schema") != SCHEMA:
        raise ValueError(f"IMPORT.json schema {manifest.get('schema')!r} is not {SCHEMA}")
    if session.get("status") != "PASS" or not session.get("gpuUuid"):
        raise ValueError("IMPORT.json does not describe a PASS session on a recorded GPU UUID")
    conventions = {}

    def verified(target, expected):
        form = text_hash_convention(target, expected)
        if form is not None:
            conventions[form] = conventions.get(form, 0) + 1
        return form is not None

    copied = directory / str(session.get("file"))
    if not verified(copied, session.get("sha256")):
        raise ValueError("the bench session file beside IMPORT.json is missing or changed")
    # The copied plan is part of the archive too (GPT Job 89, I4).
    copied_plan = directory / str(session.get("plan"))
    if not session.get("plan") or not verified(copied_plan, session.get("planSha256")):
        raise ValueError("the bench plan file beside IMPORT.json is missing or changed")
    owners = {}
    for step in manifest.get("accepted") or []:
        if (step.get("desktopLoad") or {}).get("status") != "quiet":
            raise ValueError(f"{step.get('key')}: not quiet in IMPORT.json")
        for name in step.get("files") or {}:
            owners[name] = step
    metadata_paths = []
    for csv_path in csv_paths:
        relative = csv_path.resolve().relative_to(directory.resolve()).as_posix()
        if relative not in owners:
            raise ValueError(f"{relative} is not an accepted file in IMPORT.json")
        step = owners[relative]
        voltage = relative[:-4] + "_voltage.csv"
        if [j["voltage"] for j in step.get("joins") or [] if j["csv"] == relative] != [voltage]:
            raise ValueError(f"{relative}: its voltage join is not recorded in IMPORT.json")
        for companion in (relative, relative[:-4] + ".json", voltage):
            expected = (step.get("files") or {}).get(companion)
            target = directory / companion
            if expected is None or not verified(target, expected):
                raise ValueError(f"{companion} is missing or differs from IMPORT.json")
        metadata_paths.append(directory / (relative[:-4] + ".json"))
    # Only now, with every byte verified, is anything parsed.
    recorded = load_json(copied)
    for field in ("status", "gpuUuid", "gpuName"):
        if recorded.get(field) != session.get(field):
            raise ValueError(f"IMPORT.json's {field} is not the copied bench session's")
    if str(recorded.get("planHash", "")).upper() != str(session.get("planSha256", "")).upper():
        raise ValueError("the copied plan is not the plan the bench session recorded")
    names = {load_json(p).get("gpu_name", "") for p in metadata_paths}
    if names != {session.get("gpuName")} or (gpu_names is not None and set(gpu_names) != names):
        raise ValueError(f"sweep metadata names {sorted(names)}, the bench session {session.get('gpuName')!r}")
    return {"uuid": session["gpuUuid"], "session": session.get("file"),
            "accepted": len(manifest.get("accepted") or []), "rejected": len(manifest.get("rejected") or []),
            "lineEndings": dict(sorted(conventions.items()))}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--session", type=Path, required=True)
    parser.add_argument("--plan", type=Path, required=True)
    parser.add_argument("--dest", type=Path, required=True)
    parser.add_argument("--results-root", type=Path, default=None,
                        help="the kit's results folder, when the session file is not inside one")
    parser.add_argument("--write", action="store_true")
    parser.add_argument("--recheck-closed-log", action="store_true",
                        help="re-check a step left unchecked by refused longer rows on its closed HWiNFO log "
                             "(see the module docstring); the run-time verdict is kept in IMPORT.json")
    args = parser.parse_args(argv)
    try:
        do_import(args.session, args.plan, args.dest, args.write, results_root=args.results_root,
                  recheck_closed_log=args.recheck_closed_log)
    except (ValueError, OSError, KeyError, json.JSONDecodeError) as exc:
        print(f"Not imported: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
