"""
common.py  -  Steps shared by the entry points

  - load_seed_instance(): load one instance file
  - prepare_instance():   set the demand factors and apply the setting
  - run_name():           file name of a run (the same in main.py and in the runner)
  - solution_metrics():   delivery-option shares and distances of a solution
  - write_run_outputs():  result CSV, iteration CSV and solution file of a run

Instance sets:
  ../data/     the earlier instances ('toy', 'full', 'full200'); file name
               DH_data_{type}_seed{n}.pkl
  ../data_v2/  sets made by make_instances.py; one folder per set with
               seed{n}.pkl and set_info.json (dimensions, reference distance)

Used by: main.py, evaluate.py, heuristic_fixed_scenario.py, run_experiments.py
"""

import os
import sys
import json
import math
import pickle

from config import ProblemConfig
from data_gen import SupplyChainData, generate_DI_vector_linear
from calibration import apply_calibration, csv_columns, filename_tag

CODE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(CODE_DIR, '..', 'data')
DATA_V2_DIR = os.path.join(CODE_DIR, '..', 'data_v2')

LEGACY_TYPES = ('toy', 'full', 'full200')
# Reference distance of the earlier instances: distance from a customer zone
# to the nearest candidate DC, averaged over the 50 instances with |R|=50
# (mean 28.32, median 28.31).
LEGACY_D_REF = 28.3


def set_info(instance):
    """Dimensions and constants of an instance set made by make_instances.py."""
    path = os.path.join(DATA_V2_DIR, instance, 'set_info.json')
    if not os.path.exists(path):
        raise FileNotFoundError(f"Unknown instance set '{instance}': {path} not found")
    with open(path, encoding='utf-8') as f:
        return json.load(f)


def instance_path(instance, seed):
    if instance in LEGACY_TYPES:
        return os.path.join(DATA_DIR, f"DH_data_{instance}_seed{seed}.pkl")
    return os.path.join(DATA_V2_DIR, instance, f"seed{seed}.pkl")


def load_seed_instance(instance, seed):
    """
    Load one instance. Returns (data, config).

    config.d_ref is the reference distance of the set, used by the setting.
    """
    if instance in LEGACY_TYPES:
        config = ProblemConfig(instance_type=instance)
        config.d_ref = LEGACY_D_REF
    else:
        info = set_info(instance)
        config = ProblemConfig(instance_type=instance, dims=info['dims'])
        config.d_ref = info['d_ref']
    data_file = instance_path(instance, seed)
    if not os.path.exists(data_file):
        raise FileNotFoundError(f"Data file not found: {data_file}")
    data = SupplyChainData.load(data_file)
    if (data.K, data.I, data.J, data.R) != (config.K, config.I, config.J, config.R):
        raise RuntimeError(f"Dimensions of {data_file} do not match the set")
    return data, config


def demand_factors(kappa, di_mid, M=3):
    """
    Demand factor of each delivery option for a sensitivity kappa:
        DI_m = 1.6 ** (kappa * e_m),  e = (0, di_mid, 1)
    Written with base sqrt(1.6) so that di_mid = 0.5 gives exactly the values
    stored in the earlier instance files.
    """
    if M != 3:
        raise ValueError("the demand factors are defined for three delivery options")
    base = math.sqrt(1.6)
    return [base ** (kappa * 2 * e) for e in (0.0, di_mid, 1.0)]


def prepare_instance(data, config, di_scenario, di_func, setting):
    """
    Set the demand-increase factors and apply the setting, in place.

    Order: demand-increase factors, then the setting (calibration.py).
    """
    if not (hasattr(data, 'DI_k_params') and di_scenario in data.DI_k_params):
        raise ValueError(f"DI scenario '{di_scenario}' not found in data")

    print(f"\nApplying DI scenario: {di_scenario}")
    for k in range(config.K):
        kappa = data.DI_k_params[di_scenario][k]
        if di_func == 'linear':
            # DI_m = 1 + 0.3 * kappa * m, same endpoint as the exponential form
            di_vec = generate_DI_vector_linear(kappa, config.M)
        else:
            di_vec = demand_factors(kappa, setting['di_mid'], config.M)
        for m in range(config.M):
            data.DI[(m, k)] = di_vec[m]

    print(f"DI values ({di_func}):")
    for k in range(config.K):
        k_param = data.DI_k_params[di_scenario][k]
        print(f"  Product {k}: {[f'{data.DI[(m, k)]:.3f}' for m in range(config.M)]} (k={k_param:.3f})")

    apply_calibration(data, setting, config.d_ref)
    return data


def run_name(policy, instance, seed, di_scenario, gamma, setting,
             di_func='exponential', coverage='no_limit'):
    """
    Name of a run, without extension. main.py writes its files under this
    name and run_experiments.py uses the same function to know what to expect.
    """
    parts = [f"{policy}_{instance}_seed{seed}_{di_scenario}_gamma{gamma}"]
    if di_func != 'exponential':
        parts.append(f"difunc_{di_func}")
    if coverage != 'no_limit':
        parts.append(f"cov_{coverage}")
    parts.extend(filename_tag(setting))
    return "_".join(parts)


def add_solver_args(parser, time_limit=True):
    """Options of the solution method. None of them changes optimal values."""
    if time_limit:
        parser.add_argument('--time-limit', dest='time_limit', type=float, default=None,
                            help='Overall time limit of one run in seconds. The run stops with '
                                 'the best solution found and is recorded as not proven.')
    parser.add_argument('--quiet', action='store_true', help='Do not show the solver log on the console')
    parser.add_argument('--gurobi-log', dest='gurobi_log', action='store_true',
                        help='Write the solver log of the run to <result_dir>/gurobi_logs/<run>.log')
    parser.add_argument('--threads', type=int, default=None,
                        help='Solver threads per run (default: all cores). Fix it when runs '
                             'are made in parallel or when run times are reported.')
    parser.add_argument('--plain-formulation', dest='plain', action='store_true',
                        help='Use the master formulation with big-M = DC capacity '
                             'instead of the strengthened one')
    parser.add_argument('--warm-start', dest='warm_start', action='store_true',
                        help='Give the incumbent solution to each master solve')
    parser.add_argument('--no-init-scenarios', dest='init_scenarios', action='store_false',
                        help='Start from the nominal scenario only (default: nominal plus a '
                             'top-Gamma decrease and a top-Gamma increase scenario)')
    parser.add_argument('--eps-rel', dest='eps_rel', type=float, default=None,
                        help='Stop when UB - LB <= this share of |UB| (default 0.002)')
    parser.add_argument('--eps-abs', dest='eps_abs', type=float, default=None,
                        help='Stop when UB - LB <= this value instead of the relative rule '
                             '(100 is the rule of the earlier runs)')
    parser.add_argument('--no-branch-priority', dest='branch_priority', action='store_false',
                        help='Leave the branching order to the solver (default: branch on '
                             'facility openings first, then on delivery options)')


def apply_solver_args(config, args, gurobi_log_file=None):
    """Copy the solver options into the configuration."""
    if getattr(args, 'time_limit', None) is not None:
        config.ccg_time_limit = args.time_limit
    if args.threads is not None:
        config.gurobi_threads = args.threads
    config.tight_bigM = not args.plain
    config.warm_start = args.warm_start
    config.init_scenarios = args.init_scenarios
    config.branch_priority = getattr(args, 'branch_priority', True)
    if getattr(args, 'eps_abs', None) is not None:
        config.epsilon = args.eps_abs
        config.epsilon_rel = None
    elif getattr(args, 'eps_rel', None) is not None:
        config.epsilon_rel = args.eps_rel
    # Solver log: to the console unless --quiet, to a file with --gurobi-log
    config.gurobi_log_to_console = 0 if args.quiet else 1
    config.gurobi_log_file = gurobi_log_file
    config.gurobi_output_flag = 1 if (gurobi_log_file or not args.quiet) else 0


def solution_metrics(data, solution):
    """
    Delivery-option shares and assignment distances of a first-stage solution.

    Shares are reported two ways: by number of customer zones, and weighted by
    the nominal base demand mu (before the demand-increase factor).

    Returns:
        dict of CSV columns
    """
    M = data.M
    if solution is None:
        row = {}
        for m in range(M):
            row[f'Zones_Mode{m}'] = float('nan')
            row[f'Share_Mode{m}'] = float('nan')
            row[f'DemandShare_Mode{m}'] = float('nan')
            row[f'AvgDist_Mode{m}'] = float('nan')
        row['AvgDist_All'] = float('nan')
        return row

    mode_of = {}
    dc_of = {}
    for r in range(data.R):
        for m in range(M):
            if solution['beta'][(r, m)] > 0.5:
                mode_of[r] = m
        for j in range(data.J):
            if solution['w'][(j, r)] > 0.5:
                dc_of[r] = j

    base = {r: sum(data.mu[(r, k)] for k in range(data.K)) for r in range(data.R)}
    total_base = sum(base.values())

    row = {}
    for m in range(M):
        zones = [r for r in range(data.R) if mode_of.get(r) == m]
        row[f'Zones_Mode{m}'] = len(zones)
        row[f'Share_Mode{m}'] = len(zones) / data.R
        row[f'DemandShare_Mode{m}'] = sum(base[r] for r in zones) / total_base
        dists = [data.D2[(dc_of[r], r)] for r in zones]
        row[f'AvgDist_Mode{m}'] = sum(dists) / len(dists) if dists else float('nan')
    all_dists = [data.D2[(dc_of[r], r)] for r in range(data.R)]
    row['AvgDist_All'] = sum(all_dists) / len(all_dists)
    return row


def facility_columns(data, solution):
    """Opened plants and DCs of a first-stage solution."""
    if solution is None:
        return {'Num_Plants_Opened': 0, 'Num_DCs_Opened': 0, 'Share_DCs_Opened': float('nan'),
                'Opened_Plants': '', 'Opened_DCs': ''}
    plants = {k: [i for i in range(data.I) if solution['x'][(k, i)] > 0.5] for k in range(data.K)}
    dcs = [j for j in range(data.J) if solution['y'][j] > 0.5]
    return {
        'Num_Plants_Opened': sum(len(v) for v in plants.values()),
        'Num_DCs_Opened': len(dcs),
        'Share_DCs_Opened': len(dcs) / data.J,
        'Opened_Plants': str(plants),
        'Opened_DCs': str(dcs),
    }


def peak_memory_mb():
    """Largest memory use of this process so far, in MB (nan if not available)."""
    try:
        import resource   # not available on Windows
        peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        # macOS reports bytes, Linux kilobytes
        return peak / (1024 * 1024) if sys.platform == 'darwin' else peak / 1024
    except ImportError:
        pass
    try:
        import psutil
        info = psutil.Process().memory_info()
        return getattr(info, 'peak_wset', info.rss) / (1024 * 1024)
    except Exception:
        return float('nan')


def run_columns(data, results, config):
    """Columns added to every result file: setting, option shares, solver status."""
    row = {}
    row.update(csv_columns(data))
    row['Instance'] = getattr(config, 'instance_type', '')
    row['K'], row['I'], row['J'], row['R'] = data.K, data.I, data.J, data.R
    relative = getattr(config, 'epsilon_rel', None)
    row['Epsilon'] = config.epsilon if relative is None else float('nan')
    row['Epsilon_Rel'] = float('nan') if relative is None else relative
    row['SP_Gap_Share'] = float('nan') if relative is None else getattr(config, 'sp_gap_share', float('nan'))
    row['MIPGap_Param'] = config.gurobi_mip_gap
    row['Tight_BigM'] = bool(getattr(config, 'tight_bigM', False))
    row['Warm_Start'] = bool(getattr(config, 'warm_start', False))
    row['Init_Scenarios'] = bool(getattr(config, 'init_scenarios', False))
    row['Branch_Priority'] = bool(getattr(config, 'branch_priority', False))
    row['Threads'] = getattr(config, 'gurobi_threads', 0)
    row['Time_Limit'] = getattr(config, 'ccg_time_limit', float('nan'))
    row.update(solution_metrics(data, results.get('optimal_solution')))
    row['UB_Bound'] = results.get('UB_bound', float('nan'))
    row['LB_Iter1'] = results.get('LB_iter1', float('nan'))
    row['Timed_Out'] = bool(results.get('timed_out', False))
    row['Stop_Reason'] = results.get('stop_reason', '')
    row['Iterations_Completed'] = results.get('iterations_completed', results.get('iterations'))
    row['MP_Time'] = results.get('mp_time', float('nan'))
    row['SP_Time'] = results.get('sp_time', float('nan'))
    row['MP_TimeLimit_Hits'] = results.get('mp_time_limit_hits', 0)
    row['SP_TimeLimit_Hits'] = results.get('sp_time_limit_hits', 0)
    # Model size: master at its first and last solve, largest subproblem
    row['MP_BinVars'] = results.get('mp_bin_vars', float('nan'))
    row['MP_Vars_First'] = results.get('mp_vars_first', float('nan'))
    row['MP_Constrs_First'] = results.get('mp_constrs_first', float('nan'))
    row['MP_Vars_Last'] = results.get('mp_vars_last', float('nan'))
    row['MP_Constrs_Last'] = results.get('mp_constrs_last', float('nan'))
    row['SP_BinVars'] = results.get('sp_bin_vars', float('nan'))
    row['SP_Vars'] = results.get('sp_vars', float('nan'))
    row['SP_Constrs'] = results.get('sp_constrs', float('nan'))
    row['MP_Last_Status'] = results.get('mp_last_status', float('nan'))
    row['SP_Last_Status'] = results.get('sp_last_status', float('nan'))
    row['MP_Last_MIPGap'] = results.get('mp_last_mipgap', float('nan'))
    row['SP_Last_MIPGap'] = results.get('sp_last_mipgap', float('nan'))
    row['Solver_MaxMem_GB'] = results.get('solver_max_mem_gb', float('nan'))
    row['Process_PeakMem_MB'] = peak_memory_mb()
    # A run is proven optimal when UB - LB <= config.tolerance(UB). Both
    # bounds stay valid when a solve stops at the time limit (the solver bound
    # is used then), so the hit counts above are for information only.
    row['Proven'] = bool(results.get('converged'))
    row['Command'] = " ".join(sys.argv)
    return row


def _sparse(values):
    """Keep the entries of a 0/1 solution dict that are 1."""
    return sorted(key for key, value in values.items() if value > 0.5)


def save_solution(csv_path, data, results, meta):
    """
    Save the first-stage solution and its worst-case scenario as a pickle
    next to the result CSV (same name, extension .sol.pkl).

    evaluate.py reads this file. Binary solution dicts are stored as the list
    of keys whose value is 1.
    """
    solution = results.get('optimal_solution')
    if solution is None:
        return None

    worst = results.get('worst_scenario')
    record = {
        'meta': dict(meta),
        'calibration': dict(data.calibration),
        'tc_a': dict(data.tc_a),
        'tc_b': dict(data.tc_b),
        'optimal_value': results.get('optimal_value'),
        'LB': results.get('LB'),
        'UB': results.get('UB'),
        'converged': results.get('converged'),
        'x': _sparse(solution['x']),
        'y': _sparse(solution['y']),
        'w': _sparse(solution['w']),
        'beta': _sparse(solution['beta']),
        'alpha': _sparse(solution['alpha']),
        'worst_eta_plus': _sparse(worst[0]) if worst and worst[0] is not None else None,
        'worst_eta_minus': _sparse(worst[1]) if worst and worst[1] is not None else None,
        'num_scenarios': results.get('num_scenarios'),
    }
    path = os.path.splitext(csv_path)[0] + '.sol.pkl'
    with open(path, 'wb') as f:
        pickle.dump(record, f, protocol=4)
    return path


def write_run_outputs(result_dir, name, row, data, results, meta):
    """
    Write the files of one run:
      <name>.csv        one row: identification, setting, bounds, times, sizes
      <name>.iter.csv   one row per iteration (bounds, times, solver status);
                        normally written by the algorithm as the run goes
      <name>.sol.pkl    first-stage solution and its worst-case scenario
    The result CSV is written last, under a temporary name that is then
    renamed: its presence marks the run as finished.

    Returns the path of the result CSV.
    """
    import pandas as pd
    os.makedirs(result_dir, exist_ok=True)
    csv_path = os.path.join(result_dir, name + '.csv')

    log = results.get('iteration_log') or []
    iteration_path = os.path.join(result_dir, name + '.iter.csv')
    if log and not os.path.exists(iteration_path):
        frame = pd.DataFrame(log)
        frame.insert(0, 'Run', name)
        frame.to_csv(iteration_path, index=False)
    save_solution(csv_path, data, results, meta)
    pd.DataFrame([row]).to_csv(csv_path + '.tmp', index=False)
    os.replace(csv_path + '.tmp', csv_path)
    return csv_path
