"""No-GPU checks for Headroom Bench under Windows PowerShell 5.1 or PS 7."""
import contextlib
import copy
import csv
import datetime
import hashlib
import importlib.util
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
APP = ROOT / 'tools' / 'bench-app'
CATALOG = APP / 'catalog' / 'sessiond-3070ti.json'
SESSIONE = APP / 'catalog' / 'sessione-2060s.json'
SESSIOND2 = APP / 'catalog' / 'sessiond2-3070ti.json'
SESSIONE2 = APP / 'catalog' / 'sessione2-2060s.json'
NEWCARD = APP / 'catalog' / 'newcard-rtx40-50.json'
NEWCARD3070 = APP / 'catalog' / 'newcard-rtx3070.json'
SECTION23 = APP / 'catalog' / 'section23-rtx3070.json'
# The registered section 24 run list, pinned at registration (2026-11-09): SHA-256 of its canonical LF JSON.
SECTION24_SHA256 = '0ee63665a3fa551f27c7b3d83d04435fe89b2a3e9c44ae1811114b8bc69d317b'
# The registered section 25 run list, pinned at registration (2026-11-11): SHA-256 of its canonical LF JSON.
SECTION25_SHA256 = '15fff75ee84a0356f029a43a31b4bf7f0dfb98663e9899f9b4e166cf6a4d7736'
UUID3070 = 'GPU-RTX3070-UNIT1'
OTHER_UUID = 'GPU-FIXTURE-UNIT1'
PS = (shutil.which(os.environ['HEADROOM_TEST_PS']) if os.environ.get('HEADROOM_TEST_PS')
      else (shutil.which('powershell.exe') or shutil.which('pwsh')))


@unittest.skipUnless(PS, 'PowerShell is unavailable')
class BenchAppTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.dir = Path(self.temp.name)
        self.catalog = json.loads(CATALOG.read_text(encoding='utf-8'))
        self.mock = {
            'telemetry': [290, 290, 320, '610.88'],
            'quietUtil': 0, 'profileHash': 'A1159941DA541EB90123',
            'witnesses': {
                '1': {'core': 1763, 'memory': 9501},
                '2': {'core': 1395, 'memory': 9501},
                '3': {'core': 1500, 'memory': 9501},
            },
            'voltage': 0.850,
        }

    def write(self, name, value):
        path = self.dir / name
        path.write_text(json.dumps(value), encoding='utf-8')
        return path

    def ps(self, script, *args):
        cmd = [PS, '-NoProfile']
        if os.name == 'nt':
            cmd += ['-ExecutionPolicy', 'Bypass']
        cmd += ['-File', str(APP / script), *map(str, args)]
        return subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, timeout=40)

    def ps_command(self, command):
        cmd = [PS, '-NoProfile']
        if os.name == 'nt':
            cmd += ['-ExecutionPolicy', 'Bypass']
        return subprocess.run(cmd + ['-Command', command], cwd=ROOT,
                              capture_output=True, text=True, timeout=40)

    def display(self, expression, plan=None, record=None):
        helper = str(APP / 'Bench-Display.ps1').replace("'", "''")
        prefix = f". '{helper}'; "
        if plan is not None:
            path = str(self.write('display-plan.json', plan)).replace("'", "''")
            prefix += f"$plan=Get-Content '{path}' -Raw | ConvertFrom-Json; "
        if record is not None:
            path = str(self.write('display-record.json', record)).replace("'", "''")
            prefix += f"$record=Get-Content '{path}' -Raw | ConvertFrom-Json; "
        proc = self.ps_command(prefix + expression + ' | ConvertTo-Json -Depth 12 -Compress')
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        return json.loads(proc.stdout)

    def engine(self, plan=None, session=None, resume=False):
        plan = plan or self.catalog
        session = session or self.dir / 'session.json'
        plan_path = self.write('plan.json', plan)
        mock_path = self.write('mock.json', self.mock)
        args = ['-PlanPath', plan_path, '-SessionPath', session,
                '-MockPath', mock_path, '-DryRun']
        if resume:
            args.append('-Resume')
        proc = self.ps('Run-Plan.ps1', *args)
        record = json.loads(session.read_text(encoding='utf-8')) if session.exists() else None
        return proc, record

    def validate(self, plan):
        path = self.write('invalid.json', plan)
        return self.ps('Test-Plan.ps1', '-PlanPath', path)

    def card_matches_many(self, cases):
        """Run every name/pattern pair in a fresh scope, sharing only shell startup."""
        manifest = self.write('card-match-cases.json', dict(cases=[
            dict(id=i, name=name, pattern=pattern) for i, (name, pattern) in enumerate(cases)]))
        quoted = str(manifest).replace("'", "''")
        helper = str(APP / 'Card-Checks.ps1').replace("'", "''")
        command = (f"$inputCases=Get-Content -LiteralPath '{quoted}' -Raw -Encoding UTF8 | ConvertFrom-Json; "
                   "$rows=@(foreach($case in @($inputCases.cases)){ & { param($case) "
                   f". '{helper}'; "
                   "$card=[pscustomobject]@{generic=$true; namePattern=$case.pattern}; "
                   "$answer=if(Test-CardMatches $case.name $card){'yes'}else{'no'}; "
                   "[pscustomobject]@{id=[int]$case.id; output=$answer} "
                   "} $case }); @{cases=$rows} | ConvertTo-Json -Depth 8 -Compress")
        proc = self.ps_command(command)
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        rows = json.loads(proc.stdout)['cases']
        self.assertEqual([row['id'] for row in rows], list(range(len(cases))))
        return [subprocess.CompletedProcess(proc.args, 0, row['output'], '') for row in rows]

    def validate_many(self, plans):
        """Batch the real validator entrypoint; each script retains its own scope/exit code."""
        cases = [dict(id=i, path=str(self.write('invalid-%d.json' % i, plan)))
                 for i, plan in enumerate(plans)]
        manifest = str(self.write('validation-cases.json', dict(cases=cases))).replace("'", "''")
        validator = str(APP / 'Test-Plan.ps1').replace("'", "''")
        command = (f"$inputCases=Get-Content -LiteralPath '{manifest}' -Raw -Encoding UTF8 | ConvertFrom-Json; "
                   "$rows=@(foreach ($case in @($inputCases.cases)) { & { param($case) "
                   "$global:LASTEXITCODE=0; "
                   f"$lines=@(& '{validator}' -PlanPath $case.path 2>&1 3>&1 4>&1 5>&1 6>&1); "
                   "$code=$global:LASTEXITCODE; "
                   "[pscustomobject]@{id=[int]$case.id; code=[int]$code; output=($lines | Out-String)} "
                   "} $case }); @{cases=$rows} | ConvertTo-Json -Depth 8 -Compress")
        cmd = [PS, '-NoProfile']
        if os.name == 'nt':
            cmd += ['-ExecutionPolicy', 'Bypass']
        # Keep the original 40 s cold-start ceiling for this single launch.
        # Validator bodies do no waits or external work; batching must not multiply hang time.
        proc = subprocess.run(cmd + ['-Command', command], cwd=ROOT,
                              capture_output=True, text=True, timeout=40)
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        rows = json.loads(proc.stdout)['cases']
        self.assertEqual([row['id'] for row in rows], list(range(len(cases))))
        return [subprocess.CompletedProcess(cmd, row['code'], row['output'], '') for row in rows]

    def test_full_passing_preselected_catalog(self):
        proc, record = self.engine()
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertEqual(record['status'], 'PASS')
        self.assertEqual(len(record['steps']), 63)
        self.assertEqual(record['selectedRuns'], [r['id'] for r in self.catalog['runs']])
        self.assertEqual(record['revert']['coreMhz'], 1763)
        # Unattended (2026-09-24): no end-of-session prompt, so nothing waits for a person.
        self.assertIsNone(self.catalog.get('afterRevertHuman'))
        self.assertFalse(record['afterRevertHumanCompleted'])
        self.assertTrue(record['finalState']['logging']['stoppedVerified'])
        self.assertTrue(record['finalState']['clocks']['verified'])
        self.assertEqual(record['finalState']['clocks']['readbackSmClockMhz'], 1763)
        self.assertTrue(record['finalState']['processes']['verified'])

    def test_sensors_step_passes_itself_when_sensors_window_detected(self):
        # Suggested by Raymond 2026-09-23: with HWiNFO's Sensors window up, run start to finish
        # untouched. Default (not detected) records the operator; detected records auto.
        proc, record = self.engine()
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        sensors = [s for s in record['steps'] if s['key'] == 'preflight/sensors'][0]
        self.assertEqual(sensors['witness'], {'acknowledged': True, 'confirmedBy': 'operator'})
        self.mock['sensorsReady'] = True
        proc, record = self.engine(session=self.dir / 'auto.json')
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        sensors = [s for s in record['steps'] if s['key'] == 'preflight/sensors'][0]
        self.assertEqual(sensors['witness'], {'acknowledged': True, 'confirmedBy': 'auto'})
        # Wait-Human now returns a value; no other step may pick it up as stray output.
        for step in record['steps']:
            self.assertNotIn('operator', json.dumps(step['witness']) if step['key'] != 'preflight/sensors' else '')

    def test_section8_runs_follow_the_registered_bracket(self):
        # REGISTERED-PREDICTIONS section 8 (2026-09-23): the extras must run only after stock-4
        # closes 4a/4b, so they cannot change how the registered suites are scored.
        ids = [r['id'] for r in self.catalog['runs']]
        extras = ['finefloor-pair', 'edit1-finefloor', 'edit1-5', 'stock-6']
        self.assertEqual(ids[:5], ['preflight', 'stock-1', 'edit1-2', 'edit2-3', 'stock-4'])
        self.assertEqual([i for i in ids if i in extras], extras)
        self.assertTrue(all(ids.index(e) > ids.index('stock-4') for e in extras))
        self.assertEqual(ids[-1], 'cleanup')
        runs = {r['id']: r for r in self.catalog['runs']}
        self.assertEqual(runs['finefloor-pair']['requires'], ['stock-4'])
        gate = [s for s in runs['stock-6']['steps'] if s['type'] == 'gate-drift'][0]
        self.assertEqual((gate['firstRun'], gate['lastRun']), ('stock-4', 'stock-6'))
        labels = [s.get('label') for r in self.catalog['runs'] for s in r['steps'] if s.get('label')]
        self.assertEqual(len(labels), len(set(labels)))

    @unittest.skipUnless(os.name == 'nt', 'Windows file-sharing semantics')
    def test_session_save_survives_a_reader_holding_the_file(self):
        # Session D stopped at step 27 on 2026-09-24: "Cannot create a file when that file already
        # exists". Move-Item -Force over a file another process holds open fails with exactly that;
        # Write-FileAtomic retries until the reader lets go.
        target = self.dir / 'session.json'
        target.write_text('{"old":1}', encoding='utf-8')
        path = str(target).replace("'", "''")
        hold = (f"$f=[IO.File]::Open('{path}','Open','Read','ReadWrite'); "
                "Start-Sleep -Milliseconds 1500; $f.Close()")
        args = [PS, '-NoProfile', '-ExecutionPolicy', 'Bypass', '-Command']
        reader = subprocess.Popen(args + [hold])
        self.addCleanup(reader.wait)
        time.sleep(0.8)
        helper = str(APP / 'Write-Atomic.ps1').replace("'", "''")
        old = self.ps_command(f"Set-Content -LiteralPath '{path}.tmp' -Value 'x'; "
                              f"try {{ Move-Item -LiteralPath '{path}.tmp' -Destination '{path}' -Force -ErrorAction Stop; 'ok' }} "
                              "catch { 'FAILED: ' + $_.Exception.Message }")
        self.assertIn('already exists', old.stdout)
        reader.wait()
        (self.dir / 'session.json.tmp').unlink(missing_ok=True)
        reader = subprocess.Popen(args + [hold])
        self.addCleanup(reader.wait)
        time.sleep(0.8)
        new = self.ps_command(f". '{helper}'; $n=Write-FileAtomic '{path}' '{{\"new\":2}}'; "
                              f"'attempts=' + $n + ' tmp=' + (Test-Path '{path}.tmp')")
        self.assertEqual(new.returncode, 0, new.stdout + new.stderr)
        self.assertIn('tmp=False', new.stdout)
        self.assertGreater(int(new.stdout.split('attempts=')[1].split()[0]), 1)
        reader.wait()
        self.assertEqual(target.read_text(encoding='utf-8'), '{"new":2}')

    def test_suite_top_guard_refuses_a_moved_clock_table(self):
        # Session D2 (2026-09-25): the 3070 Ti's table top moved 2115 -> 2130 overnight, the grid
        # moved with it, and 8d became NOT SCOREABLE. A catalog that states its table top refuses.
        helper = str(APP / 'Card-Checks.ps1').replace("'", "''")
        def problem(top, card_json):
            proc = self.ps_command(f". '{helper}'; $card='{card_json}' | ConvertFrom-Json; "
                                   f"$r=Get-SuiteTopProblem {top} $card; if ($null -eq $r) {{ 'NONE' }} else {{ $r }}")
            self.assertEqual(proc.returncode, 0, proc.stderr)
            return proc.stdout.strip()
        self.assertEqual(problem(2115, '{"suiteTopClockMhz":2115}'), 'NONE')
        moved = problem(2130, '{"suiteTopClockMhz":2115}')
        self.assertIn('tops out at 2130 MHz, not the 2115 MHz', moved)
        self.assertEqual(problem(2130, '{"name":"no pin"}'), 'NONE')
        plan = json.loads(SESSIONE.read_text(encoding='utf-8'))
        self.assertEqual(plan['card']['suiteTopClockMhz'], 2115)
        bad = copy.deepcopy(plan)
        bad['card']['suiteTopClockMhz'] = 5
        self.assertNotEqual(self.validate(bad).returncode, 0)

    # ---- Session D2, RTX 3070 Ti, REGISTERED-PREDICTIONS 8d (2026-09-25) --------------------

    def test_sessiond2_is_current_and_runs_through_unattended(self):
        spec = importlib.util.spec_from_file_location('build_sessiond2', APP / 'catalog' / 'build_sessiond2.py')
        builder = importlib.util.module_from_spec(spec)
        sys.path.insert(0, str(APP / 'catalog'))
        try:
            spec.loader.exec_module(builder)
        finally:
            sys.path.remove(str(APP / 'catalog'))
        plan = json.loads(SESSIOND2.read_text(encoding='utf-8'))
        self.assertEqual(json.loads(json.dumps(builder.plan)), plan, 'rerun build_sessiond2.py')
        self.assertEqual([r['id'] for r in plan['runs']], ['preflight', 'stock-7', 'edit2-8', 'stock-9', 'cleanup'])
        runs = {r['id']: r for r in plan['runs']}
        # The same preflight as Session D, so the same store hash, BIOS gate and stock witness.
        self.assertEqual(runs['preflight']['steps'], self.catalog['runs'][0]['steps'])
        self.assertEqual([s['slot'] for s in runs['edit2-8']['steps'] if s['type'] == 'apply-profile'], [3])
        for identifier in ('stock-7', 'edit2-8', 'stock-9'):
            collect = [s for s in runs[identifier]['steps'] if s['type'] == 'suite'][0]
            self.assertEqual(collect['label'], 'rtx3070ti-sessiond-' + identifier)
            self.assertEqual(collect['iterations'], self.catalog['runs'][1]['steps'][3]['iterations'])
        gate = [s for s in runs['stock-9']['steps'] if s['type'] == 'gate-drift'][0]
        self.assertEqual((gate['firstRun'], gate['lastRun'], gate['blocking']), ('stock-7', 'stock-9', False))
        self.assertIsNone(plan.get('afterRevertHuman'))
        self.assertTrue(all(r['preselected'] for r in plan['runs']))
        # Unattended: with the Sensors window already open, nothing waits for a person.
        self.mock['sensorsReady'] = True
        proc, record = self.engine(plan)
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertEqual(record['status'], 'PASS')
        sensors = [s for s in record['steps'] if s['key'] == 'preflight/sensors'][0]
        self.assertEqual(sensors['witness']['confirmedBy'], 'auto')

    def test_one_active_catalog_per_card(self):
        # The window opens the only active run list for its card with no picker. Two active lists
        # for one card would open a picker whose first entry may be the wrong session.
        active = {}
        for path in sorted((APP / 'catalog').glob('*.json')):
            plan = json.loads(path.read_text(encoding='utf-8'))
            # A check-only list (2026-11-05) is never offered by the window, like a retired one.
            if not plan.get('retired') and not plan.get('checkOnly'):
                active.setdefault(plan['card']['name'], []).append(path.name)
        # The RTX 3070's one card-specific list is section 25's since 2026-11-11 (section 24 retired, its
        # attempt 1 scored as the result; section 23 retired 2026-11-09); check lists are not offered.
        self.assertEqual(active['NVIDIA GeForce RTX 3070'], ['section25-rtx3070.json'])
        window = (APP / 'Bench-Window.ps1').read_text(encoding='utf-8')
        self.assertIn('$candidate.retired -or $candidate.checkOnly -or', window)
        # The 3070 Ti's sessions are all collected (D2 retired 2026-09-25), so it has none.
        self.assertNotIn('NVIDIA GeForce RTX 3070 Ti', active)
        # Session E is collected (retired 2026-09-27); its re-run E2 is the one active list.
        self.assertEqual(active['NVIDIA GeForce RTX 2060 SUPER'], ['sessione2-2060s.json'])
        # Two generic run lists since 2026-10-25 (RTX 40/50, and the RTX 3070), offered only where no
        # card-specific one exists. Their name patterns do not overlap; the 3070 test checks that.
        generic = sorted(path.name for path in (APP / 'catalog').glob('*.json')
                         if json.loads(path.read_text(encoding='utf-8'))['card'].get('generic'))
        self.assertEqual(generic, ['newcard-rtx3070.json', 'newcard-rtx40-50.json'])
        self.assertTrue(all(len(names) == 1 for names in active.values()), active)

    # ---- Session E, RTX 2060 Super (2026-09-24; P2 changed 2026-09-27) ----------------------
    # P2 was a curve edit below 0.669 V, which Afterburner would not build; it is now a -165 MHz
    # whole-curve offset (REGISTERED-PREDICTIONS §4d, Amendment 2). An unlocked witness cannot see
    # either, so the witnesses are locked-clock voltage checks. The mock keys them "slot@lock".

    def sessione(self):
        plan = json.loads(SESSIONE.read_text(encoding='utf-8'))
        mock = {
            'telemetry': [175, 175, 185, '616.92'], 'quietUtil': 0, 'voltage': 0.644,
            'witnesses': {
                '1': {'core': 1618, 'memory': 6801},
                '1@1065': {'core': 1065, 'memory': 6801, 'voltage': 0.644},
                '2@1065': {'core': 1065, 'memory': 6801, 'voltage': 0.681},
                '2@1275': {'core': 1275, 'memory': 6801, 'voltage': 0.744},
            },
        }
        return plan, mock

    def test_sessione_catalog_is_current_and_runs_through(self):
        spec = importlib.util.spec_from_file_location('build_sessione', APP / 'catalog' / 'build_sessione.py')
        builder = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(builder)
        plan, self.mock = self.sessione()
        self.assertEqual(json.loads(json.dumps(builder.plan)), plan, 'rerun build_sessione.py')
        self.assertEqual(plan['card']['name'], 'NVIDIA GeForce RTX 2060 SUPER')
        self.assertEqual([r['id'] for r in plan['runs']],
                         ['preflight', 'e1-desc', 'stock-1', 'offset-2', 'stock-3', 'cleanup'])
        runs = {r['id']: r for r in plan['runs']}
        sweep = [s for s in runs['e1-desc']['steps'] if s['type'] == 'sweep'][0]
        self.assertEqual((sweep['minMhz'], sweep['maxMhz'], sweep['points'], sweep['direction'],
                          sweep['iterations']), (900, 1140, 13, 'descending', 120))
        for identifier in ('stock-1', 'offset-2', 'stock-3'):
            collect = [s for s in runs[identifier]['steps'] if s['type'] == 'suite'][0]
            # 4c's baseline came from the 09-12 suite; its counts are reused, never re-derived.
            self.assertEqual(collect['iterations'], [2936, 3180, 2377, 1628, 1163, 2986, 1935, 1076, 297, 88, 223, 120])
            self.assertEqual(collect['expectedMemoryClockMhz'], 7000)
        proc, record = self.engine(plan)
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertEqual(record['status'], 'PASS')
        self.assertEqual(record['revert']['coreMhz'], 1618)

    def test_sessione_offset_missing_below_700_mv_stops_before_its_suite(self):
        # An offset that moved only the points the editor exposes leaves 1065 on stock's 0.644 V.
        plan, self.mock = self.sessione()
        self.mock['witnesses']['2@1065']['voltage'] = 0.644
        proc, record = self.engine(plan)
        self.assertNotEqual(proc.returncode, 0)
        failed = [s['key'] for s in record['steps'] if s['verdict'] == 'FAIL']
        self.assertEqual(failed, ['offset-2/witness'])
        self.assertNotIn('offset-2/collect', [s['key'] for s in record['steps']])

    def test_sessione_offset_live_in_the_stock_slot_stops_e1(self):
        # E1 measures the stock floor, so it must not run with the offset live.
        plan, self.mock = self.sessione()
        self.mock['witnesses']['1@1065']['voltage'] = 0.681
        proc, record = self.engine(plan)
        self.assertNotEqual(proc.returncode, 0)
        self.assertIn('e1-desc/witness', [s['key'] for s in record['steps'] if s['verdict'] == 'FAIL'])
        self.assertNotIn('e1-desc/sweep', [s['key'] for s in record['steps']])

    def test_sessione_offset_missing_on_the_upper_curve_stops(self):
        # Stock's 0.694 V at 1275: the offset did not shift the upper curve.
        plan, self.mock = self.sessione()
        self.mock['witnesses']['2@1275']['voltage'] = 0.694
        proc, record = self.engine(plan)
        self.assertNotEqual(proc.returncode, 0)
        self.assertIn('offset-2/witness-above', [s['key'] for s in record['steps'] if s['verdict'] == 'FAIL'])

    # ---- Session E2, the 4c-offset re-run on a fixed target list (2026-09-27) -----------------
    # Session E's offset suite shifted its grid because the offset moved the clock table's top
    # (2115 -> 2100). E2 gives every suite the same explicit 12-target list, so the table may move.

    def sessione2(self):
        plan = json.loads(SESSIONE2.read_text(encoding='utf-8'))
        _, mock = self.sessione()
        mock['witnesses']['2@1065']['voltage'] = 0.681
        mock['witnesses']['2@1275']['voltage'] = 0.744
        return plan, mock

    def test_sessione2_is_current_and_runs_with_a_moving_table(self):
        spec = importlib.util.spec_from_file_location('build_sessione2', APP / 'catalog' / 'build_sessione2.py')
        builder = importlib.util.module_from_spec(spec)
        sys.path.insert(0, str(APP / 'catalog'))
        try:
            spec.loader.exec_module(builder)
        finally:
            sys.path.pop(0)
        plan, self.mock = self.sessione2()
        self.assertEqual(json.loads(json.dumps(builder.plan)), plan, 'rerun build_sessione2.py')
        self.assertEqual([r['id'] for r in plan['runs']],
                         ['preflight', 'stock-4', 'offset-5', 'stock-6', 'cleanup'])
        runs = {r['id']: r for r in plan['runs']}
        for identifier in ('stock-4', 'offset-5', 'stock-6'):
            collect = [s for s in runs[identifier]['steps'] if s['type'] == 'suite'][0]
            self.assertEqual(collect['targetsMhz'], list(range(855, 2011, 105)))
            self.assertEqual(collect['iterations'], [2936, 3180, 2377, 1628, 1163, 2986, 1935, 1076, 297, 88, 223, 120])
        # The table top moves under the offset, as it did in Session E; explicit targets run anyway.
        self.mock['tableTopSequence'] = [2115, 2100, 2115]
        proc, record = self.engine(plan)
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertEqual(record['status'], 'PASS')

    def test_sessione2_without_its_list_would_stop_at_the_offset_suite(self):
        # The same plan with the offset suite's list removed is Session E's design: a derived grid,
        # and the newer engine's mid-session check refuses when the table top moves.
        plan, self.mock = self.sessione2()
        for step in [r for r in plan['runs'] if r['id'] == 'offset-5'][0]['steps']:
            step.pop('targetsMhz', None)
        # Since 2026-09-30 the validator refuses this plan outright (see the explicit-target test
        # below). The exemption a pre-rule run list carries lets this test still reach the engine's
        # own mid-session check, which is the second line of defence.
        plan['card']['legacyDerivedGrids'] = 'test: a derived grid, as Session E had'
        self.mock['tableTopSequence'] = [2115, 2100]
        proc, record = self.engine(plan)
        self.assertNotEqual(proc.returncode, 0)
        failed = [s for s in record['steps'] if s['verdict'] == 'FAIL']
        self.assertEqual([s['key'] for s in failed], ['offset-5/collect'])
        self.assertIn('moved from 2115 MHz to 2100 MHz', failed[0]['error'])

    def test_validator_requires_explicit_targets_with_a_profile(self):
        # Rule of 2026-09-30: a derived grid moved under two registered tests (3070 Ti D2 overnight,
        # 2060 Super Session E under an offset), so a known-card run list that applies a profile must
        # give every suite targetsMhz, or carry card.legacyDerivedGrids with a stated reason.
        plan, _ = self.sessione2()
        derived = copy.deepcopy(plan)
        for step in [r for r in derived['runs'] if r['id'] == 'offset-5'][0]['steps']:
            step.pop('targetsMhz', None)
        blank = copy.deepcopy(derived)
        blank['card']['legacyDerivedGrids'] = '   '
        unneeded = copy.deepcopy(plan)
        unneeded['card']['legacyDerivedGrids'] = 'not needed'
        stripped = copy.deepcopy(self.catalog)
        stripped['card'].pop('legacyDerivedGrids')
        generic = json.loads(NEWCARD.read_text(encoding='utf-8'))
        generic_unneeded = copy.deepcopy(generic)
        generic_unneeded['card']['legacyDerivedGrids'] = 'not needed'
        results = self.validate_many([plan, derived, blank, unneeded, self.catalog,
                                      stripped, generic, generic_unneeded])
        proc = results[0]
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)   # every suite explicit
        proc = results[1]
        self.assertNotEqual(proc.returncode, 0)
        self.assertIn('every suite must state its targets', proc.stdout)
        self.assertIn('Suites without them:', proc.stdout)
        self.assertNotEqual(results[2].returncode, 0, 'a blank reason is not an exemption')
        proc = results[3]
        self.assertNotEqual(proc.returncode, 0)
        self.assertIn('has none that need it', proc.stdout)
        # Session D carries the exemption, and loses validity without it.
        self.assertEqual(results[4].returncode, 0)
        self.assertNotEqual(results[5].returncode, 0)
        # The generic stock-only list has no profile, so it needs no exemption and may not carry one.
        self.assertEqual(results[6].returncode, 0)
        self.assertNotEqual(results[7].returncode, 0)

    def test_generic_list_needs_its_stock_only_power_gate(self):
        # GPT Job 88, R2: ordinary gates with any three positive values used to validate.
        def gates(plan):
            return [s for run in plan['runs'] for s in run['steps'] if s['type'] == 'gate-power']
        plan = json.loads(NEWCARD.read_text(encoding='utf-8'))
        self.assertTrue(gates(plan) and all(s.get('stockOnly') for s in gates(plan)))
        for step in gates(plan):
            step.pop('stockOnly'); step.update(limit=200, default=180, max=200)
        proc = self.validate(plan)
        self.assertNotEqual(proc.returncode, 0)
        self.assertIn('only stockOnly power gates', proc.stdout + proc.stderr)
        plan = json.loads(NEWCARD.read_text(encoding='utf-8'))
        for step in gates(plan):
            keep = step['id']
            step.clear(); step.update(id=keep, type='gate-quiet', name='Quiet', estimatedMinutes=0.3, maxUtil=10)
        proc = self.validate(plan)
        self.assertNotEqual(proc.returncode, 0)
        self.assertIn('stockOnly power gate before any measurement', proc.stdout + proc.stderr)

    def test_sessione2_offset_missing_below_700_mv_stops(self):
        plan, self.mock = self.sessione2()
        self.mock['witnesses']['2@1065']['voltage'] = 0.644
        proc, record = self.engine(plan)
        self.assertNotEqual(proc.returncode, 0)
        self.assertEqual([s['key'] for s in record['steps'] if s['verdict'] == 'FAIL'], ['offset-5/witness'])

    # ---- The generic new-card protocol, REGISTERED-PREDICTIONS 11 (2026-09-25) ---------------
    # Written before any card is known; stock only by construction.

    def newcard(self):
        plan = json.loads(NEWCARD.read_text(encoding='utf-8'))
        mock = {'telemetry': [165, 165, 180, '617.14'], 'quietUtil': 0, 'tableTop': 3090,
                'uuid': 'GPU-aaaa', 'witnesses': {'1': {'core': 2600, 'memory': 14001}}}
        return plan, mock

    def test_newcard_catalog_is_current_and_runs_through(self):
        spec = importlib.util.spec_from_file_location('build_newcard', APP / 'catalog' / 'build_newcard.py')
        builder = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(builder)
        plan, self.mock = self.newcard()
        self.assertEqual(json.loads(json.dumps(builder.CATALOGS['newcard-rtx40-50.json'])), plan,
                         'rerun build_newcard.py')
        self.assertTrue(plan['card']['generic'])
        self.assertIsNone(plan['revert'])
        self.assertEqual([r['id'] for r in plan['runs']],
                         ['preflight', 'calibrate', 'dense-asc', 'dense-desc', 'suite', 'cleanup'])
        self.mock['calibration'] = 250
        proc, record = self.engine(plan)
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertEqual(record['status'], 'PASS')
        self.assertIsNone(record['revert'])
        self.assertEqual(record['supportedClockRange'][1], 3090)
        self.assertEqual(record['calibration']['iterations'], [250] * 11)
        steps = {s['key']: s for s in record['steps']}
        # 40-80% of a 3090 MHz table top, resolved at run time.
        for key in ('dense-asc/sweep', 'dense-desc/sweep'):
            self.assertEqual((steps[key]['witness']['minMhz'], steps[key]['witness']['maxMhz']), (1236, 2472))
        # Calibrated counts for eleven workloads, gemm at its default 120, in suite order.
        self.assertEqual(steps['suite/collect']['witness']['iterations'], [250] * 11 + [120])
        # {session} makes every log path this session's own.
        logs = [s['witness']['path'] for s in record['steps'] if s['type'] == 'hwinfo-start']
        self.assertEqual(len(logs), 3)
        self.assertTrue(all('hwinfo-session-newcard-' in p for p in logs), logs)

    def test_newcard_card_pattern_takes_40_and_50_series_only(self):
        plan, _ = self.newcard()
        pattern = plan['card']['namePattern']
        names = {'NVIDIA GeForce RTX 5060 Ti': True, 'NVIDIA GeForce RTX 4060': True,
                 'NVIDIA GeForce RTX 4070 Ti SUPER': True, 'NVIDIA GeForce RTX 5060': True,
                 'NVIDIA GeForce RTX 3070 Ti': False, 'NVIDIA GeForce RTX 2060 SUPER': False,
                 'NVIDIA GeForce RTX 4060 Laptop GPU': False}
        results = self.card_matches_many([(name, pattern) for name in names])
        for (name, expected), proc in zip(names.items(), results):
            self.assertEqual(proc.stdout.strip(), 'yes' if expected else 'no', name)

    def test_unattended_start_builds_the_catalogs_plan_exactly(self):
        # Start-BenchUnattended.ps1 is the Start button with nobody there: preselected runs in catalog
        # order, no customization. -PlanOnly against the repository's own bench-app stops before any
        # engine starts.
        for catalog in (NEWCARD, NEWCARD3070):
            results = self.dir / ('results-' + catalog.stem)
            proc = self.ps('Start-BenchUnattended.ps1', '-CatalogPath', catalog, '-KitRoot', ROOT,
                           '-ResultsRoot', results, '-PlanOnly')
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            self.assertIn('nothing was started', proc.stdout)
            plans = list(results.glob('bench-plan-*.json'))
            self.assertEqual(len(plans), 1)
            plan = json.loads(plans[0].read_text(encoding='utf-8-sig'))
            source = json.loads(catalog.read_text(encoding='utf-8'))
            self.assertEqual(plan['customizations'], [])
            self.assertEqual([r['id'] for r in plan['runs']],
                             [r['id'] for r in source['runs'] if r['preselected']])
            self.assertEqual(plan['title'], source['title'])
            self.assertFalse(list(results.glob('bench-session-*')), 'PlanOnly must not create a session')
        proc = self.ps('Start-BenchUnattended.ps1', '-CatalogPath', 'relative.json', '-KitRoot', ROOT, '-PlanOnly')
        self.assertEqual(proc.returncode, 3, 'a relative catalog path is refused')

    def test_newcard3070_is_the_same_protocol_for_the_3070_only(self):
        # The RTX 3070 amendment to section 11 (2026-10-25): the RTX 40/50 run list exactly, except the
        # settings string each measurement records, and a pattern that takes the 3070 and nothing else.
        spec = importlib.util.spec_from_file_location('build_newcard', APP / 'catalog' / 'build_newcard.py')
        builder = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(builder)
        plan = json.loads(NEWCARD3070.read_text(encoding='utf-8'))
        self.assertEqual(json.loads(json.dumps(builder.CATALOGS['newcard-rtx3070.json'])), plan,
                         'rerun build_newcard.py')
        self.assertEqual(self.validate(plan).returncode, 0)
        base = json.loads(NEWCARD.read_text(encoding='utf-8'))
        def without_settings(p):
            p = copy.deepcopy(p)
            for run in p['runs']:
                for step in run['steps']:
                    step.pop('settings', None)
            return p['runs']
        self.assertEqual(without_settings(plan), without_settings(base))
        settings = [s['settings'] for run in plan['runs'] for s in run['steps'] if 'settings' in s]
        self.assertEqual(len(settings), 3)
        self.assertTrue(all('RTX 3070 amendment' in s and 'STOCK' in s for s in settings), settings)
        names = {'NVIDIA GeForce RTX 3070': (True, False), 'NVIDIA GeForce RTX 3070 Ti': (False, False),
                 'NVIDIA GeForce RTX 3070 Laptop GPU': (False, False), 'NVIDIA GeForce RTX 3060': (False, False),
                 'NVIDIA GeForce RTX 4070 Ti': (False, True), 'NVIDIA GeForce RTX 5060 Ti': (False, True)}
        patterns = [p['card']['namePattern'] for p in (plan, base)]
        results = iter(self.card_matches_many([(name, pattern) for name in names for pattern in patterns]))
        for name, expected in names.items():
            got = []
            for pattern in patterns:
                proc = next(results)
                got.append(proc.stdout.strip() == 'yes')
            self.assertEqual(tuple(got), expected, name)

    # ---- Section 23, RTX 3070 (2026-11-05, Amendments 1-3) -----------------------------------
    # Stock and E1 (P5) are equal from 800 mV up, so both carry a locked 1155 MHz voltage witness;
    # E2 (P3) is told apart by its peak core. The list is pinned to Raymond's card by UUID.

    def section23(self):
        plan = json.loads(SECTION23.read_text(encoding='utf-8'))
        mock = {
            'telemetry': [220, 220, 264, '621.01'], 'quietUtil': 0, 'voltage': 0.744,
            'uuid': UUID3070, 'sensorsReady': True,
            'profileHash': 'DC2C45C54707ED3173ECD66663966D0091C67840D568CBA8FCA51660C844F3F5',
            # Volts as the committed data give them: stock 0.744 at 1155 and 0.838 at 1575
            # (rtx3070-20261103), P5's 768.75 mV point at 1155, P3's decoded 1031.25 mV at 1575.
            'witnesses': {
                '1': {'core': 1665, 'memory': 6801},
                '1@1155': {'core': 1155, 'memory': 6801, 'voltage': 0.744},
                '1@1575': {'core': 1575, 'memory': 6801, 'voltage': 0.838},
                '5@1155': {'core': 1155, 'memory': 6801, 'voltage': 0.769},
                '5@1575': {'core': 1575, 'memory': 6801, 'voltage': 0.838},
                '3@1155': {'core': 1155, 'memory': 6801, 'voltage': 0.744},
                '3@1575': {'core': 1575, 'memory': 6801, 'voltage': 1.031},
            },
        }
        return plan, mock

    def test_section23_p3check_is_current_and_check_only(self):
        """The 2026-11-07 P3 build check: current with its builder, never offered, never scored."""
        spec = importlib.util.spec_from_file_location('build_section23_p3check',
                                                      APP / 'catalog' / 'build_section23_p3check.py')
        builder = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(builder)
        plan = json.loads((APP / 'catalog' / 'section23-rtx3070-p3check.json').read_text(encoding='utf-8'))
        self.assertEqual(json.loads(json.dumps(builder.plan)), plan, 'rerun build_section23_p3check.py')
        self.assertTrue(plan['checkOnly'])
        self.assertEqual(plan['card']['uuid'], UUID3070)
        self.assertNotIn('rtx3070-s23-', json.dumps(plan), 'a check label the scorer would read')
        runs = {r['id']: r for r in plan['runs']}
        self.assertEqual(list(runs), ['preflight', 'stock-ref', 'e2-load', 'cleanup'])
        self.assertEqual([s['slot'] for s in runs['e2-load']['steps'] if s['type'] == 'apply-profile'], [3])
        self.assertEqual([s['lockMhz'] for s in runs['e2-load']['steps'] if s['type'] == 'witness'], [1155])
        for which in ('stock-ref', 'e2-load'):
            sweeps = [s for s in runs[which]['steps'] if s['type'] == 'sweep']
            self.assertEqual([s['workload'] for s in sweeps], builder.b.WORKLOADS)
            self.assertEqual([s['iterations'] for s in sweeps], builder.b.ITERATIONS)
            self.assertTrue(all(s['targetsMhz'] == [1365, 1470, 1575] for s in sweeps))

    def section24_witcheck(self):
        spec = importlib.util.spec_from_file_location('build_section24_witcheck',
                                                      APP / 'catalog' / 'build_section24_witcheck.py')
        builder = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(builder)
        plan = json.loads((APP / 'catalog' / 'section24-rtx3070-witcheck.json').read_text(encoding='utf-8'))
        mock = {
            'telemetry': [220, 220, 264, '621.01'], 'quietUtil': 0, 'voltage': 0.744,
            'uuid': UUID3070, 'sensorsReady': True,
            'profileHash': '6FBC43F355D716AC36FBEFF7BE12D6605AC00598C587AEA0887759561BCFB076',
            # Warm codes from the decoded curves at zero drift, as the build checks read them nearby.
            'witnesses': {
                '1': {'core': 1665, 'memory': 6801},
                '1@1290': {'core': 1290, 'memory': 6801, 'voltage': 0.744},
                '1@1470': {'core': 1470, 'memory': 6801, 'voltage': 0.800},
                '2@1200': {'core': 1200, 'memory': 6801, 'voltage': 0.750},
                '2@1290': {'core': 1290, 'memory': 6801, 'voltage': 0.762},
                '3@1200': {'core': 1200, 'memory': 6801, 'voltage': 0.762},
                '3@1305': {'core': 1305, 'memory': 6801, 'voltage': 0.775},
                '4@1440': {'core': 1440, 'memory': 6801, 'voltage': 0.744},
                '4@1575': {'core': 1575, 'memory': 6801, 'voltage': 0.838},
                '5@1440': {'core': 1440, 'memory': 6801, 'voltage': 0.744},
                '5@1575': {'core': 1575, 'memory': 6801, 'voltage': 0.744},
            },
        }
        return builder, plan, mock

    def test_section24_witness_check_is_current_check_only_and_runs_through(self):
        """The DRAFT section 24 check stays current, with Amendment 3's wider diagnostic bands."""
        builder, plan, mock = self.section24_witcheck()
        self.assertEqual(json.loads(json.dumps(builder.plan)), plan, 'rerun build_section24_witcheck.py')
        self.assertTrue(plan['checkOnly'])
        self.assertEqual(plan['card']['uuid'], UUID3070)
        self.assertNotIn('rtx3070-s24-', json.dumps(plan), 'a check label the scorer would read')
        # Its own NUMBERS equal the registered ones (2026-11-09): the check ran what was then registered.
        self.assertEqual(builder.NUMBERS, builder.b.NUMBERS)
        runs = {r['id']: r for r in plan['runs']}
        self.assertEqual(list(runs), ['preflight', 'l1-witness', 'l2-witness', 'u1-witness', 'u2-witness', 'cleanup'])
        expected = {'preflight': (1, [(1290, .728, .753), (1470, .775, .830)]),
                    'l1-witness': (2, [(1200, .728, .759), (1290, .747, .772)]),
                    'l2-witness': (3, [(1200, .747, .772), (1305, .759, .785)]),
                    'u1-witness': (4, [(1440, .728, .756), (1575, .816, .875)]),
                    'u2-witness': (5, [(1440, .728, .756), (1575, .728, .756)]),
                    'cleanup': (1, [(1290, .728, .753), (1470, .775, .830)])}
        for rid, (slot, witnesses) in expected.items():
            self.assertEqual([s['slot'] for s in runs[rid]['steps'] if s['type'] == 'apply-profile'], [slot], rid)
            self.assertEqual([(s['lockMhz'], s['voltageMin'], s['voltageMax'])
                              for s in runs[rid]['steps'] if s['type'] == 'witness'], witnesses, rid)
        self.assertFalse([s for r in plan['runs'] for s in r['steps'] if s['type'] in ('sweep', 'suite')])
        self.mock = mock
        self.assertEqual(self.validate(plan).returncode, 0)
        proc, record = self.engine(plan)
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertEqual(record['status'], 'PASS')
        self.assertEqual(record['revertLiveCurve']['exitCode'], 0)
        # Voltage remains a diagnostic gate even though live-curve now provides slot identity.
        self.mock = copy.deepcopy(mock)
        self.mock['witnesses']['3@1305']['voltage'] = 0.746
        proc, record = self.engine(plan, session=self.dir / 'session-fail.json')
        self.assertNotEqual(record['status'], 'PASS', proc.stdout)
        verdicts = {s['key']: s.get('verdict') for s in record['steps']}
        self.assertEqual(verdicts['l2-witness/witness-1305'], 'FAIL')
        self.assertEqual(verdicts['l2-witness/witness-1200'], 'PASS')

    def assert_live_curves_follow_profiles(self, plan):
        count = 0
        path = 'C:/Program Files (x86)/MSI Afterburner/Profiles/VEN_10DE*.cfg'
        for run in plan['runs']:
            for i, step in enumerate(run['steps']):
                if step['type'] == 'apply-profile':
                    count += 1
                    following = run['steps'][i + 1]
                    self.assertEqual((following['type'], following['slot'], following['gpu'], following['path']),
                                     ('live-curve', step['slot'], 'DEV_2484', path), run['id'])
                    self.assertEqual(following['estimatedMinutes'], .1)
            self.assertEqual(sum(s['type'] == 'live-curve' for s in run['steps']),
                             sum(s['type'] == 'apply-profile' for s in run['steps']))
        self.assertGreater(count, 0)
        self.assertEqual(plan['revert']['liveCurve'], dict(gpu='DEV_2484', path=path))

    def section25_mock(self):
        return {
            'telemetry': [220, 220, 264, '621.01'], 'quietUtil': 0, 'voltage': 0.744,
            'uuid': UUID3070, 'sensorsReady': True,
            'profileHash': 'DE13A9ADF108DF6C1F305241530BFB396E0BF35BBE0C962FDB88230832C828CB',
            'witnesses': {
                '1': {'core': 1665, 'memory': 6801},
                '1@1290': {'core': 1290, 'memory': 6801, 'voltage': 0.744},
                '1@1470': {'core': 1470, 'memory': 6801, 'voltage': 0.800},
                '2@1440': {'core': 1440, 'memory': 6801, 'voltage': 0.744},
                '2@1575': {'core': 1575, 'memory': 6801, 'voltage': 0.838},
                '3@1440': {'core': 1440, 'memory': 6801, 'voltage': 0.744},
                '3@1575': {'core': 1575, 'memory': 6801, 'voltage': 0.750},
            },
        }

    def test_section25_registered_run_list_is_current_pinned_and_runs_through(self):
        """The registered section 25 run list matches its builder, its numbers and its pinned hash, and dry-runs."""
        spec = importlib.util.spec_from_file_location('build_section25', APP / 'catalog' / 'build_section25.py')
        builder = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(builder)
        path = APP / 'catalog' / 'section25-rtx3070.json'
        plan = json.loads(path.read_text(encoding='utf-8'))
        with contextlib.redirect_stdout(io.StringIO()):
            built = builder.build(drop=['R3'])
        self.assertEqual(json.loads(json.dumps(built)), plan, 'rerun build_section25.py --drop R3')
        # Pinned at registration, as the canonical LF serialization. A change after any section 25 session data
        # needs a registered amendment, never just a new hash here.
        canonical = (json.dumps(plan, indent=2) + '\n').encode('utf-8')
        self.assertEqual(hashlib.sha256(canonical).hexdigest(), SECTION25_SHA256)
        self.assertNotIn('checkOnly', plan)
        self.assertNotIn('retired', plan)
        self.assertEqual(plan['droppedArms'], ['R3', 'R4'])
        self.assertEqual((plan['card']['name'], plan['card']['uuid']), ('NVIDIA GeForce RTX 3070', UUID3070))
        runs = {r['id']: r for r in plan['runs']}
        self.assertEqual(list(runs), ['preflight', 'stock-1', 'r1-dense', 'r1', 'r2-dense', 'r2', 'stock-last',
                                      'cleanup'])
        slots = {rid: [s['slot'] for s in r['steps'] if s['type'] == 'apply-profile'] for rid, r in runs.items()}
        self.assertEqual(slots, {'preflight': [1], 'stock-1': [1], 'r1-dense': [2], 'r1': [2], 'r2-dense': [3],
                                 'r2': [3], 'stock-last': [1], 'cleanup': [1]})
        bands = {1: [(1290, .728, .753), (1470, .775, .830)], 2: [(1440, .728, .756), (1575, .816, .875)],
                 3: [(1440, .728, .756), (1575, .741, .766)]}
        for rid, r in runs.items():
            got = [(s['lockMhz'], s['voltageMin'], s['voltageMax']) for s in r['steps'] if s['type'] == 'witness']
            self.assertEqual(got, bands[slots[rid][0]], rid)
            for s in r['steps']:
                if s['type'] == 'witness':
                    self.assertEqual((s['workload'], s['iterations'], s['coreMin'], s['coreMax'], s['memoryMin'],
                                      s['memoryMax']), ('gemm', 400, s['lockMhz'] - 15, s['lockMhz'] + 15, 6700, 7100))
        self.assert_live_curves_follow_profiles(plan)
        dense = {'r1-dense': list(range(1320, 1621, 30)), 'r2-dense': list(range(1320, 1741, 30))}
        for rid, targets in dense.items():
            sweep = [s for s in runs[rid]['steps'] if s['type'] == 'sweep'][0]
            self.assertEqual((sweep['label'], sweep['direction'], sweep['workload'], sweep['iterations'],
                              sweep['targetsMhz']), ('rtx3070-s25-' + rid, 'descending', 'gemm', 120, targets))
        for rid in ('stock-1', 'r1', 'r2', 'stock-last'):
            collect = [s for s in runs[rid]['steps'] if s['type'] == 'suite'][0]
            self.assertEqual(collect['label'], 'rtx3070-s25-' + rid)
            self.assertEqual(collect['targetsMhz'], list(range(840, 2101, 105)))
            self.assertEqual(collect['iterations'], [2988, 3099, 2495, 1933, 844, 1934, 2713, 2086, 558, 123, 377, 120])
        hashgate = [s for s in runs['preflight']['steps'] if s['type'] == 'gate-hash'][0]
        self.assertEqual((hashgate['prefix'], hashgate['sections']),
                         ('DE13A9ADF108DF6C', ['Profile1', 'Profile2', 'Profile3', 'Profile4', 'Profile5']))
        gate = [s for s in runs['stock-last']['steps'] if s['type'] == 'gate-drift'][0]
        self.assertEqual((gate['firstRun'], gate['lastRun'], gate['maxMedianAbsPct']), ('stock-1', 'stock-last', 1.5))
        self.mock = self.section25_mock()
        self.assertEqual(self.validate(plan).returncode, 0)
        proc, record = self.engine(plan)
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertEqual(record['status'], 'PASS')

    def test_section25_witness_check_is_current_check_only_and_runs_through(self):
        """The DRAFT section 25 witness check stays current, runs R1 and R2 only, and reads only check labels"""
        spec = importlib.util.spec_from_file_location('build_section25_witcheck',
                                                      APP / 'catalog' / 'build_section25_witcheck.py')
        builder = importlib.util.module_from_spec(spec)
        with contextlib.redirect_stdout(io.StringIO()):
            spec.loader.exec_module(builder)
            built = builder.build_plan()
        plan = json.loads((APP / 'catalog' / 'section25-rtx3070-witcheck.json').read_text(encoding='utf-8'))
        self.assertEqual(json.loads(json.dumps(built)), plan, 'rerun build_section25_witcheck.py')
        self.assertTrue(plan['checkOnly'])
        self.assertEqual(plan['droppedArms'], ['R3', 'R4'])
        self.assertEqual(plan['card']['uuid'], UUID3070)
        self.assertNotIn('rtx3070-s25-', json.dumps(plan), 'a check label the scorer would read')
        # Its numbers equal the registered ones (2026-11-11): the check ran what was then registered, less the
        # placeholders for dropped R3/R4 that the old builder needed and the registered dropped_arms now forbids.
        self.assertEqual(builder.NUMBERS, builder.b.NUMBERS)
        runs = {r['id']: r for r in plan['runs']}
        self.assertEqual(list(runs), ['preflight', 'r1-witness', 'r2-witness', 'cleanup'])
        expected = {'preflight': (1, [(1290, .728, .753), (1470, .775, .830)]),
                    'r1-witness': (2, [(1440, .728, .756), (1575, .816, .875)]),
                    'r2-witness': (3, [(1440, .728, .756), (1575, .741, .766)]),
                    'cleanup': (1, [(1290, .728, .753), (1470, .775, .830)])}
        for rid, (slot, witnesses) in expected.items():
            self.assertEqual([s['slot'] for s in runs[rid]['steps'] if s['type'] == 'apply-profile'], [slot], rid)
            self.assertEqual([(s['lockMhz'], s['voltageMin'], s['voltageMax'])
                              for s in runs[rid]['steps'] if s['type'] == 'witness'], witnesses, rid)
        self.assertFalse([s for r in plan['runs'] for s in r['steps'] if s['type'] in ('sweep', 'suite')])
        self.assert_live_curves_follow_profiles(plan)
        self.mock = self.section25_mock()
        self.assertEqual(self.validate(plan).returncode, 0)
        proc, record = self.engine(plan)
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertEqual(record['status'], 'PASS')
        # R1's curve served in R2's slot reads R1's 1575 voltage and fails R2's witness.
        self.mock['witnesses']['3@1575']['voltage'] = 0.838
        proc, record = self.engine(plan, session=self.dir / 'session-fail.json')
        self.assertNotEqual(record['status'], 'PASS', proc.stdout)
        verdicts = {s['key']: s.get('verdict') for s in record['steps']}
        self.assertEqual(verdicts['r2-witness/witness-1575'], 'FAIL')

    def test_section24_witcheck_live_curves_follow_every_profile(self):
        _, plan, _ = self.section24_witcheck()
        self.assert_live_curves_follow_profiles(plan)
        for run in plan['runs']:
            if run['id'].endswith('-witness'):
                self.assertEqual(run['requires'], ['preflight'])
                self.assertEqual([s['type'] for s in run['steps']],
                                 ['apply-profile', 'live-curve', 'hwinfo-start', 'witness', 'witness', 'hwinfo-stop'])

    def test_section24_live_curve_mismatch_stops_only_the_selected_rung(self):
        _, original, self.mock = self.section24_witcheck()
        self.mock['liveCurve'] = {'3': 1}
        # A failed step stops its session. Independently select each rung with its sole prerequisite.
        for rung in ('l1', 'l2', 'u1', 'u2'):
            with self.subTest(rung=rung):
                plan = copy.deepcopy(original)
                plan['runs'] = [r for r in plan['runs'] if r['id'] in ('preflight', rung + '-witness')]
                proc, record = self.engine(plan, session=self.dir / (rung + '.json'))
                steps = {s['key']: s for s in record['steps']}
                result = steps[rung + '-witness/live-curve']
                code = 1 if rung == 'l2' else 0
                self.assertEqual(result['witness']['exitCode'], code)
                self.assertEqual(result['witness']['slot'], {'l1': 2, 'l2': 3, 'u1': 4, 'u2': 5}[rung])
                self.assertIsInstance(result['witness']['output'], list)
                self.assertTrue(result['witness']['output'])
                self.assertEqual(result['verdict'], 'FAIL' if code else 'PASS')
                self.assertEqual(proc.returncode, code, proc.stdout + proc.stderr)
                self.assertEqual(record['status'], 'FAIL' if code else 'PASS')
                if code:
                    self.assertFalse(any(k.startswith('l2-witness/witness-') for k in steps))
                    self.assertNotIn('l2-witness/witness-log-start', steps)
                else:
                    self.assertTrue(all(s['verdict'] == 'PASS' for s in record['steps']))
                    self.assertEqual(sum(s['type'] == 'witness' for s in record['steps']), 4)
                self.assertEqual(record['revertLiveCurve']['exitCode'], 0)

    def test_live_curve_all_nonzero_codes_fail_and_cleanup_is_recorded(self):
        _, original, self.mock = self.section24_witcheck()
        original['runs'] = original['runs'][:1]
        for code in (2, 7):
            with self.subTest(code=code):
                self.mock['liveCurve'] = {'1': code}
                proc, record = self.engine(original, session=self.dir / ('exit-%d.json' % code))
                self.assertEqual(proc.returncode, 1, proc.stdout + proc.stderr)
                failed = record['steps'][-1]
                self.assertEqual((failed['key'], failed['verdict'], failed['witness']['exitCode']),
                                 ('preflight/live-curve', 'FAIL', code))
                self.assertEqual(record['revertLiveCurve']['exitCode'], code)
                self.assertIn('Cleanup: Live-curve Profile1 check exited %d' % code, record['error'])
                self.assertEqual(record['revert']['coreMhz'], 1665, 'cleanup witness still runs')
                self.assertTrue(record['finalState']['clocks']['verified'])

    def test_live_curve_validator_requires_immediate_matching_profile_and_fields(self):
        _, plan, _ = self.section24_witcheck()
        run = plan['runs'][1]
        plan['runs'] = [plan['runs'][0], run]
        index = next(i for i, s in enumerate(run['steps']) if s['type'] == 'live-curve')
        cases = []
        wrong_slot = copy.deepcopy(plan)
        wrong_slot['runs'][1]['steps'][index]['slot'] = 3
        cases.append((wrong_slot, 'same slot'))
        no_apply = copy.deepcopy(plan)
        no_apply['runs'][1]['steps'].pop(index - 1)
        cases.append((no_apply, 'directly follow'))
        intervening = copy.deepcopy(plan)
        intervening['runs'][1]['steps'].insert(index, dict(id='pause', type='human', instruction='Fixture'))
        cases.append((intervening, 'directly follow'))
        logging = copy.deepcopy(plan)
        logging['runs'][1]['steps'].insert(0, logging['runs'][1]['steps'].pop(index + 1))
        logging['runs'][1]['steps'].pop(1)  # remove apply so the live step tests its logging rule
        cases.append((logging, 'while HWiNFO is logging'))
        for field in ('gpu', 'path'):
            missing = copy.deepcopy(plan)
            del missing['runs'][1]['steps'][index][field]
            cases.append((missing, 'live-curve needs'))
        for slot in (0, 6, 1.5):
            invalid = copy.deepcopy(plan)
            invalid['runs'][1]['steps'][index]['slot'] = slot
            cases.append((invalid, 'slot must be 1..5'))
        generic, _ = self.newcard()
        generic['runs'][0]['steps'].insert(0, copy.deepcopy(run['steps'][index]))
        cases.append((generic, 'stock only'))
        for field in ('gpu', 'path'):
            missing = copy.deepcopy(plan)
            del missing['revert']['liveCurve'][field]
            cases.append((missing, 'revert.liveCurve needs'))
        for proc, (_, expected) in zip(self.validate_many([p for p, _ in cases]), cases):
            self.assertEqual(proc.returncode, 2, proc.stdout + proc.stderr)
            self.assertIn(expected, proc.stdout)

    def test_live_curve_revert_only_failure_marks_cleanup_failed(self):
        plan = copy.deepcopy(self.catalog)
        plan['revert']['liveCurve'] = dict(gpu='DEV_2484', path='kit:/profiles/VEN_10DE*.cfg')
        self.mock['liveCurve'] = {'1': 2}  # this catalog reverts to P1, without planned live reads
        proc, record = self.engine(plan)
        self.assertEqual(proc.returncode, 1, proc.stdout + proc.stderr)
        self.assertTrue(all(s['verdict'] == 'PASS' for s in record['steps']))
        self.assertEqual(record['status'], 'FAIL')
        self.assertEqual((record['revertLiveCurve']['slot'], record['revertLiveCurve']['exitCode']), (1, 2))
        self.assertTrue(record['revertLiveCurve']['output'])
        self.assertIn('Cleanup: Live-curve Profile1 check exited 2', record['error'])
        self.assertEqual(record['revert']['coreMhz'], 1763)

    def test_section24_builder_live_curves_and_revert_use_supplied_slots(self):
        from test_build_section24 import b, fake_numbers
        numbers = fake_numbers()  # deliberately permuted slots, including stock in slot 2
        plan = b.build(numbers)
        self.assert_live_curves_follow_profiles(plan)
        self.assertEqual(plan['revert']['slot'], numbers['slots']['stock'])
        proc = self.validate(plan)
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)

    def test_section24_registered_run_list_is_current_pinned_and_runs_through(self):
        """The registered section 24 run list matches its builder, its numbers and its pinned hash, and dry-runs."""
        spec = importlib.util.spec_from_file_location('build_section24', APP / 'catalog' / 'build_section24.py')
        builder = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(builder)
        path = APP / 'catalog' / 'section24-rtx3070.json'
        plan = json.loads(path.read_text(encoding='utf-8'))
        # Retired 2026-11-11 after attempt 1 was settled as section 24's result; the flag is not part of the
        # registered list, so it is removed before the builder comparison and the pinned hash.
        self.assertIs(plan.pop('retired'), True)
        self.assertEqual(json.loads(json.dumps(builder.build())), plan, 'rerun build_section24.py')
        # Pinned at registration, as the canonical LF serialization (a checkout's line endings vary). A change
        # after any section 24 session data needs a registered amendment, never just a new hash here.
        canonical = (json.dumps(plan, indent=2) + '\n').encode('utf-8')
        self.assertEqual(hashlib.sha256(canonical).hexdigest(), SECTION24_SHA256)
        self.assertNotIn('checkOnly', plan)
        self.assertEqual((plan['card']['name'], plan['card']['uuid']), ('NVIDIA GeForce RTX 3070', UUID3070))
        runs = {r['id']: r for r in plan['runs']}
        self.assertEqual(list(runs), ['preflight', 'stock-1', 'l1-dense', 'l1', 'l2-dense', 'l2', 'u1-dense', 'u1',
                                      'u2-dense', 'u2', 'stock-last', 'cleanup'])
        slots = {rid: [s['slot'] for s in r['steps'] if s['type'] == 'apply-profile'] for rid, r in runs.items()}
        self.assertEqual(slots, {'preflight': [1], 'stock-1': [1], 'l1-dense': [2], 'l1': [2], 'l2-dense': [3],
                                 'l2': [3], 'u1-dense': [4], 'u1': [4], 'u2-dense': [5], 'u2': [5],
                                 'stock-last': [1], 'cleanup': [1]})
        bands = {1: [(1290, .728, .753), (1470, .775, .830)], 2: [(1200, .728, .759), (1290, .747, .772)],
                 3: [(1200, .747, .772), (1305, .759, .785)], 4: [(1440, .728, .756), (1575, .816, .875)],
                 5: [(1440, .728, .756), (1575, .728, .756)]}
        for rid, r in runs.items():
            got = [(s['lockMhz'], s['voltageMin'], s['voltageMax']) for s in r['steps'] if s['type'] == 'witness']
            self.assertEqual(got, bands[slots[rid][0]], rid)
            for s in r['steps']:
                if s['type'] == 'witness':
                    self.assertEqual((s['workload'], s['iterations'], s['coreMin'], s['coreMax'], s['memoryMin'],
                                      s['memoryMax']), ('gemm', 400, s['lockMhz'] - 15, s['lockMhz'] + 15, 6700, 7100))
        self.assert_live_curves_follow_profiles(plan)
        scorer = importlib.util.spec_from_file_location('score_section24', ROOT / 'analysis' / 'score_section24.py')
        scoring = importlib.util.module_from_spec(scorer)
        scorer.loader.exec_module(scoring)
        for rung in scoring.RUNGS:
            sweep = [s for s in runs[rung.lower() + '-dense']['steps'] if s['type'] == 'sweep'][0]
            self.assertEqual((sweep['label'], sweep['direction'], sweep['workload'], sweep['iterations']),
                             ('rtx3070-s24-' + rung.lower() + '-dense', 'descending', 'gemm', 120))
            self.assertEqual(sorted(sweep['targetsMhz']), sorted(scoring.dense_targets(rung)))
        for identifier in scoring.SUITES:
            collect = [s for s in runs[identifier]['steps'] if s['type'] == 'suite'][0]
            self.assertEqual(collect['label'], 'rtx3070-s24-' + identifier)
            self.assertEqual(collect['targetsMhz'], list(range(840, 2101, 105)))
            self.assertEqual(collect['iterations'], [2988, 3099, 2495, 1933, 844, 1934, 2713, 2086, 558, 123, 377, 120])
        hashgate = [s for s in runs['preflight']['steps'] if s['type'] == 'gate-hash'][0]
        self.assertEqual((hashgate['prefix'], hashgate['sections']),
                         ('6FBC43F355D716AC', ['Profile1', 'Profile2', 'Profile3', 'Profile4', 'Profile5']))
        gate = [s for s in runs['stock-last']['steps'] if s['type'] == 'gate-drift'][0]
        self.assertEqual((gate['firstRun'], gate['lastRun'], gate['maxMedianAbsPct']), ('stock-1', 'stock-last', 1.5))
        _, _, self.mock = self.section24_witcheck()
        self.assertEqual(self.validate(plan).returncode, 0)
        proc, record = self.engine(plan)
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertEqual(record['status'], 'PASS')

    def test_section23_is_current_and_runs_through(self):
        spec = importlib.util.spec_from_file_location('build_section23', APP / 'catalog' / 'build_section23.py')
        builder = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(builder)
        plan, self.mock = self.section23()
        self.assertEqual(json.loads(json.dumps(builder.plan)), plan, 'rerun build_section23.py')
        self.assertEqual((plan['card']['name'], plan['card']['uuid']), ('NVIDIA GeForce RTX 3070', UUID3070))
        self.assertEqual([r['id'] for r in plan['runs']],
                         ['preflight', 'stock-1', 'e1-dense', 'e1-2', 'e2-3', 'stock-4', 'cleanup'])
        runs = {r['id']: r for r in plan['runs']}
        # The registered order and slots: P1 stock, P5 E1, P3 E2.
        slots = [[s['slot'] for s in runs[i]['steps'] if s['type'] == 'apply-profile']
                 for i in ('stock-1', 'e1-dense', 'e1-2', 'e2-3', 'stock-4')]
        self.assertEqual(slots, [[1], [5], [5], [3], [1]])
        self.assertEqual(plan['revert']['slot'], 1)
        # The dense sweep is exactly the list score_section23.py requires, swept downward.
        sweep = [s for s in runs['e1-dense']['steps'] if s['type'] == 'sweep'][0]
        self.assertEqual(sweep['targetsMhz'], list(range(750, 1441, 30)))
        self.assertEqual((sweep['direction'], sweep['points'], sweep['workload'], sweep['iterations']),
                         ('descending', 24, 'gemm', 120))
        self.assertNotIn('minMhz', sweep)
        scorer = importlib.util.spec_from_file_location('score_section23', ROOT / 'analysis' / 'score_section23.py')
        scoring = importlib.util.module_from_spec(scorer)
        scorer.loader.exec_module(scoring)
        self.assertEqual(sorted(sweep['targetsMhz']), sorted(scoring.REGISTRATION.dense_targets))
        for identifier in ('stock-1', 'e1-2', 'e2-3', 'stock-4'):
            collect = [s for s in runs[identifier]['steps'] if s['type'] == 'suite'][0]
            self.assertEqual(collect['label'], 'rtx3070-s23-' + identifier)
            self.assertEqual(collect['targetsMhz'], list(range(840, 2101, 105)))
            self.assertEqual(collect['iterations'], [2988, 3099, 2495, 1933, 844, 1934, 2713, 2086, 558, 123, 377, 120])
            self.assertEqual(collect['expectedMemoryClockMhz'], 6801)
        gate = [s for s in runs['stock-4']['steps'] if s['type'] == 'gate-drift'][0]
        self.assertEqual((gate['firstRun'], gate['lastRun'], gate['maxMedianAbsPct']), ('stock-1', 'stock-4', 1.5))
        hashgate = [s for s in runs['preflight']['steps'] if s['type'] == 'gate-hash'][0]
        self.assertEqual(hashgate['sections'], ['Profile1', 'Profile2', 'Profile3', 'Profile4', 'Profile5'])
        self.assertEqual(self.validate(plan).returncode, 0)
        proc, record = self.engine(plan)
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertEqual(record['status'], 'PASS')
        dense = [s for s in record['steps'] if s['key'] == 'e1-dense/sweep'][0]
        self.assertEqual((dense['verdict'], dense['witness']['minMhz'], dense['witness']['maxMhz']), ('PASS', 750, 1440))
        # A passing witness's record carries the field for its loaded-sample count (null in dry run).
        witness = [s for s in record['steps'] if s['key'] == 'preflight/witness-1155'][0]
        self.assertIn('voltageSamples', witness['witness'])
        # Every log and sweep path names the session (2026-11-05), in both lists, so a re-run never
        # meets the last run's fixed-name files: the first live check's re-run stopped at one.
        check = json.loads((APP / 'catalog' / 'section23-rtx3070-check.json').read_text(encoding='utf-8'))
        for listed in (plan, check):
            paths = [s.get('path') or s.get('output') for r in listed['runs'] for s in r['steps']
                     if s['type'] in ('hwinfo-start', 'sweep')]
            self.assertTrue(paths and all('{session}' in p for p in paths), paths)

    def test_section23_witnesses_tell_the_three_slots_apart(self):
        # Each slot read as another would be stops before that slot measures anything.
        cases = [('5@1155', 0.744, 'e1-dense/witness-1155'),     # P5 behaving as stock in the floor band
                 ('3@1575', 0.838, 'e2-3/witness-1575'),         # P3 not raising the voltage at 1575
                 ('1@1575', 1.031, 'preflight/witness-1575')]    # the stock slot holding E2: caught first
        for key, volts, failing in cases:
            with self.subTest(slot=key):
                plan, self.mock = self.section23()
                self.mock['witnesses'][key]['voltage'] = volts
                proc, record = self.engine(plan, session=self.dir / ('slot-%s.json' % key.replace('@', '-')))
                self.assertNotEqual(proc.returncode, 0, proc.stdout)
                failed = [s['key'] for s in record['steps'] if s['verdict'] == 'FAIL']
                self.assertEqual(failed, [failing])
                run = failing.split('/')[0]
                self.assertFalse([s for s in record['steps'] if s['key'] in (run + '/collect', run + '/sweep')])
                if run == 'preflight':
                    self.assertFalse([s for s in record['steps'] if s['type'] in ('suite', 'sweep')])

    def test_section23_check_list_is_the_session_list_cut_and_relabelled(self):
        # The live check before the session: preflight, the E1 dense sweep and cleanup, with labels the
        # scorer never reads, never offered by the window, and otherwise the session's own steps.
        spec = importlib.util.spec_from_file_location('build_section23', APP / 'catalog' / 'build_section23.py')
        builder = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(builder)
        check = json.loads((APP / 'catalog' / 'section23-rtx3070-check.json').read_text(encoding='utf-8'))
        self.assertEqual(json.loads(json.dumps(builder.check)), check, 'rerun build_section23.py')
        self.assertTrue(check['checkOnly'])
        self.assertEqual([r['id'] for r in check['runs']], ['preflight', 'e1-dense', 'cleanup'])
        text = json.dumps(check)
        self.assertNotIn('rtx3070-s23-', text)
        plan, self.mock = self.section23()
        session = {r['id']: r for r in plan['runs']}
        for run in check['runs']:
            self.assertEqual([s['type'] for s in run['steps']], [s['type'] for s in session[run['id']]['steps']])
        sweep = [s for s in check['runs'][1]['steps'] if s['type'] == 'sweep'][0]
        self.assertEqual((sweep['label'], sweep['targetsMhz']), ('rtx3070-s23check-e1-dense', list(range(750, 1441, 30))))
        self.assertTrue(sweep['settings'].startswith('BUILD CHECK, not section 23 session data'))
        self.assertEqual(check['card']['uuid'], UUID3070)
        self.assertEqual(self.validate(check).returncode, 0)
        proc, record = self.engine(check)
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertEqual(record['status'], 'PASS')

    def test_section23_amendment4_changes_only_p3s_1575_witness(self):
        # Amendment 4 (registered 2026-11-07, after attempt 2): P3's locked-1575 witness runs copy, 9960
        # iterations, band unchanged. Every other witness is gemm 400, and undoing that one step must give back
        # the attempt-2 run list byte for byte (its canonical sha256, from 834a7c1).
        plan, _ = self.section23()
        loads = {(r['id'], s['id']): (s['workload'], s['iterations'])
                 for r in plan['runs'] for s in r['steps'] if s['type'] == 'witness'}
        self.assertEqual({k: v for k, v in loads.items() if v != ('gemm', 400)},
                         {('e2-3', 'witness-1575'): ('copy', 9960)})
        [changed] = [s for r in plan['runs'] if r['id'] == 'e2-3' for s in r['steps'] if s['id'] == 'witness-1575']
        self.assertEqual((changed['lockMhz'], changed['coreMin'], changed['coreMax'], changed['voltageMin'],
                          changed['voltageMax'], changed['memoryMin'], changed['memoryMax']),
                         (1575, 1560, 1590, 0.975, 1.065, 6700, 7100))
        changed.update(workload='gemm', iterations=400,
                       name=changed['name'].removesuffix(', copy (Amendment 4)'))
        # Retired 2026-11-09 after attempt 3 was scored; the flag is not part of the attempt-2 list.
        self.assertIs(plan.pop('retired'), True)
        canonical = (json.dumps(plan, indent=2) + '\n').encode('utf-8')
        self.assertEqual(hashlib.sha256(canonical).hexdigest(),
                         'fb729137074fd25164c7c976493010f4d022de0c254fab262d3333aeaf508e2e')

    def test_section23_amendment4_check_runs_the_session_p3_witnesses(self):
        # The live check of the new witness before attempt 3: preflight, P3's two witnesses exactly as e2-3 runs
        # them, cleanup. Labels the scorer never reads; never offered by the window.
        spec = importlib.util.spec_from_file_location('build_section23', APP / 'catalog' / 'build_section23.py')
        builder = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(builder)
        check = json.loads((APP / 'catalog' / 'section23-rtx3070-a4check.json').read_text(encoding='utf-8'))
        self.assertEqual(json.loads(json.dumps(builder.a4check)), check, 'rerun build_section23.py')
        self.assertTrue(check['checkOnly'])
        self.assertEqual(check['card']['uuid'], UUID3070)
        self.assertNotIn('rtx3070-s23-', json.dumps(check))
        self.assertEqual([r['id'] for r in check['runs']], ['preflight', 'e2-witness', 'cleanup'])
        plan, self.mock = self.section23()
        session = {r['id']: r for r in plan['runs']}
        relabel = lambda steps: json.loads(json.dumps(steps).replace('rtx3070-s23-e2-3', 'rtx3070-s23a4check-e2-witness'))
        e2 = [s for s in session['e2-3']['steps'] if s['type'] in ('apply-profile', 'hwinfo-start', 'witness', 'hwinfo-stop')]
        self.assertEqual(check['runs'][1]['steps'], relabel(e2[:5]))
        self.assertEqual(self.validate(check).returncode, 0)
        proc, record = self.engine(check)
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertEqual(record['status'], 'PASS')

    def test_witness_voltage_counts_only_samples_under_load(self):
        # The RTX 3070's first live section 23 check (2026-11-05): gemm took 17.3 minutes to load the
        # card at a 1155 MHz lock, so the median over every steady sample was the idle code, 0.706 V,
        # and the witness failed although the loaded samples read 0.744 V. Shape of that log, scaled down.
        helper = str(APP / 'Card-Checks.ps1').replace("'", "''")
        step = dict(coreMin=1140, coreMax=1170, memoryMin=6700, memoryMax=7100)
        idle = [dict(core=1155, memory=405, voltage=0.706)] * 40
        loaded = [dict(core=1155, memory=6801, voltage=0.744)] * 6 + [dict(core=1155, memory=6801, voltage=0.750)]
        def pick(samples):
            path = str(self.write('witness-samples.json', dict(samples=samples, step=step))).replace("'", "''")
            proc = self.ps_command(f". '{helper}'; $d=Get-Content '{path}' -Raw | ConvertFrom-Json; "
                                   "$r=Get-WitnessVoltage @($d.samples) $d.step; '' + $r.count + ',' + $r.voltage")
            self.assertEqual(proc.returncode, 0, proc.stderr)
            return proc.stdout.strip()
        self.assertEqual(pick(idle + loaded), '7,0.744')
        self.assertEqual(pick(idle), '0,')                                     # idle never counts
        self.assertEqual(pick(loaded + [dict(core=210, memory=6801, voltage=0.65)] * 20), '7,0.744')  # core off the lock
        self.assertEqual(pick(loaded + [dict(core=1155, memory=6801, voltage=None)] * 20), '7,0.744')  # no reading
        run_plan = (APP / 'Run-Plan.ps1').read_text(encoding='utf-8')
        self.assertIn('$picked=Get-WitnessVoltage $steady $step', run_plan)
        self.assertNotIn("$loaded=@($steady | Where-Object { $null -ne $_.voltage", run_plan)

    def test_section23_committed_store_gives_the_pinned_hash(self):
        plan, _ = self.section23()
        gate = [s for s in plan['runs'][0]['steps'] if s['type'] == 'gate-hash'][0]
        store = next((ROOT / 'data' / 'afterburner-profiles' / 'rtx3070-20261104-p5-e1').glob('VEN_10DE*.cfg'))
        proc = self.section_hash(store, gate['sections'])
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertTrue(proc.stdout.strip().startswith(gate['prefix']), proc.stdout)

    def test_section23_refuses_another_rtx3070(self):
        # A friend's RTX 3070 has the same name. The engine refuses it, and a card with no UUID,
        # before any profile is applied.
        plan, self.mock = self.section23()
        for index, uuid in enumerate((OTHER_UUID, '')):
            self.mock['uuid'] = uuid
            proc, record = self.engine(plan, session=self.dir / ('other-%d.json' % index))
            self.assertNotEqual(proc.returncode, 0, proc.stdout)
            self.assertIn('This run list is written for the card ' + UUID3070, proc.stdout + proc.stderr)
            applied = [s for s in (record or {}).get('steps', []) if s['type'] in ('apply-profile', 'suite')]
            self.assertEqual(applied, [])
        # The window offers the pinned list only on that UUID, so another card falls through to the
        # generic stock protocol, whose pattern takes it.
        helper = str(APP / 'Card-Checks.ps1').replace("'", "''")
        pinned = str(SECTION23).replace("'", "''")
        generic = str(NEWCARD3070).replace("'", "''")
        got = {}
        for uuid in (UUID3070, OTHER_UUID, ''):
            proc = self.ps_command(
                f". '{helper}'; $p=Get-Content '{pinned}' -Raw | ConvertFrom-Json; "
                f"$g=Get-Content '{generic}' -Raw | ConvertFrom-Json; "
                f"'' + (Test-CardMatches 'NVIDIA GeForce RTX 3070' $p.card '{uuid}') + ',' + "
                f"(Test-CardMatches 'NVIDIA GeForce RTX 3070' $g.card '{uuid}')")
            self.assertEqual(proc.returncode, 0, proc.stderr)
            got[uuid] = proc.stdout.strip()
        self.assertEqual(got, {UUID3070: 'True,True', OTHER_UUID: 'False,True', '': 'False,True'})

    def test_section23_validator_guards_uuid_and_sweep_targets(self):
        plan, _ = self.section23()
        def dense(p):
            return [s for s in p['runs'][2]['steps'] if s['type'] == 'sweep'][0]
        mutations = []
        def altered(change):
            p = copy.deepcopy(plan)
            change(p)
            mutations.append(p)
        altered(lambda p: p['card'].update(uuid=UUID3070.upper().replace('GPU-', 'GPU-', 1)))  # not as nvidia-smi writes it
        altered(lambda p: p['card'].update(uuid=UUID3070[4:]))
        altered(lambda p: dense(p).update(targetsMhz=list(range(1440, 749, -30))))           # written descending
        altered(lambda p: dense(p).update(targetsMhz=[750, 780, 780] + list(range(840, 1441, 30))))
        altered(lambda p: dense(p).update(points=23))
        altered(lambda p: dense(p).update(minMhz=750, maxMhz=1440))
        altered(lambda p: dense(p).update(targetsMhz=[750, 780], points=2))
        altered(lambda p: dense(p).update(targetsMhz=[300] + list(range(780, 1441, 30))))
        altered(lambda p: dense(p).update(targetsMhz=[750.5] + list(range(780, 1441, 30))))
        results = self.validate_many(mutations)
        for i, proc in enumerate(results):
            with self.subTest(mutation=i):
                self.assertNotEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        # A generic run list cannot be pinned.
        generic = json.loads(NEWCARD3070.read_text(encoding='utf-8'))
        generic['card']['uuid'] = UUID3070
        self.assertNotEqual(self.validate(generic).returncode, 0)

    def test_sweep_target_order_check_and_child_arguments(self):
        helper = str(APP / 'Card-Checks.ps1').replace("'", "''")
        csv_path = self.dir / 'dense_sweep.csv'
        def check(rows, direction):
            csv_path.write_text('target_frequency_mhz,x\n' + ''.join('%s,0\n' % r for r in rows), encoding='ascii')
            proc = self.ps_command(f". '{helper}'; $r=Get-SweepTargetProblem '{csv_path}' @(750,780,810) '{direction}'; "
                                   "if ($r) { $r } else { 'OK' }")
            self.assertEqual(proc.returncode, 0, proc.stderr)
            return proc.stdout.strip()
        self.assertEqual(check(['810.0', '780.0', '750.0'], 'descending'), 'OK')
        self.assertEqual(check([750, 780, 810], 'ascending'), 'OK')
        self.assertIn('not the plan', check([750, 780, 810], 'descending'))
        self.assertIn('not the plan', check([810, 750], 'descending'))
        self.assertIn('not the plan', check([810, 795, 750], 'descending'))
        # Run-Child hands an explicit list to the sweep tool in place of the band, with -Descending.
        stub = self.dir / 'stub-sweep.ps1'
        bound = str(self.dir / 'bound.txt').replace("'", "''")
        stub.write_text(
            'param([string]$SessionLabel,[string]$WorkloadCommand,[int]$MinFrequencyMhz,[int]$MaxFrequencyMhz,'
            '[int]$FrequencyCount,[string]$OutputDirectory,[string]$AppliedSettings,[string[]]$TargetFrequenciesMhz,'
            '[switch]$Descending)\n'
            f"Set-Content -LiteralPath '{bound}' -Value ((@($PSBoundParameters.Keys) | Sort-Object) -join ',')\n"
            f"Add-Content -LiteralPath '{bound}' -Value (@($TargetFrequenciesMhz) -join ',')\n"
            'exit 0\n', encoding='ascii')
        job = self.write('child-job.json', dict(type='sweep', script=str(stub), label='x', command='c', minMhz=750,
                                               maxMhz=810, points=3, direction='descending', output=str(self.dir),
                                               settings='s', targetsMhz=[750, 780, 810]))
        proc = self.ps('Run-Child.ps1', '-JobPath', job)
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        keys, targets = (self.dir / 'bound.txt').read_text(encoding='utf-8-sig').splitlines()
        self.assertEqual(keys.split(','), sorted(['AppliedSettings', 'Descending', 'FrequencyCount', 'OutputDirectory',
                                                  'SessionLabel', 'TargetFrequenciesMhz', 'WorkloadCommand']))
        self.assertEqual(targets, '750,780,810')

    def test_newcard_validator_keeps_it_stock_only(self):
        plan, _ = self.newcard()
        mutations = []
        def altered(change):
            p = copy.deepcopy(plan)
            change(p)
            mutations.append(p)
        altered(lambda p: p['runs'][0]['steps'].append({'id': 'profile', 'type': 'apply-profile', 'name': 'x', 'slot': 1}))
        altered(lambda p: p['runs'][0]['steps'].append({'id': 'w', 'type': 'witness', 'name': 'x', 'workload': 'gemm', 'iterations': 10,
                                                        'coreMin': 100, 'coreMax': 200, 'memoryMin': 1, 'memoryMax': 2}))
        # Well formed in every other respect, so only the stock-only rule can refuse it.
        altered(lambda p: p['runs'][0]['steps'].append({'id': 'hash', 'type': 'gate-hash', 'name': 'x',
                                                        'path': 'C:/Program Files (x86)/MSI Afterburner/Profiles/VEN.cfg', 'prefix': 'A1159941'}))
        altered(lambda p: p.update(revert={'slot': 1, 'witness': {'workload': 'gemm', 'iterations': 10, 'coreMin': 1, 'coreMax': 2, 'memoryMin': 1, 'memoryMax': 2}}))
        altered(lambda p: p['card'].update(namePattern='NVIDIA'))              # unanchored
        altered(lambda p: p['card'].update(suiteTopClockMhz=3090))
        altered(lambda p: p['runs'][2]['steps'][1].update(minMhz=1200))         # fixed MHz on a generic sweep
        altered(lambda p: p['runs'][2]['steps'][1].update(maxPctOfTop=1.2))
        altered(lambda p: p['runs'][1]['steps'][0]['workloads'].append('gemm'))  # gemm keeps 120
        altered(lambda p: p['runs'].pop(1))                                      # calibrated suite, no calibrate
        altered(lambda p: p['runs'][0]['steps'][2].update(limit=165))            # stockOnly with a limit
        results = self.validate_many(mutations)
        for i, proc in enumerate(results):
            with self.subTest(mutation=i):
                self.assertNotEqual(proc.returncode, 0, proc.stdout + proc.stderr)

    def test_newcard_refuses_a_power_limit_off_default(self):
        plan, self.mock = self.newcard()
        self.mock['telemetry'] = [180, 165, 180, '617.14']
        proc, record = self.engine(plan)
        self.assertNotEqual(proc.returncode, 0)
        self.assertEqual([s['key'] for s in record['steps'] if s['verdict'] == 'FAIL'], ['preflight/power'])

    def test_table_top_moving_mid_session_stops_before_the_next_grid(self):
        plan, self.mock = self.newcard()
        # Read 1 is preflight, read 2 the ascending sweep; read 3, the descending sweep, sees 3105.
        self.mock['tableTopSequence'] = [3090, 3090, 3105]
        proc, record = self.engine(plan)
        self.assertNotEqual(proc.returncode, 0)
        failed = [s for s in record['steps'] if s['verdict'] == 'FAIL']
        self.assertEqual([s['key'] for s in failed], ['dense-desc/sweep'])
        self.assertIn('moved from 3090 MHz to 3105 MHz', failed[0]['error'])

    def test_newcard_resume_reuses_calibration(self):
        plan, self.mock = self.newcard()
        self.mock['calibration'] = 250
        self.mock['failSuite'] = True
        first, _ = self.engine(plan)
        self.assertNotEqual(first.returncode, 0)
        # Same card: the counts are kept, not re-derived, even if calibration would now differ. A
        # resume skips the finished calibrate run entirely; the engine's reuse guard is a second
        # layer this test does not isolate (mutation-tested 2026-09-25).
        self.mock['failSuite'] = False
        self.mock['calibration'] = 999
        second, record = self.engine(plan, resume=True)
        self.assertEqual(second.returncode, 0, second.stdout + second.stderr)
        self.assertEqual(record['calibration']['iterations'], [250] * 11)
        suite = [s for s in record['steps'] if s['key'] == 'suite/collect' and s['verdict'] == 'PASS'][0]
        self.assertEqual(suite['witness']['iterations'], [250] * 11 + [120])

    def test_resume_on_another_physical_card_is_refused(self):
        plan, self.mock = self.newcard()
        self.mock['failSuite'] = True
        first, _ = self.engine(plan)
        self.assertNotEqual(first.returncode, 0)
        self.mock['failSuite'] = False
        self.mock['uuid'] = 'GPU-bbbb'
        second, record = self.engine(plan, resume=True)
        self.assertNotEqual(second.returncode, 0)
        self.assertIn('started on another card', second.stdout)

    def test_resume_after_the_table_moved_is_refused(self):
        plan, self.mock = self.newcard()
        self.mock['failSuite'] = True
        first, _ = self.engine(plan)
        self.assertNotEqual(first.returncode, 0)
        self.mock['failSuite'] = False
        self.mock['tableTop'] = 3105
        second, _ = self.engine(plan, resume=True)
        self.assertNotEqual(second.returncode, 0)
        self.assertIn('moved from 3090 MHz to 3105 MHz', second.stdout)

    def section_hash(self, path, sections):
        helper = str(APP / 'Profile-Hash.ps1').replace("'", "''")
        names = ','.join("'%s'" % name for name in sections)
        command = f". '{helper}'; Get-ProfileSectionHash '{str(path)}' @({names})"
        args = [PS, '-NoProfile'] + (['-ExecutionPolicy', 'Bypass'] if os.name == 'nt' else [])
        return subprocess.run(args + ['-Command', command], capture_output=True, text=True, timeout=30)

    def test_profile_section_hash_pins_the_slots_not_the_file(self):
        # 2026-09-24: Afterburner added [Defaults] and [Settings] to the 3070 Ti store by itself and
        # the whole-file hash stopped Session D, with Profile1-3 unchanged. The gate now hashes the
        # slots the runs apply; both real snapshots must give the catalog's prefix.
        slots = ['Profile1', 'Profile2', 'Profile3']
        prefix = [s for s in self.catalog['runs'][0]['steps'] if s['type'] == 'gate-hash'][0]['prefix']
        stores = {}
        for folder in ('3070ti-profiles-20260923', '3070ti-profiles-20260924-afterburner-rewrite'):
            store = next((ROOT / 'data' / 'afterburner-profiles' / folder).glob('VEN_10DE*.cfg'))
            stores[folder] = store
            proc = self.section_hash(store, slots)
            self.assertEqual(proc.returncode, 0, proc.stderr)
            self.assertTrue(proc.stdout.strip().startswith(prefix), (folder, proc.stdout))
        # A changed curve in a pinned slot changes the hash; an added unpinned section does not.
        text = stores['3070ti-profiles-20260923'].read_text(encoding='utf-8-sig')
        marker = text.index('VFCurve=', text.index('[Profile2]')) + len('VFCurve=') + 40
        changed = self.dir / 'changed.cfg'
        changed.write_text(text[:marker] + ('0' if text[marker] != '0' else '1') + text[marker + 1:], encoding='utf-8')
        self.assertFalse(self.section_hash(changed, slots).stdout.strip().startswith(prefix))
        extra = self.dir / 'extra.cfg'
        extra.write_text(text + '\n[Defaults]\nPowerLimit=100\n[Settings]\nCaptureDefaults=0\n', encoding='utf-8')
        self.assertTrue(self.section_hash(extra, slots).stdout.strip().startswith(prefix))
        missing = self.section_hash(stores['3070ti-profiles-20260923'], slots + ['Profile4'])
        self.assertNotEqual(missing.returncode, 0)
        self.assertIn('no [Profile4] section', missing.stdout + missing.stderr)
        # The validator accepts only ProfileN slots.
        bad = copy.deepcopy(self.catalog)
        [s for s in bad['runs'][0]['steps'] if s['type'] == 'gate-hash'][0]['sections'] = ['Defaults']
        self.assertNotEqual(self.validate(bad).returncode, 0)

    def test_edited_preselected_run_is_flagged_and_recorded(self):
        queue = copy.deepcopy(self.catalog['runs'])
        queue[1]['steps'][3]['settings'] += ' operator edit'
        queue_path = self.write('queue.json', {'runs': queue})
        plan_path = self.dir / 'edited-plan.json'
        made = self.ps('New-Plan.ps1', '-CatalogPath', CATALOG,
                       '-QueuePath', queue_path, '-OutputPath', plan_path)
        self.assertEqual(made.returncode, 0, made.stdout + made.stderr)
        plan = json.loads(plan_path.read_text(encoding='utf-8'))
        self.assertEqual(plan['customizations'][0]['kind'], 'edited')
        self.assertEqual(plan['customizations'][0]['run'], 'stock-1')
        proc, record = self.engine(plan)
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertEqual(record['customizations'][0]['actual']['steps'][3]['settings'],
                         queue[1]['steps'][3]['settings'])

    def test_unselected_cleanup_does_not_request_uninstall(self):
        queue = {'runs': self.catalog['runs'][:-1]}
        queue_path = self.write('queue.json', queue)
        plan_path = self.dir / 'subset-plan.json'
        made = self.ps('New-Plan.ps1', '-CatalogPath', CATALOG,
                       '-QueuePath', queue_path, '-OutputPath', plan_path)
        self.assertEqual(made.returncode, 0, made.stdout + made.stderr)
        plan = json.loads(plan_path.read_text(encoding='utf-8'))
        self.assertIsNone(plan['afterRevertHuman'])
        self.assertEqual(plan['customizations'][0]['kind'], 'selection-or-order')

    def test_failed_gate_stops_and_reverts(self):
        self.mock['telemetry'][0] = 310
        proc, record = self.engine()
        self.assertNotEqual(proc.returncode, 0)
        # Preflight checks the store, applies stock, then gates power, so a tuned
        # profile left live is replaced before the gate rather than failing it.
        self.assertEqual([s['type'] for s in record['steps']],
                         ['gate-hash', 'apply-profile', 'gate-power'])
        self.assertEqual(record['steps'][2]['verdict'], 'FAIL')
        self.assertEqual(record['revert']['coreMhz'], 1763)
        self.assertTrue(record['finalState']['logging']['stoppedVerified'])

    def test_final_check_stops_mocked_running_hwinfo_log(self):
        self.mock['finalLoggingStillRunning'] = True
        proc, record = self.engine()
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertEqual(record['status'], 'PASS')
        self.assertEqual(record['finalState']['logging']['status'], 'stopped')
        self.assertTrue(record['finalState']['logging']['stopAttempted'])
        self.assertTrue(record['finalState']['logging']['stoppedVerified'])

    def test_final_check_fails_if_mocked_log_cannot_stop(self):
        self.mock['finalLoggingStillRunning'] = True
        self.mock['finalLoggingStopFails'] = True
        proc, record = self.engine()
        self.assertNotEqual(proc.returncode, 0)
        self.assertEqual(record['status'], 'FAIL')
        self.assertEqual(record['finalState']['logging']['status'], 'running')
        self.assertFalse(record['finalState']['logging']['stoppedVerified'])

    def test_estimate_fresh_mid_resume_overrun_and_skipped_steps(self):
        plan = {'runs': [
            {'id': 'a', 'minutes': 2, 'steps': [{'id': 'one', 'estimatedMinutes': 2}]},
            {'id': 'b', 'minutes': 7, 'steps': [
                {'id': 'one', 'estimatedMinutes': 3}, {'id': 'two', 'estimatedMinutes': 4}]},
        ]}
        now = '2026-09-23T19:00:00'
        old = '2026-09-23T18:00:00'
        passed_a = {'key': 'a/one', 'verdict': 'PASS', 'start': '2026-09-23T18:40:00'}
        passed_b = {'key': 'b/one', 'verdict': 'PASS', 'start': '2026-09-23T18:45:00'}
        running = {'key': 'b/one', 'verdict': 'RUNNING', 'start': '2026-09-23T18:59:00'}
        cases = [
            ({'start': now, 'attemptStart': now, 'resumeRunId': '', 'steps': []}, 9, False),
            ({'start': '2026-09-23T18:40:00', 'attemptStart': '2026-09-23T18:40:00', 'resumeRunId': '',
              'steps': [passed_a, running]}, 6, False),
            ({'start': old, 'attemptStart': '2026-09-23T18:59:00', 'resumeRunId': 'b',
              'steps': [passed_a, passed_b,
                        {'key': 'b/one', 'verdict': 'RUNNING', 'start': '2026-09-23T18:30:00'},
                        running]}, 6, False),
            ({'start': old, 'attemptStart': '2026-09-23T18:45:00', 'resumeRunId': 'b',
              'steps': [passed_a, {**running, 'start': '2026-09-23T18:50:00'}]}, 4, True),
            ({'start': now, 'attemptStart': now, 'resumeRunId': '',
              'steps': [passed_a, passed_b]}, 4, False),
        ]
        for record, expected, overrun in cases:
            with self.subTest(record=record):
                value = self.display(f"Get-BenchEstimate $plan $record ([datetime]'{now}')",
                                     plan=plan, record=record)
                self.assertAlmostEqual(value['remainingMinutes'], expected)
                self.assertEqual(value['stepOverrun'], overrun)
                self.assertEqual(value['stepFinish'] is None, overrun or not any(
                    step['verdict'] == 'RUNNING' for step in record['steps']))

    def test_reading_formatter_labels_units_and_missing_fields(self):
        full = self.display("Format-BenchReadings '2572, 13801, 176.86, 62, 99' '0.720' $true")
        self.assertEqual(full, 'Core 2572 MHz   Memory 13801 MHz   Power 176.9 W   Temp 62 C   Util 99%   Voltage 0.720 V')
        missing = self.display("Format-BenchReadings '2572,,bad,62' '0.720' $false")
        self.assertEqual(missing, 'Core 2572 MHz   Memory -- MHz   Power -- W   Temp 62 C   Util --%')
        self.assertNotIn('Voltage', missing)

    def test_status_caption_value_and_color_for_each_state(self):
        names = ['Ready', 'Running', 'Pause requested', 'Paused', 'Stop requested',
                 'Stopping and reverting', 'PASS', 'FAIL']
        expression = "@('Ready','Running','Pause requested','Paused','Stop requested','Stopping and reverting','PASS','FAIL') | ForEach-Object { Get-BenchStatus $_ }"
        values = self.display(expression)
        self.assertEqual([item['value'] for item in values], names)
        self.assertTrue(all(item['caption'] == 'Status:' for item in values))
        self.assertEqual(values[-2]['color'], 'Green')
        self.assertEqual(values[-1]['color'], 'Red')

    def test_stock_drift_gate_fails_and_reverts(self):
        # A blocking gate (the default) stops the session and reverts.
        plan = copy.deepcopy(self.catalog)
        for run in plan['runs']:
            for step in run['steps']:
                step.pop('blocking', None)
        self.mock['driftPct'] = 1.6
        proc, record = self.engine(plan)
        self.assertNotEqual(proc.returncode, 0)
        self.assertIn('stock-4/stock-return', [s['key'] for s in record['steps'] if s['verdict'] == 'FAIL'])
        self.assertEqual(record['revert']['coreMhz'], 1763)

    def test_nonblocking_drift_gate_records_and_continues(self):
        # Session D's gates are non-blocking so an unattended session runs to the end; the breach
        # is recorded, and the scorer applies the same 1.5% rule afterwards.
        self.mock['driftPct'] = 1.6
        proc, record = self.engine()
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertEqual(record['status'], 'PASS')
        gates = [s for s in record['steps'] if s['key'].endswith('/stock-return')]
        self.assertEqual([g['key'] for g in gates], ['stock-4/stock-return', 'stock-6/stock-return'])
        self.assertTrue(all(g['witness']['exceeded'] for g in gates))
        self.assertIn('Recorded; not stopping.', proc.stdout)

    def test_stock_clocks_after_applied_profile_fail_witness(self):
        self.mock['witnesses']['3']['core'] = 1763
        proc, record = self.engine()
        self.assertNotEqual(proc.returncode, 0)
        self.assertIn('edit2-3/witness', [s['key'] for s in record['steps'] if s['verdict'] == 'FAIL'])
        failed = [s for s in record['steps'] if s['key'] == 'edit2-3/witness'][0]
        self.assertEqual(failed['witness']['coreMhz'], 1763)
        self.assertEqual(record['revert']['coreMhz'], 1763)

    def test_hwinfo_fallback_records_manual_path(self):
        self.mock['hwinfoStartFail'] = True
        proc, record = self.engine()
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        starts = [s for s in record['steps'] if s['type'] == 'hwinfo-start']
        self.assertTrue(starts)
        self.assertTrue(all(s['witness']['mode'] == 'manual' for s in starts))
        self.assertIn('hwinfo-rtx3070ti-sessiond-stock-1', starts[0]['witness']['path'])

    def test_resume_after_interrupted_suite_keeps_old_attempt(self):
        self.mock['failSuite'] = True
        first, old = self.engine()
        self.assertNotEqual(first.returncode, 0)
        self.assertEqual(old['status'], 'FAIL')
        self.mock['failSuite'] = False
        second, record = self.engine(resume=True)
        self.assertEqual(second.returncode, 0, second.stdout + second.stderr)
        self.assertEqual(record['status'], 'PASS')
        self.assertTrue(any(s['verdict'] == 'FAIL' for s in record['steps']))
        paths = [s['witness']['path'] for s in record['steps']
                 if s['type'] == 'hwinfo-start' and s['verdict'] == 'PASS']
        self.assertTrue(any('-resume-' in p for p in paths))
        self.assertEqual(len(paths), len(set(paths)))

    def test_second_resume_reruns_a_run_whose_latest_attempt_failed(self):
        # GPT Job 93, R2: a run's log-stop fails, then on resume its suite fails. Its historical
        # PASS entries now number as many as its steps, so counting them called the run complete
        # and a second resume skipped it, leaving a failed suite as its latest attempt.
        self.mock['failHwinfoStop'] = True
        first, _ = self.engine()
        self.assertNotEqual(first.returncode, 0)
        self.mock['failHwinfoStop'] = False
        self.mock['failSuite'] = True
        second, _ = self.engine(resume=True)
        self.assertNotEqual(second.returncode, 0)
        self.mock['failSuite'] = False
        third, record = self.engine(resume=True)
        self.assertEqual(third.returncode, 0, third.stdout + third.stderr)
        latest = {}
        for step in record['steps']:
            latest[step['key']] = step['verdict']
        self.assertEqual({k: v for k, v in latest.items() if v != 'PASS'}, {})
        self.assertEqual(record['status'], 'PASS')

    def test_refuses_session_overwrite(self):
        first, _ = self.engine()
        self.assertEqual(first.returncode, 0, first.stdout + first.stderr)
        second, record = self.engine()
        self.assertNotEqual(second.returncode, 0)
        self.assertIn('Refusing to overwrite session', second.stdout)
        self.assertEqual(record['status'], 'PASS')

    def test_validator_rejects_malformed_plans(self):
        mutations = []
        def altered(change):
            p = copy.deepcopy(self.catalog)
            change(p)
            mutations.append(p)
        altered(lambda p: p['runs'][0]['steps'][0].update(type='unknown'))
        altered(lambda p: p.pop('volumeLabel'))
        altered(lambda p: p['revert']['witness'].pop('memoryMax'))
        altered(lambda p: p['runs'][0]['steps'][2].pop('limit'))
        altered(lambda p: p['runs'][0]['steps'][0].update(path='Profiles/VEN.cfg'))
        altered(lambda p: p['runs'][1]['steps'].pop(2))  # suite with no start
        altered(lambda p: p['runs'][2]['steps'][1].update(path=p['runs'][1]['steps'][2]['path']))
        altered(lambda p: p['runs'][5]['steps'][1].update(minMhz=50))
        altered(lambda p: p['runs'][5]['steps'][1].update(maxMhz=3000))
        altered(lambda p: p['runs'][5]['steps'][1].update(iterations=[120, 200]))
        altered(lambda p: p['runs'][5]['steps'][1].update(workload='gemm;calc'))
        altered(lambda p: p['runs'][2]['steps'][0].update(type='hwinfo-start', path='relative.csv'))
        altered(lambda p: p['runs'][0]['steps'][3].update(maxUtil=0))
        altered(lambda p: p['runs'][1]['steps'][0].update(slot=0))
        altered(lambda p: p['runs'][1]['steps'][1].pop('memoryMax'))
        altered(lambda p: p['runs'][1]['steps'][1].update(coreMax=3000))
        altered(lambda p: p['runs'][1]['steps'].pop(1))  # applied profile without a witness
        altered(lambda p: p['runs'][1]['steps'][2].update(path='relative.csv'))
        altered(lambda p: p['runs'][1]['steps'][2].update(path='C:/Temp/hwinfo.csv'))
        altered(lambda p: p['runs'][1]['steps'][4].update(type='hwinfo-start', path='kit:/results/extra.csv'))
        altered(lambda p: p['runs'][1]['steps'][3].pop('settings'))
        altered(lambda p: p['runs'][5]['steps'][1].pop('output'))
        altered(lambda p: p['runs'][5]['steps'][1].update(output='C:/Temp/sweep'))
        altered(lambda p: p['runs'][0]['steps'][5].update(instruction=''))
        altered(lambda p: p['runs'][1]['steps'].insert(3, {'id':'bad-profile','type':'apply-profile','name':'Bad','slot':1}))
        altered(lambda p: p['runs'].insert(2, p['runs'].pop(5)))
        altered(lambda p: p['runs'].insert(1, p['runs'].pop(-1)))
        altered(lambda p: p['runs'].pop(0))
        results = self.validate_many(mutations)
        for i, proc in enumerate(results):
            with self.subTest(mutation=i):
                self.assertNotEqual(proc.returncode, 0, proc.stdout + proc.stderr)

    def test_all_scripts_parse_and_are_ascii(self):
        scripts = sorted(APP.glob('*.ps1'))
        # Keep ASCII assertions independent: a bad file must not hide parse checks of later files.
        for script in scripts:
            with self.subTest(script=script.name):
                self.assertTrue(script.read_bytes().isascii())
        manifest = self.write('parse-cases.json', dict(cases=[
            dict(id=i, path=str(script)) for i, script in enumerate(scripts)]))
        quoted = str(manifest).replace("'", "''")
        command = (f"$inputCases=Get-Content -LiteralPath '{quoted}' -Raw -Encoding UTF8 | ConvertFrom-Json; "
                   "$rows=@(foreach($case in @($inputCases.cases)){ $e=$null; "
                   "[void][System.Management.Automation.Language.Parser]::ParseFile($case.path,[ref]$null,[ref]$e); "
                   "[pscustomobject]@{id=[int]$case.id; code=[int]($e.Count -gt 0); "
                   "errors=(@($e | ForEach-Object { $_.Message }) -join '; ')} }); "
                   "@{cases=$rows} | ConvertTo-Json -Depth 8 -Compress")
        # 60 s, not 10: a cold pwsh start on the Ubuntu runner took over 10 s twice on 2026-10-06
        # (runs 37492019240, 37511221835) while the parse itself is instant.
        proc = subprocess.run([PS, '-NoProfile', '-Command', command],
                              capture_output=True, text=True, timeout=60)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        rows = json.loads(proc.stdout)['cases']
        self.assertEqual([row['id'] for row in rows], list(range(len(scripts))))
        for script, row in zip(scripts, rows):
            with self.subTest(script=script.name):
                self.assertEqual(row['code'], 0, row['errors'])

    def test_hwinfo_voltage_reader_handles_duplicate_headers_and_footer(self):
        source = ROOT / 'data' / 'frequency-sweeps' / 'rtx3070ti-20260825' / 'hwinfo-oc' / 'hwinfo-oc-membw-matched2130.csv'
        if not source.exists():
            self.skipTest('HWiNFO fixture is unavailable')
        with source.open(encoding='cp1252', newline='') as f:
            rows = list(csv.reader(f))
        column = [i for i, name in enumerate(rows[0]) if name.startswith('GPU Core Voltage')]
        self.assertEqual(len(column), 1)
        actual_rows = [r for r in rows[1:] if len(r) == len(rows[0]) and r[0] != 'Date' and r[0]]
        expected = float(actual_rows[-1][column[0]])
        helper = str(APP / 'Hwinfo-Csv.ps1').replace("'", "''")
        data = str(source).replace("'", "''")
        command = f". '{helper}'; Get-HwinfoCoreVoltage '{data}'"
        args = [PS, '-NoProfile']
        if os.name == 'nt':
            args += ['-ExecutionPolicy', 'Bypass']
        proc = subprocess.run(args + ['-Command', command], capture_output=True, text=True, timeout=20)
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertAlmostEqual(float(proc.stdout.strip()), expected)

    def read_voltage(self, header, rows):
        path = self.dir / 'igpu.csv'
        with path.open('w', encoding='cp1252', newline='') as f:
            writer = csv.writer(f)
            writer.writerow(header)
            writer.writerows(rows)
        helper = str(APP / 'Hwinfo-Csv.ps1').replace("'", "''")
        data = str(path).replace("'", "''")
        args = [PS, '-NoProfile']
        if os.name == 'nt':
            args += ['-ExecutionPolicy', 'Bypass']
        return subprocess.run(args + ['-Command', f". '{helper}'; Get-HwinfoCoreVoltage '{data}'"],
                              capture_output=True, text=True, timeout=20)

    def test_hwinfo_voltage_reader_accepts_appended_sensor_columns(self):
        # Synthetic version of RTX 3070 attempt 1: append after the original
        # trailing separator, and exceed the reader's 15-row fallback window.
        header = ['Date', 'Time', 'GPU Core Voltage [V]', 'GPU Clock [MHz]', '']
        opening = ['7.11.2026', '13:51:40.434', '0.744', '1155.0', '']
        wider = [['7.11.2026', '13:52:1.475', '0.838', '1575.0', '69', '2', '']
                 for _ in range(16)]
        closing = header[:-1] + ['GPU Right Fan [RPM]', 'GPU Right Fan PWM [%]', '']
        groups = ['', '', 'GPU', 'GPU', 'GPU', 'GPU', '']
        for footer in ([], [closing, groups]):
            with self.subTest(footer=bool(footer)):
                proc = self.read_voltage(header, [opening] + wider + footer)
                self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
                self.assertAlmostEqual(float(proc.stdout.strip()), 0.838)
        proc = self.read_voltage(header, [opening])
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertAlmostEqual(float(proc.stdout.strip()), 0.744)

    def test_hwinfo_voltage_reader_skips_unterminated_wider_row(self):
        # This partial append already has the opening header's width and a
        # plausible numeric voltage. It must not override the complete row.
        path = self.dir / 'partial.csv'
        path.write_text('Date,Time,GPU Core Voltage [V],GPU Clock [MHz],\n'
                        '7.11.2026,13:52:1.475,0.838,1575.0,69,2,\n'
                        '7.11.2026,13:52:1.984,0.999,1575.0,', encoding='ascii')
        helper = str(APP / 'Hwinfo-Csv.ps1').replace("'", "''")
        quoted = str(path).replace("'", "''")
        proc = self.ps_command(f". '{helper}'; Get-HwinfoCoreVoltage '{quoted}'")
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertAlmostEqual(float(proc.stdout.strip()), 0.838)

    def test_hwinfo_voltage_reader_ignores_integrated_gpu_column(self):
        # The first live run, 2026-09-23, on a Ryzen 9700X: its Radeon iGPU adds
        # "GPU Core Voltage (VDDCR_GFX) [V]" beside the NVIDIA "GPU Core Voltage [V]". The reader
        # demanded exactly one prefix match and failed every sample. Worse, the iGPU read 0.725 V,
        # inside the 5060 Ti witness window, so picking it would have passed on the wrong GPU.
        header = ['Date', 'Time', 'GPU Core Voltage (VDDCR_GFX) [V]', 'GPU Clock [MHz]',
                  'GPU Core Voltage [V]', 'GPU Clock [MHz]']
        rows = [['23.9.2026', '18:51:0%d' % i, '0.725', '600.0', '0.720', '1537.0'] for i in range(5)]
        proc = self.read_voltage(header, rows)
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertAlmostEqual(float(proc.stdout.strip()), 0.720)

    def test_hwinfo_voltage_reader_picks_the_loaded_gpu_among_same_named_columns(self):
        header = ['Date', 'Time', 'GPU Core Voltage [V]', 'GPU Clock [MHz]',
                  'GPU Core Voltage [V]', 'GPU Clock [MHz]']
        rows = [['23.9.2026', '18:51:0%d' % i, '0.900', '350.0', '0.720', '1537.0'] for i in range(5)]
        proc = self.read_voltage(header, rows)
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertAlmostEqual(float(proc.stdout.strip()), 0.720)

    def test_hwinfo_manual_fallback_requires_file_growth(self):
        path = self.dir / 'log.csv'
        path.write_text('Date,Voltage\n', encoding='ascii')
        helper = str(APP / 'Hwinfo-Csv.ps1').replace("'", "''")
        data = str(path).replace("'", "''")
        command = f". '{helper}'; Assert-HwinfoLogGrowth '{data}' -FirstDelayMs 150 -SecondDelayMs 150"
        args = [PS, '-NoProfile']
        if os.name == 'nt':
            args += ['-ExecutionPolicy', 'Bypass']
        frozen = subprocess.run(args + ['-Command', command], capture_output=True, text=True, timeout=10)
        self.assertNotEqual(frozen.returncode, 0)
        self.assertIn('not growing', frozen.stderr + frozen.stdout)
        # A real HWiNFO log grows continuously. A single append at a fixed delay raced PowerShell 7's
        # slower start on Linux CI (the append landed before the first size read), so append
        # every 100 ms for as long as the check runs.
        done = threading.Event()
        def append():
            while not done.is_set():
                with path.open('a', encoding='ascii') as f:
                    f.write('2026-09-23,0.85\n')
                time.sleep(0.1)
        thread = threading.Thread(target=append)
        thread.start()
        try:
            growing_command = f". '{helper}'; Assert-HwinfoLogGrowth '{data}' -FirstDelayMs 200 -SecondDelayMs 1200"
            growing = subprocess.run(args + ['-Command', growing_command], capture_output=True, text=True, timeout=10)
        finally:
            done.set()
            thread.join()
        self.assertEqual(growing.returncode, 0, growing.stdout + growing.stderr)

    def test_stock_drift_uses_median_absolute_matched_target_change(self):
        first = self.dir / 'first'
        last = self.dir / 'last'
        first.mkdir(); last.mkdir()
        names = ['target_frequency_mhz', 'achieved_frequency_avg', 'bench_throughput']
        for directory, factor in [(first, lambda i: 1.0),
                                  (last, lambda i: 1.01 if i < 6 else 1.016)]:
            with (directory / 'run-gemm_sweep.csv').open('w', newline='', encoding='ascii') as file:
                writer = csv.DictWriter(file, fieldnames=names)
                writer.writeheader()
                for i in range(13):
                    target = 855 + i * 105
                    writer.writerow({'target_frequency_mhz': target,
                                     'achieved_frequency_avg': target + (3 if directory == first else -3),
                                     'bench_throughput': 100 * factor(i)})
        helper = str(APP / 'Stock-Drift.ps1').replace("'", "''")
        a = str(first).replace("'", "''")
        b = str(last).replace("'", "''")
        command = f". '{helper}'; Measure-StockDrift '{a}' '{b}' @('gemm') | ConvertTo-Json -Compress"
        args = [PS, '-NoProfile']
        if os.name == 'nt':
            args += ['-ExecutionPolicy', 'Bypass']
        proc = subprocess.run(args + ['-Command', command], capture_output=True, text=True, timeout=10)
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        measured = json.loads(proc.stdout)
        self.assertAlmostEqual(measured['worstMedianAbsPct'], 1.6, places=6)
        self.assertAlmostEqual(measured['perWorkload']['gemm'], 1.6, places=6)

    def test_stock_drift_takes_its_point_count_from_the_sweep(self):
        # Session E2 (2026-09-27) sweeps a fixed 12-target list. A hard-coded 13 failed its gate
        # after all three suites had collected; the mock engine never wrote a 12-point CSV.
        def drift(count_first, count_last, changes):
            first = self.dir / f'f{count_first}{count_last}'
            last = self.dir / f'l{count_first}{count_last}'
            first.mkdir(); last.mkdir()
            names = ['target_frequency_mhz', 'achieved_frequency_avg', 'bench_throughput']
            for directory, count, factor in [(first, count_first, lambda i: 1.0),
                                             (last, count_last, lambda i: 1 + changes[i] / 100)]:
                with (directory / 'run-copy_sweep.csv').open('w', newline='', encoding='ascii') as file:
                    writer = csv.DictWriter(file, fieldnames=names)
                    writer.writeheader()
                    for i in range(count):
                        target = 855 + i * 105
                        writer.writerow({'target_frequency_mhz': target, 'achieved_frequency_avg': target,
                                         'bench_throughput': 100 * factor(i)})
            helper = str(APP / 'Stock-Drift.ps1').replace("'", "''")
            command = (f". '{helper}'; Measure-StockDrift '{str(first)}' '{str(last)}' @('copy') "
                       "| ConvertTo-Json -Compress")
            args = [PS, '-NoProfile']
            if os.name == 'nt':
                args += ['-ExecutionPolicy', 'Bypass']
            return subprocess.run(args + ['-Command', command], capture_output=True, text=True, timeout=10)
        # Twelve points: the median is the mean of the 6th and 7th, as statistics.median gives.
        changes = [0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.8, 0.9, 1.0, 1.1, 1.2, 1.3]
        proc = drift(12, 12, changes)
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertAlmostEqual(json.loads(proc.stdout)['worstMedianAbsPct'], 0.7, places=6)
        proc = drift(12, 11, changes)
        self.assertNotEqual(proc.returncode, 0)
        self.assertIn('same number of points', proc.stdout + proc.stderr)

    def test_pmon_gate_sums_processes_and_checks_video_engines(self):
        helper = str(APP / 'Pmon-Gate.ps1').replace("'", "''")
        command = (f". '{helper}'; "
                   "$rows=@('0 101 C 3 0 0 0 - - a','0 202 C 3 0 0 0 - - b',"
                   "'0 101 C 2 0 1 0 - - a','0 202 C 1 0 0 0 - - b'); "
                   "Measure-PmonQuiet $rows | ConvertTo-Json -Compress")
        args = [PS, '-NoProfile']
        if os.name == 'nt':
            args += ['-ExecutionPolicy', 'Bypass']
        proc = subprocess.run(args + ['-Command', command], capture_output=True, text=True, timeout=10)
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        measured = json.loads(proc.stdout)
        self.assertEqual(measured['maxSm'], 6)
        self.assertEqual(measured['maxEncoder'], 1)
        self.assertEqual(measured['maxDecoder'], 0)
        self.assertEqual(measured['samples'], 2)

    def test_sync_kit_lists_every_runtime_file(self):
        kit = self.dir / 'headroom-kit'
        (kit / 'python').mkdir(parents=True)
        (kit / 'python' / 'python.exe').write_bytes(b'fixture')
        cmd = [PS, '-NoProfile']
        if os.name == 'nt':
            cmd += ['-ExecutionPolicy', 'Bypass']
        cmd += ['-File', str(ROOT / 'tools' / 'collection-kit' / 'Sync-Kit.ps1'),
                '-KitPath', str(kit), '-WhatIfOnly']
        proc = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, timeout=20)
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        for file in ['RUN-BENCH.bat', 'Run-Plan.ps1', 'Bench-Window.ps1', 'Bench-Display.ps1',
                     'Run-Child.ps1', 'Test-Plan.ps1', 'New-Plan.ps1',
                     'Hwinfo-Csv.ps1', 'Stock-Drift.ps1', 'Pmon-Gate.ps1', 'sessiond-3070ti.json', 'sessione-2060s.json', 'sessiond2-3070ti.json', 'sessione2-2060s.json', 'build_sessione2.py',
                     'Invoke-HwinfoLogging.ps1', 'Write-Atomic.ps1', 'Profile-Hash.ps1', 'Card-Checks.ps1',
                     'newcard-rtx40-50.json', 'newcard-rtx3070.json', 'build_newcard.py', 'Desktop-Load.ps1',
                     'check_desktop_load.py', 'read_live_curve.py', 'decode_profiles.py']:
            self.assertIn(file, proc.stdout)
        # Every run list and builder in the catalog folder (2026-11-05: section 23's two lists were
        # built and tested but missing from the kit, which copies an explicit list).
        for path in sorted((APP / 'catalog').glob('*.json')) + sorted((APP / 'catalog').glob('build_*.py')):
            self.assertIn(path.name, proc.stdout)

    def desktop_fixture(self, fps=31, bus=0, header=None, sample_values=None):
        directory = self.dir / 'desktop fixtures with spaces'
        directory.mkdir(exist_ok=True)
        header = header or ['Date', 'Time', 'GPU Clock [MHz]', 'GPU Bus Load [%]',
                            'GPU Clock [MHz]', 'GPU Crossbar Clock [MHz]', 'GPU Bus Load [%]',
                            'Framerate Presented (avg) [FPS]']
        # The iGPU is deliberately busier than NVIDIA. Only NVIDIA bus load counts.
        values = sample_values or [[10, bus, fps], [90, bus, fps]]
        stamp = datetime.datetime(2026, 10, 3, 12, tzinfo=datetime.timezone(datetime.timedelta(hours=-7)))
        log = directory / 'suite-log.csv'
        with log.open('w', newline='', encoding='latin-1') as handle:
            writer = csv.writer(handle)
            writer.writerow(header)
            # Outside-window load must not contaminate the screen.
            for second, igpu, nvidia, presented in [(-2, 95, 99, 200), (1, *values[0]), (2, *values[1]), (5, 95, 99, 200)]:
                local = stamp + datetime.timedelta(seconds=second)
                readings = ['100', str(igpu), '1500', '1400', str(nvidia), str(presented)]
                writer.writerow([local.strftime('%d.%m.%Y'), local.strftime('%H:%M:%S.%f'), *readings])
            writer.writerow(header)  # HWiNFO repeats its header.
            writer.writerow(['03.10.2026', '12:00:01.500', 'partial'])
        files = []
        for name in ('gemm', 'membw'):
            path = directory / f'run_{name}_sweep.csv'
            with path.open('w', newline='', encoding='utf-8-sig') as handle:
                writer = csv.DictWriter(handle, fieldnames=['target_frequency_mhz', 'achieved_clock_mhz',
                                                           'window_start_unix', 'window_end_unix'])
                writer.writeheader()
                writer.writerow(dict(target_frequency_mhz=1545, achieved_clock_mhz=1537.2,
                                     window_start_unix=stamp.timestamp(), window_end_unix=stamp.timestamp()+3))
            files.append(str(path))
        return dict(sweepFiles=files, log=str(log), utcOffset='-07:00')

    def desktop_check(self, fixture):
        proc = self.ps_command(
            f". '{str(APP / 'Desktop-Load.ps1').replace(chr(39), chr(39)*2)}'; "
            f"$f=Get-Content '{str(self.write('desktop-input.json', fixture)).replace(chr(39), chr(39)*2)}' -Raw | ConvertFrom-Json; "
            f"Invoke-BenchDesktopCheck '{str(Path(sys.executable)).replace(chr(39), chr(39)*2)}' "
            f"'{str(APP / 'check_desktop_load.py').replace(chr(39), chr(39)*2)}' "
            "$f.sweepFiles $f.log $f.utcOffset | ConvertTo-Json -Depth 12 -Compress")
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        return json.loads(proc.stdout)

    def desktop_plan(self, fixture):
        plan = copy.deepcopy(self.catalog)
        plan['card'].pop('legacyDerivedGrids', None)
        source = plan['runs'][1]
        source['requires'] = []
        source['steps'] = [s for s in source['steps'] if s['type'] in ('hwinfo-start', 'suite', 'hwinfo-stop')]
        source['steps'].append(dict(id='after-check', name='Following step', type='human', instruction='Later work.'))
        plan['runs'] = [source]
        label = next(s['label'] for s in source['steps'] if s['type'] == 'suite')
        self.mock['desktopLoadFixtures'] = {label: fixture}
        self.mock['desktopCheckPython'] = sys.executable
        return plan

    def test_desktop_screen_uses_nvidia_window_medians_and_all_suite_files(self):
        result = self.desktop_check(self.desktop_fixture(fps=30, bus=10))
        self.assertEqual(result['status'], 'quiet')  # Equality is not above either threshold.
        self.assertEqual(result['checked'], 2)
        self.assertEqual(result['busColumnIndex'], 6)
        self.assertTrue(all(w['busMedian'] == 10 and w['fpsMedian'] == 30 for w in result['windows']))
        self.assertTrue(all(w['fpsSamples'] == 2 for w in result['windows']))
        result = self.desktop_check(self.desktop_fixture(fps=31, bus=0))
        self.assertEqual(result['status'], 'DESKTOP LOAD')
        self.assertEqual(result['flagged'], 2)
        # Framerate alone flags when it is logged (2026-10-03): kernels reach 13-36% bus load by
        # themselves on a quiet desktop, so 11% at a quiet framerate is reported, not flagged.
        result = self.desktop_check(self.desktop_fixture(fps=0, bus=11))
        self.assertEqual(result['status'], 'quiet')
        self.assertEqual(result['flagged'], 0)
        result = self.desktop_check(self.desktop_fixture(sample_values=[[90, 0, 0], [90, 22, 62]]))
        self.assertEqual(result['windows'][0]['fpsMedian'], 31)  # Even-sample median, not either sample.
        self.assertEqual(result['windows'][0]['busMedian'], 11)

    def test_desktop_missing_columns_windows_and_nonfinite_samples_are_unchecked(self):
        fixture = self.desktop_fixture()
        Path(fixture['log']).write_text('Date,Time,Temperature\n03.10.2026,12:00:01.000,55\n', encoding='ascii')
        self.assertEqual(self.desktop_check(fixture)['status'], 'unchecked')
        # Partial coverage remains unchecked even when the other workload is quiet.
        fixture = self.desktop_fixture(fps=0, bus=0)
        Path(fixture['sweepFiles'][0]).write_text('target_frequency_mhz,window_start_unix,window_end_unix\n1545,,\n', encoding='ascii')
        result = self.desktop_check(fixture)
        self.assertEqual(result['status'], 'unchecked')
        self.assertEqual((result['checked'], result['unchecked']), (1, 1))
        fixture = self.desktop_fixture(fps='NaN', bus='inf')
        self.assertEqual(self.desktop_check(fixture)['status'], 'unchecked')
        fixture['utcOffset'] = '+00:00'  # No matching local-time samples.
        self.assertEqual(self.desktop_check(fixture)['status'], 'unchecked')
        Path(fixture['log']).unlink()
        self.assertEqual(self.desktop_check(fixture)['status'], 'unchecked')

    def appended_column_log(self, fixture, closing):
        """Rewrite the fixture's log the way HWiNFO wrote the 2026-10-17 practice run's: the opening
        header ends in an empty cell, rows from second 2 on carry one extra trailing value, and the
        log may close with a repeated header (`closing`, or none when None)."""
        header = ['Date', 'Time', 'GPU Clock [MHz]', 'GPU Bus Load [%]', 'GPU Clock [MHz]',
                  'GPU Crossbar Clock [MHz]', 'GPU Bus Load [%]', 'Framerate Presented (avg) [FPS]', '']
        stamp = datetime.datetime(2026, 10, 3, 12, tzinfo=datetime.timezone(datetime.timedelta(hours=-7)))
        with Path(fixture['log']).open('w', newline='', encoding='latin-1') as handle:
            writer = csv.writer(handle)
            writer.writerow(header)
            for second in (1, 2):
                local = stamp + datetime.timedelta(seconds=second)
                row = [local.strftime('%d.%m.%Y'), local.strftime('%H:%M:%S.%f'), '100', '10', '1500', '1400',
                       '0', '20', '']
                if second == 2:
                    row[-1:] = ['2100', '']   # the new sensor's value, then the trailing empty cell
                writer.writerow(row)
            if closing is not None:
                writer.writerow(closing)

    def test_desktop_screen_reads_rows_with_columns_appended_mid_log_only_when_proven(self):
        names = ['Date', 'Time', 'GPU Clock [MHz]', 'GPU Bus Load [%]', 'GPU Clock [MHz]',
                 'GPU Crossbar Clock [MHz]', 'GPU Bus Load [%]', 'Framerate Presented (avg) [FPS]']
        fixture = self.desktop_fixture()
        # Proven: the closing header keeps every opening name in place and adds one at the end.
        self.appended_column_log(fixture, names + ['GPU Clock (Effective) [MHz]', ''])
        result = self.desktop_check(fixture)
        self.assertEqual(result['status'], 'quiet')
        self.assertEqual(result['appendedColumns'], ['GPU Clock (Effective) [MHz]'])
        self.assertTrue(all(w['fpsSamples'] == 2 for w in result['windows']))
        # Not proven: no closing header, so the longer row is refused and the refusal is reported.
        self.appended_column_log(fixture, None)
        result = self.desktop_check(fixture)
        self.assertEqual(result['refusedLongerRows'], 1)
        self.assertTrue(all(w['fpsSamples'] == 1 for w in result['windows']))
        self.assertIn('no closing header proves', result['reason'])
        # A repeated header whose names moved (a column inserted mid-row) makes every position in the
        # log untrustworthy, so the whole log is refused (GPT Job 107, F2-F3), not just the longer rows.
        self.appended_column_log(fixture, names[:4] + ['Inserted [MHz]'] + names[4:] + [''])
        result = self.desktop_check(fixture)
        self.assertEqual(result['status'], 'unchecked')
        self.assertIn('does not keep the opening column names in place', result['reason'])
        self.assertEqual(result['windows'], [])
        self.assertNotIn('appendedColumns', result)
        # A sensor-group label line after the closing header is not a refused sample (Job 107, F6).
        self.appended_column_log(fixture, None)
        with Path(fixture['log']).open('a', newline='', encoding='latin-1') as handle:
            csv.writer(handle).writerow(['', '', 'Memory', 'GPU [#0]: NVIDIA', '', '', '', '', '', 'extra'])
        self.assertEqual(self.desktop_check(fixture)['refusedLongerRows'], 1)

    def test_desktop_snapshot_preserves_foreground_and_distinct_pids(self):
        self.mock['desktopSnapshot'] = dict(foreground=dict(pid=42, process='renderer', title='Window title'), samples=[
            dict(InstanceName=f'pid_{pid}_luid_0_phys_0_eng_0_engtype_{engine}', CookedValue=value)
            for pid, engine, value in [(42, '3D', .8), (42, '3D', .4), (43, '3D', .6),
                                       (43, '3D', .2), (44, 'Copy', .1), (44, 'Copy', .1)]])
        proc, record = self.engine()
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        snapshot = record['desktopPreflights'][0]['snapshot']
        self.assertEqual(snapshot['foreground']['title'], 'Window title')
        self.assertEqual([u['pid'] for u in snapshot['gpuUsers']], [42, 43])
        self.assertAlmostEqual(snapshot['gpuUsers'][0]['percent'], .6)
        self.mock['desktopSnapshot']['counterError'] = 'Counters unavailable.'
        proc, record = self.engine(session=self.dir / 'counter-missing.json')
        snapshot = record['desktopPreflights'][0]['snapshot']
        self.assertEqual(snapshot['foreground']['pid'], 42)
        self.assertIn('Counters unavailable.', snapshot['errors'][0])

    def test_renderer_list_defaults_and_plan_generation_and_exact_window_selection(self):
        catalog = json.loads((APP / 'catalog/localtest-5060ti.json').read_text(encoding='utf-8'))
        self.assertEqual(catalog['minimizeKnownRenderers'], ['claude'])
        plan = copy.deepcopy(self.catalog)
        plan['minimizeKnownRenderers'] = ['claude']
        self.mock['rendererWindows'] = [dict(pid=1, process='claude', handle=100, alreadyMinimized=False),
                                        dict(pid=2, process='claude', handle=200, alreadyMinimized=True),
                                        dict(pid=3, process='other', handle=300, alreadyMinimized=False)]
        proc, record = self.engine(plan)
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        minimized = record['desktopPreflights'][0]['minimizeKnownRenderers']
        self.assertEqual([w['handle'] for w in minimized['windows']], [100, 200])
        self.assertTrue(all(w['minimizedVerified'] for w in minimized['windows']))
        proc, record = self.engine(session=self.dir / 'no-renderers.json')
        self.assertEqual(record['desktopPreflights'][0]['minimizeKnownRenderers']['names'], [])
        self.assertEqual(record['desktopPreflights'][0]['minimizeKnownRenderers']['windows'], [])
        queue = self.write('renderer-queue.json', dict(runs=plan['runs']))
        catalog_path = self.write('renderer-catalog.json', plan)
        output = self.dir / 'renderer-plan.json'
        made = self.ps('New-Plan.ps1', '-CatalogPath', catalog_path, '-QueuePath', queue, '-OutputPath', output)
        self.assertEqual(made.returncode, 0, made.stdout + made.stderr)
        self.assertEqual(json.loads(output.read_text(encoding='utf-8'))['minimizeKnownRenderers'], ['claude'])
        invalid_plans = []
        for invalid in ('claude', ['*'], ['claude.exe'], ['HWiNFO64'], [42]):
            bad = copy.deepcopy(plan)
            bad['minimizeKnownRenderers'] = invalid
            invalid_plans.append(bad)
        plan['runs'][0]['steps'].insert(0, dict(id='minimize', name='Minimize known renderers', type='minimize-known-renderers'))
        results = self.validate_many(invalid_plans + [plan])
        for proc in results[:-1]:
            self.assertNotEqual(proc.returncode, 0)
        self.assertEqual(results[-1].returncode, 0)
        self.mock['rendererWindows'][0]['fail'] = True
        proc, record = self.engine(plan, session=self.dir / 'minimize-failure.json')
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn('Could not verify minimized window', record['desktopPreflights'][0]['minimizeKnownRenderers']['errors'][0])
        explicit = next(s for s in record['steps'] if s['type'] == 'minimize-known-renderers')
        self.assertFalse(explicit['witness']['windows'][0]['minimizedVerified'])

    def test_desktop_native_declarations_compile_without_calling_windows(self):
        helper = str(APP / 'Desktop-Load.ps1').replace("'", "''")
        proc = self.ps_command(f". '{helper}'; Initialize-BenchWindows; 'HeadroomBench.Desktop' -as [type] | ForEach-Object FullName")
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertEqual(proc.stdout.strip(), 'HeadroomBench.Desktop')

    def test_desktop_screen_checks_a_single_available_column_and_reports_partial_errors(self):
        fixture = self.desktop_fixture()
        log = Path(fixture['log'])
        for column, value, status in [('Framerate Presented (avg) [FPS]', 30, 'quiet'),
                                      ('Framerate Presented (avg) [FPS]', 31, 'DESKTOP LOAD'),
                                      ('GPU Bus Load [%]', 11, 'DESKTOP LOAD')]:
            log.write_text(f'Date,Time,{column}\n03.10.2026,12:00:01.000,{value}\n', encoding='ascii')
            self.assertEqual(self.desktop_check(fixture)['status'], status)
        fixture['sweepFiles'][1] = str(self.dir / 'missing_sweep.csv')
        result = self.desktop_check(fixture)
        self.assertEqual(result['status'], 'DESKTOP LOAD')
        self.assertEqual(result['flagged'], 1)
        self.assertIn('reason', result)

    def test_custom_sweep_receives_the_same_desktop_check(self):
        # Framerate flags since 2026-10-03; bus load alone no longer does.
        fixture = self.desktop_fixture(fps=31, bus=0)
        fixture['sweepFiles'] = fixture['sweepFiles'][:1]
        plan = self.desktop_plan(fixture)
        source = next(s for s in self.catalog['runs'][5]['steps'] if s['type'] == 'sweep')
        source = copy.deepcopy(source)
        source['label'] = next(s['label'] for s in plan['runs'][0]['steps'] if s['type'] == 'suite')
        plan['runs'][0]['steps'][1] = source
        proc, record = self.engine(plan)
        self.assertEqual(proc.returncode, 1, proc.stdout + proc.stderr)
        measured = next(s for s in record['steps'] if s['type'] == 'sweep')
        self.assertEqual(measured['desktopLoad']['status'], 'DESKTOP LOAD')
        self.assertEqual(measured['desktopLoad']['flagged'], 1)

    def test_desktop_result_is_recorded_per_step_and_survives_continue(self):
        fixture = self.desktop_fixture()
        plan = self.desktop_plan(fixture)
        proc, record = self.engine(plan)
        self.assertEqual(proc.returncode, 1, proc.stdout + proc.stderr)
        self.assertIsNotNone(record, proc.stdout + proc.stderr)
        measured = next(s for s in record['steps'] if s['type'] == 'suite')
        self.assertEqual(measured['verdict'], 'DESKTOP LOAD')
        self.assertEqual(measured['desktopLoad']['flagged'], 2)
        self.assertEqual(measured['desktopLoad']['acknowledgedBy'], 'operator')
        self.assertEqual(record['steps'][-1]['verdict'], 'PASS')
        self.assertEqual(record['status'], 'FAIL')
        self.assertIn('ACTION NEEDED: DESKTOP LOAD', proc.stdout)
        self.assertTrue(record['finalState']['clocks']['verified'])
        fixture = self.desktop_fixture(fps=0, bus=0)
        plan = self.desktop_plan(fixture)
        proc, record = self.engine(plan, resume=True)
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        replacements = [s for s in record['steps'] if s['type'] == 'suite']
        self.assertEqual([s['desktopLoad']['status'] for s in replacements], ['DESKTOP LOAD', 'quiet'])
        self.assertEqual(record['operatorState'], 'Stopping and reverting')
        self.assertIsNone(record['operatorMessage'])
        self.assertEqual(record['desktopPreflights'][-2]['key'], 'session-start')
        proc, record = self.engine(plan, session=self.dir / 'quiet-desktop.json')
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertEqual(next(s for s in record['steps'] if s['type'] == 'suite')['desktopLoad']['status'], 'quiet')
        Path(fixture['log']).write_text('Date,Time\n', encoding='ascii')
        proc, record = self.engine(plan, session=self.dir / 'unchecked-desktop.json')
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertEqual(next(s for s in record['steps'] if s['type'] == 'suite')['desktopLoad']['status'], 'unchecked')

    def test_desktop_pause_waits_for_fresh_continue_or_stop(self):
        for action in ('continue', 'stop'):
            with self.subTest(action=action):
                plan = self.desktop_plan(self.desktop_fixture())
                self.mock['desktopPauseWait'] = True
                session = self.dir / f'wait-{action}.json'
                control = Path(str(session) + '.control.json')
                control.write_text(json.dumps(dict(pause=False, stop=False, **{'continue': True})), encoding='utf-8')
                plan_path = self.write('wait-plan.json', plan)
                mock_path = self.write('wait-mock.json', self.mock)
                cmd = [PS, '-NoProfile'] + (['-ExecutionPolicy', 'Bypass'] if os.name == 'nt' else [])
                cmd += ['-File', str(APP / 'Run-Plan.ps1'), '-PlanPath', str(plan_path), '-SessionPath', str(session),
                        '-DryRun', '-MockPath', str(mock_path), '-ParentPid', str(os.getpid())]
                process = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
                def cleanup(p=process):
                    if p.poll() is None:
                        p.kill()
                    p.communicate()
                self.addCleanup(cleanup)
                deadline = time.monotonic() + 20
                while time.monotonic() < deadline:
                    try:
                        record = json.loads(session.read_text(encoding='utf-8'))
                        if record['operatorState'] == 'Paused':
                            break
                    except (OSError, ValueError):
                        pass
                    if process.poll() is not None:
                        stdout, stderr = process.communicate()
                        self.fail('Engine exited before pause: ' + stdout + stderr)
                    time.sleep(.05)
                else:
                    self.fail('Desktop pause was never published.')
                time.sleep(.8)
                self.assertIsNone(process.poll(), 'A stale Continue bypassed the desktop warning.')
                self.assertIn('DESKTOP LOAD', record['operatorMessage'])
                self.assertFalse(any(s['key'].endswith('/after-check') for s in record['steps']))
                control.write_text(json.dumps(dict(pause=False, stop=action == 'stop', **{'continue': action == 'continue'})), encoding='utf-8')
                stdout, stderr = process.communicate(timeout=15)
                self.assertEqual(process.returncode, 1, stdout + stderr)
                record = json.loads(session.read_text(encoding='utf-8'))
                self.assertEqual(any(s['key'].endswith('/after-check') for s in record['steps']), action == 'continue')
                self.assertTrue(record['finalState']['clocks']['verified'])

    def test_new_desktop_runtime_files_are_copied_and_verified_on_temporary_kit(self):
        kit = self.dir / 'headroom-kit'
        (kit / 'python').mkdir(parents=True)
        (kit / 'python/python.exe').write_bytes(b'fixture')
        cmd = [PS, '-NoProfile'] + (['-ExecutionPolicy', 'Bypass'] if os.name == 'nt' else [])
        # PS 5.1 launched beneath PS 7 can inherit PS 7's Utility module first; that module lacks
        # the PS 5.1 script function Get-FileHash. Import the current host's own bundled module.
        script = str(ROOT / 'tools/collection-kit/Sync-Kit.ps1').replace("'", "''")
        destination = str(kit).replace("'", "''")
        cmd += ['-Command', "Import-Module (Join-Path $PSHOME 'Modules/Microsoft.PowerShell.Utility') -Force; "
                f"& '{script}' -KitPath '{destination}'"]
        proc = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, timeout=30)
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn('files match the repository', proc.stdout)
        for relative in ('tools/bench-app/Desktop-Load.ps1', 'tools/bench-app/check_desktop_load.py',
                         'tools/hwinfo-logging/check_desktop_load.py',
                         'tools/afterburner/read_live_curve.py', 'tools/afterburner/decode_profiles.py'):
            self.assertEqual((kit / relative).read_bytes(), (ROOT / relative).read_bytes())
        fixture = self.desktop_fixture(fps=0, bus=0)
        command = [sys.executable, str(kit / 'tools/bench-app/check_desktop_load.py'), '--hwinfo-log', fixture['log'],
                   '--utc-offset=-07:00']
        for path in fixture['sweepFiles']:
            command += ['--sweep', path]
        proc = subprocess.run(command, capture_output=True, text=True, timeout=10)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertEqual(json.loads(proc.stdout)['status'], 'quiet')

    @unittest.skipUnless(os.name == 'nt', 'WinForms needs Windows desktop')
    def test_window_opens_in_dry_run(self):
        mock = self.write('mock.json', self.mock)
        # -Hidden keeps the full ShowDialog path (timer, FormClosing) but off-screen and invisible,
        # so the suite stops flashing the bench window on the desktop (2026-09-29).
        proc = self.ps('Bench-Window.ps1', '-DryRun', '-MockPath', mock, '-AutoCloseSeconds', '1',
                       '-Hidden')
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        # 6 of 7 since 2026-09-23: C8 runs the evening before in shakedown-3070ti.json, so the
        # Session D catalog no longer preselects it.
        self.assertIn('CATALOG LOADED: 11 runs, 10 preselected.', proc.stdout)

    def test_hidden_refused_outside_dry_run(self):
        """A real bench window must never be hidden: -Hidden without -DryRun throws before any
        GPU query, catalog load or window."""
        proc = self.ps('Bench-Window.ps1', '-Hidden', '-AutoCloseSeconds', '1')
        self.assertNotEqual(proc.returncode, 0)
        self.assertIn('-Hidden is allowed only with -DryRun', proc.stdout + proc.stderr)
        self.assertNotIn('CATALOG LOADED', proc.stdout)


if __name__ == '__main__':
    class ReportingResult(unittest.TextTestResult):
        def addSuccess(self, test):
            super().addSuccess(test)
            print('[PASS] ' + test.id())

        def addSkip(self, test, reason):
            super().addSkip(test, reason)
            print('[SKIP] ' + test.id() + ': ' + reason)

    suite = unittest.defaultTestLoader.loadTestsFromModule(sys.modules[__name__])
    outcome = unittest.TextTestRunner(resultclass=ReportingResult).run(suite)
    raise SystemExit(0 if outcome.wasSuccessful() else 1)
