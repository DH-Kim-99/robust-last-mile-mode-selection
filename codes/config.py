"""
config.py  -  Configuration & Parameters

Problem dimensions, solver settings, cost parameters for the robust supply chain model.
All other modules import from this file.

Used by: data_gen.py, master.py, sub.py, algo.py, main.py, main_fixed_mode.py
Key classes:
  - ProblemConfig: dimensions (by earlier instance type or given directly), epsilon,
    Gamma, solver tolerances
  - DataParameters: cost ranges, capacity ranges, DI base values, demand parameters
  - SensitivityConfig: Gamma sensitivity analysis settings
"""

import os

class ProblemConfig:
    """Configuration class for problem dimensions and algorithm settings."""

    def __init__(self, instance_type='full', dims=None):
        """
        Initialize problem configuration.

        Args:
            instance_type: name of the instance set. 'toy', 'full' and 'full200'
                           are the earlier instance types with fixed dimensions
                           ('full200': R=200, 4x capacity). Any other name is a
                           set made by make_instances.py and needs dims.
            dims: (K, I, J, R) = products, candidate plants per product,
                  candidate DCs, customer zones
        """
        self.instance_type = instance_type
        if dims is not None:
            self.K, self.I, self.J, self.R = (int(v) for v in dims)
            self.M = 3
            self.grid_size = 100
        elif instance_type == 'toy':
            self.K = 1
            self.I = 2
            self.J = 2
            self.R = 5
            self.M = 2
            self.grid_size = 50
        elif instance_type == 'full':
            self.K = 3
            self.I = 3
            self.J = 5
            self.R = 50
            self.M = 3
            self.grid_size = 100
        elif instance_type == 'full200':
            self.K = 3
            self.I = 3
            self.J = 5
            self.R = 200
            self.M = 3
            self.grid_size = 100
        else:
            raise ValueError(f"Unknown instance type: {instance_type}")

        if instance_type == 'full200':
            self.capacity_scale = 4.0
        else:
            self.capacity_scale = 1.0

        self.epsilon = 100
        self.epsilon_rel = 0.002
        self.sp_gap_share = 0.25
        self.max_iterations = 100

        if instance_type == 'full200':
            self.ccg_time_limit = 82800

        self.gurobi_time_limit = 3600
        self.gurobi_mip_gap = 1e-4
        self.gurobi_threads = 0
        self.gurobi_output_flag = 1

        self.gurobi_feasibility_tol = 1e-9
        self.gurobi_int_feas_tol = 1e-9
        self.gurobi_opt_tol = 1e-9

        self.tight_bigM = True

        self.warm_start = False
        self.init_scenarios = True

        self.branch_priority = True

        self.gurobi_log_file = None
        self.gurobi_log_to_console = 1

        self.d_ref = None

        self.Gamma = None

        self.data_file = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'data', f"DH_data_{instance_type}.pkl")
        self.results_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'result')

        self.log_console = True
        self.save_results = True

    def tolerance(self, upper_bound):
        """Convergence tolerance (absolute) for the current upper bound."""
        if getattr(self, 'epsilon_rel', None) is None or upper_bound != upper_bound \
                or abs(upper_bound) == float('inf'):
            return self.epsilon
        return self.epsilon_rel * abs(upper_bound)

    def set_gamma(self, gamma_value):
        """Set the uncertainty budget Gamma_k (same for all products)."""
        if gamma_value < 0 or gamma_value > self.R:
            raise ValueError(f"Gamma must be in [0, {self.R}]")
        self.Gamma = gamma_value

    def __repr__(self):
        return (f"ProblemConfig(K={self.K}, I={self.I}, J={self.J}, "
                f"R={self.R}, M={self.M}, Gamma={self.Gamma})")


class DataParameters:
    """
    Default parameter values for data generation.
    These are reasonable values for a supply chain optimization problem.
    """

    S = 150.0
    SC = 50.0

    C_plant_min = 3500
    C_plant_max = 7000

    C_dc_min = 2000
    C_dc_max = 4000

    O_min = 3500
    O_max = 10000

    L1_min = 1000
    L1_max = 5000

    L2_min = 500
    L2_max = 2000

    F_min = 10.0
    F_max = 30.0

    h_min = 2.0
    h_max = 8.0

    t = 0.1

    TC_modes = [0.05, 0.10, 0.20]

    DI_base = [
        [1.0, 1.0, 1.0],
        [1.265, 1.265, 1.265],
        [1.60, 1.60, 1.60]
    ]

    MP_min = 900
    MP_max = 1800

    MC_min = 1500
    MC_max = 1800

    mu_min = 8.0
    mu_max = 35.0

    mu_hat_factor_min = 0.2
    mu_hat_factor_max = 0.5

    @classmethod
    def get_TC_modes(cls, M):
        """Get transport mode costs, extended if M > 3."""
        if M <= len(cls.TC_modes):
            return cls.TC_modes[:M]
        else:
            return cls.TC_modes + [cls.TC_modes[-1]] * (M - len(cls.TC_modes))

    @classmethod
    def get_DI_matrix(cls, M, K):
        """Get demand increase factors matrix (M x K)."""
        import numpy as np
        if M <= len(cls.DI_base) and K <= len(cls.DI_base[0]):
            sublist = [cls.DI_base[m][:K] for m in range(M)]
            return np.array(sublist)
        else:
            DI = np.ones((M, K))
            for m in range(M):
                factor = 1.0 + 0.25 * m
                DI[m, :] = factor
            return DI


class SensitivityConfig:
    """Configuration for Gamma sensitivity analysis."""

    def __init__(self, R):
        """
        Initialize sensitivity analysis configuration.

        Args:
            R: Number of customers (determines max Gamma)
        """
        self.gamma_values = list(range(0, R + 1, max(1, R // 10)))
        self.output_file = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'result', 'DH_sensitivity_results.csv')
        self.plot_file = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'result', 'DH_sensitivity_plot.png')

    def __repr__(self):
        return f"SensitivityConfig(gamma_values={self.gamma_values})"
