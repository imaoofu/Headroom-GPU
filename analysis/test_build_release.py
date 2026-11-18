"""Release selection and trust-boundary checks, using temporary synthetic repositories only.

Never invokes a collection runner or writes into the real data tree. Achieved clocks deliberately
differ from targets, sessions use a BOM, samples use CRLF, and excluded neighbours share a folder.
"""

import hashlib
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import tempfile
from unittest.mock import patch

REPO_ROOT = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location("release_builder", REPO_ROOT / "tools/release/build_release.py")
builder = importlib.util.module_from_spec(spec)
spec.loader.exec_module(builder)
passed = 0


def check(description, condition):
    global passed
    if not condition:
        print("  [FAIL] " + description)
        raise AssertionError(description)
    passed += 1
    print("  [PASS] " + description)


def write(repo, name, data):
    path = repo / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data if isinstance(data, bytes) else data.encode("utf-8"))
    return path


def session(repo, name, label="dataset-gemm"):
    stem = "data/frequency-sweeps/" + name + "_sweep"
    write(repo, stem + ".json", b"\xef\xbb\xbf" + json.dumps({
        "session_label": label, "gpu_name": "Synthetic GPU", "frequencies_measured": 3,
        "workload_command": r"python C:\Users\Alice\bench.py", "username": "operator42",
    }).encode("utf-8"))
    write(repo, stem + ".csv", b"target_frequency_mhz,achieved_frequency_avg,bench_throughput,power_avg_w,bench_ok,bench_throughput_unit\r\n1545,1537,100,10,True,GB/s\r\n2010,2002,120,20,True,GB/s\r\n2350,2340,130,30,True,GB/s\r\n")
    return repo / (stem + ".json")


def snapshot(repo):
    return {p.relative_to(repo).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in repo.rglob("*") if p.is_file() and ".git" not in p.parts}


def refuses(description, action):
    try:
        action()
    except (ValueError, OSError):
        check(description, True)
    else:
        check(description, False)


with tempfile.TemporaryDirectory(prefix="headroom-release-test-") as temporary:
    base = Path(temporary)
    repo = base / "source"
    repo.mkdir()
    write(repo, builder.LABEL_POLICY, builder.json_bytes({"gpu_uuids": {}, "pc_names": {}}))
    for relative in builder.ROOT_FILES:
        write(repo, relative, "Raymond owns this test fixture.\n")
    census_path = write(repo, "analysis/build_data_manifest.py", (REPO_ROOT / "analysis/build_data_manifest.py").read_bytes())
    # Ensure the canonical classification source itself is distributed, without editing its rules.
    write(repo, "analysis/analyze_sweep.py", (REPO_ROOT / "analysis/analyze_sweep.py").read_bytes())
    write(repo, "data/frequency-sweeps/README.md", "Synthetic sweep root.\n")
    write(repo, "data/frequency-sweeps/mixed/README.md", "Dataset and kit verification share this folder.\n")
    good = session(repo, "mixed/good")
    kittest = session(repo, "mixed/kit", "5060ti-kittest-stock-gemm-stock")
    excluded = session(repo, "mixed/no", "kitverify-idle")
    verification = session(repo, "verify/early", "verify-3pt")
    nested = session(repo, "mixed/nested/suite")
    write(repo, "data/frequency-sweeps/verify/README.md", "Verification only.\n")
    write(repo, "data/frequency-sweeps/mixed/good_sweep_voltage.csv", "voltage_v\r\n0.720\r\n")
    write(repo, "data/frequency-sweeps/mixed/no_sweep_voltage.csv", "Do not copy.\n")
    write(repo, "data/frequency-sweeps/mixed/orphan_sweep.csv", "No session exists.\n")
    write(repo, "data/frequency-sweeps/mixed/machine-info.txt", "hostname: DESKTOP-" + "PRIVATE\n")
    write(repo, "data/frequency-sweeps/mixed/runner-console.log", "username: operator42\n")
    write(repo, "data/frequency-sweeps/excluded-only/x.txt", "Excluded support folder without README.\n")
    raw_path = write(repo, "data/HWiNFO-Data/raw.CSV", "GPU Crossbar Clock,username\n1342,operator42\n")
    third_party = write(repo, "data/raw/upstream.csv", "Uncleared third-party data.\n")
    write(repo, "data/afterburner-profiles/numeric.json", '{"clock": 1530}')
    write(repo, "data/afterburner-profiles/VEN_10DE&DEV_1234.cfg", "Do not redistribute.\n")
    write(repo, "tools/frequency-sweep/helper.ps1", "# collection helper, never executed\n")
    write(repo, "tools/frequency-sweep/fixtures/example.json", "fixture excluded\n")
    write(repo, "tools/collection-kit/private.ini", "username=operator42\n")
    write(repo, "tools/collection-kit/HWiNFO64.INI", "SensorInterval=500\n")
    write(repo, ".obsidian/app.json", "private UI\n")
    write(repo, ".gitignore", "data/HWiNFO-Data/*\ndata/raw/*.csv\ntools/collection-kit/private.ini\n")
    for args in (["init", "-q"], ["add", "."],
                 ["-c", "user.name=Fixture", "-c", "user.email=fixture@example.test", "commit", "-qm", "fixture"]):
        subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True)
    before = snapshot(repo)
    # Inventory already happened in the fixture setup; suppress only import cache writes.
    old_bytecode = sys.dont_write_bytecode
    sys.dont_write_bytecode = True
    try:
        out = base / "release"
        report = builder.build_release(out, repo, identifiers=("Alice", "Raymond"))
        check("all and only census dataset-grade sessions are selected, including kittest", report["release_sweeps"] == 3)
        check("the excluded and verification neighbours remain in the source census", report["source_counts"] == {"dataset-grade": 3, "excluded": 1, "verification": 1})
        check("excluded session and its voltage extract are not copied", not (out / excluded.relative_to(repo)).exists() and not (out / "data/frequency-sweeps/mixed/no_sweep_voltage.csv").exists())
        check("verification measurements are not counted or copied", not (out / verification.relative_to(repo)).exists())
        check("source and release censuses have distinct row counts", len(json.loads((out / "manifest/SOURCE-CENSUS.json").read_text())) == 5 and len(json.loads((out / "data/MANIFEST.json").read_text())) == 3)
        check("session BOM and CRLF samples are preserved exactly", (out / good.relative_to(repo)).read_bytes() == good.read_bytes() and (out / good.with_suffix(".csv").relative_to(repo)).read_bytes() == good.with_suffix(".csv").read_bytes())
        check("the rule source is copied unchanged", (out / census_path.relative_to(repo)).read_bytes() == census_path.read_bytes())
        check("matching distilled voltage telemetry is included", (out / "data/frequency-sweeps/mixed/good_sweep_voltage.csv").exists())
        check("nested missing READMEs and excluded-only missing READMEs are reported", set(report["missing_readmes"]) == {"data/frequency-sweeps/mixed/nested", "data/frequency-sweeps/excluded-only"})
        check("ancestor READMEs are present", (out / "data/frequency-sweeps/README.md").exists() and (out / "data/frequency-sweeps/mixed/README.md").exists())
        omissions = {x["path"]: x["reason"] for x in report["omitted_files"]}
        check("census-excluded files carry their named rule", omissions[excluded.relative_to(repo).as_posix()] == "census-kit-verification")
        check("orphan samples are reported rather than silently selected", "data/frequency-sweeps/mixed/orphan_sweep.csv" in omissions and any("NO SESSION" in x for x in report["structural_problems"]))
        check("raw HWiNFO and third-party inputs are omitted and inventoried", not (out / raw_path.relative_to(repo)).exists() and not (out / third_party.relative_to(repo)).exists() and raw_path.relative_to(repo).as_posix() in report["gitignored_inputs"])
        check("ignored collection configuration is never distributed", not (out / "tools/collection-kit/private.ini").exists())
        check("ordinary HWiNFO configuration required by the kit is copied", (out / "tools/collection-kit/HWiNFO64.INI").is_file())
        check("raw profiles, transcripts and machine-info are excluded", not (out / "data/afterburner-profiles/VEN_10DE&DEV_1234.cfg").exists() and not (out / "data/frequency-sweeps/mixed/machine-info.txt").exists() and not (out / "data/frequency-sweeps/mixed/runner-console.log").exists())
        check("numeric curve JSON is retained for the predictor", (out / "data/afterburner-profiles/numeric.json").exists())
        check("source history and Obsidian state are not copied", not (out / ".git").exists() and not (out / ".obsidian").exists())
        check("MIT/data licenses, citation and checksum convention are present", all((out / x).exists() for x in ("LICENSE", "LICENSE-DATA", "CITATION.cff", "CHECKSUMS.md")))
        check("citation does not invent a DOI or source-as-release URL", "doi:" not in (out / "CITATION.cff").read_text() and "repository-code:" not in (out / "CITATION.cff").read_text())
        kinds = {x["kind"] for x in report["identifier_findings"]}
        check("known names, user paths and explicit account fields are flagged", {"windows-path", "account-or-host-field", "known-identifier-1"} <= kinds)
        check("identifier report gives locations without sensitive matches or token hashes", all("match" not in x and "match_sha256" not in x for x in report["identifier_findings"]))
        check("generated README/citation and the report are scanned too", {"README.md", "CITATION.cff", "RELEASE-REPORT.json"} <= set(report["identifier_scanned_files"]) and {"CITATION.cff", "RELEASE-REPORT.json"} <= {x["path"] for x in report["identifier_findings"]})
        check("source bytes and file inventory are unchanged after assembly", snapshot(repo) == before)
        expected = {p.relative_to(out).as_posix() for p in out.rglob("*") if p.is_file() and p.name != "SHA256SUMS"}
        hashed = {}
        for line in (out / "SHA256SUMS").read_text().splitlines():
            digest, relative = line.split("  ", 1)
            hashed[relative] = digest
        check("checksums cover the report and every payload file exactly once", set(hashed) == expected and len(hashed) == len(expected))
        check("every published checksum hashes the distributed bytes", all(hashlib.sha256((out / name).read_bytes()).hexdigest() == digest for name, digest in hashed.items()))
        check("the source-independent verifier checks the complete artifact", builder.verify_release(out) == {"files": len(expected), "sweeps": 3})
        # Rehash an altered CSV to test semantic census agreement, independently of byte integrity.
        original_manifest_csv = (out / "data/MANIFEST.csv").read_bytes()
        (out / "data/MANIFEST.csv").write_bytes(original_manifest_csv.replace(b"Synthetic GPU", b"Changed GPU"))
        original_sums = (out / "SHA256SUMS").read_bytes()
        altered_digest = hashlib.sha256((out / "data/MANIFEST.csv").read_bytes()).hexdigest()
        (out / "SHA256SUMS").write_bytes(original_sums.replace(hashed["data/MANIFEST.csv"].encode(), altered_digest.encode()))
        refuses("a deliberately rehashed CSV census mismatch is caught", lambda: builder.verify_release(out))
        (out / "data/MANIFEST.csv").write_bytes(original_manifest_csv)
        (out / "SHA256SUMS").write_bytes(original_sums)
        original_samples = (out / good.with_suffix(".csv").relative_to(repo)).read_bytes()
        (out / good.with_suffix(".csv").relative_to(repo)).write_bytes(original_samples.replace(b"100,10", b"900,10"))
        refuses("a deliberate throughput mutation is caught by byte verification", lambda: builder.verify_release(out))
        (out / good.with_suffix(".csv").relative_to(repo)).write_bytes(original_samples)
        write(out, "unlisted.txt", "extra\n")
        refuses("a deliberately injected unlisted file is caught", lambda: builder.verify_release(out))
        (out / "unlisted.txt").unlink()
        check("sample clocks unequal to targets survive and are usable by the shipped analysis", b"1545,1537" in (out / good.with_suffix(".csv").relative_to(repo)).read_bytes())
        analysis_run = subprocess.run([sys.executable, str(out / "analysis/analyze_sweep.py"), "--pattern", "**/*good_sweep.csv"], capture_output=True, text=True)
        check("a copied read-only analysis runs in the trimmed tree", analysis_run.returncode == 0 and "optimum" in analysis_run.stdout)
        check("LF/CRLF normalization would change the release checksum", hashlib.sha256(good.with_suffix(".csv").read_bytes()).hexdigest() != hashlib.sha256(good.with_suffix(".csv").read_bytes().replace(b"\r\n", b"\n")).hexdigest())
        refuses("existing output is refused without overwriting", lambda: builder.build_release(out, repo))
        refuses("output under data is refused before any mutation", lambda: builder.build_release(repo / "data/release", repo))
        refuses("the source repository itself is refused", lambda: builder.build_release(repo, repo))
        refuses("an ancestor directory is refused", lambda: builder.build_release(base, repo))
        refuses("a plain file cannot be an output directory", lambda: builder.build_release(raw_path, repo))
        empty = base / "empty"
        empty.mkdir()
        # Compare RESOLVED paths: GitHub's Windows runner puts temp under the 8.3 short name
        # RUNNER~1, which resolve() expands, so the raw path never matched there (CI,
        # 2026-10-03; local temp paths are already long, so it passed here).
        check("an existing empty external directory is allowed", builder.validate_output(repo, empty) == empty.resolve())
        hidden = base / "hidden"
        hidden.mkdir()
        write(hidden, ".keep", "keep\n")
        refuses("hidden files also prevent overwriting", lambda: builder.build_release(hidden, repo))
        docs = base / "owner-docs"
        write(docs, "README.md", "# Public README\n")
        write(docs, "CITATION.cff", "cff-version: 1.2.0\ntitle: Synthetic\n")
        write(docs, "DATASHEET.md", "# Datasheet\n")
        census_rows_source = [good, kittest, nested]

        def census(rows):
            write(repo, builder.DESKTOP_CENSUS, "sweep,verdict\r\n" + "".join(
                p.relative_to(repo).as_posix() + ",quiet\r\n" for p in rows))
        builder.DESKTOP_CENSUS_GPU = "Synthetic GPU"  # the fixture's sweeps stand in for the screened card
        census(census_rows_source[:2])
        refuses("a desktop census missing a distributed sweep is refused", lambda: builder.build_release(base / "census-short", repo, release_docs=docs))
        check("a refused census build creates no output", not (base / "census-short").exists())
        census(census_rows_source + [good])
        refuses("a desktop census naming a sweep twice is refused", lambda: builder.build_release(base / "census-twice", repo, release_docs=docs))
        census(census_rows_source + [excluded])
        docs_report = builder.build_release(base / "docs-review", repo, release_docs=docs)
        published = base / "docs-review"
        check("owner README, citation and datasheet replace the generated stubs byte for byte",
              all((published / n).read_bytes() == (docs / n).read_bytes() for n in builder.RELEASE_DOCS)
              and set(docs_report["release_docs"]) == set(builder.RELEASE_DOCS))
        census_rows = (published / "manifest/DESKTOP-LOAD-CENSUS.csv").read_bytes()
        check("the desktop-load census ships restricted to distributed sweeps, CRLF",
              good.relative_to(repo).as_posix().encode() in census_rows and b"mixed/no_sweep" not in census_rows
              and census_rows.startswith(b"sweep,verdict\r\n"))
        check("a release with owner documents still verifies", builder.verify_release(published)["sweeps"] == 3)
        for hidden_name in ("fixtures/unlisted.txt", "__pycache__/unlisted.bin", "nested/venv/private.txt"):
            write(published, hidden_name, "extra\n")
            refuses("an unlisted file under a skipped folder name is caught: " + hidden_name, lambda: builder.verify_release(published))
            (published / hidden_name).unlink()
        report_path = published / "RELEASE-REPORT.json"
        original_report = report_path.read_bytes()
        sums_path = published / "SHA256SUMS"
        original_sums = sums_path.read_bytes()
        bad = json.loads(original_report)
        bad["release_sweeps"] = 999
        report_path.write_bytes(builder.json_bytes(bad))
        sums_path.write_bytes(original_sums.replace(hashlib.sha256(original_report).hexdigest().encode(),
                                                    hashlib.sha256(report_path.read_bytes()).hexdigest().encode()))
        refuses("a rehashed report claiming the wrong sweep count is caught", lambda: builder.verify_release(published))
        report_path.write_bytes(original_report)
        sums_path.write_bytes(original_sums)
        self_findings = [x for x in docs_report["identifier_findings"] if x["path"] == "RELEASE-REPORT.json"]
        report_lines = report_path.read_text(encoding="utf-8").splitlines()
        fresh = builder.scan_bytes(report_path.read_bytes(), "RELEASE-REPORT.json", builder.DEFAULT_IDENTIFIERS)
        key = lambda x: (x["line"], x["kind"], x.get("match_sha256"))
        check("report self-findings match a fresh scan of the final report, line for line",
              sorted(map(key, self_findings)) == sorted(map(key, fresh)) and len(report_lines) > 0)
        citation = (docs / "CITATION.cff").read_bytes()
        (docs / "CITATION.cff").write_bytes(citation + b"doi: ZENODO-DOI-PENDING\n")
        refuses("owner documents still carrying a PENDING placeholder are refused",
                lambda: builder.build_release(base / "docs-pending", repo, release_docs=docs))
        (docs / "CITATION.cff").unlink()
        refuses("owner documents without a citation are refused", lambda: builder.build_release(base / "docs-missing", repo, release_docs=docs))
        (repo / builder.DESKTOP_CENSUS).unlink()
        builder.DESKTOP_CENSUS_GPU = "NVIDIA GeForce RTX 5060 Ti"
        strip = builder.strip_emoji_bytes
        check("a check alone in a table cell becomes yes", strip("| rises | \u2705 |".encode()) == b"| rises | yes |")
        check("a check after a value becomes (yes), a cross (no)",
              strip("| 1545 \u2705 | 1065 \u2717 |".encode()) == b"| 1545 (yes) | 1065 (no) |")
        check("a leading marker emoji and its space are removed",
              strip("\u26a0\ufe0f **Note** and \U0001f511 key".encode()) == b"**Note** and key")
        check("a BOM, CRLF and arrows survive", strip("\ufeffa \u2192 b\r\n".encode()) == "\ufeffa \u2192 b\r\n".encode())
        readme = repo / "data/frequency-sweeps/mixed/README.md"
        original_readme = readme.read_bytes()
        readme.write_bytes("\u2705 Dataset and kit verification share this folder.\n".encode())
        emoji_report = builder.build_release(base / "emoji-review", repo, strip_emoji=True)
        edited = {r["path"]: r for r in emoji_report["copied_files"] if r.get("edit")}
        check("--strip-emoji edits documentation, keeps original hashes private, and leaves code alone",
              set(edited) == {"data/frequency-sweeps/mixed/README.md"}
              and "source_sha256" not in edited["data/frequency-sweeps/mixed/README.md"]
              and (base / "emoji-review/data/frequency-sweeps/mixed/README.md").read_bytes() == b"Dataset and kit verification share this folder.\n")
        check("an emoji-stripped release verifies", builder.verify_release(base / "emoji-review")["sweeps"] == 3)
        readme.write_bytes(original_readme)
        raw_report = builder.build_release(base / "raw-review", repo, include_raw=True)
        check("raw HWiNFO inclusion requires the explicit option and retains exact bytes", raw_report["raw_hwinfo_included"] and (base / "raw-review" / raw_path.relative_to(repo)).read_bytes() == raw_path.read_bytes())
        check("raw inclusion still does not copy third-party tables", not (base / "raw-review" / third_party.relative_to(repo)).exists())
        sample = builder.scan_bytes(b"email: alice@example.test\npath: /home/alice/bench\n", "Alice/record.json", ("Alice",))
        check("filenames, emails and Unix account paths are scanned", {"email", "unix-account-path", "known-identifier-1"} <= {x["kind"] for x in sample} and any(x["line"] == 0 for x in sample))
        utf16 = builder.scan_bytes("username: Alice\n".encode("utf-16"), "record.txt", ("Alice",))
        check("UTF-16 identifiers are not skipped", any(x["kind"] == "known-identifier-1" for x in utf16))
        check("binary content gets an explicit manual-review finding", builder.scan_bytes(b"binary\x00content", "file.bin", ()) == [{"path": "file.bin", "line": 0, "kind": "binary-needs-manual-review"}])
        with patch.object(builder, "REPO_ROOT", repo), patch.object(builder, "build_release", return_value=report):
            check("CLI reports review-required with exit 2", builder.main([str(base / "cli")]) == 2)
        # Production selection discovers imported evidence without a stamped path list.
        fake_uuid = "GPU-" + "12345678-1234-5678-9abc-123456789abc"
        fake_pc = "DESKTOP-" + "ABC1234"
        fake_label = "GPU-FIXTURE-UNIT1"
        policy = {"gpu_uuids": {fake_uuid: fake_label}, "pc_names": {fake_pc: "PC-FIXTURE"}}
        write(repo, builder.LABEL_POLICY, builder.json_bytes(policy))
        write(repo, "tools/release/generated-id.ini", (fake_uuid.lower() + " " + fake_pc.lower() + "\n").encode("utf-16"))
        folder = good.parent
        original_good = good.read_bytes()
        meta = json.loads(original_good.decode("utf-8-sig"))
        meta["gpuUuid"] = fake_uuid
        meta["host"] = fake_pc
        good.write_bytes(b"\xef\xbb\xbf" + builder.json_bytes(meta))
        plan_path = write(repo, "data/frequency-sweeps/mixed/custom-choice.json", builder.json_bytes({"uuid": fake_uuid, "pc": fake_pc}))
        # Plan bytes use LF but their recorded hash uses CRLF, the awkward case.
        plan_hash = hashlib.sha256(plan_path.read_bytes().replace(b"\n", b"\r\n")).hexdigest().upper()
        copied_session = {"status": "PASS", "gpuUuid": fake_uuid, "gpuName": "Synthetic GPU", "host": fake_pc, "planHash": plan_hash}
        session_path = write(repo, "data/frequency-sweeps/mixed/custom-record.json", builder.json_bytes(copied_session).replace(b"\n", b"\r\n"))
        csv_path = good.with_suffix(".csv")
        voltage_path = good.with_name(good.stem + "_voltage.csv")
        csv_path.write_bytes(csv_path.read_bytes().replace(b"\r\n", ("," + fake_uuid + "," + fake_pc + "\r\n").encode()))
        voltage_path.write_bytes(("voltage_v,gpu,host\r\n0.720," + fake_uuid + "," + fake_pc + "\r\n").encode())
        step_files = {p.name: hashlib.sha256(p.read_bytes()).hexdigest().upper() for p in (good, csv_path, voltage_path)}
        imported = {"schema": 1, "session": {**copied_session, "file": session_path.name, "plan": plan_path.name,
                    "sha256": hashlib.sha256(session_path.read_bytes().replace(b"\r\n", b"\n")).hexdigest().upper(), "planSha256": plan_hash},
                    "accepted": [{"key": "fixture-suite/collect", "desktopLoad": {"status": "quiet"}, "files": step_files,
                                  "joins": [{"csv": csv_path.name, "voltage": voltage_path.name,
                                             "voltageSha256": step_files[voltage_path.name]}]}], "rejected": []}
        import_path = write(repo, "data/frequency-sweeps/mixed/IMPORT.json", builder.json_bytes(imported))
        # A hash of a hash ledger exercises transitive dependency rewriting.
        ledger_path = write(repo, "tools/release/ledger.json", builder.json_bytes({
            "sha256": hashlib.sha256(import_path.read_bytes()).hexdigest()}))
        private_before = snapshot(repo)
        privacy_docs = base / "privacy-docs"
        write(privacy_docs, "README.md", "Fixture " + fake_uuid + " " + fake_pc + "\n")
        write(privacy_docs, "CITATION.cff", "cff-version: 1.2.0\ntitle: Fixture\n")
        labelled_output = base / "labelled"
        label_report = builder.build_release(labelled_output, repo, strip_emoji=True, release_docs=privacy_docs,
                                             identifiers=(fake_uuid, fake_pc))
        check("labelling never changes source bytes or inventory", snapshot(repo) == private_before)
        check("owner-generated documents and their report hashes use released bytes",
              (labelled_output / "README.md").read_text().strip() == "Fixture " + fake_label + " PC-FIXTURE"
              and label_report["release_docs"]["README.md"] == hashlib.sha256((labelled_output / "README.md").read_bytes()).hexdigest())
        check("RELEASE-REPORT.json labels its own identifier strings and publishes no token hashes",
              label_report["identifiers_searched"] == [fake_label, "PC-FIXTURE"]
              and all("match_sha256" not in row for row in label_report["identifier_findings"]))
        check("the private label policy is explicitly excluded", not (labelled_output / builder.LABEL_POLICY).exists()
              and any(r["path"] == builder.LABEL_POLICY and r["reason"] == "private-identifier-policy" for r in label_report["omitted_files"]))
        built_folder = labelled_output / folder.relative_to(repo)
        new_plan = (built_folder / plan_path.name).read_bytes()
        new_session = json.loads((built_folder / session_path.name).read_bytes())
        new_import = json.loads((built_folder / "IMPORT.json").read_bytes())
        check("GPU and PC labels apply even to registered byte-preserved evidence",
              fake_label.encode() in new_plan and b"PC-FIXTURE" in new_plan and fake_uuid.encode() not in new_plan)
        check("planHash and IMPORT planSha256 retain their CRLF hash convention",
              new_session["planHash"] == new_import["session"]["planSha256"] == hashlib.sha256(new_plan.replace(b"\n", b"\r\n")).hexdigest().upper())
        check("the copied session retains its recorded LF hash convention",
              new_import["session"]["sha256"] == hashlib.sha256((built_folder / session_path.name).read_bytes().replace(b"\r\n", b"\n")).hexdigest().upper())
        check("a ledger referencing IMPORT.json gets the final transitive hash",
              json.loads((labelled_output / ledger_path.relative_to(repo)).read_bytes())["sha256"] == hashlib.sha256((built_folder / "IMPORT.json").read_bytes()).hexdigest())
        import score_new_card
        verified = score_new_card.verify_import(built_folder, [built_folder / csv_path.name])
        check("score_new_card's unchanged import verifier accepts production-selected evidence", verified["uuid"] == fake_label
              and verified["lineEndings"].get("CRLF") == 1 and verified["lineEndings"].get("LF") == 1)
        check("IMPORT keeps rewritten hashes for every sweep companion and voltage join",
              all(new_import["accepted"][0]["files"][p.name] == hashlib.sha256((built_folder / p.name).read_bytes()).hexdigest().upper()
                  for p in (good, csv_path, voltage_path))
              and new_import["accepted"][0]["joins"][0]["voltageSha256"] == hashlib.sha256((built_folder / voltage_path.name).read_bytes()).hexdigest().upper())
        check("identifiers in the plan, session, import and every companion are labelled",
              all(fake_label.encode() in (built_folder / p.name).read_bytes() and b"PC-FIXTURE" in (built_folder / p.name).read_bytes()
                  for p in (plan_path, session_path, import_path, good, csv_path, voltage_path)))
        check("source hashes and original identifier tokens are absent from every built file",
              all("source_sha256" not in r for r in label_report["copied_files"])
              and all(fake_uuid.encode() not in p.read_bytes() and fake_pc.encode() not in p.read_bytes()
                      and imported["session"]["sha256"].lower().encode() not in p.read_bytes().lower()
                      for p in labelled_output.rglob("*") if p.is_file()))
        utf16_built = (labelled_output / "tools/release/generated-id.ini").read_bytes()
        check("case-insensitive UTF-16 labelling preserves its encoding", utf16_built.startswith(b"\xff\xfe")
              and utf16_built.decode("utf-16").strip() == fake_label + " PC-FIXTURE")
        check("labelled fixture inventories, report and SHA256SUMS verify", builder.verify_release(labelled_output)["sweeps"] == 3)
        generated_uuid = builder.json_bytes({"identifier": fake_uuid, "host": fake_pc})
        labelled, aliases = builder.release_payload({"generated.json": generated_uuid}, {"generated.json": generated_uuid},
                                                  {fake_uuid.lower(): fake_label, fake_pc.lower(): "PC-FIXTURE"})
        check("the same transformation covers generated JSON", json.loads(labelled["generated.json"]) == {"identifier": fake_label, "host": "PC-FIXTURE"})
        # A UUID shortened to its first group, as README tables write it, is labelled whole.
        short = fake_uuid[:12]
        policy_labels, _ = builder.load_labels(repo, (repo / builder.LABEL_POLICY).read_bytes())
        for written in (short + "-…", short + "…", short + "...", short + " "):
            for encoding in ("utf-8", "utf-16-le"):
                out = builder.label_bytes(("card `" + written + "` here").encode(encoding), policy_labels).decode(encoding)
                check("a shortened UUID " + ascii(written[12:]) + " is labelled in " + encoding,
                      out == "card `" + fake_label + written[len(short):].lstrip("-….") + "` here"
                      and short.lower() not in out.lower())
        refuses("an unmapped shortened UUID raises",
                lambda: builder.label_bytes(("GPU-" + "87654321-…").encode(), policy_labels))
        refuses("a residual shortened UUID fails closed",
                lambda: builder.assert_private_free({"short.md": (short + "…").encode()}))
        check("ordinary GPU- prose is not mistaken for a shortened UUID",
              builder.label_bytes(b"GPU-accelerated GPU-RTX3070-UNIT1", policy_labels) == b"GPU-accelerated GPU-RTX3070-UNIT1")
        for encoding in ("utf-8", "utf-16-le", "utf-16-be", "utf-32-le", "utf-32-be"):
            refuses("residual identifiers fail closed in " + encoding,
                    lambda encoding=encoding: builder.assert_private_free({"unexpected.txt": fake_uuid.encode(encoding)}))
        unknown_uuid = "GPU-" + "87654321-1234-5678-9abc-123456789abc"
        unknown_path = write(repo, "tools/release/unmapped.txt", unknown_uuid)
        refuses("an unmapped GPU UUID raises instead of just reporting", lambda: builder.build_release(base / "unknown-uuid", repo))
        unknown_path.write_text("LAPTOP-" + "ZYX9876", encoding="utf-8")
        refuses("an unmapped PC name raises instead of just reporting", lambda: builder.build_release(base / "unknown-pc", repo))
        unknown_path.unlink()
        for description, digest in (
                ("raw identifier token", hashlib.sha256(fake_uuid.encode()).hexdigest()),
                ("private policy", hashlib.sha256((repo / builder.LABEL_POLICY).read_bytes()).hexdigest())):
            oracle = write(repo, "tools/release/oracle.json", builder.json_bytes({"sha256": digest}))
            refuses("a hash oracle for the " + description + " aborts assembly",
                    lambda: builder.build_release(base / ("oracle-" + description.replace(" ", "-")), repo))
            oracle.unlink()
        # Hash conventions beyond the import fixture's CRLF-recorded plan.
        raw = ("start\r\n" + fake_uuid + "\nend\rtail").encode()
        replacement = raw.replace(fake_uuid.encode(), fake_label.encode())
        for index, convention in enumerate(("exact mixed endings", "LF", "CRLF")):
            recorded = builder.hash_forms(raw)[index]
            original_files = {"payload.txt": raw, "ledger.txt": recorded.encode()}
            result, _ = builder.release_payload(original_files, original_files, {fake_uuid.lower(): fake_label})
            check("hash rewriting preserves " + convention,
                  result["ledger.txt"].decode() == builder.hash_forms(replacement)[index])
        shared = (fake_uuid + "\n").encode()
        refuses("ambiguous equal source digests with unequal released forms are refused",
                lambda: builder.release_payload({"a": shared, "b": shared},
                                                {"a": shared, "b": shared + b"different"},
                                                {fake_uuid.lower(): fake_label}))
        historical_bytes = ("retired catalog " + fake_uuid + "\n").encode()
        pin = hashlib.sha256(historical_bytes).hexdigest()
        current_files = {"test.py": ("PIN = '" + pin + "'\n").encode()}
        rewritten, _ = builder.release_payload(current_files, current_files, {fake_uuid.lower(): fake_label},
                                                {"fixture-history": historical_bytes})
        check("historical catalog pins describe labelled historical bytes",
              hashlib.sha256(historical_bytes.replace(fake_uuid.encode(), fake_label.encode())).hexdigest().encode()
              in rewritten["test.py"])
        refuses("a remaining pre-labelling hash raises", lambda: builder.assert_private_free({"oracle.txt": plan_hash.encode()}, {plan_hash.lower()}))
        (labelled_output / builder.LABEL_POLICY).parent.mkdir(parents=True, exist_ok=True)
        (labelled_output / builder.LABEL_POLICY).write_text("{}", encoding="utf-8")
        refuses("verification rejects an injected policy even before checksums", lambda: builder.verify_release(labelled_output))
        original_import = import_path.read_bytes()
        import_path.write_bytes(b"[]")
        malformed_output = base / "malformed-import"
        refuses("a non-object owning import stops assembly", lambda: builder.build_release(malformed_output, repo))
        check("malformed imported evidence fails before output creation", not malformed_output.exists())
        import_path.write_bytes(original_import)

        # Ownership and trust-boundary cases use a separate, minimal source tree.
        evidence_repo = base / "evidence-source"
        for relative in builder.ROOT_FILES:
            write(evidence_repo, relative, "Fixture dependency.\n")
        write(evidence_repo, "analysis/build_data_manifest.py", census_path.read_bytes())
        evidence_sweep = session(evidence_repo, "owner/nested/accepted")
        excluded_sweep = session(evidence_repo, "failed/unused", "kitverify-idle")
        unrelated_import = write(evidence_repo, "data/frequency-sweeps/failed/IMPORT.json", b"not JSON")
        evidence_census = builder.census_module(evidence_repo)
        owner_dir = evidence_sweep.parent.parent
        relative_sweep = evidence_sweep.relative_to(owner_dir).as_posix()
        evidence_value = {"schema": 1, "session": {"file": "unusual-record.json", "plan": "unusual-choice.json"},
                          "accepted": [{"key": "workloads/collect", "files": {relative_sweep: "fixture-digest"}}]}
        owner_import = write(evidence_repo, (owner_dir / "IMPORT.json").relative_to(evidence_repo), builder.json_bytes(evidence_value))
        evidence_record = write(evidence_repo, (owner_dir / "unusual-record.json").relative_to(evidence_repo), b"{}")
        evidence_plan = write(evidence_repo, (owner_dir / "unusual-choice.json").relative_to(evidence_repo), b"{}")

        def evidence_selection(ignored=()):
            return builder.select_files(evidence_repo, evidence_census, ignored=ignored)[0]

        def evidence_names(paths):
            return {p.relative_to(evidence_repo).as_posix() for p in paths}

        selected = evidence_selection()
        check("an ancestor IMPORT selects exactly its named session and plan with relative paths retained",
              evidence_names((owner_import, evidence_record, evidence_plan)) <= set(selected)
              and selected[owner_import.relative_to(evidence_repo).as_posix()] == "imported-session-evidence")
        check("an unrelated malformed import in an excluded-only folder is never opened or selected",
              unrelated_import.relative_to(evidence_repo).as_posix() not in selected
              and excluded_sweep.relative_to(evidence_repo).as_posix() not in selected)
        nearer_value = json.loads(builder.json_bytes(evidence_value))
        nearer_value["accepted"][0]["files"] = {evidence_sweep.name: "fixture-digest"}
        nearer_import = write(evidence_repo, (evidence_sweep.parent / "IMPORT.json").relative_to(evidence_repo), builder.json_bytes(nearer_value))
        nearer_files = [write(evidence_repo, (evidence_sweep.parent / n).relative_to(evidence_repo), b"{}")
                        for n in ("unusual-record.json", "unusual-choice.json")]
        selected = evidence_selection()
        check("the nearest owning import wins over a higher import claiming the same sweep",
              evidence_names((nearer_import, *nearer_files)) <= set(selected)
              and not (evidence_names((owner_import, evidence_record, evidence_plan)) & set(selected)))
        for path in (nearer_import, *nearer_files):
            path.unlink()
        for supports in builder.SECTION_SUPPORT.values():
            for relative in supports:
                write(evidence_repo, relative, "Fixture support.\n")
        all_supports = {p for supports in builder.SECTION_SUPPORT.values() for p in supports}
        for prefix, supports in builder.SECTION_SUPPORT.items():
            metadata = json.loads(evidence_sweep.read_bytes().decode("utf-8-sig"))
            metadata["session_label"] = prefix + "stock-1-copy"
            evidence_sweep.write_bytes(builder.json_bytes(metadata))
            selected = evidence_selection()
            check("only the imported session's declared section support is selected for " + prefix,
                  set(selected) & all_supports == set(supports))
        evidence_value["accepted"][0]["key"] = "dense-check/sweep"
        owner_import.write_bytes(builder.json_bytes(evidence_value))
        selected = evidence_selection()
        check("a sweep-only build check selects neither imported session evidence nor section support",
              not (evidence_names((owner_import, evidence_record, evidence_plan)) & set(selected))
              and not (set(selected) & all_supports)
              and evidence_sweep.relative_to(evidence_repo).as_posix() in selected)
        evidence_value["accepted"].append({"key": "unrelated/collect", "files": {"excluded_sweep.json": "fixture-digest"}})
        owner_import.write_bytes(builder.json_bytes(evidence_value))
        check("a collect step that owns no selected dataset sweep cannot promote a build check",
              owner_import.relative_to(evidence_repo).as_posix() not in evidence_selection())
        evidence_value["accepted"] = evidence_value["accepted"][:1]
        evidence_value["accepted"][0]["key"] = "workloads/collect"
        valid_import = builder.json_bytes(evidence_value)
        owner_import.write_bytes(valid_import)
        for field in ("file", "plan"):
            for bad_name in (None, "", "../escape.json", "/absolute.json", "nested/record.json",
                             "nested\\record.json", "C:drive.json", "C:/absolute.json", "//server/share.json", ".", ".."):
                invalid = json.loads(valid_import)
                invalid["session"][field] = bad_name
                owner_import.write_bytes(builder.json_bytes(invalid))
                refuses("unsafe or empty imported " + field + " name is refused: " + repr(bad_name), evidence_selection)
        for malformed in (b"{bad", b"[]", b"null", builder.json_bytes({**evidence_value, "schema": 2}),
                          builder.json_bytes({**evidence_value, "schema": True}),
                          builder.json_bytes({**evidence_value, "session": []}),
                          builder.json_bytes({**evidence_value, "accepted": {}}),
                          builder.json_bytes({**evidence_value, "accepted": [None]})):
            owner_import.write_bytes(malformed)
            refuses("malformed owning import structures fail loudly", evidence_selection)
        owner_import.write_bytes(valid_import)
        for path in (owner_import, evidence_record, evidence_plan):
            refuses("ignored required import evidence is refused: " + path.name,
                    lambda path=path: evidence_selection(evidence_names((path,))))
        # The current selected label belongs to the last family, not the first.
        current_support = list(builder.SECTION_SUPPORT.values())[-1][0]
        refuses("ignored required section support is refused", lambda: evidence_selection((current_support,)))
        for path in (evidence_record, evidence_plan):
            data = path.read_bytes()
            path.unlink()
            refuses("missing named imported evidence is refused: " + path.name, evidence_selection)
            path.write_bytes(b"[]")
            refuses("non-object named imported evidence is refused: " + path.name, evidence_selection)
            path.write_bytes(data)
        link_target = base / "linked-evidence.json"
        link_target.write_bytes(b"{}")
        evidence_record.unlink()
        try:
            evidence_record.symlink_to(link_target)
        except OSError:
            print("  [NOTE] Symlink creation is unavailable; imported-evidence link test was not run.")
        else:
            refuses("a linked required imported record is refused", evidence_selection)
            evidence_record.unlink()
        evidence_record.write_bytes(b"{}")
        # Restore this synthetic repo for the existing malformed-input tests.
        good.write_bytes(original_good)


        # Broken required measurements fail before creating the destination.
        good.with_suffix(".csv").unlink()
        failed_output = base / "failed"
        refuses("missing required samples prevent an incomplete release", lambda: builder.build_release(failed_output, repo))
        check("missing samples fail before output creation", not failed_output.exists())
        write(repo, good.with_suffix(".csv").relative_to(repo).as_posix(), "restored\n")
        good.write_text("{bad JSON}", encoding="utf-8")
        refuses("unreadable sessions cannot disappear from the release", lambda: builder.build_release(base / "bad-json", repo))
        good.write_text("[]", encoding="utf-8")
        refuses("valid non-object JSON is refused explicitly", lambda: builder.build_release(base / "wrong-shape", repo))
        # Symlink privileges are optional on Windows; record an unavailable check without claiming it passed.
        link = base / "source-alias"
        try:
            link.symlink_to(repo, target_is_directory=True)
        except OSError:
            print("  [NOTE] Symlink creation is unavailable on this host; alias test was not run.")
        else:
            refuses("an output alias resolving inside the repository is refused", lambda: builder.validate_output(repo, link / "out"))
        if sys.platform == "win32":
            junction = base / "source-junction"
            result = subprocess.run(["cmd", "/c", "mklink", "/J", str(junction), str(repo)], capture_output=True)
            if result.returncode == 0:
                refuses("a Windows junction output alias is refused after resolving", lambda: builder.validate_output(repo, junction / "out"))
                refuses("source directory junctions are rejected by the file walker", lambda: builder.files_under(junction))
            else:
                print("  [NOTE] Junction creation is unavailable on this host; junction tests were not run.")
    finally:
        sys.dont_write_bytecode = old_bytecode

print(f"\n{passed} checks passed.")
