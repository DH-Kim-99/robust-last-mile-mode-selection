"""
summarize.py  -  Value measures from the result files of one experiment group

Reads every result CSV in a directory, pairs the policies run on the same
instance and setting, and computes:

  Value of faster delivery   VoFD = Z(Optimal) - Z(FM0)
  Value of differentiation   VoD  = Z(Optimal) - max_m Z(FM_m)
  Loss of the all-fast policy       Z(Optimal) - Z(FM2)

Rules:
  - Each run is solved to an absolute tolerance EPSILON. A difference of at
    most EPSILON between two policies is reported as 0.
  - Every run has a lower bound LB (value of a feasible design) and an upper
    bound UB. For a proven run they differ by at most EPSILON. Besides the
    point value (from LB), each measure is given as an interval that is valid
    also for runs that stopped at a time limit:
        VoD_Low  = max(0, LB(Optimal) - max_m UB(FM_m))
        VoD_High = UB(Optimal) - max_m LB(FM_m)
    Averages of the point value use proven instances only and are therefore
    biased if the hard instances are the ones with large values; the interval
    averages use all instances.
  - If Z(Optimal) is more than EPSILON below a uniform policy the pair is
    flagged (Order_Error): the Optimal policy can never be worse.
  - Percentages are relative to Z(FM0) for VoFD and to the best uniform
    policy for VoD.
  - Reuse of runs: FM0 does not depend on the coverage limit. When such a
    run is missing in a setting it is taken from the matching run without a
    limit (give its directory with --fm-from).

Usage:
  python summarize.py ../result/stage0
  python summarize.py ../result/coverage --fm-from ../result/base
      (--fm-from: a second directory to read as well, for groups that reuse
       runs of another group)

Output: instance-level table (summary_instances.csv) and the averages by
setting (summary.csv) in the directory given first.
"""

import os
import sys
import glob
import argparse

import pandas as pd

EPSILON = 100.0

# Columns that identify an instance and its setting. Runs that agree on all of
# these differ only in the policy.
KEYS = ['Instance', 'Seed', 'DI_Scenario', 'Gamma', 'DI_Func', 'Coverage', 'Calib', 'F_Shift',
        'TC_Scale', 'TC_B', 'TC_Ref', 'TC_Ratio', 'Dev_Form', 'DI_Mid']
# Columns a uniform policy does not depend on (see "Reuse of runs" above)
INVARIANT = {'fm0': ['Coverage']}
# CSV files in a result folder that are not run results
NOT_RUNS = ('summary', 'evaluation', 'runs.csv', 'check_runs')
# Columns that define a setting (everything in KEYS except the instance)
SETTING = [k for k in KEYS if k != 'Seed']


def load(directories):
    frames = []
    for directory in directories:
        for path in sorted(glob.glob(os.path.join(directory, '*.csv'))):
            if os.path.basename(path).startswith(NOT_RUNS):
                continue
            if path.endswith('.eval.csv') or path.endswith('.iter.csv'):
                continue
            frame = pd.read_csv(path)
            frame['File'] = os.path.basename(path)
            frames.append(frame)
    if not frames:
        sys.exit("No result files found")
    df = pd.concat(frames, ignore_index=True)
    missing = [c for c in KEYS + ['Policy', 'Proven', 'LB', 'UB'] if c not in df.columns]
    if missing:
        sys.exit(f"Result files lack columns {missing}; they were not written by this code version")
    if df.duplicated(subset=KEYS + ['Policy']).any():
        dup = df[df.duplicated(subset=KEYS + ['Policy'], keep=False)]['File'].tolist()
        sys.exit(f"Two result files describe the same run: {dup[:4]}")
    return df


def clip(value):
    """Differences within the solution tolerance are reported as 0."""
    return 0.0 if abs(value) <= EPSILON else value


def reuse_lookup(df):
    """Index of FM0 / FM2 runs by the columns they do depend on."""
    lookup = {}
    for policy, free in INVARIANT.items():
        cols = [k for k in KEYS if k not in free]
        for run in df[df['Policy'] == policy].itertuples():
            lookup.setdefault((policy, tuple(getattr(run, c) for c in cols)), run)
    return lookup


def instance_table(df):
    lookup = reuse_lookup(df)
    rows = []
    for key, group in df.groupby(KEYS, dropna=False):
        runs = {row.Policy: row for row in group.itertuples()}
        if not any(p in runs for p in ('optimal', 'fastest', 'heuristic2', 'heuristic3')):
            continue    # a setting that only supplies reused uniform-policy runs
        row = dict(zip(KEYS, key))
        reused = []
        for policy, free in INVARIANT.items():
            if policy not in runs:
                short = tuple(v for k, v in zip(KEYS, key) if k not in free)
                if (policy, short) in lookup:
                    runs[policy] = lookup[(policy, short)]
                    reused.append(policy)
        row['Policies'] = ",".join(sorted(runs))
        row['Reused'] = ",".join(reused)
        row['All_Proven'] = all(bool(r.Proven) for r in runs.values())
        for policy, run in runs.items():
            row[f'Z_{policy}'] = run.LB
            row[f'UB_{policy}'] = run.UB
            row[f'Time_{policy}'] = run.Total_Time
        fm = {p: runs[p].LB for p in ('fm0', 'fm1', 'fm2') if p in runs}
        fm_ub = {p: runs[p].UB for p in fm}
        if 'optimal' in runs:
            z_opt = runs['optimal'].LB
            ub_opt = max(runs['optimal'].UB, z_opt)
            row['Order_Error'] = any(z_opt < value - EPSILON for value in fm.values())
            for m in range(3):
                row[f'Share_Mode{m}'] = getattr(runs['optimal'], f'Share_Mode{m}')
            if 'fm0' in fm:
                row['VoFD'] = clip(z_opt - fm['fm0'])
                row['VoFD_pct'] = 100 * row['VoFD'] / fm['fm0'] if fm['fm0'] > 0 else float('nan')
            if 'fm2' in fm:
                row['Loss_AllFast'] = clip(z_opt - fm['fm2'])
            if len(fm) == 3:
                best = max(fm, key=fm.get)
                row['Best_Uniform'] = best
                row['VoD'] = clip(z_opt - fm[best])
                row['VoD_pct'] = 100 * row['VoD'] / fm[best] if fm[best] > 0 else float('nan')
                row['VoD_Low'] = max(0.0, z_opt - max(max(fm_ub[p], fm[p]) for p in fm))
                row['VoD_High'] = ub_opt - fm[best]
            if 'fastest' in runs:
                row['Opt_minus_Fastest'] = clip(z_opt - runs['fastest'].LB)
            for name in ('heuristic2', 'heuristic3'):
                if name in runs:
                    row[f'Opt_minus_{name}'] = clip(z_opt - runs[name].LB)
        rows.append(row)
    return pd.DataFrame(rows)


def setting_table(inst):
    rows = []
    for key, group in inst.groupby(SETTING, dropna=False):
        row = dict(zip(SETTING, key))
        row['Instances'] = len(group)
        proven = group[group['All_Proven']]
        row['Instances_Proven'] = len(proven)
        for col in [c for c in inst.columns if c.startswith('Z_')]:
            row[f'Mean_{col}'] = proven[col].mean()
            row[f'Negative_{col}'] = int((proven[col] <= 0).sum())
        for col in ['VoFD', 'VoFD_pct', 'VoD', 'VoD_pct', 'Loss_AllFast',
                    'Opt_minus_Fastest', 'Opt_minus_heuristic2', 'Opt_minus_heuristic3',
                    'Share_Mode0', 'Share_Mode1', 'Share_Mode2']:
            if col in proven.columns:
                row[f'Mean_{col}'] = proven[col].mean()
        # Interval averages over all instances, proven or not
        for col in ['VoD_Low', 'VoD_High']:
            if col in group.columns:
                row[f'MeanAll_{col}'] = group[col].mean()
        if 'Order_Error' in group.columns:
            row['Order_Errors'] = int(group['Order_Error'].fillna(False).sum())
        if 'VoD' in proven.columns:
            row['VoD_Positive'] = int((proven['VoD'] > 0).sum())
        if 'Best_Uniform' in proven.columns:
            for policy in ('fm0', 'fm1', 'fm2'):
                row[f'Best_{policy}'] = int((proven['Best_Uniform'] == policy).sum())
        for col in [c for c in inst.columns if c.startswith('Time_')]:
            row[f'Mean_{col}'] = group[col].mean()
            row[f'Max_{col}'] = group[col].max()
        rows.append(row)
    return pd.DataFrame(rows)


def main():
    parser = argparse.ArgumentParser(description='Value measures of one experiment group')
    parser.add_argument('directory')
    parser.add_argument('--fm-from', dest='extra', action='append', default=[],
                        help='Additional directory with runs to pair (may be repeated)')
    args = parser.parse_args()

    df = load([args.directory] + args.extra)
    inst = instance_table(df)
    summary = setting_table(inst)

    inst.to_csv(os.path.join(args.directory, 'summary_instances.csv'), index=False)
    summary.to_csv(os.path.join(args.directory, 'summary.csv'), index=False)

    unproven = inst[~inst['All_Proven']]
    print(f"Runs: {len(df)}   instance-setting pairs: {len(inst)}   not proven: {len(unproven)}")
    with pd.option_context('display.width', 250, 'display.max_columns', 60,
                           'display.float_format', '{:,.2f}'.format):
        varying = [c for c in SETTING if summary[c].nunique(dropna=False) > 1]
        cols = varying + [c for c in summary.columns if c not in SETTING]
        print(summary[cols].to_string(index=False))
    print(f"\nSaved: {os.path.join(args.directory, 'summary.csv')}")


if __name__ == "__main__":
    main()
