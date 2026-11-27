"""
run_experiments.py  -  Runner for groups of runs

Each run is a separate process (main.py). A run whose result CSV already
exists is skipped, so an interrupted group is resumed with the same command.

Groups of the small test before the full experiments (results go to
../result/<group>/):
  speed    set base, instance 1, 4 demand scenarios x 4 policies (16 runs);
           a first look at run times on any computer
  stage0   set base, instances 1-5, 4 demand scenarios x 4 policies (80 runs)
  stage1   last-mile cost level doubled (the upper end of the range):
           instances 1-5, HD and LD, Optimal and FM2 (20 runs)
  stage2a  scale sets s2, s3, s4 (one instance each, Optimal, Mixed) and the
           set r200 (instances 1-2, Gamma 20 and 100, HD and LD, Optimal)
           (11 runs)
  stage2b  scale sets s5 and s6 (one instance each, Optimal, Mixed) (2 runs);
           run them one at a time with all threads
  scale150 scale steps up to 150 zones, one instance each (4 runs)

Groups of the full experiments (4,400 runs):
  exp_base     set base, instances 1-50, 4 demand scenarios x 4 policies,
               Gamma 10 (800 runs)
  exp_cost     the same at last-mile cost levels 0.5, 1.5 and 2 (2,400 runs)
  exp_gamma    set s2b (150 zones), instances 1-10, Gamma 15, 30, 45, 60, 75
               (10% to 50% of the zones), 4 demand scenarios x 4 policies
               (800 runs)
  exp_scale    scale steps base, s2, s2b, s3: instances 1-10, Optimal, Mixed,
               Gamma = one fifth of the zones, 1 hour (40 runs)
  exp_det      deterministic model (Gamma 0), set base, instances 1-50,
               4 demand scenarios (200 runs); compared with exp_base by
               evaluate.py
  exp_lowprem  small extra cost of the faster options (reference costs 2.83,
               3.40, 5.94), set base, instances 1-10, 4 demand scenarios x
               4 policies (160 runs)

Files written to the result folder of a group:
  <run>.csv, <run>.iter.csv, <run>.sol.pkl   by main.py, one set per run
  logs/<run>.log          console output of the run
  gurobi_logs/<run>.log   solver log of the run
  runs.csv                one line per finished run: command, start, end,
                          elapsed time, exit code, status, end of the error
  runner.log              the progress lines shown on the screen
  environment_<time>.json computer, versions, code checksums, settings
  failures.log            names of the runs that failed
  check_report.txt, check_runs.csv   written by --check

Usage (from codes/):
  python run_experiments.py stage0 --workers 4 --threads 4
  python run_experiments.py stage0 --dry-run     # list the runs only
  python run_experiments.py stage0 --check       # what is there, what is missing,
                                                 # failures, run times, pass rule
"""

import os
import sys
import csv
import json
import time
import hashlib
import argparse
import platform
import threading
import subprocess
from datetime import datetime
from concurrent.futures import ThreadPoolExecutor, as_completed
from itertools import product

from calibration import setting_from, command_flags
from common import run_name, CODE_DIR

DI_ALL = ['HD', 'MD', 'LD', 'Mixed']
POLICIES = ['optimal', 'fm0', 'fm1', 'fm2']
RESULT_ROOT = os.path.normpath(os.path.join(CODE_DIR, '..', 'result'))

# Budget of the scale sets: one fifth of the customer zones (10 for 50 zones)
SCALE_SETS = {'s2': 20, 's2b': 30, 's3': 20, 's3b': 30, 's4': 40, 's5': 40, 's6': 80}

# Per group: default time limit per run (seconds), workers and threads
GROUPS = {
    'speed':   dict(time_limit=1800, workers=2, threads=4),
    'stage0':  dict(time_limit=1800, workers=4, threads=4),
    'stage1':  dict(time_limit=1800, workers=4, threads=4),
    'stage2a': dict(time_limit=3600, workers=4, threads=4),
    'stage2b': dict(time_limit=3600, workers=1, threads=16),
    'scale150': dict(time_limit=3600, workers=4, threads=4),
    'exp_base':    dict(time_limit=1800, workers=4, threads=4),
    'exp_cost':    dict(time_limit=1800, workers=4, threads=4),
    'exp_gamma':   dict(time_limit=1800, workers=4, threads=4),
    'exp_scale':   dict(time_limit=3600, workers=4, threads=4),
    'exp_det':     dict(time_limit=1800, workers=4, threads=4),
    'exp_lowprem': dict(time_limit=1800, workers=4, threads=4),
}

# Full experiments
COST_LEVELS = [0.5, 1.5, 2.0]                 # exp_cost (level 1 is exp_base)
GAMMA_SET, GAMMA_LEVELS = 's2b', [15, 30, 45, 60, 75]   # exp_gamma
SCALE_STEPS = [('base', 10), ('s2', 20), ('s2b', 30), ('s3', 20)]   # exp_scale
LOW_PREMIUM_REF = (2.83, 3.40, 5.94)          # exp_lowprem

# Pass rule of stage0: runs proven optimal within the time limit
STAGE0_RULE = {'optimal': (16, 20), 'uniform': (48, 60)}


def _job(policy, instance, gamma, seed, di, overrides=None, time_limit=None):
    """One run: name, command arguments after 'main.py', policy, time limit."""
    overrides = dict(COMMON_OVERRIDES, **(overrides or {}))
    setting = setting_from(**overrides)
    name = run_name(policy, instance, seed, di, gamma, setting)
    args = [instance, str(gamma), '--seed', str(seed), '--di', di, '--policy', policy]
    args += command_flags(overrides)
    return {'name': name, 'args': args, 'policy': policy, 'time_limit': time_limit}


# Overrides added to every run of the group (set from the command line)
COMMON_OVERRIDES = {}


def build_jobs(group, seeds=None):
    jobs = _build_jobs(group, seeds)
    return jobs


def _build_jobs(group, seeds=None):
    jobs = []
    if group == 'speed':
        for seed, di, pol in product(seeds or [1], DI_ALL, POLICIES):
            jobs.append(_job(pol, 'base', 10, seed, di))
    elif group == 'stage0':
        for seed, di, pol in product(seeds or range(1, 6), DI_ALL, POLICIES):
            jobs.append(_job(pol, 'base', 10, seed, di))
    elif group == 'stage1':
        for seed, di, pol in product(seeds or range(1, 6), ['HD', 'LD'], ['optimal', 'fm2']):
            jobs.append(_job(pol, 'base', 10, seed, di, overrides={'tc_scale': 2.0}))
    elif group == 'stage2a':
        for name in ('s2', 's3', 's4'):
            jobs.append(_job('optimal', name, SCALE_SETS[name], 1, 'Mixed'))
        for seed, gamma, di in product(seeds or [1, 2], [20, 100], ['HD', 'LD']):
            jobs.append(_job('optimal', 'r200', gamma, seed, di, time_limit=1800))
    elif group == 'scale150':
        # Scale steps up to 150 zones (s2, s2b, s3, s3b), Optimal, Mixed
        for name, seed in product(('s2', 's2b', 's3', 's3b'), seeds or [1]):
            jobs.append(_job('optimal', name, SCALE_SETS[name], seed, 'Mixed'))
    elif group == 'exp_base':
        for seed, di, pol in product(seeds or range(1, 51), DI_ALL, POLICIES):
            jobs.append(_job(pol, 'base', 10, seed, di))
    elif group == 'exp_cost':
        for level, seed, di, pol in product(COST_LEVELS, seeds or range(1, 51), DI_ALL, POLICIES):
            jobs.append(_job(pol, 'base', 10, seed, di, overrides={'tc_scale': level}))
    elif group == 'exp_gamma':
        for gamma, seed, di, pol in product(GAMMA_LEVELS, seeds or range(1, 11), DI_ALL, POLICIES):
            jobs.append(_job(pol, GAMMA_SET, gamma, seed, di))
    elif group == 'exp_scale':
        for (name, gamma), seed in product(SCALE_STEPS, seeds or range(1, 11)):
            jobs.append(_job('optimal', name, gamma, seed, 'Mixed'))
    elif group == 'exp_det':
        for seed, di in product(seeds or range(1, 51), DI_ALL):
            jobs.append(_job('optimal', 'base', 0, seed, di))
    elif group == 'exp_lowprem':
        for seed, di, pol in product(seeds or range(1, 11), DI_ALL, POLICIES):
            jobs.append(_job(pol, 'base', 10, seed, di, overrides={'tc_ref': LOW_PREMIUM_REF}))
    elif group == 'stage2b':
        for name in ('s5', 's6'):
            jobs.append(_job('optimal', name, SCALE_SETS[name], 1, 'Mixed'))
    else:
        raise ValueError(f"Unknown group: {group}")
    return jobs


def parse_seeds(text):
    if text is None:
        return None
    if '-' in text:
        lo, hi = text.split('-')
        return list(range(int(lo), int(hi) + 1))
    return [int(s) for s in text.split(',')]


# ---------------------------------------------------------------- environment

def _sha256(path):
    digest = hashlib.sha256()
    with open(path, 'rb') as f:
        digest.update(f.read())
    return digest.hexdigest()


def environment(args, n_jobs):
    """Computer, versions, code checksums and settings of this invocation."""
    info = {
        'time': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
        'group': args.group,
        'command': " ".join(sys.argv),
        'runs_in_group': n_jobs,
        'workers': args.workers,
        'threads_per_run': args.threads,
        'computer': platform.node(),
        'system': platform.platform(),
        'machine': platform.machine(),
        'processor': platform.processor(),
        'logical_cpus': os.cpu_count(),
        'python': sys.version.replace("\n", " "),
        'python_executable': sys.executable,
    }
    try:
        import psutil
        info['physical_cores'] = psutil.cpu_count(logical=False)
        info['memory_gb'] = round(psutil.virtual_memory().total / 2 ** 30, 2)
    except Exception:
        # psutil is not installed: physical cores unknown, memory where the
        # system can tell it without it
        info['physical_cores'] = None
        try:
            info['memory_gb'] = round(os.sysconf('SC_PAGE_SIZE') * os.sysconf('SC_PHYS_PAGES') / 2 ** 30, 2)
        except Exception:
            info['memory_gb'] = None
    for module in ('gurobipy', 'numpy', 'pandas', 'psutil'):
        try:
            mod = __import__(module)
            if module == 'gurobipy':
                info[module] = ".".join(str(v) for v in mod.gurobi.version())
            else:
                info[module] = mod.__version__
        except Exception as error:
            info[module] = f"not available ({type(error).__name__})"
    info['code_sha256'] = {name: _sha256(os.path.join(CODE_DIR, name))
                           for name in sorted(os.listdir(CODE_DIR)) if name.endswith('.py')}
    return info


# -------------------------------------------------------------------- running

class Progress:
    """Progress lines on the screen and in runner.log."""

    def __init__(self, jobs, todo, workers, log_path, result_dir):
        self.total = len(jobs)
        self.already = len(jobs) - len(todo)
        self.todo = todo
        self.workers = workers
        self.log_path = log_path
        self.result_dir = result_dir
        self.lock = threading.Lock()
        self.running = {}                 # name -> start time
        self.finished = []                # (policy, seconds)
        self.done = 0
        self.failed = 0
        self.start = time.time()
        self.stop = threading.Event()
        # Run times of runs finished earlier, for the estimate
        self.earlier = self._earlier_times(jobs)

    def _earlier_times(self, jobs):
        times = []
        for job in jobs:
            path = os.path.join(self.result_dir, job['name'] + '.csv')
            if os.path.exists(path):
                try:
                    with open(path, newline='', encoding='utf-8') as f:
                        row = next(csv.DictReader(f))
                    times.append((job['policy'], float(row['Total_Time'])))
                except Exception:
                    pass
        return times

    def say(self, text):
        line = f"[{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] {text}"
        print(line, flush=True)
        with open(self.log_path, 'a', encoding='utf-8') as f:
            f.write(line + "\n")

    def remaining_seconds(self):
        """
        Rough estimate: for each run not finished, the mean time of the
        finished runs of the same policy (the time limit if none finished
        yet), less the time already spent on the running ones, divided by
        the number of workers.
        """
        known = {}
        for policy, seconds in self.earlier + self.finished:
            known.setdefault(policy, []).append(seconds)
        now = time.time()
        total = 0.0
        finished_names = set(self._finished_names)
        for job in self.todo:
            if job['name'] in finished_names:
                continue
            values = known.get(job['policy'])
            expect = sum(values) / len(values) if values else job['time_limit']
            if job['name'] in self.running:
                spent = now - self.running[job['name']]
                expect = max(expect - spent, min(60.0, job['time_limit'] - spent), 0.0)
            total += expect
        return total / max(1, self.workers)

    _finished_names = ()

    def status_line(self):
        with self.lock:
            now = time.time()
            running = ", ".join(f"{name} {int((now - start) / 60)}m"
                                for name, start in sorted(self.running.items(), key=lambda kv: kv[1]))
            left = self.remaining_seconds()
            return (f"done {self.already + self.done}/{self.total} "
                    f"(this session {self.done}/{len(self.todo)}), failed {self.failed}, "
                    f"elapsed {_hm(now - self.start)}, about {_hm(left)} left"
                    f" | running: {running if running else '-'}")

    def heartbeat(self, interval):
        while not self.stop.wait(interval):
            self.say(self.status_line())


def _hm(seconds):
    seconds = int(max(0, seconds))
    return f"{seconds // 3600}h{(seconds % 3600) // 60:02d}m"


def _tail(path, n=12):
    try:
        with open(path, encoding='utf-8', errors='replace') as f:
            lines = f.read().splitlines()
        return " / ".join(line.strip() for line in lines[-n:] if line.strip())[-1500:]
    except Exception:
        return ''


# Runs in progress (name -> process) and the flag set when the runner is stopped
ACTIVE = {}
STOP = threading.Event()


def stop_all():
    """Stop the runs in progress. A stopped run leaves no result CSV."""
    STOP.set()
    for process in list(ACTIVE.values()):
        try:
            process.terminate()
        except Exception:
            pass
    for process in list(ACTIVE.values()):
        try:
            process.wait(timeout=30)
        except Exception:
            try:
                process.kill()
            except Exception:
                pass


def run_one(job, cmd, result_dir, log_dir, progress):
    name = job['name']
    if STOP.is_set():
        return None
    log_path = os.path.join(log_dir, name + '.log')
    start = time.time()
    start_text = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    with progress.lock:
        progress.running[name] = start
    # UTF-8 and unbuffered output, no .pyc files, whatever the console settings are
    env = dict(os.environ, PYTHONUTF8='1', PYTHONIOENCODING='utf-8',
               PYTHONDONTWRITEBYTECODE='1', PYTHONUNBUFFERED='1')
    # The run gets its own process group, so Ctrl+C in the console reaches
    # only the runner, which then stops the runs itself (stop_all).
    if os.name == 'nt':
        group = {'creationflags': subprocess.CREATE_NEW_PROCESS_GROUP}
    else:
        group = {'start_new_session': True}
    with open(log_path, 'w', encoding='utf-8') as log:
        process = subprocess.Popen(cmd, stdout=log, stderr=subprocess.STDOUT, cwd=CODE_DIR,
                                   env=env, **group)
        ACTIVE[name] = process
        code = process.wait()
        ACTIVE.pop(name, None)
    elapsed = time.time() - start
    if STOP.is_set():
        # Stopped by the user: not a result and not a failure
        for suffix in ('.csv', '.csv.tmp'):
            leftover = os.path.join(result_dir, name + suffix)
            if code != 0 and os.path.exists(leftover):
                os.remove(leftover)
        return None

    csv_path = os.path.join(result_dir, name + '.csv')
    record = {'run': name, 'policy': job['policy'], 'start': start_text,
              'end': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
              'elapsed_seconds': round(elapsed, 1), 'exit_code': code,
              'status': '', 'proven': '', 'stop_reason': '', 'error_tail': '',
              'command': " ".join(cmd)}
    if code == 0 and os.path.exists(csv_path):
        with open(csv_path, newline='', encoding='utf-8') as f:
            row = next(csv.DictReader(f))
        record['proven'] = row.get('Proven', '')
        record['stop_reason'] = row.get('Stop_Reason', '')
        record['status'] = 'ok' if row.get('Proven') == 'True' else 'not_proven'
    else:
        tail = _tail(log_path)
        lowered = tail.lower()
        memory = ('memoryerror' in lowered or 'out of memory' in lowered
                  or 'error 10001' in lowered or 'bad_alloc' in lowered)
        record['status'] = 'out_of_memory' if memory else 'error'
        record['error_tail'] = tail
    return record


def write_run_record(path, record, lock):
    with lock:
        new = not os.path.exists(path)
        with open(path, 'a', newline='', encoding='utf-8') as f:
            writer = csv.DictWriter(f, fieldnames=list(record))
            if new:
                writer.writeheader()
            writer.writerow(record)


# ---------------------------------------------------------------------- check

def check(group, jobs, result_dir):
    """What is there, what is missing, failures, run times, pass rule."""
    import pandas as pd
    lines = [f"CHECK of group {group}   {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
             f"Result folder: {os.path.abspath(result_dir)}", ""]
    rows, missing = [], []
    for job in jobs:
        path = os.path.join(result_dir, job['name'] + '.csv')
        if not os.path.exists(path):
            missing.append(job['name'])
            continue
        row = pd.read_csv(path).iloc[0].to_dict()
        row['run'] = job['name']
        row['has_solution'] = os.path.exists(os.path.join(result_dir, job['name'] + '.sol.pkl'))
        row['has_iterations'] = os.path.exists(os.path.join(result_dir, job['name'] + '.iter.csv'))
        rows.append(row)
    expected = {job['name'] for job in jobs}
    present = {name[:-4] for name in os.listdir(result_dir)
               if name.endswith('.csv') and not name.endswith('.iter.csv')
               and not name.startswith('.')} if os.path.isdir(result_dir) else set()
    other = sorted(present - expected - {'runs', 'check_runs', 'evaluation', 'summary',
                                         'summary_instances'})
    lines.append(f"Runs expected: {len(jobs)}   present: {len(rows)}   missing: {len(missing)}   "
                 f"result files not in the list: {len(other)}")
    for name in missing[:40]:
        lines.append(f"  missing: {name}")
    for name in other[:20]:
        lines.append(f"  not in the list: {name}")

    failures = []
    runs_csv = os.path.join(result_dir, 'runs.csv')
    if os.path.exists(runs_csv):
        log = pd.read_csv(runs_csv)
        last = log.drop_duplicates(subset='run', keep='last')
        failures = last[last['status'].isin(['error', 'out_of_memory'])]
        failures = failures[~failures['run'].isin([r['run'] for r in rows])]
        lines.append(f"Runs that failed and have no result: {len(failures)}")
        for rec in failures.itertuples():
            lines.append(f"  {rec.status}: {rec.run} (exit {rec.exit_code})")

    if rows:
        df = pd.DataFrame(rows)
        df['kind'] = df['Policy'].map(lambda p: 'optimal' if p == 'optimal' else 'uniform')
        df.to_csv(os.path.join(result_dir, 'check_runs.csv'), index=False)
        lines += ["", "Proven optimal within the time limit, and run time in seconds:"]
        for policy, part in df.groupby('Policy'):
            t = part['Total_Time']
            lines.append(f"  {policy:8s} proven {int(part['Proven'].sum()):3d}/{len(part):3d}   "
                         f"time median {t.median():7.0f}  mean {t.mean():7.0f}  max {t.max():7.0f}   "
                         f"iterations median {part['Iterations'].median():.0f} max {part['Iterations'].max():.0f}")
        not_proven = df[~df['Proven'].astype(bool)]
        lines.append(f"Not proven: {len(not_proven)}")
        for rec in not_proven.itertuples():
            lines.append(f"  {rec.run}: LB {rec.LB:.0f}  UB {rec.UB:.0f}  gap {rec.UB - rec.LB:.0f}  "
                         f"stop {rec.Stop_Reason}")
        lines.append(f"Runs without a solution file: {int((~df['has_solution']).sum())}")
        if 'Share_DCs_Opened' in df.columns:
            opt = df[df['Policy'] == 'optimal']
            if len(opt):
                lines.append(f"Share of candidate DCs opened, Optimal policy: mean "
                             f"{opt['Share_DCs_Opened'].mean():.2f} "
                             f"(min {opt['Share_DCs_Opened'].min():.2f}, max {opt['Share_DCs_Opened'].max():.2f})")
        negative = df[df['LB'] <= 0]
        lines.append(f"Runs with a nonpositive value: {len(negative)}")
        for rec in negative.itertuples():
            lines.append(f"  {rec.run}: {rec.LB:.0f}")
        lines.append(f"Largest solver memory: {df['Solver_MaxMem_GB'].max():.2f} GB")

        if group == 'stage0':
            lines += ["", "PASS RULE OF STAGE 0"]
            ok = True
            for kind, (need, of) in STAGE0_RULE.items():
                part = df[df['kind'] == kind]
                proven = int(part['Proven'].sum())
                complete = len(part) == of
                passed = proven >= need
                ok = ok and passed and complete
                lines.append(f"  {kind:8s}: proven {proven} of {len(part)} present (needs {need} of {of})"
                             f"   {'ok' if passed else 'NOT MET'}"
                             f"{'' if complete else '   (runs missing)'}")
            lines.append(f"  RESULT: {'PASS - go on to stage1' if ok else 'NOT PASSED - stop and report'}")

    text = "\n".join(lines)
    print(text)
    os.makedirs(result_dir, exist_ok=True)
    with open(os.path.join(result_dir, 'check_report.txt'), 'w', encoding='utf-8') as f:
        f.write(text + "\n")
    print(f"\nWritten: {os.path.join(result_dir, 'check_report.txt')}")


# ----------------------------------------------------------------------- main

def main():
    parser = argparse.ArgumentParser(description='Run one group of runs')
    parser.add_argument('group', choices=sorted(GROUPS))
    parser.add_argument('--seeds', default=None, help="e.g. '1-5' or '1,2' (default: those of the group)")
    parser.add_argument('--workers', type=int, default=None, help='Runs in parallel')
    parser.add_argument('--threads', type=int, default=None, help='Solver threads per run')
    parser.add_argument('--time-limit', dest='time_limit', type=float, default=None,
                        help='Time limit per run in seconds (default: that of the group)')
    parser.add_argument('--no-gurobi-log', dest='gurobi_log', action='store_false',
                        help='Do not write the solver log of every run')
    parser.add_argument('--tc-ratio', dest='tc_ratio', default=None, choices=['fixed', 'instance'],
                        help='Pass --tc-ratio to every run (default: the value of the preset)')
    parser.add_argument('--result-root', dest='result_root', default=RESULT_ROOT)
    parser.add_argument('--interval', type=float, default=60.0,
                        help='Seconds between progress lines (default 60)')
    parser.add_argument('--dry-run', action='store_true', help='List the runs and stop')
    parser.add_argument('--check', action='store_true', help='Report on the results and stop')
    args = parser.parse_args()

    if args.tc_ratio is not None:
        COMMON_OVERRIDES['tc_ratio'] = args.tc_ratio
    defaults = GROUPS[args.group]
    args.workers = args.workers or defaults['workers']
    args.threads = args.threads or defaults['threads']
    result_dir = os.path.join(args.result_root, args.group)
    log_dir = os.path.join(result_dir, 'logs')

    jobs = build_jobs(args.group, parse_seeds(args.seeds))
    for job in jobs:
        job['time_limit'] = args.time_limit or job['time_limit'] or defaults['time_limit']
    names = [job['name'] for job in jobs]
    assert len(names) == len(set(names)), "two runs share a name"

    if args.check:
        check(args.group, jobs, result_dir)
        return

    def command(job):
        cmd = [sys.executable, 'main.py'] + job['args'] + [
            '--result_dir', result_dir, '--quiet', '--threads', str(args.threads),
            '--time-limit', str(job['time_limit'])]
        if args.gurobi_log:
            cmd.append('--gurobi-log')
        return cmd

    todo = [job for job in jobs if not os.path.exists(os.path.join(result_dir, job['name'] + '.csv'))]
    print("=" * 70)
    print(f"GROUP {args.group}: {len(jobs)} runs, {len(jobs) - len(todo)} already done, {len(todo)} to run")
    print(f"  workers {args.workers} x threads {args.threads}   results: {os.path.abspath(result_dir)}")
    print("=" * 70)
    if args.dry_run:
        for job in todo:
            print(" ".join(['python', 'main.py'] + command(job)[2:]))
        return
    if not todo:
        print("Nothing to run. Use --check for a report.")
        return

    os.makedirs(log_dir, exist_ok=True)
    stamp = datetime.now().strftime('%Y%m%d_%H%M%S')
    info = environment(args, len(jobs))
    info['time_limits_of_runs'] = sorted({job['time_limit'] for job in jobs})
    with open(os.path.join(result_dir, f'environment_{stamp}.json'), 'w', encoding='utf-8') as f:
        json.dump(info, f, indent=2)

    progress = Progress(jobs, todo, args.workers, os.path.join(result_dir, 'runner.log'), result_dir)
    progress.say(f"START group {args.group}: {len(todo)} runs to do, "
                 f"workers {args.workers} x threads {args.threads}")
    beat = threading.Thread(target=progress.heartbeat, args=(args.interval,), daemon=True)
    beat.start()

    runs_csv = os.path.join(result_dir, 'runs.csv')
    file_lock = threading.Lock()
    finished_names = []
    progress._finished_names = finished_names
    failures = []
    interrupted = False
    try:
        with ThreadPoolExecutor(max_workers=args.workers) as pool:
            futures = {pool.submit(run_one, job, command(job), result_dir, log_dir, progress): job
                       for job in todo}
            try:
                for future in as_completed(futures):
                    job = futures[future]
                    record = future.result()
                    if record is None:      # stopped by the user
                        continue
                    write_run_record(runs_csv, record, file_lock)
                    with progress.lock:
                        progress.running.pop(job['name'], None)
                        progress.done += 1
                        finished_names.append(job['name'])
                        if record['status'] in ('error', 'out_of_memory'):
                            progress.failed += 1
                            failures.append(job['name'])
                        else:
                            progress.finished.append((job['policy'], record['elapsed_seconds']))
                    progress.say(f"finished {job['name']}: {record['status']}, "
                                 f"{record['elapsed_seconds']:.0f}s   [{progress.status_line()}]")
            except KeyboardInterrupt:
                # Handled inside the pool block: leaving the block waits for the
                # worker threads, so the runs must be stopped before that.
                interrupted = True
                progress.say("STOPPING: Ctrl+C received. Stopping the runs in progress; "
                             "they leave no result and are run again next time.")
                STOP.set()
                for future in futures:
                    future.cancel()
                stop_all()
    finally:
        progress.stop.set()

    if failures:
        with open(os.path.join(result_dir, 'failures.log'), 'a', encoding='utf-8') as f:
            f.write("\n".join(failures) + "\n")
    if interrupted:
        progress.say(f"STOPPED group {args.group}: {progress.done} finished in this session. "
                     f"Give the same command to continue.")
        sys.exit(130)
    progress.say(f"END group {args.group}: {len(todo) - len(failures)}/{len(todo)} finished, "
                 f"{len(failures)} failed, wall time {_hm(time.time() - progress.start)}")
    print("Next: python run_experiments.py", args.group, "--check")


if __name__ == '__main__':
    main()
