# Checks on the live card that a registered design depends on.
#
# WHY. Collect.ps1 builds its suite grid from the card's supported-clock table: 40% of the table's
# top entry, up to that top entry, in 13 points. On 2026-09-25 the 3070 Ti's table had 116 entries
# and topped out at 2130 MHz, against 115 entries and 2115 the day before. Session D2's top six
# targets moved by 15 MHz, and its registered prediction (8d), which named Session D's grid, became
# NOT SCOREABLE after three hours of collection. A catalog can now state the table top its grid
# needs, and the engine refuses at the start instead.

# Returns $null when the table top matches, or a sentence saying why the session must not start.
function Get-SuiteTopProblem([int]$tableTopMhz, $card) {
    if ($null -eq $card.suiteTopClockMhz) { return $null }
    $expected = [int]$card.suiteTopClockMhz
    if ($tableTopMhz -eq $expected) { return $null }
    return ("The card's supported-clock table tops out at {0} MHz, not the {1} MHz this run list's " +
            "registered suite grid is built from. The suites would sweep a different grid and the " +
            "registered prediction could not be scored. Nothing was run.") -f $tableTopMhz, $expected
}

# A GENERIC run list (card.generic) is written before the card is known, for any card whose name
# matches card.namePattern. It may only run stock (Test-Plan refuses profiles, witnesses and a
# revert slot in one), so matching by pattern cannot apply a curve meant for another card.
# Added 2026-09-25 for REGISTERED-PREDICTIONS 11, the new-card protocol.
function Test-CardMatches([string]$gpuName, $card, [string]$gpuUuid='') {
    if ($card.generic) { return ($gpuName -match [string]$card.namePattern) }
    # A run list pinned to one physical card (card.uuid, 2026-11-05) matches that card only, so a
    # second card of the same model falls through to the generic stock protocol. With no UUID to
    # compare (nvidia-smi gave none), a pinned list never matches.
    if ($null -ne $card.uuid -and [string]$card.uuid -ne $gpuUuid) { return $false }
    return ($gpuName -eq [string]$card.name)
}

# A generic sweep states its range as fractions of the table top, because the top is not known
# until the card is. Returns @(minMhz, maxMhz); a fixed sweep passes through unchanged.
function Resolve-SweepRange($step, [int]$tableTopMhz) {
    if ($null -ne $step.minPctOfTop) {
        return @([int][math]::Round($tableTopMhz * [double]$step.minPctOfTop),
                 [int][math]::Round($tableTopMhz * [double]$step.maxPctOfTop))
    }
    return @([int]$step.minMhz, [int]$step.maxMhz)
}

# The table top must not move INSIDE a session either: every suite and sweep grid is computed from
# it, so a move between two runs puts them on different grids (what cost D2 its verdict, across
# two days). Returns $null, or a sentence saying why the step must not start.
function Get-TableTopMoveProblem([int]$recordedTopMhz, [int]$currentTopMhz) {
    if ($recordedTopMhz -le 0 -or $recordedTopMhz -eq $currentTopMhz) { return $null }
    return ("The card's supported-clock table top moved from {0} MHz to {1} MHz during this " +
            "session. Later grids would not match earlier ones, so nothing more was run.") -f $recordedTopMhz, $currentTopMhz
}

# A sweep with an explicit target list (2026-11-05, section 23's E1 dense sweep) must have swept
# exactly that list, in the step's direction: its scorer refuses any other. Returns $null, or a
# sentence saying why the step failed.
function Get-SweepTargetProblem([string]$csvPath, $targets, [string]$direction) {
    $got=@(Import-Csv $csvPath | ForEach-Object { [int][double]$_.target_frequency_mhz })
    $want=@($targets | ForEach-Object { [int]$_ })
    if ($direction -eq 'descending') { $want=@($want | Sort-Object -Descending) } else { $want=@($want | Sort-Object) }
    if (($got -join ',') -eq ($want -join ',')) { return $null }
    return "Sweep CSV targets ($($got -join ',')) are not the plan's list in its order ($($want -join ',')): $csvPath"
}

# The witness voltage is the median over samples taken UNDER LOAD: those whose own core and memory
# clocks sit inside the witness's bounds, with a voltage read. Returns @{ voltage; count }, voltage
# $null when no sample qualifies; the caller requires at least four.
# WHY (2026-11-05, the RTX 3070's first live section 23 check): the median used to run over every
# sample after the first four. That witness's gemm took 17.3 minutes to start loading the card, so
# the median was the idle code (0.706 V) and the step failed, although all 86 of 87 loaded samples
# read 0.744 V, inside the stock bounds. The bounds were right; the sample selection was not.
function Get-WitnessVoltage($samples, $step) {
    $inBand=@($samples | Where-Object {
        $null -ne $_.voltage -and [double]$_.voltage -gt 0 -and
        [double]$_.core -ge [double]$step.coreMin -and [double]$_.core -le [double]$step.coreMax -and
        [double]$_.memory -ge [double]$step.memoryMin -and [double]$_.memory -le [double]$step.memoryMax
    } | ForEach-Object { [double]$_.voltage } | Sort-Object)
    if ($inBand.Count -eq 0) { return @{ voltage=$null; count=0 } }
    return @{ voltage=$inBand[[int][math]::Floor($inBand.Count/2)]; count=$inBand.Count }
}
