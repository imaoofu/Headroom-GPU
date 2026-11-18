"""Generate a BUILD CHECK for the RTX 3070's E2 (P3) under load: not section 23 session data, not an attempt.

Written 2026-11-07, after attempt 2 stopped at e2-3/witness-1575: under P3 the locked 1575 MHz `gemm` witness ran at
1470 MHz / 0.800 V with HWiNFO's power-limit flag set (docs/section23/ATTEMPTS.md, line 2). Option 0 of
docs/agents/DRAFT-3070-section23-attempt3.md. It answers, before anything is amended, what neither attempt can:
- which of the twelve workloads hold 1365, 1470 and 1575 MHz under P3 at the stock 220 W limit;
- what voltage each one reads there. A5 is a median across the twelve suite workloads;
- whether the power-limit flag appears on the lighter workloads. That flag is in the HWiNFO log, not the sweep CSV.
Stock (P1) is run first at the same three targets in the same session, so the comparison is same-day, same-card.

Design, kept as close to the registered run list as the question allows (build_section23.py is reused, not copied):
- the same card pin, profile-store hash gate, power gate, quiet gate, HWiNFO step, revert and cleanup;
- the same twelve workloads and the same calibrated iteration counts (rtx3070-20261103, gemm 120);
- each workload is a `sweep` with explicit targets [1365, 1470, 1575], ascending. A `suite` would need at least ten
  targets (SCHEMA.md, 2026-09-30). A sweep records a lock it cannot hold as UNDERSHOT and continues
  (Invoke-FrequencySweep.ps1), so P3's expected miss at 1575 is recorded, not fatal;
- P3 gets only its 1155 MHz witness. The 1575 witness is what failed, and this check exists to measure that
  point, so it is dropped here. P3 reads the same 0.744 V as stock at 1155, so on this list the slot is identified
  by the hash gate and the profile apply, not by voltage. Say so wherever this check's data is used.
Labels start `rtx3070-s23p3check-`, which score_section23.py does not read. The window never offers it
(checkOnly); start it with Start-BenchUnattended.ps1 -CatalogPath. Needs Raymond's go in the 3070 PC chat.
"""
import importlib.util
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location('build_section23', HERE / 'build_section23.py')
b = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(b)

TARGETS = [1365, 1470, 1575]
PREFIX = 'rtx3070-s23p3check-'
NOTE = ('BUILD CHECK of E2 (P3) under load at 1365/1470/1575 MHz, not section 23 session data and not an attempt '
        '(DRAFT-3070-section23-attempt3.md option 0); ')
SETTINGS = {
    'stock': NOTE + 'STOCK P1, same-session reference; ' + b.STORE,
    'e2': NOTE + ('E2 P3 as built: lowered 0 to 330 MHz from 806.25 mV up, flat 1455 MHz 806.25-943.75 mV, '
                  'top 1650 MHz; ') + b.STORE,
}


def sweeps(which, label):
    steps = []
    for workload, iterations in zip(b.WORKLOADS, b.ITERATIONS):
        name = label + '-' + workload
        steps.append(b.step('sweep-' + workload, 'sweep', '%s at 1365, 1470, 1575 MHz' % workload, minutes=1.3,
                            label=name, workload=workload, iterations=iterations, points=len(TARGETS),
                            direction='ascending', targetsMhz=TARGETS,
                            output='kit:/results/{session}-' + name, settings=SETTINGS[which]))
    return steps


def slot_run(identifier, which, title, why, requires):
    label = PREFIX + identifier
    applied = b.apply_and_witness(which, label)
    if which == 'e2':
        applied = [s for s in applied if s['id'] != 'witness-1575']
    measured = ([b.step('minimize', 'minimize-known-renderers', 'Minimize Claude before measuring'),
                 b.step('log-start', 'hwinfo-start', 'Start HWiNFO log',
                        path='kit:/results/hwinfo-{session}-' + label + '.csv')]
                + sweeps(which, label)
                + [b.step('log-stop', 'hwinfo-stop', 'Stop HWiNFO log')])
    return b.run(identifier, title, why, 20, applied + measured, requires)


registered = json.loads(json.dumps(b.plan).replace(b.PREFIX, PREFIX))
by_id = {r['id']: r for r in registered['runs']}
plan = dict(registered)
plan['title'] = 'RTX 3070 section 23: CHECK ONLY, E2 (P3) under load at 1365-1575 MHz, not session data'
plan['checkOnly'] = True
plan['runs'] = [
    by_id['preflight'],
    slot_run('stock-ref', 'stock', 'Stock at 1365, 1470, 1575 MHz, twelve workloads',
             'Same-session stock reference for the P3 check.', ['preflight']),
    slot_run('e2-load', 'e2', 'E2 (P3) at 1365, 1470, 1575 MHz, twelve workloads',
             'Does E2 hold 1575 MHz, and at what voltage, at 220 W?', ['stock-ref']),
    by_id['cleanup'],
]

if __name__ == '__main__':
    (HERE / 'section23-rtx3070-p3check.json').write_text(json.dumps(plan, indent=2) + '\n', encoding='utf-8')
