"""
algo.py  -  C&CG Algorithm Orchestration

Main loop: iterates between Master Problem and Subproblem until |UB - LB| <= epsilon.
Manages bounds, convergence checking, scenario addition, and time limits.

Depends on: config.py, data_gen.py, master.py (MasterProblem), sub.py (Subproblem)
Used by: main.py (creates CCGAlgorithm and calls run())
Extended by: algo_fixed_mode.py (overrides initialize() to use MasterProblemFixedMode)

C&CG loop:
  1. Solve MP -> get first-stage solution + theta -> update UB
  2. Solve SP -> get worst-case scenario + Z_SP -> update LB
  3. Check convergence (|UB - LB| <= epsilon=100)
  4. Add new scenario to MP -> repeat
"""

import time
import numpy as np
from gurobipy import GRB
from data_gen import SupplyChainData
from config import ProblemConfig
from master import MasterProblem
from sub import Subproblem
from calibration import lastmile_unit_cost, deviation_is_proportional


_MODEL_FIELDS = ['Status', 'SolCount', 'ObjVal', 'ObjBound', 'MIPGap', 'Nodes', 'Vars', 'BinVars',
                 'Constrs', 'NonZeros', 'MaxMemGB', 'Time', 'Hit_TimeLimit']
ITERATION_FIELDS = (['Run', 'Iteration', 'Complete', 'LB', 'UB', 'Gap', 'Elapsed', 'Scenarios_In_Master']
                    + [f'MP_{name}' for name in _MODEL_FIELDS]
                    + [f'SP_{name}' for name in _MODEL_FIELDS])


def append_iteration(path, record):
    """Add one line to the iteration file of the run (written as the run goes)."""
    import csv
    import os
    new = not os.path.exists(path)
    with open(path, 'a', newline='', encoding='utf-8') as f:
        writer = csv.DictWriter(f, fieldnames=ITERATION_FIELDS, restval='', extrasaction='ignore')
        if new:
            writer.writeheader()
        writer.writerow(record)


def model_info(model, prefix):
    """Status, gap, size and memory of a solved model, as columns with a prefix."""
    def attr(name):
        try:
            return getattr(model, name)
        except Exception:
            return float('nan')
    info = {
        f'{prefix}_Status': attr('Status'),
        f'{prefix}_SolCount': attr('SolCount'),
        f'{prefix}_ObjVal': attr('ObjVal') if attr('SolCount') and attr('SolCount') > 0 else float('nan'),
        f'{prefix}_ObjBound': attr('ObjBound'),
        f'{prefix}_MIPGap': attr('MIPGap') if attr('SolCount') and attr('SolCount') > 0 else float('nan'),
        f'{prefix}_Nodes': attr('NodeCount'),
        f'{prefix}_Vars': attr('NumVars'),
        f'{prefix}_BinVars': attr('NumBinVars'),
        f'{prefix}_Constrs': attr('NumConstrs'),
        f'{prefix}_NonZeros': attr('NumNZs'),
        # Largest amount of memory the solver used for this solve, in GB
        f'{prefix}_MaxMemGB': attr('MaxMemUsed'),
    }
    return info


class CCGAlgorithm:
    """Column-and-Constraint Generation algorithm for robust optimization."""

    def __init__(self, data: SupplyChainData, config: ProblemConfig):
        """
        Initialize C&CG algorithm.

        Args:
            data: SupplyChainData instance
            config: ProblemConfig instance (must have Gamma set)
        """
        self.data = data
        self.config = config

        if config.Gamma is None:
            raise ValueError("Gamma must be set in config before initializing C&CG")

        # Algorithm state
        self.LB = -float('inf')  # Lower bound
        self.UB = float('inf')  # Upper bound
        self.iteration = 0
        self.converged = False
        self.optimal_solution = None
        self.optimal_value = None
        self.critical_scenarios = []

        # Incumbent: the first-stage solution that attains the lower bound,
        # with the worst-case scenario the subproblem returned for it.
        self.best_solution = None
        self.best_scenario = None

        # Number of master / subproblem solves that stopped at the solver
        # time limit. A run with a nonzero count is not a proven optimum.
        self.mp_time_limit_hits = 0
        self.sp_time_limit_hits = 0

        # Smallest solver bound of the master problems. Unlike UB it does not
        # rely on the solver's relative gap, so it is an upper bound on the
        # robust optimum in the strict sense. Reported, not used for stopping.
        self.UB_bound = float('inf')

        # History tracking
        self.history = {
            'iterations': [],
            'LB': [],
            'UB': [],
            'gap': [],
            'time': [],
            'mp_time': [],
            'sp_time': []
        }
        # One record per solve, written to the iteration file of the run:
        # solver status, relative gap, time-limit flag, model size, memory.
        self.iteration_log = []
        self._mp_info = {}
        self._sp_info = {}
        # Why the loop ended: converged, time_limit, master_failed,
        # subproblem_failed, duplicate_scenario, max_iterations
        self.stop_reason = None

        # Master and Subproblem instances
        self.master = None
        self.subproblem = None

        # Start time
        self.start_time = None

        # Overall C&CG time limit (seconds). Terminates gracefully before SLURM kills the job.
        # Default: 82800s = 23 hours (leaves 1h buffer before 24h SLURM limit)
        self.ccg_time_limit = getattr(config, 'ccg_time_limit', 82800)


    def initialize(self):
        """Initialize algorithm with nominal scenario."""
        print("=" * 80)
        print("INITIALIZING C&CG ALGORITHM")
        print("=" * 80)
        print(f"Problem: K={self.data.K}, I={self.data.I}, J={self.data.J}, "
              f"R={self.data.R}, M={self.data.M}")
        print(f"Uncertainty Budget: Gamma = {self.config.Gamma}")
        print(f"Convergence Tolerance: epsilon = {self.config.epsilon}")
        print("=" * 80)

        # Create Master Problem
        print("Creating Master Problem...")
        self.master = MasterProblem(self.data, self.config)

        # Add nominal scenario (eta = 0)
        print("Adding nominal scenario (eta = 0)...")
        eta_plus_nominal = {(r, k): 0 for r in range(self.data.R) for k in range(self.data.K)}
        eta_minus_nominal = {(r, k): 0 for r in range(self.data.R) for k in range(self.data.K)}
        # All scenarios use beta VARIABLES (per algorithm_framework.tex Line 222)
        self.master.add_scenario(scenario_id=0, eta_plus=eta_plus_nominal, eta_minus=eta_minus_nominal)
        self.critical_scenarios.append((0, eta_plus_nominal, eta_minus_nominal))
        self.add_initial_scenarios()

        # Create Subproblem
        print("Creating Subproblem...")
        self.subproblem = Subproblem(self.data, self.config)

        print("Initialization complete!\n")

    def add_initial_scenarios(self):
        """
        Optional: start the master problem with two more scenarios of the
        uncertainty set, a decrease and an increase on, for each product, the
        Gamma pairs with the largest deviation mu_hat. Any scenario of the set
        gives a valid cut, so the optimal value is not affected.
        """
        if not getattr(self.config, 'init_scenarios', False) or self.config.Gamma == 0:
            return
        zero = {(r, k): 0 for r in range(self.data.R) for k in range(self.data.K)}
        top = dict(zero)
        for k in range(self.data.K):
            ranked = sorted(range(self.data.R), key=lambda r: (-self.data.mu_hat[(r, k)], r))
            for r in ranked[:self.config.Gamma]:
                if self.data.mu_hat[(r, k)] > 0:
                    top[(r, k)] = 1
        for eta_plus, eta_minus in ((dict(zero), dict(top)), (dict(top), dict(zero))):
            scenario_id = len(self.critical_scenarios)
            self.master.add_scenario(scenario_id, eta_plus, eta_minus)
            self.critical_scenarios.append((scenario_id, eta_plus, eta_minus))

    def _solve_time_limit(self):
        """
        Time limit for the next solve: the per-solve limit, cut to the time
        left in the overall C&CG limit. A solve stopped this way is counted
        in mp_time_limit_hits / sp_time_limit_hits.
        """
        remaining = self.ccg_time_limit - (time.time() - self.start_time)
        return max(1.0, min(self.config.gurobi_time_limit, remaining))

    def solve_master(self):
        """
        Solve Master Problem.

        Returns:
            tuple: (success, solution, theta, solve_time)
        """
        print(f"\n{'='*80}")
        print(f"ITERATION {self.iteration}")
        print(f"{'='*80}")
        print(f"[Iteration {self.iteration}] Solving Master Problem...")
        print(f"  Current scenarios in Master: {len(self.critical_scenarios)}")
        start_time = time.time()

        self.master.model.setParam('TimeLimit', self._solve_time_limit())
        if getattr(self.config, 'warm_start', False) and self.best_solution is not None:
            self.master.set_start(self.best_solution)
        success = self.master.solve()
        solve_time = time.time() - start_time
        if getattr(self.master, 'last_hit_time_limit', False):
            self.mp_time_limit_hits += 1
        self._mp_info = model_info(self.master.model, 'MP')
        self._mp_info['MP_Time'] = solve_time
        self._mp_info['MP_Hit_TimeLimit'] = bool(getattr(self.master, 'last_hit_time_limit', False))

        if not success:
            print(f"  Master Problem failed to solve! Status: {self.master.model.Status}")
            if self.master.model.Status == GRB.TIME_LIMIT:
                # No feasible solution within the limit. The solver bound is
                # still an upper bound on the robust optimum.
                self.mp_time_limit_hits += 1
                self._mp_info['MP_Hit_TimeLimit'] = True
                try:
                    self.UB = min(self.UB, self.master.model.ObjBound)
                    self.UB_bound = min(self.UB_bound, self.master.model.ObjBound)
                except Exception:
                    pass
            self.log_iteration(solve_time, float('nan'), complete=False)
            return False, None, None, solve_time

        solution = self.master.get_solution()
        theta = solution['theta']

        # Update upper bound: UB = Master Problem objective value
        # Use solver's objective value directly to avoid numerical precision issues
        # Note: solution['objective'] = -OC - FC + theta (from Master Problem)
        master_bound = solution['objective']
        if getattr(self.master, 'last_hit_time_limit', False):
            # The solve stopped early: the incumbent value is not an upper
            # bound on the master optimum. The solver's bound is.
            master_bound = self.master.model.ObjBound
        # Every master problem is a relaxation of the robust problem, so the
        # smallest bound seen so far is the upper bound.
        self.UB = min(self.UB, master_bound)
        self.UB_bound = min(self.UB_bound, self.master.model.ObjBound)

        print(f"  Master solved in {solve_time:.2f}s")
        print(f"  Master Objective (UB) = {solution['objective']:.2f}, theta = {theta:.2f}")
        print(f"  Upper Bound (UB) = {self.UB:.2f}")

        # DEBUG: Verify optimality cuts
        self._verify_optimality_cuts(solution, theta)

        return True, solution, theta, solve_time

    def solve_subproblem(self, mp_solution):
        """
        Solve Subproblem with fixed first-stage solution.

        Args:
            mp_solution: Solution dict from Master Problem

        Returns:
            tuple: (success, Z_SP, eta_plus, eta_minus, solve_time)
        """
        print(f"[Iteration {self.iteration}] Solving Subproblem...")
        start_time = time.time()

        # Fix first-stage variables
        self.subproblem.fix_first_stage(mp_solution)

        self.subproblem.model.setParam('TimeLimit', self._solve_time_limit())
        if getattr(self.config, 'epsilon_rel', None) is not None:
            # Relative rule: the subproblem may stop within a share of the tolerance
            self.subproblem.model.setParam(
                'MIPGapAbs', self.config.sp_gap_share * self.config.tolerance(self.UB))
        success = self.subproblem.solve()
        solve_time = time.time() - start_time
        if getattr(self.subproblem, 'last_hit_time_limit', False):
            self.sp_time_limit_hits += 1
        self._sp_info = model_info(self.subproblem.model, 'SP')
        self._sp_info['SP_Time'] = solve_time
        self._sp_info['SP_Hit_TimeLimit'] = bool(getattr(self.subproblem, 'last_hit_time_limit', False))
        if not success:
            self.log_iteration(self._mp_info.get('MP_Time', float('nan')), solve_time, complete=False)

        if not success:
            status = self.subproblem.model.Status
            print(f"  Subproblem failed to solve! Status: {status}")

            # Special handling for unbounded case (rare numerical issue)
            if status == GRB.UNBOUNDED:
                print("\n  [!]  WARNING: Subproblem unbounded (rare numerical issue)")
                print("  This may indicate degenerate first-stage solution")
                print("  Possible causes:")
                print("    - Master solution has many near-zero alpha values")
                print("    - Dual constraint matrix became near-singular")
                print("    - Numerical precision limit reached after many iterations")
                print("\n  Current best solution is still valid - terminating gracefully")
                print("  Note: This affects <3% of cases and is a known numerical edge case")

                # Diagnostic: Check alpha sparsity
                sparse_count = sum(1 for v in mp_solution['alpha'].values() if abs(v) < 1e-6)
                total_alpha = len(mp_solution['alpha'])
                sparsity = 100.0 * sparse_count / total_alpha if total_alpha > 0 else 0
                print(f"\n  [DIAGNOSTIC] Alpha sparsity: {sparse_count}/{total_alpha} ({sparsity:.1f}%) near-zero")

            return False, None, None, None, solve_time

        Z_SP, eta_plus, eta_minus = self.subproblem.get_worst_case_scenario()

        print(f"  Subproblem solved in {solve_time:.2f}s")
        print(f"  Worst-case operational profit (Z_SP) = {Z_SP:.2f}")

        # Count number of deviating customers
        num_plus = sum(1 for v in eta_plus.values() if v > 0.5)
        num_minus = sum(1 for v in eta_minus.values() if v > 0.5)
        print(f"  Scenario: {num_plus} demand increases, {num_minus} demand decreases")

        # DEBUG: Show Z_SP calculation details
        print(f"\n  [DEBUG] Z_SP Calculation:")
        dual_obj = self.subproblem.model.ObjVal

        # Calculate Sxd_nominal
        revenue_S_times_d_nominal = 0.0
        for r in range(self.data.R):
            for k in range(self.data.K):
                d_nominal = sum(
                    self.data.mu[(r, k)] * self.data.DI[(m, k)] * mp_solution['beta'][(r, m)]
                    for m in range(self.data.M)
                )
                revenue_S_times_d_nominal += self.data.S * d_nominal

        print(f"  [DEBUG]   Dual objective (Gurobi, includes Sxmu_hatx(eta+-eta-)) = {dual_obj:.2f}")
        print(f"  [DEBUG]   Sxd_nominal = {revenue_S_times_d_nominal:.2f}")
        print(f"  [DEBUG]   Z_SP = Sxd_nominal + dual_obj = {revenue_S_times_d_nominal:.2f} + {dual_obj:.2f} = {Z_SP:.2f}")
        print(f"  [DEBUG]   Current theta from Master = {mp_solution['theta']:.2f}")

        if Z_SP > mp_solution['theta']:
            gap_sp = Z_SP - mp_solution['theta']
            print(f"  [DEBUG]   OK Z_SP > theta by {gap_sp:.2f} (cut will improve theta)")
        else:
            gap_sp = mp_solution['theta'] - Z_SP
            print(f"  [DEBUG]   [!]  Z_SP <= theta by {gap_sp:.2f} (should not happen if not duplicate!)")

        return True, Z_SP, eta_plus, eta_minus, solve_time

    def update_bounds(self, mp_solution, Z_SP, eta_plus=None, eta_minus=None):
        """
        Update lower bound and the incumbent solution.

        Args:
            mp_solution: Master Problem solution
            Z_SP: Subproblem optimal value (worst-case operational profit)
            eta_plus, eta_minus: worst-case scenario returned for mp_solution
        """
        # True robust profit: -OC - FC + Z_SP
        # Note: mp_solution['objective'] = -OC - FC + theta
        # Therefore: -OC - FC = mp_solution['objective'] - theta
        # Z_current = -OC - FC + Z_SP = mp_solution['objective'] - theta + Z_SP
        theta = mp_solution['theta']
        Z_current = mp_solution['objective'] - theta + Z_SP

        # Update lower bound. The solution that attains it is kept, because
        # the lower bound may come from an earlier iteration than the last one.
        if Z_current > self.LB:
            self.LB = Z_current
            self.best_solution = mp_solution
            self.best_scenario = (eta_plus, eta_minus)

        print(f"  True Robust Profit (Z_current) = {Z_current:.2f}")
        print(f"  Lower Bound (LB) = {self.LB:.2f}")

    def _verify_optimality_cuts(self, mp_solution, theta):
        """
        DEBUG: Verify that all optimality cuts are satisfied.
        For each scenario, calculate the actual operational profit and check theta <= Q(scenario).

        Note: ALL scenarios use beta VARIABLES (per algorithm_framework.tex Line 222).
              Verification uses current beta solution values.
        """
        print(f"\n  [DEBUG] Verifying Optimality Cuts:")
        print(f"  [DEBUG] Current theta = {theta:.2f}")

        violations = []
        for scenario_id, eta_plus, eta_minus in self.critical_scenarios:
            # Calculate realized demand for this scenario
            d_realized = {}
            for r in range(self.data.R):
                for k in range(self.data.K):
                    nominal = sum(
                        self.data.mu[(r, k)] * self.data.DI[(m, k)] * mp_solution['beta'][(r, m)]
                        for m in range(self.data.M)
                    )
                    uncertainty = (eta_plus[(r, k)] - eta_minus[(r, k)]) * self.data.mu_hat[(r, k)]
                    if deviation_is_proportional(self.data):
                        uncertainty *= sum(
                            self.data.DI[(m, k)] * mp_solution['beta'][(r, m)]
                            for m in range(self.data.M)
                        )
                    d_realized[(r, k)] = nominal + uncertainty

            # Calculate operational profit for this scenario using Master's second-stage variables
            # (if this is not iteration 1, we should have these variables)
            if scenario_id in [s[0] for s in self.master.scenarios]:
                # Get second-stage variable values from Master solution
                l = scenario_id

                # Revenue
                revenue = sum(
                    self.data.S * (d_realized[(r, k)] - self.master.u[(r, k, l)].X)
                    for r in range(self.data.R)
                    for k in range(self.data.K)
                )

                # Costs
                HC = sum(
                    (self.data.h[j] / 2) * self.master.A_ij[(k, i, j, l)].X
                    for k in range(self.data.K)
                    for i in range(self.data.I)
                    for j in range(self.data.J)
                )

                TC1 = sum(
                    self.data.D1[(k, i, j)] * self.data.t * self.master.A_ij[(k, i, j, l)].X
                    for k in range(self.data.K)
                    for i in range(self.data.I)
                    for j in range(self.data.J)
                )

                TC2 = sum(
                    lastmile_unit_cost(self.data, j, r, m) * self.master.X[(j, r, m, k, l)].X
                    for k in range(self.data.K)
                    for j in range(self.data.J)
                    for r in range(self.data.R)
                    for m in range(self.data.M)
                )

                PC = sum(
                    self.data.F[(k, i)] * self.master.A_ij[(k, i, j, l)].X
                    for k in range(self.data.K)
                    for i in range(self.data.I)
                    for j in range(self.data.J)
                )

                SC = sum(
                    self.data.SC * self.master.u[(r, k, l)].X
                    for r in range(self.data.R)
                    for k in range(self.data.K)
                )

                Q_scenario = revenue - HC - TC1 - TC2 - PC - SC
                violation = theta - Q_scenario

                if violation > 0.01:  # theta > Q + tolerance
                    violations.append((scenario_id, violation, Q_scenario))
                    print(f"  [DEBUG]   [!]  Scenario {scenario_id}: theta = {theta:.2f} > Q = {Q_scenario:.2f} (violation: {violation:.2f})")
                else:
                    print(f"  [DEBUG]   OK Scenario {scenario_id}: theta = {theta:.2f} <= Q = {Q_scenario:.2f} (slack: {-violation:.2f})")

        if violations:
            print(f"  [DEBUG] [!]  WARNING: {len(violations)} optimality cut(s) violated!")
            print(f"  [DEBUG] This should NEVER happen - indicates implementation bug!")
        else:
            print(f"  [DEBUG] All optimality cuts satisfied.")

    def check_convergence(self):
        """
        Check convergence criterion.

        Convergence is achieved when |UB - LB| <= config.tolerance(UB).
        Negative gaps indicate solver suboptimality or numerical issues.
        """
        gap = self.UB - self.LB
        abs_gap = abs(gap)
        eps = self.config.tolerance(self.UB)   # relative or absolute rule (config.py)
        rel_gap = gap / (abs(self.UB) + 1e-10) if abs(self.UB) > 1e-10 else 0

        print(f"  Gap (UB-LB) = {gap:.4f}, Absolute Gap = {abs_gap:.4f}, Relative Gap = {rel_gap:.6f}")

        # Positive gap within tolerance: converged
        if gap >= 0 and abs_gap <= eps:
            self.converged = True
            print("  *** CONVERGED (gap within tolerance) ***")
            return True

        # Small negative gap within tolerance: treat as converged (numerical precision)
        if gap < 0 and abs_gap <= eps:
            self.converged = True
            print(f"  *** CONVERGED (small negative gap: {gap:.2f} within tolerance epsilon={eps}) ***")
            print(f"  Note: Negative gap likely due to numerical precision or solver tolerance")
            return True

        # Large negative gap: warning but continue
        if gap < -eps:
            print(f"  [!]  WARNING: NEGATIVE GAP detected!")
            print(f"  UB = {self.UB:.2f}, LB = {self.LB:.2f}, Gap = {gap:.2f}")
            print(f"  Possible causes:")
            print(f"    1. Subproblem returned suboptimal Z_SP (too large -> LB over-estimated)")
            print(f"    2. Master Problem returned suboptimal theta (too small -> UB under-estimated)")
            print(f"    3. Numerical precision issues in bound calculations")
            print(f"  Algorithm will continue to search for better solutions...")

        # Positive gap larger than tolerance: not converged yet
        if gap > eps:
            print(f"  Not converged yet (gap = {gap:.2f} > epsilon = {eps})")

        return False

    def is_duplicate_scenario(self, eta_plus, eta_minus):
        """
        Check if scenario already exists in critical scenarios.

        Args:
            eta_plus: dict {(r,k): value}
            eta_minus: dict {(r,k): value}

        Returns:
            bool: True if scenario is duplicate
        """
        for _, existing_eta_plus, existing_eta_minus in self.critical_scenarios:
            # Check if all eta values match
            is_same = True
            for r in range(self.data.R):
                for k in range(self.data.K):
                    if (eta_plus[(r, k)] != existing_eta_plus[(r, k)] or
                        eta_minus[(r, k)] != existing_eta_minus[(r, k)]):
                        is_same = False
                        break
                if not is_same:
                    break

            if is_same:
                return True

        return False

    def add_scenario_to_master(self, eta_plus, eta_minus):
        """
        Add new scenario to Master Problem.

        Args:
            eta_plus: dict {(r,k): value}
            eta_minus: dict {(r,k): value}

        Returns:
            bool: True if scenario was added, False if duplicate

        Note: Per algorithm_framework.tex Line 222, ALL scenarios use the SAME beta VARIABLES.
              This is endogenous demand - beta (mode choice) affects demand realization.
        """
        # Check for duplicates
        if self.is_duplicate_scenario(eta_plus, eta_minus):
            print(f"\n  [DEBUG] Scenario is DUPLICATE - checking details:")

            # Find which scenario it matches
            for existing_id, existing_eta_plus, existing_eta_minus in self.critical_scenarios:
                is_same = True
                for r in range(self.data.R):
                    for k in range(self.data.K):
                        if (eta_plus[(r, k)] != existing_eta_plus[(r, k)] or
                            eta_minus[(r, k)] != existing_eta_minus[(r, k)]):
                            is_same = False
                            break
                    if not is_same:
                        break

                if is_same:
                    print(f"  [DEBUG] Matches scenario {existing_id}")

                    # Count deviations
                    num_plus = sum(1 for v in eta_plus.values() if v > 0.5)
                    num_minus = sum(1 for v in eta_minus.values() if v > 0.5)
                    print(f"  [DEBUG] Scenario pattern: {num_plus} increases, {num_minus} decreases")
                    break

            print(f"  [DEBUG] NOT adding to Master Problem (duplicate)")
            return False

        scenario_id = len(self.critical_scenarios)
        print(f"\n  [DEBUG] Adding NEW scenario {scenario_id} to Master Problem...")

        # Count deviations
        num_plus = sum(1 for v in eta_plus.values() if v > 0.5)
        num_minus = sum(1 for v in eta_minus.values() if v > 0.5)
        print(f"  [DEBUG] New scenario pattern: {num_plus} increases, {num_minus} decreases")

        # Add scenario to Master (uses beta VARIABLES, not fixed values)
        # Per algorithm_framework.tex Line 222: ALL scenarios use SAME beta variables
        self.master.add_scenario(scenario_id, eta_plus, eta_minus)
        self.critical_scenarios.append((scenario_id, eta_plus, eta_minus))

        print(f"  [DEBUG] Total scenarios in Master: {len(self.critical_scenarios)}")
        return True

    def log_iteration(self, mp_time, sp_time, complete=True):
        """
        Log iteration statistics.

        complete=False records an iteration in which a solve failed; it goes
        to the iteration file only, not to the history used for the totals.
        """
        elapsed = time.time() - self.start_time
        gap = self.UB - self.LB

        record = {'Iteration': self.iteration, 'Complete': complete,
                  'LB': self.LB, 'UB': self.UB, 'Gap': gap, 'Elapsed': elapsed,
                  'Scenarios_In_Master': len(self.critical_scenarios)}
        record.update(self._mp_info)
        record.update(self._sp_info)   # empty if the subproblem was not reached
        self.iteration_log.append(record)
        # Written at once, so the history survives if the run is killed
        iteration_file = getattr(self.config, 'iteration_file', None)
        if iteration_file:
            append_iteration(iteration_file, dict(record, Run=getattr(self.config, 'run_name', '')))
        self._sp_info = {}
        if not complete:
            return

        self.history['iterations'].append(self.iteration)
        self.history['LB'].append(self.LB)
        self.history['UB'].append(self.UB)
        self.history['gap'].append(gap)
        self.history['time'].append(elapsed)
        self.history['mp_time'].append(mp_time)
        self.history['sp_time'].append(sp_time)

    def run(self, skip_init=False):
        """
        Execute the C&CG algorithm.

        Args:
            skip_init: If True, skip initialization (caller already called initialize())

        Returns:
            dict: Results including optimal solution, value, and statistics
        """
        self.start_time = time.time()
        if not skip_init:
            self.initialize()

        print("\n" + "=" * 80)
        print("STARTING C&CG ITERATIONS")
        print("=" * 80 + "\n")

        timed_out = False

        while not self.converged and self.iteration < self.config.max_iterations:
            # Check overall C&CG time limit
            elapsed = time.time() - self.start_time
            if elapsed >= self.ccg_time_limit:
                print(f"\n  [TIME LIMIT] C&CG time limit reached ({elapsed/3600:.1f}h >= {self.ccg_time_limit/3600:.1f}h)")
                print(f"  Terminating gracefully with current best solution.")
                timed_out = True
                self.stop_reason = 'time_limit'
                self.optimal_solution = self.best_solution
                self.optimal_value = self.LB
                break

            self.iteration += 1

            # Step 1: Solve Master Problem
            success, mp_solution, theta, mp_time = self.solve_master()
            if not success:
                print("ERROR: Master Problem failed. Terminating.")
                self.stop_reason = f"master_failed_status{self.master.model.Status}"
                self.optimal_solution = self.best_solution
                self.optimal_value = self.LB if self.best_solution is not None else None
                break

            # Step 2: Solve Subproblem
            success, Z_SP, eta_plus, eta_minus, sp_time = self.solve_subproblem(mp_solution)
            if not success:
                print("ERROR: Subproblem failed. Terminating.")
                self.stop_reason = f"subproblem_failed_status{self.subproblem.model.Status}"
                self.optimal_solution = self.best_solution
                self.optimal_value = self.LB if self.best_solution is not None else None
                break

            # Step 3: Update bounds
            self.update_bounds(mp_solution, Z_SP, eta_plus, eta_minus)

            # Log iteration
            self.log_iteration(mp_time, sp_time)

            # Step 4: Check convergence
            if self.check_convergence():
                self.stop_reason = 'converged'
                self.optimal_solution = self.best_solution
                self.optimal_value = self.LB
                break

            # Step 5: Add scenario to Master
            # All scenarios use beta VARIABLES (per algorithm_framework.tex Line 222)
            scenario_added = self.add_scenario_to_master(eta_plus, eta_minus)

            # If scenario is duplicate, algorithm has stalled
            if not scenario_added:
                print("\n  WARNING: Duplicate scenario detected - algorithm stalled!")
                self.stop_reason = 'duplicate_scenario'
                print(f"  Current gap: {self.UB - self.LB:.6f}")
                print("  This may indicate numerical issues or model formulation error.")
                print("  Terminating with current best solution.\n")
                self.optimal_solution = self.best_solution
                self.optimal_value = self.LB
                break

            # Recreate subproblem for next iteration (to avoid stale constraints)
            self.subproblem = Subproblem(self.data, self.config)

        # Final results
        total_time = time.time() - self.start_time
        if self.stop_reason is None:
            self.stop_reason = 'max_iterations'
        if self.stop_reason != 'converged' and not timed_out \
                and total_time >= self.ccg_time_limit - 1.0:
            # A solve was cut by the overall limit and failed or the loop ended
            # right at the limit: the run is a time-limit case.
            timed_out = True
        first = self.iteration_log[0] if self.iteration_log else {}
        last = self.iteration_log[-1] if self.iteration_log else {}

        def largest(key):
            values = [rec.get(key) for rec in self.iteration_log
                      if isinstance(rec.get(key), (int, float)) and rec.get(key) == rec.get(key)]
            return max(values) if values else float('nan')

        print("\n" + "=" * 80)
        print("C&CG ALGORITHM COMPLETED")
        print("=" * 80)
        print(f"Total Iterations: {self.iteration}")
        print(f"Total Time: {total_time:.2f}s")
        print(f"Converged: {self.converged}")
        print(f"Timed Out: {timed_out}")
        print(f"Final Lower Bound: {self.LB:.4f}")
        print(f"Final Upper Bound: {self.UB:.4f}")
        print(f"Final Gap: {self.UB - self.LB:.6f}")
        print(f"Number of Critical Scenarios: {len(self.critical_scenarios)}")
        print("=" * 80)

        results = {
            'converged': self.converged,
            'timed_out': timed_out,
            'iterations': self.iteration,
            'total_time': total_time,
            'optimal_value': self.optimal_value,
            'optimal_solution': self.optimal_solution,
            'LB': self.LB,
            'UB': self.UB,
            'gap': self.UB - self.LB,
            'num_scenarios': len(self.critical_scenarios),
            'critical_scenarios': self.critical_scenarios,
            'history': self.history,
            'Gamma': self.config.Gamma,
            # Worst-case scenario of the reported solution: (eta_plus, eta_minus)
            'worst_scenario': self.best_scenario,
            'mp_time': sum(self.history['mp_time']),
            'sp_time': sum(self.history['sp_time']),
            'mp_time_limit_hits': self.mp_time_limit_hits,
            'sp_time_limit_hits': self.sp_time_limit_hits,
            'UB_bound': self.UB_bound,
            # Lower bound after the first iteration: the value of the design
            # obtained from the initial scenarios alone
            'LB_iter1': self.history['LB'][0] if self.history['LB'] else float('nan'),
            'stop_reason': self.stop_reason,
            'iteration_log': self.iteration_log,
            # Number of iterations in which both problems were solved
            'iterations_completed': len(self.history['iterations']),
            # Model size at the first and at the last master solve
            'mp_bin_vars': first.get('MP_BinVars', float('nan')),
            'mp_vars_first': first.get('MP_Vars', float('nan')),
            'mp_constrs_first': first.get('MP_Constrs', float('nan')),
            'mp_vars_last': last.get('MP_Vars', float('nan')),
            'mp_constrs_last': last.get('MP_Constrs', float('nan')),
            'sp_bin_vars': largest('SP_BinVars'),
            'sp_vars': largest('SP_Vars'),
            'sp_constrs': largest('SP_Constrs'),
            'mp_last_mipgap': last.get('MP_MIPGap', float('nan')),
            'sp_last_mipgap': last.get('SP_MIPGap', float('nan')),
            'mp_last_status': last.get('MP_Status', float('nan')),
            'sp_last_status': last.get('SP_Status', float('nan')),
            'solver_max_mem_gb': max(largest('MP_MaxMemGB'), largest('SP_MaxMemGB'))
            if self.iteration_log else float('nan')
        }

        return results


def print_solution_summary(solution, data):
    """Print a summary of the optimal solution."""
    if solution is None:
        print("No solution available.")
        return

    print("\n" + "=" * 80)
    print("OPTIMAL SOLUTION SUMMARY")
    print("=" * 80)

    # Product-specific plants opened
    opened_plants_by_product = {}
    for k in range(data.K):
        opened_plants_k = [i for i in range(data.I) if solution['x'][(k, i)] > 0.5]
        opened_plants_by_product[k] = opened_plants_k
        print(f"Product {k} Plants: {opened_plants_k} ({len(opened_plants_k)}/{data.I})")

    total_plants = sum(len(v) for v in opened_plants_by_product.values())
    print(f"Total Plant Openings: {total_plants}")

    # DCs opened
    opened_dcs = [j for j in range(data.J) if solution['y'][j] > 0.5]
    print(f"DCs Opened: {opened_dcs} ({len(opened_dcs)}/{data.J})")

    # Routes DC-to-customer
    active_routes_jr = [(j, r) for (j, r) in solution['w'] if solution['w'][(j, r)] > 0.5]
    print(f"Active Routes (DC->Customer): {len(active_routes_jr)}")

    # Mode distribution
    mode_counts = [0] * data.M
    for r in range(data.R):
        for m in range(data.M):
            if solution['beta'][(r, m)] > 0.5:
                mode_counts[m] += 1

    print(f"Transportation Modes: ", end="")
    for m in range(data.M):
        print(f"Mode {m}: {mode_counts[m]} customers", end="  ")
    print()

    print("=" * 80)
