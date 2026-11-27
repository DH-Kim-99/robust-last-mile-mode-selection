# Robust supply chain network design with zone-specific delivery options and delivery-time-dependent demand

Code, instance data and result tables for the computational experiments of the
paper with the title above.

The model is a two-stage robust optimization model for a three-echelon supply
chain (plants, distribution centers, customer zones). The first stage opens
facilities, assigns each customer zone to a distribution center and selects one
of three delivery options for the zone; the option sets the demand of the zone
and its unit delivery cost. The second stage sets production and shipments
under the worst-case demand of a budgeted uncertainty set. The model is solved
by column-and-constraint generation (C&CG).

## Requirements

- Python 3 with the packages in `requirements.txt`
- Gurobi with a valid license

The experiments of the paper were run with Python 3.14 and Gurobi 14.0.0 on
Windows 11 (8 cores, 16 threads, 16 GB of memory).

```bash
pip install -r requirements.txt
```

## Contents

```
codes/
  config.py              problem dimensions, solver settings
  calibration.py         cost and demand settings of the experiments
  data_gen.py            instance data: coordinates, costs, demand, demand factors
  make_instances.py      makes the instance sets in data_v2/
  master.py              master problem (first-stage MILP)
  sub.py                 subproblem (dual of the second stage, McCormick linearization)
  algo.py                C&CG algorithm
  master_fixed_mode.py   master problem with one delivery option for all zones
  algo_fixed_mode.py     C&CG for the uniform policies
  main.py                entry point for one run
  main_fixed_mode.py     entry point for one run of a uniform policy
  run_experiments.py     runs a group of runs in parallel
  evaluate.py            second-stage evaluation of a stored solution
  common.py              shared functions
analysis/
  summarize.py           value measures of a group of runs
  final_tables.py        collects all runs and writes the tables of the paper
data_v2/                 instance sets used in the paper, with checksums
result/final_tables/     results of all 4,200 runs and the tables of the paper
```

## Instance sets

| Set | Products | Candidate plants per product | Candidate DCs | Customer zones | Instances |
|---|---|---|---|---|---|
| `base` | 3 | 5 | 10 | 50 | 50 |
| `s2` | 3 | 5 | 10 | 100 | 10 |
| `s2b` | 3 | 5 | 10 | 150 | 10 |
| `s3` | 5 | 5 | 15 | 100 | 10 |

Each set folder holds one file per instance (`seed<n>.pkl`) and
`set_info.json` with the dimensions and summary statistics. The rules that
generate the instances are in the header of `codes/make_instances.py`.
`data_v2/MANIFEST.csv` lists the checksum of every file:

```bash
cd codes
python make_instances.py --verify
```

`make_instances.py` also defines larger sets that were not used in the paper;
they are not included here.

## Running

All commands are run from `codes/`.

One run:

```bash
python main.py base 10 --seed 1 --di HD                 # Optimal policy, Gamma = 10
python main.py base 10 --seed 1 --di HD --policy fm0    # Uniform-Slow
python main.py base 10 --seed 1 --di HD --policy fm1    # Uniform-Medium
python main.py base 10 --seed 1 --di HD --policy fm2    # Uniform-Fast
```

The arguments are the instance set, the uncertainty budget, the instance
number (`--seed`) and the demand sensitivity scenario (`--di`: `HD`, `MD`,
`Mixed` or `LD`).

A group of runs:

```bash
python run_experiments.py exp_base --workers 4 --threads 4
python run_experiments.py exp_base --dry-run     # list the runs only
python run_experiments.py exp_base --check       # report on the finished runs
```

| Experiment in the paper | Group | Runs | Content |
|---|---|---|---|
| 1. Base | `exp_base` | 800 | `base`, 50 instances, 4 scenarios, 4 policies, Gamma 10 |
| 2. Delivery cost level | `exp_cost` | 2,400 | the same at cost levels 0.5, 1.5 and 2 |
| 3. Uncertainty budget | `exp_gamma` | 800 | `s2b`, 10 instances, Gamma 15, 30, 45, 60, 75 |
| 4. Lower cost ratios | `exp_lowprem` | 160 | `base`, instances 1-10, reference costs 2.83, 3.40, 5.94 |
| 5. Scale | `exp_scale` | 40 | `base`, `s2`, `s2b`, `s3`: 10 instances each, Optimal, Mixed |

The time limit of a run is 30 minutes (one hour in `exp_scale`). A run stops
when `UB - LB <= 0.2%` of `UB` or at the time limit. `run_experiments.py`
defines further groups (`exp_det` and small test groups) that are not part of
the paper.

Each run writes `<run>.csv` (one row: setting, bounds, times, model size),
`<run>.iter.csv` (one row per iteration) and `<run>.sol.pkl` (first-stage
solution and its worst-case scenario) to `result/<group>/`.

After a group has finished:

```bash
python evaluate.py --all ../result/exp_base     # writes evaluation.csv
python ../analysis/summarize.py ../result/exp_base
```

## Result tables

`result/final_tables/` holds the results reported in the paper:

| File | Content |
|---|---|
| `runs_final.csv` | one row per run (4,200 runs): bounds, gap, times, iterations, opened facilities, option shares |
| `instances_final.csv` | one row per instance: the four policies and the value of differentiation |
| `T1.csv` | base experiment by demand scenario |
| `T2.csv` | delivery cost level |
| `T3.csv` | uncertainty budget |
| `T4.csv` | lower cost ratios |
| `T5.csv` | scale |
| `T6.csv` | solution statistics |
| `T7.csv` | worst-case scenario: direction of the deviations, sorting rule |
| `T8.csv` | cost composition |
| `T9a.csv`, `T9b.csv` | opened facilities |
| `V1.csv` to `V4.csv` | check tables |
| `final_tables.md` | definitions and all tables in one file |

The tables were written by `analysis/final_tables.py` from the per-run result
files and the audit files named in `final_tables.md`. Those files are not part
of this repository; `runs_final.csv` holds the values taken from them.

Runs that stop at the time limit depend on the computer, so their bounds can
differ from the stored ones. Runs that are solved within the limit give the
same value up to the stopping tolerance.
