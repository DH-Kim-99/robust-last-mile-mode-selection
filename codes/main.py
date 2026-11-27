"""
main.py  -  Entry point: one run of the C&CG algorithm

One run = one instance, one demand-sensitivity scenario, one budget Gamma and
one policy:
  optimal   delivery option chosen freely for every customer zone
  fm0, fm1, fm2   the same option for all zones (slow, middle, fast)
  fastest   on each link the fastest option within its coverage limit
            (needs --coverage)

Depends on: config.py, data_gen.py, calibration.py, common.py, algo.py,
            algo_fixed_mode.py
Called by: run_experiments.py (one process per run)

Usage:
  python main.py base 10 --seed 1 --di HD                    # Optimal policy
  python main.py base 10 --seed 1 --di HD --policy fm2       # all zones fast
  python main.py base 0  --seed 1 --di HD                    # deterministic model
  python main.py base 10 --seed 1 --di HD --tc-scale 2       # cost level doubled
  python main.py full 10 --seed 1 --di HD --calib prestudy   # earlier instances

Files written to --result_dir (see common.write_run_outputs):
  <run>.csv, <run>.iter.csv, <run>.sol.pkl, and gurobi_logs/<run>.log with
  --gurobi-log
"""

import os
import sys
import time
import argparse
from datetime import datetime

from algo import CCGAlgorithm, print_solution_summary
from algo_fixed_mode import CCGAlgorithmFixedMode
from calibration import add_calibration_args, resolve
from common import (load_seed_instance, prepare_instance, run_columns, facility_columns,
                    run_name, write_run_outputs, add_solver_args, apply_solver_args)

POLICIES = ['optimal', 'fm0', 'fm1', 'fm2', 'fastest']


def run_single_gamma(data, config, gamma, coverage_thresholds=None, policy='optimal'):
    """
    Run the C&CG algorithm for one Gamma value and one policy.

    Args:
        data: SupplyChainData instance (setting already applied)
        config: ProblemConfig instance
        gamma: uncertainty budget
        coverage_thresholds: dict {m: max_distance} or None for no coverage limit
        policy: one of POLICIES

    Returns:
        dict: results of the algorithm, with start and end time added
    """
    print("\n" + "=" * 80)
    print(f"RUNNING C&CG FOR Gamma = {gamma}, policy = {policy}")
    print("=" * 80)

    config.set_gamma(gamma)
    start_time_str = datetime.now().strftime('%Y-%m-%d %H:%M:%S')

    if policy in ('fm0', 'fm1', 'fm2'):
        ccg = CCGAlgorithmFixedMode(data, config, int(policy[-1]))
    else:
        ccg = CCGAlgorithm(data, config)

    # A coverage limit is applied after initialize() has created the master
    # problem and before the loop starts.
    if coverage_thresholds is not None:
        ccg.initialize()
        if policy == 'fastest':
            # Rule: the fastest option whose coverage limit reaches the customer
            ccg.master.apply_fastest_available(coverage_thresholds)
        else:
            ccg.master.apply_coverage_constraint(coverage_thresholds)
        results = ccg.run(skip_init=True)
    else:
        results = ccg.run()

    results['start_time'] = start_time_str
    results['end_time'] = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    if results['optimal_solution'] is not None:
        print_solution_summary(results['optimal_solution'], data)
    return results


def build_parser():
    parser = argparse.ArgumentParser(description='One run of the C&CG algorithm')
    parser.add_argument('instance_type',
                        help="Instance set: a folder of ../data_v2 (e.g. base) or an earlier "
                             "type (toy, full, full200)")
    parser.add_argument('gamma', type=int, help='Uncertainty budget Gamma (0: deterministic model)')
    parser.add_argument('--seed', type=int, required=True, help='Instance number within the set')
    parser.add_argument('--di', '--di_scenario', dest='di_scenario', default='HD',
                        choices=['HD', 'MD', 'LD', 'Mixed'],
                        help='Demand-sensitivity scenario (default: HD)')
    parser.add_argument('--policy', default='optimal', choices=POLICIES,
                        help="optimal (default), fm0/fm1/fm2 (one option for all zones), "
                             "fastest (fastest option within the coverage limit)")
    parser.add_argument('--result_dir', type=str, default=os.path.join('..', 'result'),
                        help='Directory for the result files (default: ../result)')
    parser.add_argument('--di-func', dest='di_func', default='exponential',
                        choices=['exponential', 'linear'],
                        help='Form of the demand factor: exponential (default) or linear')
    parser.add_argument('--coverage', type=str, default='no_limit',
                        choices=['tight', 'moderate', 'relaxed', 'no_limit'],
                        help='Service coverage scenario (default: no_limit)')
    add_calibration_args(parser)
    add_solver_args(parser)
    return parser


def main(argv=None):
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.policy == 'fastest' and args.coverage == 'no_limit':
        parser.error("--policy fastest needs a coverage scenario; without a limit it equals fm2")
    setting = resolve(args)

    name = run_name(args.policy, args.instance_type, args.seed, args.di_scenario, args.gamma,
                    setting, di_func=args.di_func, coverage=args.coverage)

    print("\n" + "=" * 80)
    print("ROBUST SUPPLY CHAIN DESIGN - C&CG ALGORITHM")
    print("=" * 80)
    print(f"Run: {name}")
    print(f"Start Time: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print("=" * 80)

    data, config = load_seed_instance(args.instance_type, args.seed)
    log_file = None
    if args.gurobi_log:
        log_dir = os.path.join(args.result_dir, 'gurobi_logs')
        os.makedirs(log_dir, exist_ok=True)
        log_file = os.path.join(log_dir, name + '.log')
        if os.path.exists(log_file):
            os.remove(log_file)
    apply_solver_args(config, args, gurobi_log_file=log_file)

    # Iteration history, written line by line during the run
    os.makedirs(args.result_dir, exist_ok=True)
    config.run_name = name
    config.iteration_file = os.path.join(args.result_dir, name + '.iter.csv')
    if os.path.exists(config.iteration_file):
        os.remove(config.iteration_file)

    # Demand-increase factors and the setting (calibration.py)
    prepare_instance(data, config, args.di_scenario, args.di_func, setting)

    coverage_thresholds = None
    if args.coverage != 'no_limit':
        from data_gen import compute_coverage_thresholds
        coverage_thresholds = compute_coverage_thresholds(data, args.coverage)
        print(f"\n[COVERAGE] Scenario: {args.coverage}")
        for m in range(config.M):
            d_bar = coverage_thresholds[m]
            d_str = f"{d_bar:.1f}" if d_bar != float('inf') else "unlimited"
            print(f"  Mode {m}: max distance = {d_str}")

    data.summary()

    start_time = time.time()
    try:
        results = run_single_gamma(data, config, args.gamma, coverage_thresholds, args.policy)
    except KeyboardInterrupt:
        print("\nInterrupted. No result file is written.")
        sys.exit(130)
    if 'status11' in str(results.get('stop_reason')):
        # The solver was interrupted (Ctrl+C). The run is not a result: no
        # result file is written, so the runner will run it again.
        print("\nInterrupted during a solve. No result file is written.")
        sys.exit(130)

    print("\n" + "=" * 80)
    print("RUN RESULTS")
    print("=" * 80)
    opt_val_str = f"{results['optimal_value']:.2f}" if results['optimal_value'] is not None else "N/A"
    print(f"Converged: {results['converged']}   Stop reason: {results.get('stop_reason')}")
    print(f"Iterations: {results['iterations']}   Total Time: {results['total_time']:.2f}s")
    print(f"Value: {opt_val_str}   LB: {results['LB']:.2f}   UB: {results['UB']:.2f}   "
          f"Gap: {results['gap']:.4f}")
    print("=" * 80)

    row = {
        'Gamma': args.gamma,
        'Seed': args.seed,
        'DI_Scenario': args.di_scenario,
        'Policy': args.policy,
        'DI_Func': args.di_func,
        'Coverage': args.coverage,
        'Converged': results['converged'],
        'Iterations': results['iterations'],
        'Start_Time': results.get('start_time', ''),
        'End_Time': results.get('end_time', ''),
        'Total_Time': results['total_time'],
        'Optimal_Value': results['optimal_value'],
        'LB': results['LB'],
        'UB': results['UB'],
        'Gap': results['gap'],
        'Num_Scenarios': len(results['critical_scenarios']) if results['critical_scenarios'] else 0,
        **facility_columns(data, results['optimal_solution']),
        **run_columns(data, results, config),
    }
    meta = {'policy': args.policy, 'instance_type': args.instance_type, 'seed': args.seed,
            'di_scenario': args.di_scenario, 'di_func': args.di_func, 'gamma': args.gamma,
            'coverage': args.coverage}
    output_file = write_run_outputs(args.result_dir, name, row, data, results, meta)
    print(f"\nResults saved to: {output_file}")

    print(f"Total Execution Time: {time.time() - start_time:.2f} seconds")
    print(f"End Time: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print("\nRun completed.")


if __name__ == "__main__":
    main()
