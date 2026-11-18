<#
.SYNOPSIS
    Pull the latest repository and sync it into the collection kit, as one command.

.DESCRIPTION
    Updating the kit used to take two manual steps: `git pull`, then Sync-Kit.ps1. The second one
    gets forgotten. A kit that is behind the repository then reaches a registered run carrying old
    tooling, and the run looks completely successful while being worth less than it should be (see
    the header of Sync-Kit.ps1 for the 2026-08-23 case). This script makes "update the kit" one
    step that cannot be half done.

    What it does, in order:
      1. Resolves the kit folder. -KitPath is used, and remembered in
         tools\collection-kit\kit-path.local.txt (gitignored) once a real sync into it has succeeded;
         without it that file is read.
      2. Refuses to run while a measurement is going (the project's rule-5 process check, plus the
         headroom-bench scheduled task). Nothing is touched in that case.
      3. Runs `git pull --ff-only` in the repository. If it cannot fast-forward the kit is NOT
         synced, because a kit built from a half-updated tree is the failure this exists to stop.
      4. Runs Sync-Kit.ps1 against the kit and propagates its exit code.
      5. Prints the repository HEAD, and writes KIT-COMMIT.txt at the kit root (full hash, subject,
         ISO timestamp) so anyone can see which commit the kit holds.

    Limits: this does NOT test the kit. A synced kit is not a tested kit; run RUN-ME.bat once on a
    machine you understand first. It does not check that the kit's Python or PyTorch are present
    beyond what Sync-Kit.ps1 itself checks. It never runs during a measurement, by design, and its
    process check is a name match on command lines, so a measurement started in some unlisted way
    would not be seen.

.PARAMETER KitPath
    The existing kit folder, e.g. F:\headroom-kit. Saved for next time once a sync into it succeeds.

.PARAMETER WhatIfOnly
    Passed through to Sync-Kit.ps1: report what differs and change nothing. The pull still runs
    (it is how the repository gets current) but KIT-COMMIT.txt is not written.

.EXAMPLE
    .\Update-Kit.ps1 -KitPath F:\headroom-kit
    .\Update-Kit.ps1
#>

param(
    [string]$KitPath,
    [switch]$WhatIfOnly
)

$ErrorActionPreference = "Stop"

# This file lives in tools\collection-kit, so the repository root is two levels up.
$repoRoot = Split-Path (Split-Path $PSScriptRoot -Parent) -Parent
$savedPathFile = Join-Path $PSScriptRoot "kit-path.local.txt"
$syncScript = Join-Path $PSScriptRoot "Sync-Kit.ps1"

function Say([string]$text, [string]$colour = "White") {
    Write-Host $text -ForegroundColor $colour
}

# --- Resolve the kit path ---------------------------------------------------------------------
if ($KitPath) {
    $KitPath = $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($KitPath)
    # Remembered only after a real sync succeeds (step 4), so a mistyped path is never saved.
    $rememberKitPath = $true
} elseif (Test-Path -LiteralPath $savedPathFile) {
    $KitPath = (Get-Content -LiteralPath $savedPathFile -Raw).Trim()
    if (-not $KitPath) {
        Say "The saved kit path file is empty. Pass -KitPath once to set it." "Red"
        exit 1
    }
    Say "Using the saved kit path $KitPath." "Gray"
} else {
    Say "No kit path is known. Pass -KitPath once (for example -KitPath F:\headroom-kit) and it will be remembered." "Red"
    exit 1
}

# --- Step 1: refuse during a measurement ------------------------------------------------------
# The project's rule-5 check. The cmdlets are Windows-only; where they are absent (the Linux CI
# runner) the check is skipped with a printed note rather than failing.
if ($env:HEADROOM_UPDATE_KIT_SKIP_MEASUREMENT_CHECK -eq "1") {
    # Set only by analysis/test_update_kit.py, whose fixtures run beside other test suites.
    Say "NOTE: the measurement-running check was skipped (HEADROOM_UPDATE_KIT_SKIP_MEASUREMENT_CHECK=1, a test setting)." "Yellow"
} elseif ((Get-Command Get-CimInstance -ErrorAction SilentlyContinue) -and (Get-Command Get-ScheduledTask -ErrorAction SilentlyContinue)) {
    $m = Get-CimInstance Win32_Process | Where-Object { $_.CommandLine -match 'Invoke-(Frequency|Logged)Sweep[.]ps1|Invoke-Rerun15Session[.]ps1|Invoke-StabilityProtocol[.]ps1|run_core_session[.]py|section20b.reader[.]py|sample_power[.]py|gpu_workload[.]py|experiments.Run-|bench-app.Run-Plan[.]ps1' -and $_.CommandLine -notmatch 'Get-CimInstance|-MockPath' }
    $t = (Get-ScheduledTask -TaskName headroom-bench -ErrorAction SilentlyContinue).State
    if ($m -or $t -eq 'Running') {
        Say "A measurement appears to be running, so nothing was pulled or synced." "Red"
        foreach ($p in @($m)) {
            if ($p) { Say ("  process {0}: {1}" -f $p.ProcessId, $p.CommandLine) "Yellow" }
        }
        if ($t -eq 'Running') { Say "  scheduled task headroom-bench is Running." "Yellow" }
        Say "Wait for it to finish, then run this again." "Yellow"
        exit 1
    }
} else {
    Say "NOTE: Get-CimInstance or Get-ScheduledTask is not available here, so the measurement-running check was skipped." "Yellow"
}

# --- Step 2: fast-forward pull ----------------------------------------------------------------
Say "Pulling the repository (fast-forward only)..." "Cyan"
git -C $repoRoot pull --ff-only
if ($LASTEXITCODE -ne 0) {
    Say "The pull did not fast-forward: there is a local change in the way, or this copy's history has diverged from the remote." "Red"
    Say "The kit was NOT synced. Sort out the repository first, then run this again." "Red"
    exit 1
}

# --- Step 3: sync the kit ---------------------------------------------------------------------
$global:LASTEXITCODE = 0
if ($WhatIfOnly) {
    & $syncScript -KitPath $KitPath -WhatIfOnly
} else {
    & $syncScript -KitPath $KitPath
}
$syncExit = $LASTEXITCODE
if ($syncExit -ne 0) {
    Say "Sync-Kit.ps1 exited with code $syncExit. The kit is not safe to use until that is resolved." "Red"
    exit $syncExit
}

# --- Step 4: record what the kit holds --------------------------------------------------------
$fullHash = (git -C $repoRoot log -1 --format=%H | Out-String).Trim()
$shortHash = (git -C $repoRoot log -1 --format=%h | Out-String).Trim()
$subject = (git -C $repoRoot log -1 --format=%s | Out-String).Trim()
Say ""
Say "Repository HEAD is ${shortHash}: $subject" "Cyan"

if ($WhatIfOnly) {
    Say "This was a WhatIfOnly run, so KIT-COMMIT.txt was not written." "Gray"
} else {
    $stamp = (Get-Date).ToString("yyyy-MM-ddTHH:mm:sszzz")
    $text = "commit: $fullHash`r`nsubject: $subject`r`nsynced: $stamp`r`n"
    [System.IO.File]::WriteAllText((Join-Path $KitPath "KIT-COMMIT.txt"), $text, (New-Object System.Text.UTF8Encoding($false)))
    Say "Wrote KIT-COMMIT.txt at the kit root. The kit holds that commit; it has not been tested (run RUN-ME.bat once)." "Green"
    if ($rememberKitPath) {
        [System.IO.File]::WriteAllText($savedPathFile, $KitPath, (New-Object System.Text.UTF8Encoding($false)))
        Say "Remembered the kit path $KitPath for next time." "Gray"
    }
}
exit 0
