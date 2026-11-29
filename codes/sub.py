"""
sub.py  -  Subproblem (SP-Dual) Formulation

Finds worst-case demand scenario (eta+, eta-) given fixed first-stage decisions.
Uses dual reformulation + McCormick linearization for bilinear terms.

Depends on: config.py, data_gen.py (SupplyChainData)
Used by: algo.py (CCGAlgorithm feeds MP solution here, gets worst-case scenario back)

Key flow:
  1. Receives fixed (x, y, w, beta, alpha) from Master Problem solution
  2. Maximizes adversarial profit via dual formulation
  3. Returns worst-case (eta_plus, eta_minus) and Z_SP value
"""

import gurobipy as gp
from gurobipy import GRB
import numpy as np
from data_gen import SupplyChainData
from config import ProblemConfig
from calibration import lastmile_unit_cost, deviation_is_proportional


class Subproblem:
    """Subproblem for identifying worst-case demand scenarios."""

    def __init__(self, data: SupplyChainData, config: ProblemConfig):
        """
        Initialize Subproblem.

        Args:
            data: SupplyChainData instance
            config: ProblemConfig instance with Gamma set
        """
        self.data = data
        self.config = config
        self.K = data.K
        self.I = data.I
        self.J = data.J
        self.R = data.R
        self.M = data.M

        if config.Gamma is None:
            raise ValueError("Gamma must be set in config before creating Subproblem")
        self.Gamma = config.Gamma

        self.model = gp.Model("Subproblem")
        self._configure_solver()

        self.pi = {}
        self.sigma = {}
        self.phi = {}
        self.gamma = {}
        self.kappa = {}

        self.eta_plus = {}
        self.eta_minus = {}

        self.p_plus = {}
        self.p_minus = {}

        self.fixed_x = None
        self.fixed_y = None
        self.fixed_w = None
        self.fixed_beta = None
        self.fixed_alpha = None

        self.dual_feasibility_constrs = []

        self._build_variables()
        self._build_constraints()

        self.model.update()

    def _configure_solver(self):
        """Configure Gurobi solver parameters."""
        self.model.setParam('TimeLimit', self.config.gurobi_time_limit)
        self.model.setParam('MIPGap', self.config.gurobi_mip_gap)
        self.model.setParam('Threads', self.config.gurobi_threads)
        self.model.setParam('OutputFlag', self.config.gurobi_output_flag)
        self.model.setParam('LogToConsole', getattr(self.config, 'gurobi_log_to_console', 1))
        if getattr(self.config, 'gurobi_log_file', None):
            self.model.setParam('LogFile', self.config.gurobi_log_file)
        self.model.setParam('FeasibilityTol', self.config.gurobi_feasibility_tol)
        self.model.setParam('IntFeasTol', self.config.gurobi_int_feas_tol)
        self.model.setParam('OptimalityTol', self.config.gurobi_opt_tol)

    def _build_variables(self):
        """Create decision variables."""
        for k in range(self.K):
            for i in range(self.I):
                self.pi[(k, i)] = self.model.addVar(
                    vtype=GRB.CONTINUOUS, lb=0, name=f"pi_{k}_{i}"
                )

        for j in range(self.J):
            self.sigma[j] = self.model.addVar(
                vtype=GRB.CONTINUOUS, lb=0, name=f"sigma_{j}"
            )

        for k in range(self.K):
            for j in range(self.J):
                for r in range(self.R):
                    self.phi[(k, j, r)] = self.model.addVar(
                        vtype=GRB.CONTINUOUS, lb=0, name=f"phi_{k}_{j}_{r}"
                    )

        gamma_L = -(self.data.S + self.data.SC)
        gamma_U = self.data.S
        for r in range(self.R):
            for k in range(self.K):
                self.gamma[(r, k)] = self.model.addVar(
                    vtype=GRB.CONTINUOUS, lb=gamma_L, ub=gamma_U, name=f"gamma_{r}_{k}"
                )

        for k in range(self.K):
            for j in range(self.J):
                self.kappa[(k, j)] = self.model.addVar(
                    vtype=GRB.CONTINUOUS, lb=-GRB.INFINITY, name=f"kappa_{k}_{j}"
                )

        for r in range(self.R):
            for k in range(self.K):
                self.eta_plus[(r, k)] = self.model.addVar(
                    vtype=GRB.BINARY, name=f"eta_plus_{r}_{k}"
                )
                self.eta_minus[(r, k)] = self.model.addVar(
                    vtype=GRB.BINARY, name=f"eta_minus_{r}_{k}"
                )

        for r in range(self.R):
            for k in range(self.K):
                self.p_plus[(r, k)] = self.model.addVar(
                    vtype=GRB.CONTINUOUS, lb=gamma_L, ub=gamma_U, name=f"p_plus_{r}_{k}"
                )
                self.p_minus[(r, k)] = self.model.addVar(
                    vtype=GRB.CONTINUOUS, lb=gamma_L, ub=gamma_U, name=f"p_minus_{r}_{k}"
                )

    def _build_constraints(self):
        """Build constraints (before fixing first-stage variables)."""
        for k in range(self.K):
            self.model.addConstr(
                gp.quicksum(
                    self.eta_plus[(r, k)] + self.eta_minus[(r, k)]
                    for r in range(self.R)
                ) <= self.Gamma,
                name=f"budget_k{k}"
            )

        for r in range(self.R):
            for k in range(self.K):
                self.model.addConstr(
                    self.eta_plus[(r, k)] + self.eta_minus[(r, k)] <= 1,
                    name=f"mutex_r{r}_k{k}"
                )

        gamma_L = -(self.data.S + self.data.SC)
        gamma_U = self.data.S

        for r in range(self.R):
            for k in range(self.K):
                eta_p = self.eta_plus[(r, k)]
                gamma_var = self.gamma[(r, k)]
                p_p = self.p_plus[(r, k)]

                self.model.addConstr(
                    p_p >= gamma_L * eta_p,
                    name=f"mc_pp1_r{r}_k{k}"
                )
                self.model.addConstr(
                    p_p <= gamma_U * eta_p,
                    name=f"mc_pp2_r{r}_k{k}"
                )
                self.model.addConstr(
                    p_p >= gamma_var - gamma_U * (1 - eta_p),
                    name=f"mc_pp3_r{r}_k{k}"
                )
                self.model.addConstr(
                    p_p <= gamma_var - gamma_L * (1 - eta_p),
                    name=f"mc_pp4_r{r}_k{k}"
                )

        for r in range(self.R):
            for k in range(self.K):
                eta_m = self.eta_minus[(r, k)]
                gamma_var = self.gamma[(r, k)]
                p_m = self.p_minus[(r, k)]

                self.model.addConstr(
                    p_m >= gamma_L * eta_m,
                    name=f"mc_pm1_r{r}_k{k}"
                )
                self.model.addConstr(
                    p_m <= gamma_U * eta_m,
                    name=f"mc_pm2_r{r}_k{k}"
                )
                self.model.addConstr(
                    p_m >= gamma_var - gamma_U * (1 - eta_m),
                    name=f"mc_pm3_r{r}_k{k}"
                )
                self.model.addConstr(
                    p_m <= gamma_var - gamma_L * (1 - eta_m),
                    name=f"mc_pm4_r{r}_k{k}"
                )

    def fix_first_stage(self, solution):
        """
        Fix first-stage variables from Master Problem solution.

        Args:
            solution: dict with keys 'x', 'y', 'w', 'beta', 'alpha'

        Note: This method is called every iteration with potentially different first-stage values.
        We must remove old dual feasibility constraints (which depend on fixed_alpha)
        and rebuild them with the new fixed values.
        """
        beta_changed = False
        if self.fixed_beta is not None:
            for key in solution['beta']:
                if abs(solution['beta'][key] - self.fixed_beta[key]) > 1e-6:
                    beta_changed = True
                    break

        print(f"\n  [DEBUG-SUBPROBLEM] fix_first_stage() called")
        if self.fixed_beta is not None:
            print(f"  [DEBUG-SUBPROBLEM] Beta values changed: {beta_changed}")
            if beta_changed:
                count = 0
                for key in solution['beta']:
                    if abs(solution['beta'][key] - self.fixed_beta[key]) > 1e-6 and count < 3:
                        print(f"  [DEBUG-SUBPROBLEM]   beta{key}: {self.fixed_beta[key]:.4f} -> {solution['beta'][key]:.4f}")
                        count += 1
        else:
            print(f"  [DEBUG-SUBPROBLEM] First call (no previous beta)")

        self.fixed_x = solution['x']
        self.fixed_y = solution['y']
        self.fixed_w = solution['w']
        self.fixed_beta = solution['beta']
        self.fixed_alpha = solution['alpha']

        if self.dual_feasibility_constrs:
            num_old_constrs = len(self.dual_feasibility_constrs)
            print(f"  [DEBUG-SUBPROBLEM] Removing {num_old_constrs} old dual feasibility constraints")
            for constr in self.dual_feasibility_constrs:
                self.model.remove(constr)
            self.dual_feasibility_constrs = []
            self.model.update()

        print(f"  [DEBUG-SUBPROBLEM] Adding new dual feasibility constraints")
        self._build_dual_feasibility()
        num_new_constrs = len(self.dual_feasibility_constrs)
        print(f"  [DEBUG-SUBPROBLEM] Added {num_new_constrs} new dual feasibility constraints")

        print(f"  [DEBUG-SUBPROBLEM] Updating objective function")
        self._build_objective()

        self.model.update()

        print(f"  [DEBUG-SUBPROBLEM] Model fingerprint after update: {hex(self.model.fingerprint)}")

    def _build_dual_feasibility(self):
        """
        Build dual feasibility constraints with fixed first-stage variables.

        Note: These constraints depend on fixed_alpha, so they must be rebuilt
        whenever the first-stage solution changes.
        """
        for k in range(self.K):
            for i in range(self.I):
                for j in range(self.J):
                    rhs = -(self.data.h[j] / 2) - self.data.D1[(k, i, j)] * self.data.t - self.data.F[(k, i)]
                    constr = self.model.addConstr(
                        self.pi[(k, i)] + self.sigma[j] + self.kappa[(k, j)] >= rhs,
                        name=f"dual_Aij_k{k}_i{i}_j{j}"
                    )
                    self.dual_feasibility_constrs.append(constr)

        for k in range(self.K):
            for j in range(self.J):
                for r in range(self.R):
                    rhs = -sum(
                        lastmile_unit_cost(self.data, j, r, m) * self.fixed_alpha[(j, r, m)]
                        for m in range(self.M)
                    )
                    constr = self.model.addConstr(
                        self.phi[(k, j, r)] + self.gamma[(r, k)] - self.kappa[(k, j)] >= rhs,
                        name=f"dual_Ajr_k{k}_j{j}_r{r}"
                    )
                    self.dual_feasibility_constrs.append(constr)

        for r in range(self.R):
            for k in range(self.K):
                constr = self.model.addConstr(
                    self.gamma[(r, k)] >= -(self.data.S + self.data.SC),
                    name=f"dual_u_r{r}_k{k}"
                )
                self.dual_feasibility_constrs.append(constr)

    def _build_objective(self):
        """Build objective function (dual objective to minimize)."""

        obj = 0

        dev = self.deviation_size()

        obj += gp.quicksum(
            self.data.MP[(k, i)] * self.fixed_x[(k, i)] * self.pi[(k, i)]
            for k in range(self.K)
            for i in range(self.I)
        )

        obj += gp.quicksum(
            self.data.MC[j] * self.sigma[j]
            for j in range(self.J)
        )

        obj += gp.quicksum(
            self.data.MC[j] * self.fixed_w[(j, r)] * self.phi[(k, j, r)]
            for k in range(self.K)
            for j in range(self.J)
            for r in range(self.R)
        )

        obj += gp.quicksum(
            sum(self.data.mu[(r, k)] * self.data.DI[(m, k)] * self.fixed_beta[(r, m)]
                for m in range(self.M)) * self.gamma[(r, k)]
            for r in range(self.R)
            for k in range(self.K)
        )

        obj += gp.quicksum(
            dev[(r, k)] * (self.p_plus[(r, k)] - self.p_minus[(r, k)])
            for r in range(self.R)
            for k in range(self.K)
        )

        obj += gp.quicksum(
            self.data.S * dev[(r, k)] * (self.eta_plus[(r, k)] - self.eta_minus[(r, k)])
            for r in range(self.R)
            for k in range(self.K)
        )

        self.model.setObjective(obj, GRB.MINIMIZE)

    def deviation_size(self):
        """Deviation size per (r,k) under the fixed delivery options."""
        dev = {}
        proportional = deviation_is_proportional(self.data)
        for r in range(self.R):
            for k in range(self.K):
                size = self.data.mu_hat[(r, k)]
                if proportional:
                    size *= sum(self.data.DI[(m, k)] * self.fixed_beta[(r, m)]
                                for m in range(self.M))
                dev[(r, k)] = size
        return dev

    def solve(self):
        """
        Solve the subproblem.

        Returns:
            bool: True if solved successfully (OPTIMAL or TIME_LIMIT with solution)
        """
        self.model.optimize()
        status = self.model.Status
        self.last_hit_time_limit = (status == GRB.TIME_LIMIT)

        if status == GRB.OPTIMAL:
            return True

        elif status == GRB.TIME_LIMIT and self.model.SolCount > 0:
            mip_gap = self.model.MIPGap * 100
            print(f"  [!]  WARNING: Subproblem time limit reached!")
            print(f"  MIP Gap: {mip_gap:.4f}%")
            print(f"  Using best solution found (may be suboptimal)")
            print(f"  Note: Z_SP may be over-estimated (minimization problem)")
            return True

        else:
            return False

    def get_worst_case_scenario(self):
        """
        Extract worst-case scenario from subproblem solution.

        Returns:
            tuple: (Z_SP, eta_plus, eta_minus)
                Z_SP: Worst-case operational profit
                eta_plus: dict {(r,k): value}
                eta_minus: dict {(r,k): value}
        """
        status = self.model.Status
        if status != GRB.OPTIMAL and not (status == GRB.TIME_LIMIT and self.model.SolCount > 0):
            return None, None, None

        eta_plus = {}
        eta_minus = {}
        for r in range(self.R):
            for k in range(self.K):
                eta_plus[(r, k)] = round(self.eta_plus[(r, k)].X)
                eta_minus[(r, k)] = round(self.eta_minus[(r, k)].X)


        dual_obj = self.model.ObjVal
        if getattr(self, 'last_hit_time_limit', False):
            dual_obj = self.model.ObjBound

        revenue_S_times_d_nominal = 0.0
        for r in range(self.R):
            for k in range(self.K):
                d_nominal = sum(
                    self.data.mu[(r, k)] * self.data.DI[(m, k)] * self.fixed_beta[(r, m)]
                    for m in range(self.M)
                )
                revenue_S_times_d_nominal += self.data.S * d_nominal

        Z_SP = revenue_S_times_d_nominal + dual_obj

        return Z_SP, eta_plus, eta_minus

    def get_dual_solution(self):
        """Get dual variable values (for debugging/analysis)."""
        status = self.model.Status
        if status != GRB.OPTIMAL and not (status == GRB.TIME_LIMIT and self.model.SolCount > 0):
            return None

        dual_sol = {
            'pi': {(k, i): self.pi[(k, i)].X for k in range(self.K) for i in range(self.I)},
            'sigma': {j: self.sigma[j].X for j in range(self.J)},
            'phi': {(k, j, r): self.phi[(k, j, r)].X
                    for k in range(self.K) for j in range(self.J) for r in range(self.R)},
            'gamma': {(r, k): self.gamma[(r, k)].X for r in range(self.R) for k in range(self.K)},
            'kappa': {(k, j): self.kappa[(k, j)].X for k in range(self.K) for j in range(self.J)}
        }

        return dual_sol
