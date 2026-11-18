"""Tests for tools/collection-kit/Update-Kit.ps1, in temp directories only.

Each test copies the script into a throwaway git repository laid out as tools/collection-kit/,
beside a STUB Sync-Kit.ps1 that records its arguments, and clones from a throwaway bare remote so
`git pull --ff-only` works. The real repository and any real kit are never touched.

NOT TESTED, deliberately: the "a measurement is running" branch. Exercising it means launching a
process whose command line matches the project's measurement pattern, which is exactly what this
suite must not do. That branch is covered only by reading it. Note the converse: if a real
measurement is running on the machine when this suite runs, the script under test will see it and
refuse, so these tests would fail. That is correct behaviour, and the suite should not run beside
a sweep anyway.
"""
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "tools" / "collection-kit" / "Update-Kit.ps1"
PS = (shutil.which(os.environ["HEADROOM_TEST_PS"]) if os.environ.get("HEADROOM_TEST_PS")
      else (shutil.which("powershell.exe") or shutil.which("pwsh")))
GIT = shutil.which("git")

failures = []
passes = 0


def check(name, condition, detail=""):
    global passes
    if condition:
        passes += 1
        print("[PASS] " + name)
    else:
        failures.append(name)
        print("[FAIL] " + name + ((" -- " + detail) if detail else ""))


def git(cwd, *args):
    result = subprocess.run(
        [GIT, "-c", "user.name=t", "-c", "user.email=t@example.invalid", "-c", "commit.gpgsign=false",
         *args], cwd=str(cwd), capture_output=True, text=True, check=True)
    return result.stdout.strip()


STUB_OK = ("param([string]$KitPath, [switch]$WhatIfOnly)\n"
           "Add-Content -LiteralPath (Join-Path $PSScriptRoot 'stub-calls.txt') -Value \"kit=$KitPath whatif=$($WhatIfOnly.IsPresent)\"\n"
           "exit 0\n")
STUB_FAIL = STUB_OK.replace("exit 0", "exit 1")


class Fixture:
    """A clone with the script and a stub Sync-Kit, a bare remote, and an empty kit folder."""

    def __init__(self, base, stub):
        self.remote = base / "remote.git"
        self.seed = base / "seed"
        self.repo = base / "repo"
        self.kit = base / "kit"
        self.kit.mkdir()
        git(base, "init", "--bare", str(self.remote))
        git(base, "clone", str(self.remote), str(self.seed))
        folder = self.seed / "tools" / "collection-kit"
        folder.mkdir(parents=True)
        shutil.copyfile(SCRIPT, folder / "Update-Kit.ps1")
        (folder / "Sync-Kit.ps1").write_text(stub, encoding="ascii")
        git(self.seed, "add", "-A")
        git(self.seed, "commit", "-m", "Seed commit")
        git(self.seed, "push", "-u", "origin", "HEAD")
        git(base, "clone", str(self.remote), str(self.repo))
        self.folder = self.repo / "tools" / "collection-kit"
        self.script = self.folder / "Update-Kit.ps1"
        self.saved = self.folder / "kit-path.local.txt"
        self.calls = self.folder / "stub-calls.txt"

    def run(self, *extra):
        cmd = [PS, "-NoProfile"]
        if PS.lower().endswith("powershell.exe"):
            cmd += ["-ExecutionPolicy", "Bypass"]
        cmd += ["-File", str(self.script), *extra]
        # The suite runs beside other suites (run_gates.py runs them in parallel), and one of those
        # launches a mock bench run, which the script's real measurement check rightly sees. So the
        # fixtures switch that host check off; the measurement branch itself stays untested.
        env = dict(os.environ, HEADROOM_UPDATE_KIT_SKIP_MEASUREMENT_CHECK="1")
        return subprocess.run(cmd, capture_output=True, text=True, timeout=120, env=env)

    def head(self):
        return git(self.repo, "rev-parse", "HEAD")


def main():
    if not PS or not GIT:
        print("PowerShell or git unavailable: Update-Kit was not verified.")
        return 0
    print("Update-Kit.ps1 tests (shell: " + os.path.basename(PS) + ")")

    # 1. No kit path and no saved file.
    with tempfile.TemporaryDirectory() as tmp:
        fx = Fixture(Path(tmp), STUB_OK)
        r = fx.run()
        check("missing KitPath with no saved file exits 1", r.returncode == 1, str(r.returncode))
        check("missing KitPath message tells the user to pass -KitPath",
              "Pass -KitPath once" in r.stdout, r.stdout)
        check("missing KitPath does not call the sync", not fx.calls.exists())

    # 2. -KitPath is saved, and a later bare run reuses it.
    with tempfile.TemporaryDirectory() as tmp:
        fx = Fixture(Path(tmp), STUB_OK)
        r = fx.run("-KitPath", str(fx.kit))
        check("success path exits 0", r.returncode == 0, r.stdout + r.stderr)
        check("-KitPath saves kit-path.local.txt",
              fx.saved.exists() and fx.saved.read_text().strip() == str(fx.kit))
        r2 = fx.run()
        check("a later run with no -KitPath uses the saved path", r2.returncode == 0
              and fx.calls.read_text().count("kit=" + str(fx.kit)) == 2, r2.stdout + r2.stderr)

    # 3. Success path writes KIT-COMMIT.txt with the HEAD hash.
    with tempfile.TemporaryDirectory() as tmp:
        fx = Fixture(Path(tmp), STUB_OK)
        r = fx.run("-KitPath", str(fx.kit))
        marker = fx.kit / "KIT-COMMIT.txt"
        text = marker.read_text() if marker.exists() else ""
        check("success writes KIT-COMMIT.txt", marker.exists(), r.stdout + r.stderr)
        check("KIT-COMMIT.txt carries the full HEAD hash", fx.head() in text, text)
        check("KIT-COMMIT.txt carries the subject", "Seed commit" in text, text)
        check("KIT-COMMIT.txt carries an ISO timestamp", "synced: 20" in text and "T" in text, text)
        check("the output names the short hash", fx.head()[:7] in r.stdout, r.stdout)

    # 4. -WhatIfOnly passes through and writes no KIT-COMMIT.txt.
    with tempfile.TemporaryDirectory() as tmp:
        fx = Fixture(Path(tmp), STUB_OK)
        r = fx.run("-KitPath", str(fx.kit), "-WhatIfOnly")
        check("-WhatIfOnly exits 0", r.returncode == 0, r.stdout + r.stderr)
        check("-WhatIfOnly writes no KIT-COMMIT.txt", not (fx.kit / "KIT-COMMIT.txt").exists())
        check("-WhatIfOnly is passed to Sync-Kit",
              fx.calls.exists() and "whatif=True" in fx.calls.read_text())
        check("-WhatIfOnly does not remember the kit path (only a real, successful sync does)",
              not fx.saved.exists())

    # 5. A failing sync gives a non-zero exit and no KIT-COMMIT.txt.
    with tempfile.TemporaryDirectory() as tmp:
        fx = Fixture(Path(tmp), STUB_FAIL)
        r = fx.run("-KitPath", str(fx.kit))
        check("a failing sync exits non-zero", r.returncode != 0, str(r.returncode))
        check("a failing sync writes no KIT-COMMIT.txt", not (fx.kit / "KIT-COMMIT.txt").exists())
        check("a failing sync says the kit is not safe", "not safe to use" in r.stdout, r.stdout)
        check("a failing sync does not remember the kit path, so a mistyped path is never saved",
              not fx.saved.exists())

    # 6. A diverged clone makes the pull fail and the sync is never called.
    with tempfile.TemporaryDirectory() as tmp:
        fx = Fixture(Path(tmp), STUB_OK)
        (fx.seed / "upstream.txt").write_text("remote change\n")
        git(fx.seed, "add", "-A")
        git(fx.seed, "commit", "-m", "Remote change")
        git(fx.seed, "push")
        (fx.repo / "local.txt").write_text("local change\n")
        git(fx.repo, "add", "local.txt")
        git(fx.repo, "commit", "-m", "Local change")
        r = fx.run("-KitPath", str(fx.kit))
        check("a diverged pull exits 1", r.returncode == 1, str(r.returncode))
        check("a diverged pull says the kit was NOT synced", "NOT synced" in r.stdout, r.stdout)
        check("a diverged pull never calls Sync-Kit", not fx.calls.exists())
        check("a diverged pull writes no KIT-COMMIT.txt", not (fx.kit / "KIT-COMMIT.txt").exists())

    print("")
    print("{} checks passed, {} failed.".format(passes, len(failures)))
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
