<#
.SYNOPSIS
    Start a bench session from a catalog with nobody at the machine: the same plan the window's Start
    button builds when nothing is edited (the catalog's preselected runs, in catalog order), launched
    hidden.

.DESCRIPTION
    WHY. Written 2026-11-02 for the RTX 5060 Ti new-card practice (attempt 2), to run while Raymond
    is at school, and for the RTX 3070's stock run later. The window needs a person to press Start;
    this does what that button does and nothing more.

    It runs the KIT's copies of New-Plan.ps1, Test-Plan.ps1 and Run-Plan.ps1, so what measures is
    what Sync-Kit copied. It refuses a plan that records any customization, so the session is the
    catalog's plan exactly.

    It does NOT apply a profile, start HWiNFO or minimize windows. Do those first
    (MSIAfterburner.exe -profileN -q, tools\hwinfo-logging\Start-HwinfoSensors.ps1), and the plan's
    own gates check the result: quiet card, Sensors window, power limit at the default.

    -PlanOnly writes and validates the plan and stops, for a check before the real start.

    Exit codes: 0 started (or, with -PlanOnly, the plan is valid); 2 not elevated; 3 kit, volume or
    catalog not found; 4 a bench engine is already running; 5 the plan failed validation.
#>
param(
    [Parameter(Mandatory=$true)][string]$CatalogPath,
    [string]$KitRoot = '',
    [string]$ResultsRoot = '',
    [string]$VolumeLabel = 'ESD-USB',
    [switch]$PlanOnly
)
$ErrorActionPreference = 'Stop'

if (-not $KitRoot) {
    $volumes = @(Get-Volume | Where-Object { $_.FileSystemLabel -eq $VolumeLabel -and $_.DriveLetter })
    if ($volumes.Count -ne 1) {
        Write-Host "Expected exactly one mounted volume labelled $VolumeLabel and found $($volumes.Count). Nothing was started."
        exit 3
    }
    $KitRoot = "$($volumes[0].DriveLetter):\headroom-kit"
}
$app = Join-Path $KitRoot 'tools\bench-app'
foreach ($file in 'New-Plan.ps1', 'Test-Plan.ps1', 'Run-Plan.ps1') {
    if (-not (Test-Path (Join-Path $app $file))) {
        Write-Host "The kit at $KitRoot has no tools\bench-app\$file. Sync it first. Nothing was started."
        exit 3
    }
}
if (-not [IO.Path]::IsPathRooted($CatalogPath) -or -not (Test-Path $CatalogPath)) {
    Write-Host "The catalog path must be absolute and must exist: $CatalogPath. Nothing was started."
    exit 3
}
if (-not $PlanOnly) {
    $principal = New-Object Security.Principal.WindowsPrincipal([Security.Principal.WindowsIdentity]::GetCurrent())
    if (-not $principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) {
        Write-Host 'Not elevated: the engine locks clocks and drives HWiNFO, which both need an elevated shell. Nothing was started.'
        exit 2
    }
}
# Mock engines (the test suite's dry runs) are ignored, as in the project's measurement check.
# Get-CimInstance does not exist under PowerShell 7 on Linux, where CI runs the tests.
$running = @()
if (Get-Command Get-CimInstance -ErrorAction SilentlyContinue) {
    $running = @(Get-CimInstance Win32_Process -Filter "Name='powershell.exe'" |
        Where-Object { $_.CommandLine -like '*Run-Plan.ps1*' -and $_.CommandLine -notlike '*-MockPath*' })
}
if ($running.Count -gt 0) {
    Write-Host "A bench engine is already running (process $($running[0].ProcessId)). Nothing was started."
    exit 4
}

if (-not $ResultsRoot) { $ResultsRoot = Join-Path $KitRoot 'results' }
if (-not (Test-Path $ResultsRoot)) { New-Item -ItemType Directory -Path $ResultsRoot -Force | Out-Null }
$catalog = Get-Content $CatalogPath -Raw -Encoding UTF8 | ConvertFrom-Json
$runs = @($catalog.runs | Where-Object { $_.preselected })
$stamp = Get-Date -Format 'yyyyMMdd-HHmmss'
$planPath = Join-Path $ResultsRoot ('bench-plan-' + $stamp + '.json')
$session = Join-Path $ResultsRoot ('bench-session-' + $stamp + '.json')
$queuePath = Join-Path $ResultsRoot ('bench-queue-' + $stamp + '.json')
if ((Test-Path $planPath) -or (Test-Path $session)) {
    Write-Host 'A plan or session with this stamp already exists. Wait one second and run again. Nothing was started.'
    exit 5
}
$utf8 = New-Object Text.UTF8Encoding($false)
[IO.File]::WriteAllText($queuePath, (@{ runs = $runs } | ConvertTo-Json -Depth 30), $utf8)
& (Join-Path $app 'New-Plan.ps1') -CatalogPath $CatalogPath -QueuePath $queuePath -OutputPath $planPath | Out-Null
$check = @(& (Join-Path $app 'Test-Plan.ps1') -PlanPath $planPath 2>&1)
if ($LASTEXITCODE -ne 0) {
    Write-Host "The plan failed validation. Nothing was started.`n$($check -join "`n")"
    exit 5
}
$plan = Get-Content $planPath -Raw -Encoding UTF8 | ConvertFrom-Json
if (@($plan.customizations).Count -gt 0) {
    Write-Host "The plan records $(@($plan.customizations).Count) customization(s), so it is not the catalog's plan. Nothing was started."
    exit 5
}
Write-Host "Plan: $planPath"
Write-Host "Title: $($plan.title). Runs: $((@($plan.runs) | ForEach-Object id) -join ', ')."
if ($PlanOnly) {
    Write-Host 'The plan is valid and records no customization. -PlanOnly: nothing was started.'
    exit 0
}

[IO.File]::WriteAllText(($session + '.control.json'), (@{ stop = $false; pause = $false; continue = $false } | ConvertTo-Json), $utf8)
$engineArgs = @('-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', (Join-Path $app 'Run-Plan.ps1'),
    '-PlanPath', $planPath, '-SessionPath', $session, '-VolumeLabel', $plan.volumeLabel)
$engine = Start-Process -FilePath 'powershell.exe' -ArgumentList $engineArgs -PassThru -WindowStyle Hidden `
    -RedirectStandardOutput ($session + '.output.txt') -RedirectStandardError ($session + '.error.txt')
Write-Host "Engine started as process $($engine.Id). Session: $session"
Write-Host "Progress is in $session.output.txt; to stop, set stop to true in $session.control.json."
exit 0
