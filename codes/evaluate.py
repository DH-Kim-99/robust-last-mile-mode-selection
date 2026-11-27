"""
evaluate.py  -  Second-stage evaluation of a fixed first-stage solution

Fixes the first-stage decisions (x, y, w, beta, alpha) read from a
.sol.pkl file and solves the second-stage LP for a given demand scenario.
The LP is the inner problem of the robust model: flows A_ij, A_jr and unmet
demand u are chosen to maximize operational profit.

Three uses:
  1. Check: the profit under the worst-case scenario stored with the solution
     must equal the reported robust value within epsilon.
  2. Cost breakdown and demand direction of the worst-case scenario, read
     from the LP solution.
  3. Out-of-sample evaluation: profit under the nominal demand and under
     randomly drawn scenarios. The draws depend only on the size of the
     instance, the number of samples, the seed and the distribution, not on
     Gamma and not on the solution, so the robust and the deterministic
     solution of an instance are evaluated on the same draws. Two
     distributions: 'indep' (every eta_rk uniform on [-1, 1], independent)
     and 'common' (a product-level common factor with weight 0.5).

Depends on: config.py, data_gen.py, calibration.py, common.py

  4. Worst case under another budget: --gamma G solves the subproblem with
     budget G for the stored solution. This is how a solution of the
     deterministic model (Gamma = 0) is judged under uncertainty.

Usage:
  python evaluate.py SOLUTION.sol.pkl                 # check + worst case + nominal
  python evaluate.py SOLUTION.sol.pkl --samples 500   # adds the random scenarios
  python evaluate.py SOLUTION.sol.pkl --gamma 10      # adds the worst case under Gamma = 10
  python evaluate.py --all ../result/base --gamma 10 --samples 500 --sample-dist both
                                                      # every solution in a directory;
                                                      # writes evaluation.csv there
"""

import os
import time
import pickle
import argparse

import numpy as np
import pandas as pd
import gurobipy as gp
from gurobipy import GRB

from calibration import PRESETS, lastmile_unit_cost, deviation_is_proportional
from common import load_seed_instance, prepare_instance


def load_solution(path):
    """Read a .sol.pkl file written by common.save_solution()."""
    with open(path, 'rb') as f:
        return pickle.load(f)


def instance_for(record):
    """Rebuild the instance (with its setting) that a stored solution belongs to."""
    meta = record['meta']
    data, config = load_seed_instance(meta['instance_type'], meta['seed'])
    if 'tc_a' not in record:
        raise RuntimeError("Solution file was written by an earlier code version "
                           "(plant-DC link variables, other cost form); it cannot be evaluated here")
    setting = {key: value for key, value in record['calibration'].items() if key != 'd_ref'}
    for key in ('tc_ref', 'tc_a'):
        if setting.get(key) is not None:
            setting[key] = tuple(setting[key])
    prepare_instance(data, config, meta['di_scenario'], meta['di_func'], setting)
    # The stored cost coefficients must match the rebuilt ones
    for m in range(data.M):
        if abs(data.tc_a[m] - record['tc_a'][m]) > 1e-12 or abs(data.tc_b[m] - record['tc_b'][m]) > 1e-12:
            raise RuntimeError("Rebuilt instance does not match the stored solution (cost coefficients differ)")
    return data, config


def first_stage_cost(data, record):
    """Fixed cost of the first-stage decisions (the part of the objective outside theta)."""
    cost = sum(data.O[j] + data.C_dc[j] for j in record['y'])
    cost += sum(data.C_plant[key] for key in record['x'])
    return cost


class SecondStage:
    """Second-stage LP for one fixed first-stage solution. Demand is set per scenario."""

    def __init__(self, data, record):
        self.data = data
        self.K, self.I, self.J, self.R, self.M = data.K, data.I, data.J, data.R, data.M

        # A plant-DC flow exists for every open plant and every open DC
        self.links = {(k, i, j) for (k, i) in record['x'] for j in record['y']}
        self.w = set(record['w'])
        self.mode_of = {r: m for (r, m) in record['beta']}
        self.dc_of = {r: j for (j, r) in record['w']}
        if len(self.mode_of) != self.R or len(self.dc_of) != self.R:
            raise RuntimeError("Every customer zone needs exactly one DC and one delivery option")

        # Demand factor of the chosen option, per (r,k)
        self.di = {(r, k): data.DI[(self.mode_of[r], k)]
                   for r in range(self.R) for k in range(self.K)}
        self.proportional = deviation_is_proportional(data)

        self.model = gp.Model("SecondStage")
        self.model.setParam('OutputFlag', 0)
        self._build()

    def _build(self):
        d, mdl = self.data, self.model

        # Flows exist only between open facilities
        self.A_ij = {key: mdl.addVar(lb=0, name=f"A_ij_{key}") for key in sorted(self.links)}
        self.A_jr = {(k, j, r): mdl.addVar(lb=0, name=f"A_jr_{k}_{j}_{r}")
                     for (j, r) in sorted(self.w) for k in range(self.K)}
        self.u = {(r, k): mdl.addVar(lb=0, name=f"u_{r}_{k}")
                  for r in range(self.R) for k in range(self.K)}
        mdl.update()

        # Plant capacity
        for k in range(self.K):
            for i in range(self.I):
                flows = [self.A_ij[(k, i, j)] for j in range(self.J) if (k, i, j) in self.links]
                if flows:
                    mdl.addConstr(gp.quicksum(flows) <= d.MP[(k, i)])
        # DC capacity and flow balance
        for j in range(self.J):
            inflow = [self.A_ij[(k, i, j)] for k in range(self.K) for i in range(self.I)
                      if (k, i, j) in self.links]
            if inflow:
                mdl.addConstr(gp.quicksum(inflow) <= d.MC[j])
            for k in range(self.K):
                into = gp.quicksum(self.A_ij[(k, i, j)] for i in range(self.I) if (k, i, j) in self.links)
                out = gp.quicksum(self.A_jr[(k, j, r)] for r in range(self.R) if (j, r) in self.w)
                mdl.addConstr(into == out)
        # Demand: delivered + unmet = demand (right-hand side set per scenario)
        self.demand_constr = {}
        for r in range(self.R):
            j = self.dc_of[r]
            for k in range(self.K):
                self.demand_constr[(r, k)] = mdl.addConstr(
                    self.A_jr[(k, j, r)] + self.u[(r, k)] == 0.0)

        # Cost expressions
        self.expr_handling = gp.quicksum((d.h[j] / 2) * v for (k, i, j), v in self.A_ij.items())
        self.expr_inbound = gp.quicksum(d.D1[(k, i, j)] * d.t * v for (k, i, j), v in self.A_ij.items())
        self.expr_production = gp.quicksum(d.F[(k, i)] * v for (k, i, j), v in self.A_ij.items())
        self.expr_lastmile = gp.quicksum(
            lastmile_unit_cost(d, j, r, self.mode_of[r]) * v for (k, j, r), v in self.A_jr.items())
        self.expr_unmet = gp.quicksum(self.u.values())
        mdl.update()

    def demand(self, eta):
        """Demand per (r,k) for a scenario eta: dict {(r,k): value in [-1,1]}; missing keys are 0."""
        d = self.data
        out = {}
        for r in range(self.R):
            for k in range(self.K):
                e = eta.get((r, k), 0.0)
                if self.proportional:
                    out[(r, k)] = (d.mu[(r, k)] + e * d.mu_hat[(r, k)]) * self.di[(r, k)]
                else:
                    out[(r, k)] = d.mu[(r, k)] * self.di[(r, k)] + e * d.mu_hat[(r, k)]
        return out

    def solve(self, eta):
        """
        Solve the LP for one scenario.

        Returns:
            dict with the operational profit and its components
        """
        d = self.data
        dem = self.demand(eta)
        for key, constr in self.demand_constr.items():
            constr.RHS = dem[key]
        total_demand = sum(dem.values())

        # Profit = S*(demand - unmet) - costs - SC*unmet. S*demand is a constant.
        self.model.setObjective(
            -(d.S + d.SC) * self.expr_unmet - self.expr_handling - self.expr_inbound
            - self.expr_production - self.expr_lastmile, GRB.MAXIMIZE)
        self.model.optimize()
        if self.model.Status != GRB.OPTIMAL:
            raise RuntimeError(f"Second-stage LP not optimal (status {self.model.Status})")

        unmet = self.expr_unmet.getValue()
        # Value of one more unit of demand at (r,k): the selling price plus
        # the dual of the demand constraint (the objective omits S * demand).
        self.unit_value = {key: d.S + constr.Pi for key, constr in self.demand_constr.items()}
        row = {
            'demand': total_demand,
            'unmet': unmet,
            'revenue': d.S * (total_demand - unmet),
            'production': self.expr_production.getValue(),
            'inbound': self.expr_inbound.getValue(),
            'handling': self.expr_handling.getValue(),
            'lastmile': self.expr_lastmile.getValue(),
            'shortage_penalty': d.SC * unmet,
        }
        row['operational_profit'] = (row['revenue'] - row['production'] - row['inbound']
                                     - row['handling'] - row['lastmile'] - row['shortage_penalty'])
        return row


def eta_from_record(record):
    """Worst-case scenario stored with the solution, as {(r,k): +1/-1}."""
    eta = {}
    for key in record.get('worst_eta_plus') or []:
        eta[key] = 1.0
    for key in record.get('worst_eta_minus') or []:
        eta[key] = eta.get(key, 0.0) - 1.0
    return eta


# Weight of the product-level common factor in the 'common' distribution
COMMON_WEIGHT = 0.5


def sample_scenarios(data, n, sample_seed, dist='indep'):
    """
    n scenarios. Depends only on (R, K, n, sample_seed, dist), not on Gamma
    and not on the solution.

      'indep'   eta_rk uniform on [-1,1], independent across (r,k). Deviations
                largely cancel in the total, which favours designs sized for
                the nominal demand.
      'common'  eta_rk = COMMON_WEIGHT * c_k + (1 - COMMON_WEIGHT) * e_rk with
                c_k and e_rk uniform on [-1,1]: all zones of a product share
                the factor c_k, so total demand of a product moves.
    """
    rng = np.random.default_rng(sample_seed)
    draws = rng.uniform(-1.0, 1.0, size=(n, data.R, data.K))
    if dist == 'common':
        common = rng.uniform(-1.0, 1.0, size=(n, 1, data.K))
        draws = COMMON_WEIGHT * common + (1.0 - COMMON_WEIGHT) * draws
    elif dist != 'indep':
        raise ValueError(f"Unknown distribution: {dist}")
    return [{(r, k): float(draws[s, r, k]) for r in range(data.R) for k in range(data.K)}
            for s in range(n)]


def worst_top_overlap(data, stage, record):
    """
    Share of the pairs in the stored worst-case scenario (increase or decrease)
    that are among the pairs with the largest deviation of their product, when
    as many pairs are taken as the scenario uses for that product.
    """
    if record.get('worst_eta_plus') is None or record.get('worst_eta_minus') is None:
        return None
    used = set(record['worst_eta_plus']) | set(record['worst_eta_minus'])
    if not used:
        return None
    hits = 0
    for k in range(data.K):
        size = {r: data.mu_hat[(r, k)] * (stage.di[(r, k)] if stage.proportional else 1.0)
                for r in range(data.R)}
        chosen = [r for r in range(data.R) if (r, k) in used]
        top = set(sorted(range(data.R), key=lambda r: (-size[r], r))[:len(chosen)])
        hits += sum(1 for r in chosen if r in top)
    return hits / len(used)


def sorting_scenario(data, stage, gamma):
    """
    Scenario given by the sorting rule. With the unit values v_rk taken from
    the second-stage LP at the nominal demand, take for each product the Gamma
    pairs with the largest |v_rk| * deviation_rk; demand goes down where
    v_rk > 0 and up where v_rk < 0. This is the worst case when capacities do
    not bind (the unit values then do not depend on the scenario).
    """
    stage.solve({})
    value = dict(stage.unit_value)
    eta = {}
    for k in range(data.K):
        key = {}
        for r in range(data.R):
            size = data.mu_hat[(r, k)] * (stage.di[(r, k)] if stage.proportional else 1.0)
            key[r] = abs(value[(r, k)]) * size
        ranked = sorted(range(data.R), key=lambda r: (-key[r], r))
        for r in ranked[:gamma]:
            if key[r] > 0:
                eta[(r, k)] = -1.0 if value[(r, k)] > 0 else 1.0
    return eta


def worst_case_under(data, config, record, gamma):
    """
    Worst-case profit of the stored first stage under the budget gamma, from
    the subproblem of the algorithm. Returns (profit, increases, decreases).
    """
    import io
    import contextlib
    from collections import defaultdict
    from sub import Subproblem

    def dense(keys):
        values = defaultdict(float)
        for key in keys:
            values[key] = 1.0
        return values

    solution = {name: dense(record[name]) for name in ('x', 'y', 'w', 'beta', 'alpha')}
    previous = config.Gamma
    config.set_gamma(gamma)
    try:
        with contextlib.redirect_stdout(io.StringIO()):
            sub = Subproblem(data, config)
            sub.fix_first_stage(solution)
            if not sub.solve():
                raise RuntimeError(f"Subproblem not solved (status {sub.model.Status})")
            value, eta_plus, eta_minus = sub.get_worst_case_scenario()
    finally:
        config.Gamma = previous
    n_plus = sum(1 for v in eta_plus.values() if v > 0.5)
    n_minus = sum(1 for v in eta_minus.values() if v > 0.5)
    return value - first_stage_cost(data, record), n_plus, n_minus


def evaluate(record, samples=0, sample_seed=0, epsilon=100.0, check=True, gamma=None,
             dist='indep'):
    """
    Evaluate one stored solution.

    Returns:
        (summary dict, list of per-sample profits)
    """
    data, config = instance_for(record)
    stage = SecondStage(data, record)
    fixed = first_stage_cost(data, record)

    worst = stage.solve(eta_from_record(record))
    nominal = stage.solve({})
    # Profit under the scenario of the sorting rule. It can never be below the
    # true worst case; a gap of (almost) zero means the sorting rule finds it.
    sorted_eta = sorting_scenario(data, stage, record['meta']['gamma'])
    sorted_profit = stage.solve(sorted_eta)['operational_profit'] - first_stage_cost(data, record)
    worst_profit = worst['operational_profit'] - fixed
    nominal_profit = nominal['operational_profit'] - fixed

    reported = record['optimal_value']
    diff = worst_profit - reported if reported is not None else float('nan')
    if check and record.get('converged') and abs(diff) > epsilon:
        raise RuntimeError(
            f"Check failed: second-stage profit {worst_profit:.2f} differs from the "
            f"reported robust value {reported:.2f} by {diff:.2f} (> epsilon = {epsilon})")

    n_plus = len(record.get('worst_eta_plus') or [])
    n_minus = len(record.get('worst_eta_minus') or [])
    meta = record['meta']
    summary = {
        'Policy': meta['policy'], 'Instance': meta['instance_type'], 'Seed': meta['seed'],
        'DI_Scenario': meta['di_scenario'], 'Gamma': meta['gamma'],
        'Reported_Value': reported,
        'Worst_Profit': worst_profit,
        'Check_Diff': diff,
        'Nominal_Profit': nominal_profit,
        'First_Stage_Cost': fixed,
        'Worst_Eta_Plus': n_plus,
        'Worst_Eta_Minus': n_minus,
        'Worst_Top_Overlap': worst_top_overlap(data, stage, record),
        'Sort_Rule_Profit': sorted_profit,
        'Sort_Rule_Gap': sorted_profit - (worst['operational_profit'] - fixed),
        # The sorting rule gives the worst case if its profit is within epsilon
        'Sort_Rule_Match': abs(sorted_profit - worst_profit) <= epsilon,
        'Worst_Direction': ('none' if n_plus + n_minus == 0 else 'decrease' if n_plus == 0
                            else 'increase' if n_minus == 0 else 'mixed'),
        'Proven': bool(record.get('converged')),
        'DCs_Open': len(record['y']),
        'DC_Capacity_Open': sum(data.MC[j] for j in record['y']),
        'Plants_Open': len(record['x']),
        'DC_Fixed_Cost': sum(data.O[j] + data.C_dc[j] for j in record['y']),
        'Plant_Fixed_Cost': sum(data.C_plant[key] for key in record['x']),
    }
    for name in ['demand', 'unmet', 'revenue', 'production', 'inbound', 'handling',
                 'lastmile', 'shortage_penalty']:
        summary[f'Worst_{name}'] = worst[name]
        summary[f'Nominal_{name}'] = nominal[name]
    # Share of the nominal demand that is delivered
    summary['Nominal_Fill'] = 1.0 - nominal['unmet'] / nominal['demand']
    summary['Worst_Fill'] = 1.0 - worst['unmet'] / worst['demand']
    # Use of the opened DC capacity under the nominal demand
    summary['Nominal_DC_Use'] = (nominal['demand'] - nominal['unmet']) / summary['DC_Capacity_Open']
    # Logistics cost = inbound transport + DC handling + DC fixed cost + last mile
    logistics = (nominal['inbound'] + nominal['handling'] + summary['DC_Fixed_Cost']
                 + nominal['lastmile'])
    summary['Nominal_Lastmile_Share'] = nominal['lastmile'] / logistics
    # Gross margin: revenue less production and inbound transport
    summary['Nominal_Gross_Margin'] = 1.0 - (nominal['production'] + nominal['inbound']) / nominal['revenue']

    if gamma is not None:
        value, g_plus, g_minus = worst_case_under(data, config, record, gamma)
        summary['Eval_Gamma'] = gamma
        summary['Worst_Profit_Eval_Gamma'] = value
        summary['Eval_Gamma_Eta_Plus'] = g_plus
        summary['Eval_Gamma_Eta_Minus'] = g_minus

    profits = []
    if samples > 0:
        summary['Sample_N'] = samples
        summary['Sample_Seed'] = sample_seed
        for name in (['indep', 'common'] if dist == 'both' else [dist]):
            values = [stage.solve(eta)['operational_profit'] - fixed
                      for eta in sample_scenarios(data, samples, sample_seed, name)]
            arr = np.array(values)
            summary[f'Sample_{name}_Mean'] = float(arr.mean())
            summary[f'Sample_{name}_Std'] = float(arr.std(ddof=1)) if samples > 1 else float('nan')
            summary[f'Sample_{name}_P05'] = float(np.percentile(arr, 5))
            summary[f'Sample_{name}_Min'] = float(arr.min())
            profits.extend(values)
    return summary, profits


def main():
    parser = argparse.ArgumentParser(description='Second-stage evaluation of stored solutions')
    parser.add_argument('solution', nargs='?', default=None, help='Path to a .sol.pkl file')
    parser.add_argument('--all', dest='directory', default=None,
                        help='Evaluate every .sol.pkl in this directory; one table is written')
    parser.add_argument('--samples', type=int, default=0,
                        help='Number of random scenarios (default 0: worst case and nominal only)')
    parser.add_argument('--sample-seed', dest='sample_seed', type=int, default=0,
                        help='Seed of the random scenarios (default 0)')
    parser.add_argument('--sample-dist', dest='dist', default='indep',
                        choices=['indep', 'common', 'both'],
                        help="Distribution of the random scenarios: independent (default), "
                             "with a product-level common factor, or both")
    parser.add_argument('--policy', default=None,
                        help="With --all: evaluate only the solutions of this policy (e.g. optimal)")
    parser.add_argument('--gamma', type=int, default=None,
                        help='Also compute the worst case under this budget')
    parser.add_argument('--no-check', dest='check', action='store_false',
                        help='Do not stop when the worst-case profit differs from the reported value')
    parser.add_argument('--out', default=None, help='Output CSV')
    args = parser.parse_args()
    if (args.solution is None) == (args.directory is None):
        parser.error("give either one solution file or --all DIRECTORY")

    if args.directory is not None:
        import glob
        paths = sorted(glob.glob(os.path.join(args.directory, '*.sol.pkl')))
        if args.policy:
            paths = [p for p in paths if os.path.basename(p).startswith(args.policy + '_')]
        out = args.out or os.path.join(args.directory, 'evaluation.csv')
    else:
        paths = [args.solution]
        out = args.out or args.solution.replace('.sol.pkl', '.eval.csv')

    import io
    import contextlib
    rows = []
    started = time.time()
    for number, path in enumerate(paths, start=1):
        if len(paths) > 1:
            spent = time.time() - started
            left = spent / (number - 1) * (len(paths) - number + 1) if number > 1 else float('nan')
            print(f"[{number}/{len(paths)}] elapsed {spent / 60:.1f} min, "
                  f"about {left / 60:.1f} min left", flush=True)
        record = load_solution(path)
        try:
            with contextlib.redirect_stdout(io.StringIO()):
                summary, _ = evaluate(record, args.samples, args.sample_seed,
                                      check=args.check, gamma=args.gamma, dist=args.dist)
        except Exception as error:
            # With --all a failure is recorded and the other files are still evaluated
            if args.directory is None:
                raise
            rows.append({'File': os.path.basename(path), 'Error': f"{type(error).__name__}: {error}"})
            print(f"{os.path.basename(path)}: ERROR {error}")
            continue
        summary['File'] = os.path.basename(path)
        summary.update({f"Setting_{k}": (str(v) if isinstance(v, (tuple, list)) else v)
                        for k, v in record['calibration'].items()})
        rows.append(summary)
        print(f"{os.path.basename(path)}: worst {summary['Worst_Profit']:.2f}, "
              f"check diff {summary['Check_Diff']:.2e}, nominal {summary['Nominal_Profit']:.2f}")

    pd.DataFrame(rows).to_csv(out, index=False)
    if len(rows) == 1:
        print("=" * 60)
        for key, value in rows[0].items():
            print(f"  {key}: {value}")
        print("=" * 60)
    print(f"Saved to: {out}")


if __name__ == "__main__":
    main()
