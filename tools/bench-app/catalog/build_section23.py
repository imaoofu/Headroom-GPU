"""Generate the section 23 run list for the RTX 3070: stock -> E1 dense -> E1 -> E2 -> stock.

Written 2026-11-05, after section 23 Amendments 1-3 were registered and BEFORE any session data.
Modelled on build_sessiond.py (the 3070 Ti's Session D), with the rules that came after it:
- every suite AND the dense sweep state their targets (targetsMhz), so nothing moves with the clock
  table (SCHEMA.md, 2026-09-30; the sweep form added to the engine 2026-11-05 for this run list);
- the suite grid is B2 A's 13 targets, 840-2100 MHz, 105 MHz apart;
- the dense sweep is Amendment 1's A2: 1440 down to 750 MHz, 30 MHz apart, 24 targets, descending;
- iterations are the calibrated counts of the stock session rtx3070-20261103 (gemm 120), fixed, so all
  four suites do the same work as each other and as that session;
- the profile store is pinned by the section hash of Profile1-Profile5, as snapshotted with P5
  (data/afterburner-profiles/rtx3070-20261104-p5-e1/, e53642e): P1 stock, P3 E2, P5 E1;
- Claude's window is minimized before each measured run, and HWiNFO logs at its configured interval;
- every log and sweep path carries {session} (2026-11-05), so a re-run attempt (A6) or a second check never
  meets the last run's files: the first live check's re-run stopped at its witness log, which had a fixed name.

Witnesses: every applied slot is identified by its VOLTAGE at two locked clocks, in its own short log.
A peak-core witness cannot do it on this card: unlocked `gemm` at stock is power-capped near 1650 MHz
(the 2026-11-04 stock soak's per-iteration peaks run 1665-1920), while E2 (P3) peaks at 1530-1620 in its
soak and its live base drifts up to +45 MHz, so the two would overlap; and P5 equals P1 from 800 mV up.
- 1155 MHz: stock reads 0.744 V in all 28 committed rtx3070-20261103 voltage extracts (0.750 when cool,
  Amendment 2); P5 needs its 768.75 mV point (762.5 mV if the live base rises +60 MHz). Bounds: stock and
  P3 0.735-0.756 V, P5 0.759-0.790 V.
- 1575 MHz: stock reads 0.838-0.850 V in those extracts; P3's decoded point there is 1031.25 mV
  (993.75-1043.75 across a -15 to +45 MHz drift, Amendment 1 A4). Bounds: stock and P5 0.825-0.870 V,
  P3 0.975-1.065 V. This is the lock E2's suite target A5 checks.
- memory under compute reads 6801 MHz (rtx3070-20261103): bounds 6700-7100 for every witness.
- AMENDMENT 4 (registered 2026-11-07, after attempt 2): P3's 1575 MHz witness runs `copy`, 9960 iterations
  (copy's suite count 2988 times the gemm witness's 400 / 120), with B2's band unchanged. Under P3, `gemm` at
  1575 hits the power-limit flag and falls back to ~1470 MHz (attempt 2, docs/section23/ATTEMPTS.md line 2);
  `copy` held 1575 at 1.019-1.025 V in the P3 build check (bench-session-20261107-200223). Every other witness
  is unchanged and still runs `gemm`.
- The revert witness (run after a failure, with no log) is unlocked and checks only that the card runs:
  1500-2100 MHz. It cannot tell P3 from stock; the cleanup run's two locked witnesses can.

Not checked by this run list: Afterburner's live curve (tools/afterburner/read_live_curve.py). The
voltage and peak-core witnesses check what the card does; the live read-back was done by hand for P5
(c2f3b41) and stays a manual check.
"""
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
WORKLOADS = 'copy reduce softmax layernorm bgemm32 bgemm64 bgemm128 bgemm256 bgemm1024 attention conv gemm'.split()
# rtx3070-20261103's calibration (bench-session-20261103-195831.json), gemm 120 as always.
ITERATIONS = [2988, 3099, 2495, 1933, 844, 1934, 2713, 2086, 558, 123, 377, 120]
SUITE_TARGETS = list(range(840, 2101, 105))            # B2 A
DENSE_TARGETS = list(range(750, 1441, 30))             # Amendment 1, A2 (swept descending)
HASH = 'DC2C45C54707ED31'
HASH_SECTIONS = ['Profile1', 'Profile2', 'Profile3', 'Profile4', 'Profile5']
MEMORY = (6700, 7100)
RUNNING = (1500, 2100)
# Volts at each lock, per slot: P1 stock, P5 E1, P3 E2.
LOCKS = (1155, 1575)
VOLTS = {1: {1155: (0.735, 0.756), 1575: (0.825, 0.870)},
         5: {1155: (0.759, 0.790), 1575: (0.825, 0.870)},
         3: {1155: (0.735, 0.756), 1575: (0.975, 1.065)}}
PREFIX = 'rtx3070-s23-'
STORE = ('profile store P1-P5 section hash dc2c45c54707ed31 (snapshot rtx3070-20261104-p5-e1, e53642e); '
         'driver 621.01; PL default 220 W; memory +0; IR off; Claude minimized; baseline under 5 pct')
SLOT = {'stock': 1, 'e1': 5, 'e2': 3}
SETTINGS = {
    'stock-1': 'STOCK P1, opening suite; ' + STORE + '; REGISTERED-PREDICTIONS 23 (B1, Amendments 1-3)',
    'e1-dense': ('E1 P5 as built: floor band 700-743.75 mV ending 915 MHz decoded (930 measured, build check '
                 '51c51ef), ramp +60 MHz per point 750-793.75 mV, stock from 800 mV; dense gemm 1440-750 MHz '
                 'DESCENDING, 30 MHz apart (Amendment 1, A2); ' + STORE + '; REGISTERED-PREDICTIONS 23'),
    'e1-2': ('E1 P5 as built (floor end 915 MHz decoded), the manipulation; ' + STORE
             + '; REGISTERED-PREDICTIONS 23'),
    'e2-3': ('E2 P3 as built, the control: lowered 0 to 330 MHz from 806.25 mV up, flat 1455 MHz 806.25-943.75 mV, '
             'top 1650 MHz; ' + STORE + '; REGISTERED-PREDICTIONS 23'),
    'stock-4': 'STOCK P1, closing suite after both edits; ' + STORE + '; REGISTERED-PREDICTIONS 23',
}


def step(identifier, kind, name, minutes=None, **fields):
    estimates = {'gate-power': 0.1, 'gate-quiet': 0.3, 'gate-hash': 0.1, 'gate-drift': 0.2,
                 'apply-profile': 0.2, 'live-curve': 0.1, 'witness': 1.5, 'hwinfo-start': 0.3, 'hwinfo-stop': 0.2,
                 'suite': 67, 'sweep': 13, 'human': 0.5, 'minimize-known-renderers': 0.1}
    return dict(id=identifier, type=kind, name=name,
                estimatedMinutes=minutes if minutes is not None else estimates[kind], **fields)


def run(identifier, name, why, minutes, steps, requires, group='section23'):
    return dict(id=identifier, name=name, why=why, minutes=minutes, priority=0, preselected=True,
                locked=True, requires=requires, group=group, finalRun=(identifier == 'cleanup'),
                steps=steps)


# Amendment 4: the one witness that does not run gemm 400. Keyed (slot, lock).
WITNESS_LOAD = {(3, 1575): ('copy', 9960)}


def witness(name, core, lock=0, voltage=None, workload='gemm', iterations=400):
    data = dict(workload=workload, iterations=iterations, coreMin=core[0], coreMax=core[1],
                memoryMin=MEMORY[0], memoryMax=MEMORY[1])
    if lock:
        data['lockMhz'] = lock
    if voltage:
        data['voltageMin'], data['voltageMax'] = voltage
    return step('witness', 'witness', name, **data)


def voltage_witnesses(slot, label):
    """The slot's voltage at both locks, in its own short log."""
    name = {1: 'stock (P1)', 5: 'E1 (P5)', 3: 'E2 (P3)'}[slot]
    steps = [step('witness-log-start', 'hwinfo-start', 'Start short witness voltage log',
                  path='kit:/results/hwinfo-{session}-' + label + '-witness.csv')]
    for lock in LOCKS:
        low, high = VOLTS[slot][lock]
        title = 'Locked %d MHz voltage witness for %s, %.3f-%.3f V' % (lock, name, low, high)
        workload, iterations = WITNESS_LOAD.get((slot, lock), ('gemm', 400))
        if workload != 'gemm':
            title += ', %s (Amendment 4)' % workload
        steps.append(dict(witness(title, (lock - 15, lock + 15), lock=lock, voltage=(low, high),
                                  workload=workload, iterations=iterations), id='witness-%d' % lock))
    return steps + [step('witness-log-stop', 'hwinfo-stop', 'Stop witness voltage log')]


def apply_and_witness(which, label):
    """Apply the slot, then identify it by voltage at both locks."""
    return ([step('profile', 'apply-profile', 'Apply profile P%d (%s)' % (SLOT[which], which), slot=SLOT[which])]
            + voltage_witnesses(SLOT[which], label))


def logged(label, measurement):
    return [step('minimize', 'minimize-known-renderers', 'Minimize Claude before measuring'),
            step('log-start', 'hwinfo-start', 'Start HWiNFO log', path='kit:/results/hwinfo-{session}-' + label + '.csv'),
            measurement,
            step('log-stop', 'hwinfo-stop', 'Stop HWiNFO log')]


def suite_run(identifier, which, title, why, requires):
    label = PREFIX + identifier
    collect = step('collect', 'suite', 'Collect 12-workload suite', label=label, settings=SETTINGS[identifier],
                   workloads=WORKLOADS, iterations=ITERATIONS, targetsMhz=SUITE_TARGETS,
                   expectedMemoryClockMhz=6801)
    return run(identifier, title, why, 70, apply_and_witness(which, label) + logged(label, collect), requires)


dense_label = PREFIX + 'e1-dense'
plan = dict(
    schemaVersion=1, title='RTX 3070 section 23: floor manipulation and control',
    # Retired 2026-11-09: attempt 3 was scored (docs/section23/ATTEMPTS.md), so the window offers section 24 instead.
    retired=True,
    volumeLabel='ESD-USB',
    minimizeKnownRenderers=['claude'],
    # Pinned to Raymond's card (its UUID in every session of rtx3070-20261103): a friend's RTX 3070 has
    # the same name and must be offered only the stock protocol (CLAUDE.md, the 2026-10-25 narrowing).
    card=dict(name='NVIDIA GeForce RTX 3070', uuid='GPU-RTX3070-UNIT1',
              minClockMhz=405, maxClockMhz=2100),
    revert=dict(slot=1, witness=dict(workload='gemm', iterations=400, coreMin=RUNNING[0], coreMax=RUNNING[1],
                                     memoryMin=MEMORY[0], memoryMax=MEMORY[1])),
    runs=[
        run('preflight', 'Preflight: profile store, stock, power, quiet card',
            'Reject a changed profile store, a raised power limit or a busy card before measuring.', 3, [
                step('profile-hash', 'gate-hash', 'Verify Afterburner P1-P5 are the snapshotted store',
                     path='C:/Program Files (x86)/MSI Afterburner/Profiles/VEN_10DE*.cfg', prefix=HASH,
                     sections=HASH_SECTIONS),
                step('profile', 'apply-profile', 'Apply profile P1 (stock)', slot=1),
                step('power', 'gate-power', 'Power limit 220 / 220 / 264 W (default)', limit=220, default=220, max=264),
                step('quiet', 'gate-quiet', 'Quiet pmon baseline and video engines', maxUtil=5),
                step('sensors', 'human', 'Confirm HWiNFO Sensors window',
                     instruction='HWiNFO has launched from the kit (if it was not already running). Open Sensors only and close any update popup. The run continues by itself once the Sensors window is detected; Continue also works.',
                     launchHwinfo=True),
            ] + voltage_witnesses(1, PREFIX + 'preflight'), requires=[], group=None),
        suite_run('stock-1', 'stock', 'Stock suite, opening', 'The baseline E1 and E2 are scored against.',
                  ['preflight']),
        run('e1-dense', 'E1 dense floor sweep, 1440-750 MHz descending',
            "Measures E1's floor end F', which M1 is scored against (B1, Amendment 1 A2).", 15,
            apply_and_witness('e1', dense_label) + logged(dense_label, step(
                'sweep', 'sweep', 'Dense gemm sweep on E1, 1440 down to 750 MHz, 24 targets',
                label=dense_label, workload='gemm', iterations=120, points=len(DENSE_TARGETS),
                direction='descending', targetsMhz=DENSE_TARGETS,
                output='kit:/results/{session}-' + dense_label, settings=SETTINGS['e1-dense'])),
            ['stock-1']),
        suite_run('e1-2', 'e1', 'E1 suite: the floor manipulation', 'M1 and M2.', ['e1-dense']),
        suite_run('e2-3', 'e2', 'E2 suite: the upper-curve control', 'C.', ['e1-2']),
        suite_run('stock-4', 'stock', 'Stock suite, closing', 'The scoreability gate.', ['e2-3']),
        run('cleanup', 'Verify stock and the power limit', 'End on stock, read back.', 2, [
                step('profile', 'apply-profile', 'Apply profile P1 (stock)', slot=1),
                step('power', 'gate-power', 'Power limit is still 220 W', limit=220, default=220, max=264),
            ] + voltage_witnesses(1, PREFIX + 'cleanup'), requires=['preflight'], group=None),
    ],
)
[stock4] = [r for r in plan['runs'] if r['id'] == 'stock-4']
stock4['steps'].append(step('stock-return', 'gate-drift', 'Check stock return across 12 workloads',
                            firstRun='stock-1', lastRun='stock-4', workloads=WORKLOADS,
                            maxMedianAbsPct=1.5, blocking=False))

# The CHECK list (2026-11-05): preflight, the E1 dense sweep and cleanup, live, before the session, to exercise
# on the real card what a dry run cannot (the UUID pin, the hash gate, HWiNFO voltage at the locked
# witnesses) and to put one real sweep through import_bench_session.py. It is a build check, not session
# data and not an attempt: its labels start rtx3070-s23check-, which score_section23.py does not read. The
# window never offers it (checkOnly); it is started with Start-BenchUnattended.ps1 -CatalogPath.
CHECK_PREFIX = 'rtx3070-s23check-'
check = json.loads(json.dumps(plan).replace(PREFIX, CHECK_PREFIX))
check['title'] = 'RTX 3070 section 23: CHECK ONLY (preflight, E1 dense sweep, cleanup), not session data'
check['checkOnly'] = True
check['runs'] = [r for r in check['runs'] if r['id'] in ('preflight', 'e1-dense', 'cleanup')]
for r in check['runs']:
    if r['id'] == 'e1-dense':
        r['requires'] = ['preflight']
        for s in r['steps']:
            if s['type'] == 'sweep':
                s['settings'] = 'BUILD CHECK, not section 23 session data; ' + s['settings']

# The AMENDMENT 4 CHECK (2026-11-07): the new P3 witness, live, alone, before attempt 3. Preflight, then apply P3
# and run its two witnesses exactly as the session's e2-3 does, then cleanup. Not session data, not an attempt;
# labels start rtx3070-s23a4check-, which score_section23.py does not read. Never offered (checkOnly).
A4_PREFIX = 'rtx3070-s23a4check-'
a4check = json.loads(json.dumps(plan).replace(PREFIX, A4_PREFIX))
a4check['title'] = 'RTX 3070 section 23: CHECK ONLY, the Amendment 4 P3 witness (copy at 1575 MHz), not session data'
a4check['checkOnly'] = True
_a4 = {r['id']: r for r in a4check['runs']}
a4check['runs'] = [_a4['preflight'],
                   run('e2-witness', 'E2 (P3) slot witnesses only, as e2-3 runs them',
                       "Exercise Amendment 4's copy witness live before attempt 3.", 5,
                       apply_and_witness('e2', A4_PREFIX + 'e2-witness'), ['preflight']),
                   _a4['cleanup']]

if __name__ == '__main__':
    (HERE / 'section23-rtx3070.json').write_text(json.dumps(plan, indent=2) + '\n', encoding='utf-8')
    (HERE / 'section23-rtx3070-check.json').write_text(json.dumps(check, indent=2) + '\n', encoding='utf-8')
    (HERE / 'section23-rtx3070-a4check.json').write_text(json.dumps(a4check, indent=2) + '\n', encoding='utf-8')
