"""Checks for import_bench_session.py (GPT Job 88, R4); synthetic kit folders only, no GPU.

The importer was also run on the real 2026-10-11 bench-app live session from the USB kit (into a
scratch folder, not data/): both measured steps accepted, each joined to its own log at -07:00,
manifest verified. That session is not committed, so it cannot be a fixture here.
"""

import copy
import importlib.util
import csv
import hashlib
import json
import tempfile
from datetime import datetime, timedelta, timezone
from pathlib import Path

from import_bench_session import DESKTOP_CHECKER, do_import, plan_import, verify_import
from recheck_archived_import import main as recheck_archived


def check(condition, message):
    if not condition:
        print(f"[FAIL] {message}")
        raise AssertionError(message)
    print(f"[PASS] {message}")


# A deliberately foreign offset: if the importer fell back to this computer's zone, the HWiNFO
# rows would land hours away from the benchmark windows and the join would find nothing.
OFFSET = "+05:30"
ZONE = timezone(timedelta(hours=5, minutes=30))
START = datetime(2026, 10, 13, 9, 0, tzinfo=timezone.utc).timestamp()


def write_sweep(folder, label, gpu="NVIDIA GeForce RTX 4060"):
    folder.mkdir(parents=True)
    csv_path = folder / f"20261013-090000_{label}_sweep.csv"
    with csv_path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(["target_frequency_mhz", "achieved_frequency_avg", "bench_throughput",
                         "power_avg_w", "window_start_unix", "window_end_unix"])
        writer.writerow([1500, 1500, 3e11, 100, START, START + 5])
        writer.writerow([1600, 1600, 3.1e11, 105, START + 10, START + 15])
    csv_path.with_suffix(".json").write_text(json.dumps({"gpu_name": gpu}), encoding="utf-8")
    return csv_path


def write_log(path):
    with path.open("w", newline="", encoding="latin-1") as handle:
        writer = csv.writer(handle)
        writer.writerow(["Date", "Time", "GPU Clock [MHz]", "GPU Core Voltage [V]",
                         "GPU Crossbar Clock [MHz]", "GPU Power [W]"])
        for seconds, mhz, volts in ((1, 1500, 0.72), (2, 1500, 0.72), (11, 1600, 0.73), (12, 1600, 0.73)):
            local = datetime.fromtimestamp(START + seconds, ZONE)
            writer.writerow([local.strftime("%d.%m.%Y"), local.strftime("%H:%M:%S.%f")[:-3], mhz, volts, 1300, 100])


def kit(root):
    """A results folder like the USB kit's: one sweep step that failed, then its accepted retry."""
    results = root / "F" / "headroom-kit" / "results"
    results.mkdir(parents=True)
    recorded = "F:\\headroom-kit\\results\\"
    sweep = write_sweep(results / "run-newcard-dense-asc", "newcard-dense-asc")
    write_log(results / "hwinfo-asc.csv")
    plan = results / "bench-plan-x.json"
    plan.write_text('{"runs": []}', encoding="utf-8")
    load = {"status": "quiet", "flagged": 0, "unchecked": 0, "log": recorded + "hwinfo-asc.csv",
            "utcOffset": OFFSET, "windows": [{"sweep": recorded + "run-newcard-dense-asc\\" + sweep.name}]}
    session = {"schemaVersion": 1, "planHash": hashlib.sha256(plan.read_bytes()).hexdigest().upper(),
               "status": "PASS", "dryRun": False, "gpuName": "NVIDIA GeForce RTX 4060", "gpuUuid": "GPU-abc",
               "driver": "999.99",
               "finalState": {"clocks": {"verified": True}, "logging": {"stoppedVerified": True}},
               "steps": [
                   {"key": "dense-asc/log-start", "type": "hwinfo-start", "verdict": "PASS", "witness": {}},
                   {"key": "dense-asc/sweep", "type": "sweep", "verdict": "FAIL", "error": "driver reset",
                    "witness": None, "desktopLoad": None},
                   {"key": "dense-asc/sweep", "type": "sweep", "verdict": "PASS", "start": "s", "end": "e",
                    "witness": {"output": recorded + "run-newcard-dense-asc"}, "desktopLoad": load}]}
    return results, session, plan


def add_second_step(results, session, log_folder="desc", log_name="hwinfo-asc.csv"):
    """A second accepted sweep whose log has the SAME basename in another folder (GPT Job 89, I1).

    Its sweep windows sit 60 s after the first's, so only its own log covers them."""
    recorded = "F:\\headroom-kit\\results\\"
    folder = results / "run-newcard-dense-des"
    folder.mkdir(parents=True)
    csv_path = folder / "20261013-090100_newcard-dense-des_sweep.csv"
    with csv_path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(["target_frequency_mhz", "achieved_frequency_avg", "bench_throughput",
                         "power_avg_w", "window_start_unix", "window_end_unix"])
        writer.writerow([1600, 1600, 3.1e11, 105, START + 60, START + 65])
        writer.writerow([1500, 1500, 3e11, 100, START + 70, START + 75])
    csv_path.with_suffix(".json").write_text(json.dumps({"gpu_name": "NVIDIA GeForce RTX 4060"}), encoding="utf-8")
    (results / log_folder).mkdir(exist_ok=True)
    with (results / log_folder / log_name).open("w", newline="", encoding="latin-1") as handle:
        writer = csv.writer(handle)
        writer.writerow(["Date", "Time", "GPU Clock [MHz]", "GPU Core Voltage [V]",
                         "GPU Crossbar Clock [MHz]", "GPU Power [W]"])
        for seconds, mhz, volts in ((61, 1600, 0.74), (62, 1600, 0.74), (71, 1500, 0.725), (72, 1500, 0.725)):
            local = datetime.fromtimestamp(START + seconds, ZONE)
            writer.writerow([local.strftime("%d.%m.%Y"), local.strftime("%H:%M:%S.%f")[:-3], mhz, volts, 1300, 100])
    load = {"status": "quiet", "flagged": 0, "unchecked": 0, "log": recorded + log_folder + "\\" + log_name,
            "utcOffset": OFFSET, "windows": [{"sweep": recorded + "run-newcard-dense-des\\" + csv_path.name}]}
    session["steps"].append({"key": "dense-desc/sweep", "type": "sweep", "verdict": "PASS",
                             "witness": {"output": recorded + "run-newcard-dense-des"}, "desktopLoad": load})


def write_growing_log(path, closing=True, late_fps=6.0, straddle=False):
    """A log like the RTX 3070's dense-asc one (2026-11-03): HWiNFO's trailing empty column, then a
    fan sensor appearing mid-log as one more column at the END of every later row, and, once logging
    stops, a closing header naming it. Only the second window's rows are longer."""
    names = ["Date", "Time", "GPU Clock [MHz]", "GPU Core Voltage [V]", "GPU Crossbar Clock [MHz]",
             "GPU Power [W]", "Framerate Presented (avg) [FPS]"]
    with path.open("w", newline="", encoding="latin-1") as handle:
        writer = csv.writer(handle)
        writer.writerow(names + [""])
        # straddle: the fan column appears at 3 s, INSIDE the first window, as it did at the RTX 3070's
        # 915 MHz point, so the run reads that window's opening-width rows only.
        early = ((1, 1500, 0.72, 6.0, None), (2, 1500, 0.72, 6.0, None)) + (
            ((3, 1500, 0.72, 6.0, 1190),) if straddle else ())
        for seconds, mhz, volts, fps, fan in early + ((11, 1600, 0.73, late_fps, 1200),
                                                      (12, 1600, 0.73, late_fps, 1210)):
            local = datetime.fromtimestamp(START + seconds, ZONE)
            row = [local.strftime("%d.%m.%Y"), local.strftime("%H:%M:%S.%f")[:-3], mhz, volts, 1300, 100, fps]
            writer.writerow(row + ([""] if fan is None else [fan, ""]))
        if closing:
            writer.writerow(names + ["GPU Right Fan [RPM]", ""])


def unchecked_by_growth(session, results, closing=True, late_fps=6.0, straddle=False, **recorded):
    """Record the step the way the bench app did: run its own checker on the log BEFORE the closing
    header exists, which leaves the late window unchecked with refused longer rows and nothing
    flagged, and keep that verdict, per-window record included (GPT Job 121's fixture method). Then
    write the log as it stands afterwards, closed unless closing=False."""
    log = results / "hwinfo-asc.csv"
    write_growing_log(log, False, late_fps, straddle)
    load = last(session)["desktopLoad"]
    spec = importlib.util.spec_from_file_location("fixture_desktop_load", DESKTOP_CHECKER)
    checker = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(checker)
    csvs = sorted((results / "run-newcard-dense-asc").glob("*_sweep.csv"))
    at_run = checker.check_step([str(c) for c in csvs], str(log), load["utcOffset"])
    load.update({k: v for k, v in at_run.items() if k != "log"})
    write_growing_log(log, closing, late_fps, straddle)
    load.update(recorded)


def recheck_refused(edit, expect):
    with tempfile.TemporaryDirectory() as temporary:
        results, session, plan = kit(Path(temporary))
        edit(session, results)
        try:
            plan_import(save(results, session), plan, recheck_closed_log=True)
        except ValueError as exc:
            return expect in str(exc)
        return False


def save(results, session):
    path = results / "bench-session-x.json"
    path.write_text(json.dumps(session), encoding="utf-8")
    return path


def refused(edit, expect):
    with tempfile.TemporaryDirectory() as temporary:
        results, session, plan = kit(Path(temporary))
        edit(session, results)
        try:
            plan_import(save(results, session), plan)
        except ValueError as exc:
            return expect in str(exc)
        return False


def last(session):
    return session["steps"][-1]


def main():
    with tempfile.TemporaryDirectory() as temporary:
        root = Path(temporary)
        results, session, plan = kit(root)
        session_path = save(results, session)
        _, accepted, rejected = plan_import(session_path, plan)
        check(len(accepted) == 1 and accepted[0]["key"] == "dense-asc/sweep",
              "the last attempt of a step is the accepted one")
        check([r["verdict"] for r in rejected] == ["FAIL"] and rejected[0]["error"] == "driver reset",
              "the earlier failed attempt is listed as rejected with its error")
        check(accepted[0]["folder"] == results / "run-newcard-dense-asc",
              "recorded F:\\ kit paths are found beside the session file, wherever the USB is mounted")
        lines = []
        check(do_import(session_path, plan, root / "dest", out=lines.append) is None and not (root / "dest").exists(),
              "without --write nothing is written")
        manifest = do_import(session_path, plan, root / "dest", write=True, out=lines.append, raw_root=root / "raw")
        dest = root / "dest"
        voltage = dest / "run-newcard-dense-asc" / "20261013-090000_newcard-dense-asc_sweep_voltage.csv"
        with voltage.open(encoding="utf-8") as handle:
            rows = list(csv.DictReader(handle))
        check([float(r["voltage"]) for r in rows] == [0.72, 0.73] and {r["hwinfoUtcOffsetMinutes"] for r in rows} == {"330"},
              "the join used the step's recorded +05:30 offset, not this computer's zone")
        check((root / "raw" / "dest" / "hwinfo-asc.csv").is_file() and not (dest / "hwinfo-asc.csv").exists(),
              "the raw HWiNFO log goes to the gitignored raw folder, not into the data folder")
        check(manifest["session"]["gpuUuid"] == "GPU-abc" and len(manifest["rejected"]) == 1
              and (dest / "bench-session-x.json").is_file() and (dest / "bench-plan-x.json").is_file(),
              "IMPORT.json records the UUID and the rejected attempt; session and plan are kept beside it")
        csv_path = dest / "run-newcard-dense-asc" / "20261013-090000_newcard-dense-asc_sweep.csv"
        summary = verify_import(dest, [csv_path], {"NVIDIA GeForce RTX 4060"})
        check({k: v for k, v in summary.items() if k != "lineEndings"}
              == {"uuid": "GPU-abc", "session": "bench-session-x.json", "accepted": 1, "rejected": 1}
              and set(summary["lineEndings"]) == {"as-copied"},
              "the imported folder verifies against its own manifest, every file as copied")
        # GPT Job 121, P2: a git checkout rewrites line endings. Convert every text file the manifest
        # covers to the OTHER convention and it must still verify, reporting which form matched.
        flipped = 0
        for item in dest.rglob("*"):
            if item.is_file() and item.name != "IMPORT.json" and item.suffix in (".json", ".csv"):
                raw = item.read_bytes()
                lf = raw.replace(b"\r\n", b"\n")
                item.write_bytes(lf.replace(b"\n", b"\r\n") if raw == lf else lf)
                flipped += item.read_bytes() != raw
        relined = verify_import(dest, [csv_path], {"NVIDIA GeForce RTX 4060"})
        check(flipped >= 2 and sum(n for f, n in relined["lineEndings"].items() if f != "as-copied") == flipped
              and sum(relined["lineEndings"].values()) == sum(summary["lineEndings"].values()),
              "Job 121 P2: with every multi-line file's line endings rewritten, the import still verifies and says which")
        bench = dest / "bench-session-x.json"
        bench.write_bytes(bench.read_bytes().replace(b"GPU-abc", b"GPU-abd"))
        try:
            verify_import(dest, [csv_path], {"NVIDIA GeForce RTX 4060"})
            content_caught = False
        except ValueError as exc:
            content_caught = "changed" in str(exc)
        check(content_caught, "Job 121 P2: a one-byte content change is still refused after the relaxation")
        bench.write_bytes(bench.read_bytes().replace(b"GPU-abd", b"GPU-abc"))
        try:
            do_import(session_path, plan, dest, write=True, out=lines.append, raw_root=root / "raw2")
            again = False
        except ValueError:
            again = True
        check(again, "an existing destination is never written into")
        (dest / "bench-session-x.json").write_text("{}", encoding="utf-8")
        try:
            verify_import(dest, [csv_path], {"NVIDIA GeForce RTX 4060"})
            tampered = False
        except ValueError as exc:
            tampered = "changed" in str(exc)
        check(tampered, "a changed copy of the bench session file is refused")

    # ------------------------------------------------ GPT Job 89's importer findings
    with tempfile.TemporaryDirectory() as temporary:
        root = Path(temporary)
        results, session, plan = kit(root)
        add_second_step(results, session)
        manifest = do_import(save(results, session), plan, root / "dest", write=True, out=lambda _: None,
                             raw_root=root / "raw")
        with (root / "dest" / "run-newcard-dense-des" / "20261013-090100_newcard-dense-des_sweep_voltage.csv").open(
                encoding="utf-8") as handle:
            des = [float(r["voltage"]) for r in csv.DictReader(handle)]
        check(des == [0.74, 0.725] and (root / "raw" / "dest" / "desc" / "hwinfo-asc.csv").is_file()
              and (root / "raw" / "dest" / "hwinfo-asc.csv").is_file()
              and [a["log"]["name"] for a in manifest["accepted"]] == ["hwinfo-asc.csv", "desc/hwinfo-asc.csv"],
              "I1: two logs with one basename in different folders stay two logs, each joined to its own sweep")
        (root / "dest" / "bench-plan-x.json").write_text("{}", encoding="utf-8")
        csv_path = root / "dest" / "run-newcard-dense-asc" / "20261013-090000_newcard-dense-asc_sweep.csv"
        try:
            verify_import(root / "dest", [csv_path])
            plan_changed = False
        except ValueError as exc:
            plan_changed = "plan" in str(exc)
        check(plan_changed, "I4: a copied plan changed after import is refused")

    with tempfile.TemporaryDirectory() as temporary:
        root = Path(temporary)
        results, session, plan = kit(root)
        nested = results / "sessions"
        nested.mkdir()
        session_path = nested / "bench-session-x.json"
        session_path.write_text(json.dumps(session), encoding="utf-8")
        _, accepted, _ = plan_import(session_path, plan)
        check(accepted[0]["folder"] == results / "run-newcard-dense-asc",
              "I2: a session file in a subfolder of results still finds its outputs under results")

    with tempfile.TemporaryDirectory() as temporary:
        root = Path(temporary)
        results, session, plan = kit(root)
        add_second_step(results, session, log_name="other.csv")
        (results / "desc" / "other.csv").write_text("Date,Time,GPU Clock [MHz],GPU Core Voltage [V]\n",
                                                   encoding="latin-1")
        try:
            do_import(save(results, session), plan, root / "dest", write=True, out=lambda _: None,
                      raw_root=root / "raw")
            failed = False
        except ValueError:
            failed = True
        left = [p.name for p in list(root.iterdir()) + list((root / "raw").iterdir() if (root / "raw").exists() else [])
                if p.name.startswith("dest")]
        check(failed and left == [], "a failed join leaves no destination, staging or raw folder behind")

    # GPT Job 93, R3: the second staging folder cannot be made (a file sits where its parent should be).
    # The first must not be left behind to block a retry.
    with tempfile.TemporaryDirectory() as temporary:
        root = Path(temporary)
        results, session, plan = kit(root)
        session_path = save(results, session)
        (root / "blocked").write_text("a file, not a folder", encoding="utf-8")
        try:
            do_import(session_path, plan, root / "dest", write=True, out=lambda _: None, raw_root=root / "blocked")
            raised = False
        except OSError:
            raised = True
        retried = do_import(session_path, plan, root / "dest", write=True, out=lambda _: None, raw_root=root / "raw")
        check(raised and not (root / "dest.importing").exists() and retried is not None,
              "a staging folder that cannot be made leaves nothing behind, and a retry succeeds")

    check(refused(lambda s, r: s.update(dryRun=True), "dry run"), "a dry-run session is refused")
    check(refused(lambda s, r: s.update(status="FAIL"), "not 'PASS'"), "a session that finished FAIL is refused")
    check(refused(lambda s, r: s.update(gpuUuid=""), "GPU UUID"), "a session with no GPU UUID is refused")
    check(refused(lambda s, r: s.update(planHash="00"), "SHA-256"), "a plan other than the session's is refused")
    check(refused(lambda s, r: s["finalState"]["clocks"].update(verified=False), "clock reset"),
          "a session whose clock reset was not verified is refused")
    check(refused(lambda s, r: last(s)["desktopLoad"].update(status="DESKTOP LOAD"), "not 'quiet'"),
          "an accepted step flagged for desktop load is refused")
    check(refused(lambda s, r: last(s)["desktopLoad"].update(status="unchecked"), "not 'quiet'"),
          "an accepted step whose desktop load was never checked is refused")
    check(refused(lambda s, r: last(s).update(verdict="DESKTOP LOAD"), "verdict"),
          "an accepted step whose verdict is not PASS is refused")
    check(refused(lambda s, r: last(s)["desktopLoad"].update(utcOffset=""), "UTC offset"),
          "a step with no recorded UTC offset is refused")
    check(refused(lambda s, r: (r / "run-newcard-dense-asc" / "20261013-090001_extra_sweep.csv").write_text("x"),
                  "not the ones"),
          "a sweep CSV the desktop-load check never read is refused")
    check(refused(lambda s, r: s["steps"].append(copy.deepcopy(s["steps"][1])), "verdict"),
          "a later failed retry replaces an earlier pass as the accepted attempt, and is refused")

    # ------------------------------------------------ the closed-log re-check (RTX 3070, 2026-11-03)
    check(refused(unchecked_by_growth, "--recheck-closed-log"),
          "without the flag, a step left unchecked by a sensor appearing mid-log is still refused, "
          "and the refusal names the flag")
    with tempfile.TemporaryDirectory() as temporary:
        root = Path(temporary)
        results, session, plan = kit(root)
        unchecked_by_growth(session, results)
        session_path = save(results, session)
        _, accepted, _ = plan_import(session_path, plan, recheck_closed_log=True)
        record = accepted[0]["desktopLoad"]
        rechecked = record.get("recheckedOnClosedLog") or {}
        check(record["status"] == "quiet" and rechecked.get("recordedAtRun", {}).get("status") == "unchecked"
              and rechecked["recordedAtRun"]["refusedLongerRows"] == 2
              and rechecked["recheck"]["checked"] == 2
              and rechecked["recheck"]["appendedColumns"] == ["GPU Right Fan [RPM]"]
              and len(rechecked["checkerSha256"]) == 64,
              "with the flag, the closed log re-checks quiet and the run-time 'unchecked' is kept beside it")
        lines = []
        manifest = do_import(session_path, plan, root / "dest", write=True, out=lines.append,
                             raw_root=root / "raw", recheck_closed_log=True)
        dest = root / "dest"
        csv_path = dest / "run-newcard-dense-asc" / "20261013-090000_newcard-dense-asc_sweep.csv"
        with csv_path.with_name(csv_path.stem + "_voltage.csv").open(encoding="utf-8") as handle:
            volts = [float(r["voltage"]) for r in csv.DictReader(handle)]
        check(volts == [0.72, 0.73] and verify_import(dest, [csv_path])["accepted"] == 1
              and manifest["accepted"][0]["desktopLoad"]["recheckedOnClosedLog"]["recordedAtRun"]["status"]
              == "unchecked" and any("UNCHECKED at run time" in line for line in lines),
              "a re-checked step imports, joins voltage across the longer rows, verifies, and says so in IMPORT.json "
              "and in its output")
    with tempfile.TemporaryDirectory() as temporary:
        results, session, plan = kit(Path(temporary))
        _, accepted, _ = plan_import(save(results, session), plan, recheck_closed_log=True)
        check("recheckedOnClosedLog" not in accepted[0]["desktopLoad"],
              "the flag changes nothing for a step the run already checked quiet")
    check(recheck_refused(lambda s, r: unchecked_by_growth(s, r, closing=False), "re-checked on the closed log"),
          "a log with no closing header still cannot prove its longer rows, so the re-check refuses")
    check(recheck_refused(lambda s, r: unchecked_by_growth(s, r, late_fps=60.0), "DESKTOP LOAD"),
          "a window the re-check finds loaded is refused")
    check(recheck_refused(lambda s, r: unchecked_by_growth(s, r, flagged=1), "does not cover"),
          "a step the run itself flagged is never re-checked")
    check(recheck_refused(lambda s, r: unchecked_by_growth(s, r, refusedLongerRows=0), "does not cover"),
          "a step left unchecked for any other reason is never re-checked")

    # ------------------------------------------------ GPT Job 121's importer findings (2026-11-04)
    def mixed_reason(session, results):
        unchecked_by_growth(session, results)
        window = last(session)["desktopLoad"]["windows"][0]
        window.update(status="unchecked", reason="No valid benchmark window.")
    check(recheck_refused(mixed_reason, "does not cover"),
          "Job 121 P3: one window unchecked for another cause makes the step ineligible, refused longer rows or not")

    def source_moved(session, results):
        unchecked_by_growth(session, results)
        last(session)["desktopLoad"]["windows"][0]["fpsSamples"] += 1
    check(recheck_refused(source_moved, "sources changed"),
          "Job 121 P3: a window the run read that reads differently on the closed log is refused")

    with tempfile.TemporaryDirectory() as temporary:
        root = Path(temporary)
        results, session, plan = kit(root)
        unchecked_by_growth(session, results, straddle=True)
        at_run = last(session)["desktopLoad"]["windows"][0]
        _, accepted, _ = plan_import(save(results, session), plan, recheck_closed_log=True)
        closed = accepted[0]["desktopLoad"]["recheckedOnClosedLog"]["recheckWindows"][0]
        check(at_run["status"] == "quiet" and at_run["fpsSamples"] == 2 and closed["fpsSamples"] == 3,
              "a window straddling the column append is read in part at run time and in full when closed, "
              "and is accepted: the comparison reads the closed log as the run did (3070 PC session, 11-04)")
    check(recheck_refused(lambda s, r: (unchecked_by_growth(s, r, straddle=True),
                                        last(s)["desktopLoad"]["windows"][0].update(fpsMedian=7.0)),
                          "sources changed"),
          "a straddling window whose opening-width rows read differently is still refused")

    def overlapping(session, results):
        add_second_step(results, session)
        des = results / "run-newcard-dense-des" / "20261013-090100_newcard-dense-des_sweep.csv"
        des.write_text(des.read_text(encoding="utf-8").replace(str(START + 60), str(START + 12)), encoding="utf-8")
    check(refused(overlapping, "overlap"),
          "Job 121 P2: two accepted steps whose benchmark windows share time are refused")
    check(refused(lambda s, r: (r / "run-newcard-dense-asc" / "20261013-090000_newcard-dense-asc_sweep.csv")
                  .write_text("target_frequency_mhz,window_start_unix,window_end_unix\n1500,,\n", encoding="utf-8"),
                  "no benchmark window"),
          "Job 121 P2: a point with no benchmark window is refused before anything is joined")

    with tempfile.TemporaryDirectory() as temporary:
        root = Path(temporary)
        results, session, plan = kit(root)
        unchecked_by_growth(session, results)
        _, accepted, _ = plan_import(save(results, session), plan, recheck_closed_log=True)
        rechecked = accepted[0]["desktopLoad"]["recheckedOnClosedLog"]
        helper = DESKTOP_CHECKER.parents[1] / "hwinfo-logging" / "check_desktop_load.py"
        check(rechecked["helper"] == "tools/hwinfo-logging/check_desktop_load.py"
              and rechecked["helperSha256"] == hashlib.sha256(helper.read_bytes()).hexdigest().upper()
              and rechecked["thresholds"]["FPS_LIMIT"] == 30.0 and rechecked["thresholds"]["BUS_LIMIT"] == 10.0
              and [w["fpsSamples"] for w in rechecked["recheckWindows"]] == [2, 2],
              "Job 121 P3: the re-check records the helper's hash, its thresholds and every window it read")
        do_import(save(results, session), plan, root / "dest", write=True, out=lambda _: None,
                  raw_root=root / "raw", recheck_closed_log=True)
        archived = lambda: recheck_archived([str(root / "dest"), "--raw-root", str(root / "raw")])
        check(archived() == 0, "recheck_archived_import accepts the archived import from its raw logs")
        raw_log = root / "raw" / "dest" / "hwinfo-asc.csv"
        raw_log.write_bytes(raw_log.read_bytes().replace(b"6.0", b"7.0"))
        check(archived() == 2, "recheck_archived_import refuses a raw log that is not the one IMPORT.json recorded")


if __name__ == "__main__":
    main()
