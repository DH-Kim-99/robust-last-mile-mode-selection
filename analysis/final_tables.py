"""
final_tables.py  -  Final run table, instance table and paper tables

Collects the 4,200 runs of the five experiment groups (exp_base, exp_cost,
exp_gamma, exp_scale, exp_lowprem) from result, applies the
two audited corrections, and computes the instance-level value measures and
the tables of the paper.

Corrections (from result/audit):
  rerun      3 runs whose master problem returned a wrong "optimal" value on
             the Windows machine. The whole row is replaced by the rerun on
             the Mac (audit/rerun/<run>.csv).
  lb_recalc  13 runs whose last subproblem stopped at its time limit. The
             worst case of the stored design was solved again
             (audit/E_lb_recalc.csv, Status ok); LB = max(LB, that value).

Definitions (TOL = 0.002):
  Gap_pct  = 100 (UB - LB) / |UB|          Proven = (UB - LB) <= TOL |UB|
  Instance = (Group, Instance, Seed, DI_Scenario, Gamma, TC_Scale, TC_Ref)
  Fm_Best_LB = max_m LB_fm, Best_Uniform = argmax (ties: fm0 < fm1 < fm2)
  Fm_Best_UB = max_m max(UB_fm, LB_fm)
  Opt_LB = max(LB_optimal, Fm_Best_LB)     (a uniform design is feasible for
                                            the optimal policy)
  Opt_UB = max(UB_optimal, Opt_LB)
  VoD = Opt_LB - Fm_Best_LB, VoD_Low = max(0, Opt_LB - Fm_Best_UB),
  VoD_High = Opt_UB - Fm_Best_LB; percentages relative to Fm_Best_LB
  Gain_fmX = Opt_LB - LB_fmX; percentage relative to LB_fmX

Usage:
  python -B final_tables.py

Output: result/final_tables/ (runs_final.csv, instances_final.csv,
T1..T9 CSV files, V1..V4 check files, final_tables.md). Running the script
again gives the same files.
"""

import os
import ast
import glob
import math

import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
BASE = os.path.abspath(os.path.join(HERE, '..'))
RESULT = os.path.join(BASE, 'result')
AUDIT = os.path.join(RESULT, 'audit')
OUT = os.path.join(BASE, 'result', 'final_tables')

GROUPS = ['exp_base', 'exp_cost', 'exp_gamma', 'exp_scale', 'exp_lowprem']
POLICIES = ['optimal', 'fm0', 'fm1', 'fm2']
UNIFORM = ['fm0', 'fm1', 'fm2']
DI_ORDER = ['HD', 'MD', 'Mixed', 'LD']
STAGES = ['base', 's2', 's2b', 's3']
TOL = 0.002
KEY = ['Group', 'Instance', 'Seed', 'DI_Scenario', 'Gamma', 'TC_Scale', 'TC_Ref']

RUN_COLUMNS = ['Group', 'Run', 'Instance', 'Seed', 'DI_Scenario', 'Gamma', 'TC_Scale', 'TC_Ref',
               'Policy', 'K', 'I', 'J', 'R', 'LB_raw', 'UB_raw', 'LB', 'UB', 'Gap_pct',
               'Proven_raw', 'Proven', 'Correction', 'Stop_Reason', 'Iterations', 'Num_Scenarios',
               'Total_Time', 'MP_Time', 'SP_Time', 'LB_Iter1', 'Num_DCs_Opened', 'Opened_DCs',
               'Num_Plants_Opened', 'Opened_Plants', 'Share_Mode0', 'Share_Mode1', 'Share_Mode2']
# Kept internally for table T5 only
EXTRA_COLUMNS = ['MP_BinVars', 'MP_Constrs_First']


# ----------------------------------------------------------------------------
# Loading and corrections
# ----------------------------------------------------------------------------

def run_files(folder):
    """Result CSV files of single runs in a folder (no iteration files, no AppleDouble files)."""
    paths = []
    for path in sorted(glob.glob(os.path.join(folder, '*.csv'))):
        name = os.path.basename(path)
        if name.startswith('._') or name.endswith('.iter.csv') or name.endswith('.eval.csv'):
            continue
        if not any(name.startswith(p + '_') for p in POLICIES):
            continue
        paths.append(path)
    return paths


def read_run(path):
    frame = pd.read_csv(path)
    if len(frame) != 1:
        raise RuntimeError(f"{path}: expected one row, found {len(frame)}")
    frame['Run'] = os.path.basename(path)[:-len('.csv')]
    return frame


def as_bool(series):
    return series.astype(str).str.strip().str.lower().eq('true')


def load_runs():
    frames = []
    for group in GROUPS:
        for path in run_files(os.path.join(RESULT, group)):
            frame = read_run(path)
            frame['Group'] = group
            frames.append(frame)
    runs = pd.concat(frames, ignore_index=True)
    runs['LB_raw'] = runs['LB']
    runs['UB_raw'] = runs['UB']
    # Proven_raw is the flag the run wrote itself
    runs['Proven_raw'] = as_bool(runs['Proven'])
    runs['Correction'] = 'none'
    return runs


def apply_reruns(runs):
    paths = run_files(os.path.join(AUDIT, 'rerun'))
    for path in paths:
        new = read_run(path).iloc[0]
        match = runs.index[runs['Run'] == new['Run']]
        if len(match) != 1:
            raise RuntimeError(f"Rerun {new['Run']}: {len(match)} matching runs")
        i = match[0]
        for col in runs.columns:
            if col in new.index and col not in ('Group', 'Run'):
                runs.at[i, col] = new[col]
        runs.at[i, 'Correction'] = 'rerun'
    return len(paths)


def apply_lb_recalc(runs):
    table = pd.read_csv(os.path.join(AUDIT, 'E_lb_recalc.csv'))
    table = table[table['Status'] == 'ok']
    for row in table.itertuples():
        match = runs.index[(runs['Group'] == row.Bundle) & (runs['Run'] == row.Run)]
        if len(match) != 1:
            raise RuntimeError(f"lb_recalc {row.Bundle}/{row.Run}: {len(match)} matching runs")
        i = match[0]
        if runs.at[i, 'Correction'] != 'none':
            raise RuntimeError(f"{row.Run} is corrected twice")
        if abs(runs.at[i, 'LB_raw'] - row.LB_orig) > 1e-6 * abs(row.LB_orig):
            raise RuntimeError(f"{row.Run}: LB in E_lb_recalc.csv differs from the result file")
        runs.at[i, 'LB'] = max(runs.at[i, 'LB'], row.Worst_Profit_Eval_Gamma)
        runs.at[i, 'Correction'] = 'lb_recalc'
    return len(table)


def finish_runs(runs):
    runs['Gap_pct'] = 100 * (runs['UB'] - runs['LB']) / runs['UB'].abs()
    runs['Proven'] = (runs['UB'] - runs['LB']) <= TOL * runs['UB'].abs()
    runs['Gap_raw_pct'] = 100 * (runs['UB_raw'] - runs['LB_raw']) / runs['UB_raw'].abs()
    runs['Policy'] = pd.Categorical(runs['Policy'], POLICIES, ordered=True)
    runs = runs.sort_values(['Group', 'Instance', 'Seed', 'DI_Scenario', 'Gamma', 'TC_Scale',
                             'TC_Ref', 'Policy']).reset_index(drop=True)
    runs['Policy'] = runs['Policy'].astype(str)
    return runs


# ----------------------------------------------------------------------------
# Instance table
# ----------------------------------------------------------------------------

def canonical(text):
    """Comparable form of an Opened_DCs list or an Opened_Plants dict."""
    value = ast.literal_eval(str(text))
    if isinstance(value, dict):
        return tuple(sorted((k, tuple(sorted(v))) for k, v in value.items()))
    return tuple(sorted(value))


def instance_table(runs):
    rows = []
    for key, group in runs.groupby(KEY, sort=True):
        by_policy = {r.Policy: r for r in group.itertuples()}
        if len(by_policy) != len(group):
            raise RuntimeError(f"Duplicate policy in instance {key}")
        expected = ['optimal'] if key[0] == 'exp_scale' else POLICIES
        if sorted(by_policy) != sorted(expected):
            raise RuntimeError(f"Instance {key} has policies {sorted(by_policy)}")
        row = dict(zip(KEY, key))
        for p in POLICIES:
            r = by_policy.get(p)
            have = r is not None
            row[f'LB_{p}'] = r.LB if have else math.nan
            row[f'UB_{p}'] = r.UB if have else math.nan
            row[f'Proven_{p}'] = bool(r.Proven) if have else None
            row[f'Total_Time_{p}'] = r.Total_Time if have else math.nan
            row[f'Num_DCs_Opened_{p}'] = r.Num_DCs_Opened if have else math.nan
            row[f'Opened_DCs_{p}'] = r.Opened_DCs if have else None
            row[f'Opened_Plants_{p}'] = r.Opened_Plants if have else None
        opt = by_policy['optimal']
        row['All_Proven'] = all(bool(r.Proven) for r in by_policy.values())
        row['Corrections'] = ','.join(sorted(r.Correction for r in by_policy.values() if r.Correction != 'none'))
        for m in range(3):
            row[f'Share_Mode{m}'] = getattr(opt, f'Share_Mode{m}')
        if key[0] == 'exp_scale':
            row['Opt_LB'] = opt.LB
            row['Opt_UB'] = max(opt.UB, opt.LB)
            row['Floor_Applied'] = False
            rows.append(row)
            continue
        # max() keeps the first of equal values, so ties go to fm0 < fm1 < fm2
        best = max(UNIFORM, key=lambda p: by_policy[p].LB)
        fm_best_lb = by_policy[best].LB
        # A feasible value bounds the optimum from below, so a UB below its own LB is round-off
        fm_best_ub = max(max(by_policy[p].UB, by_policy[p].LB) for p in UNIFORM)
        opt_lb = max(opt.LB, fm_best_lb)
        opt_ub = max(opt.UB, opt_lb)
        row.update({
            'Best_Uniform': best, 'Fm_Best_LB': fm_best_lb, 'Fm_Best_UB': fm_best_ub,
            'Opt_LB': opt_lb, 'Opt_UB': opt_ub,
            'Floor_Applied': opt.LB < fm_best_lb,
            'Floor_Amount': max(0.0, fm_best_lb - opt.LB),
            'UB_Below_Fm_Best_LB': opt.UB < fm_best_lb,
            'UB_Lift': opt_ub - opt.UB,
        })
        row['Floor_Amount_pct'] = 100 * row['Floor_Amount'] / fm_best_lb
        row['VoD'] = opt_lb - fm_best_lb
        row['VoD_pct'] = 100 * row['VoD'] / fm_best_lb
        row['VoD_Low'] = max(0.0, opt_lb - fm_best_ub)
        row['VoD_Low_pct'] = 100 * row['VoD_Low'] / fm_best_lb
        row['VoD_High'] = opt_ub - fm_best_lb
        row['VoD_High_pct'] = 100 * row['VoD_High'] / fm_best_lb
        row['Positive_Certain'] = row['VoD_Low'] > 0
        row['Positive_Point'] = row['VoD_pct'] > 0.2
        for p in UNIFORM:
            row[f'Gain_{p}'] = opt_lb - by_policy[p].LB
            row[f'Gain_{p}_pct'] = 100 * row[f'Gain_{p}'] / by_policy[p].LB
        rows.append(row)
    return pd.DataFrame(rows)


# ----------------------------------------------------------------------------
# Tables
# ----------------------------------------------------------------------------

def value_block(inst):
    """Columns of T1 (also used by T2, T3, T4) for one set of instances."""
    ap = inst[inst['All_Proven']]
    row = {'N': len(inst), 'All_Proven': int(inst['All_Proven'].sum()),
           'Mean_Opt_LB': inst['Opt_LB'].mean()}
    for p in UNIFORM:
        row[f'Mean_LB_{p}'] = inst[f'LB_{p}'].mean()
    row.update({'Mean_VoD': inst['VoD'].mean(), 'Mean_VoD_pct': inst['VoD_pct'].mean(),
                'Median_VoD_pct': inst['VoD_pct'].median(), 'Max_VoD_pct': inst['VoD_pct'].max(),
                'AP_Mean_VoD': ap['VoD'].mean(), 'AP_Mean_VoD_pct': ap['VoD_pct'].mean(),
                'AP_Median_VoD_pct': ap['VoD_pct'].median(), 'AP_Max_VoD_pct': ap['VoD_pct'].max(),
                'Mean_VoD_Low_pct': inst['VoD_Low_pct'].mean(), 'Mean_VoD_High_pct': inst['VoD_High_pct'].mean(),
                'Positive_Certain': int(inst['Positive_Certain'].sum()),
                'Positive_Point': int(inst['Positive_Point'].sum())})
    for p in UNIFORM:
        row[f'Best_{p}'] = int((inst['Best_Uniform'] == p).sum())
    for m in range(3):
        row[f'Mean_Share_Mode{m}'] = inst[f'Share_Mode{m}'].mean()
    for p in UNIFORM:
        row[f'Mean_Gain_{p}_pct'] = inst[f'Gain_{p}_pct'].mean()
    row['Floor_Applied'] = int(inst['Floor_Applied'].sum())
    row['Max_Floor_Amount'] = inst['Floor_Amount'].max()
    row['Max_Floor_Amount_pct'] = inst['Floor_Amount_pct'].max()
    return row


def grouped_values(inst, by, orders):
    rows = []
    levels = [orders[c] for c in by]

    def product(i):
        if i == len(levels):
            yield ()
            return
        for v in levels[i]:
            for rest in product(i + 1):
                yield (v,) + rest
    for combo in product(0):
        mask = pd.Series(True, index=inst.index)
        for c, v in zip(by, combo):
            mask &= inst[c] == v
        if not mask.any():
            continue
        rows.append({**dict(zip(by, combo)), **value_block(inst[mask])})
    return pd.DataFrame(rows)


def table_t5(runs):
    rows = []
    s = runs[runs['Group'] == 'exp_scale']
    for stage in STAGES:
        x = s[s['Instance'] == stage]
        row = {'Stage': stage}
        for c in ['K', 'I', 'J', 'R', 'Gamma']:
            values = sorted(x[c].unique())
            if len(values) != 1:
                raise RuntimeError(f"exp_scale {stage}: several values of {c}")
            row[c] = values[0]
        mp, sp = x['MP_Time'].sum(), x['SP_Time'].sum()
        row.update({
            'N': len(x), 'Proven': int(x['Proven'].sum()),
            'Gap_mean': x['Gap_pct'].mean(), 'Gap_median': x['Gap_pct'].median(), 'Gap_max': x['Gap_pct'].max(),
            'Gap_le_0.5': int((x['Gap_pct'] <= 0.5).sum()), 'Gap_le_1.0': int((x['Gap_pct'] <= 1.0).sum()),
            'Time_mean': x['Total_Time'].mean(), 'Time_median': x['Total_Time'].median(),
            'Time_max': x['Total_Time'].max(),
            'Iter_mean': x['Iterations'].mean(), 'Iter_max': int(x['Iterations'].max()),
            'Scenarios_mean': x['Num_Scenarios'].mean(), 'MP_Share': mp / (mp + sp),
            'MP_BinVars_mean': x['MP_BinVars'].mean(), 'MP_Constrs_First_mean': x['MP_Constrs_First'].mean(),
            'Proven_raw': int(x['Proven_raw'].sum()), 'Gap_raw_max': x['Gap_raw_pct'].max(),
        })
        rows.append(row)
    return pd.DataFrame(rows)


def solve_stats(x):
    timed = x[x['Correction'] != 'rerun']
    unproven = x[~x['Proven']]
    return {'Runs': len(x), 'Proven': int(x['Proven'].sum()), 'Time_N': len(timed),
            'Time_median': timed['Total_Time'].median(), 'Time_mean': timed['Total_Time'].mean(),
            'Time_max': timed['Total_Time'].max(),
            'Iter_mean': x['Iterations'].mean(), 'Iter_max': int(x['Iterations'].max()),
            'Iter_eq_1': int((x['Iterations'] == 1).sum()),
            'Unproven_Gap_median': unproven['Gap_pct'].median() if len(unproven) else math.nan,
            'Unproven_Gap_max': unproven['Gap_pct'].max() if len(unproven) else math.nan}


def table_t6(runs):
    rows = []
    for g in GROUPS:
        for p in POLICIES:
            x = runs[(runs['Group'] == g) & (runs['Policy'] == p)]
            if len(x):
                rows.append({'Group': g, 'DI_Scenario': 'all', 'Policy': p, **solve_stats(x)})
    for di in DI_ORDER:
        for p in POLICIES:
            x = runs[(runs['Group'] == 'exp_base') & (runs['DI_Scenario'] == di) & (runs['Policy'] == p)]
            rows.append({'Group': 'exp_base', 'DI_Scenario': di, 'Policy': p, **solve_stats(x)})
    return pd.DataFrame(rows)


def load_evaluation(group):
    e = pd.read_csv(os.path.join(RESULT, group, 'evaluation.csv'))
    e['Run'] = e['File'].str[:-len('.sol.pkl')]
    e['Group'] = group
    return e


def direction_block(x):
    row = {'Rows': len(x), 'Sort_Rule_Match_share': as_bool(x['Sort_Rule_Match']).mean()}
    for d in ['decrease', 'increase', 'mixed', 'none']:
        row[f'Dir_{d}'] = int((x['Worst_Direction'] == d).sum())
    return row


def table_t7(evals):
    rows = []
    e = evals['exp_base']
    for di in DI_ORDER:
        for p in POLICIES:
            x = e[(e['DI_Scenario'] == di) & (e['Policy'] == p)]
            rows.append({'Group': 'exp_base', 'DI_Scenario': di, 'Policy': p, **direction_block(x)})
    for g in GROUPS[1:]:
        for p in POLICIES:
            x = evals[g][evals[g]['Policy'] == p]
            if len(x):
                rows.append({'Group': g, 'DI_Scenario': 'all', 'Policy': p, **direction_block(x)})
    return pd.DataFrame(rows)


T8_COLUMNS = ['Nominal_Profit', 'Worst_Profit', 'Nominal_revenue', 'Nominal_production', 'Nominal_inbound',
              'Nominal_handling', 'Nominal_lastmile', 'Nominal_shortage_penalty', 'DC_Fixed_Cost',
              'Plant_Fixed_Cost', 'Worst_revenue', 'Worst_production', 'Worst_inbound', 'Worst_handling',
              'Worst_lastmile', 'Worst_shortage_penalty', 'Nominal_Fill', 'Worst_Fill', 'Nominal_DC_Use',
              'Nominal_Lastmile_Share']


def table_t8(evals):
    e = evals['exp_base']
    rows = []
    for di in DI_ORDER:
        for p in POLICIES:
            x = e[(e['DI_Scenario'] == di) & (e['Policy'] == p)]
            rows.append({'DI_Scenario': di, 'Policy': p, 'Rows': len(x), **{c: x[c].mean() for c in T8_COLUMNS}})
    return pd.DataFrame(rows)


def table_t9(runs, inst):
    b = runs[runs['Group'] == 'exp_base']
    counts = sorted(b['Num_DCs_Opened'].unique())
    rows = []
    for di in DI_ORDER:
        for p in POLICIES:
            x = b[(b['DI_Scenario'] == di) & (b['Policy'] == p)]
            row = {'DI_Scenario': di, 'Policy': p, 'Runs': len(x), 'Mean_DCs': x['Num_DCs_Opened'].mean()}
            for c in counts:
                row[f'DCs_{int(c)}'] = int((x['Num_DCs_Opened'] == c).sum())
            row['Mean_Plants'] = x['Num_Plants_Opened'].mean()
            rows.append(row)
    a = pd.DataFrame(rows)
    rows = []
    ib = inst[inst['Group'] == 'exp_base']
    for di in DI_ORDER:
        x = ib[ib['DI_Scenario'] == di]
        dc_diff = plant_diff = all_same = 0
        for r in x.to_dict('records'):
            best = r['Best_Uniform']
            dc_diff += canonical(r['Opened_DCs_optimal']) != canonical(r[f'Opened_DCs_{best}'])
            plant_diff += canonical(r['Opened_Plants_optimal']) != canonical(r[f'Opened_Plants_{best}'])
            all_same += len({canonical(r[f'Opened_DCs_{p}']) for p in POLICIES}) == 1
        rows.append({'DI_Scenario': di, 'Instances': len(x), 'Opt_DCs_differ_from_Best_Uniform': dc_diff,
                     'Opt_Plants_differ_from_Best_Uniform': plant_diff, 'All_four_same_DCs': all_same})
    return a, pd.DataFrame(rows)


# ----------------------------------------------------------------------------
# Checks
# ----------------------------------------------------------------------------

def check_v1(runs, inst):
    rows = [{'Item': 'runs', 'Value': len(runs)}]
    for c in ['rerun', 'lb_recalc', 'none']:
        rows.append({'Item': f'Correction {c}', 'Value': int((runs['Correction'] == c).sum())})
    for g in GROUPS:
        rows.append({'Item': f'instances {g}', 'Value': int((inst['Group'] == g).sum())})
    rows.append({'Item': 'runs where Proven_raw differs from the TOL rule on raw values',
                 'Value': int((runs['Proven_raw'] != ((runs['UB_raw'] - runs['LB_raw'])
                                                     <= TOL * runs['UB_raw'].abs())).sum())})
    return pd.DataFrame(rows)


def summary_instances(group):
    s = pd.read_csv(os.path.join(RESULT, group, 'summary_instances.csv'))
    s['Group'] = group
    return s


def check_v2(inst, t1, t2, t3):
    """Proven-only mean VoD_pct here vs Mean_VoD_pct of summary.csv (threshold 100, no floor)."""
    def summary(group):
        s = pd.read_csv(os.path.join(RESULT, group, 'summary.csv'))
        s['Group'] = group
        return s
    sums = {g: summary(g) for g in ['exp_base', 'exp_cost', 'exp_gamma']}
    sinst = pd.concat([summary_instances(g) for g in ['exp_base', 'exp_cost', 'exp_gamma']], ignore_index=True)
    keys = ['Group', 'Instance', 'Seed', 'DI_Scenario', 'Gamma', 'TC_Scale', 'TC_Ref']
    compared = inst[inst['Group'].isin(['exp_base', 'exp_cost', 'exp_gamma'])]
    both = compared.merge(sinst[keys + ['All_Proven', 'VoD', 'VoD_pct']], on=keys, how='left',
                      suffixes=('', '_summary'))
    if both['VoD_pct_summary'].isna().any():
        raise RuntimeError("Some instances have no row in summary_instances.csv")

    def reasons(cell):
        out = []
        member = cell['All_Proven'] != cell['All_Proven_summary'].astype(bool)
        for r in cell[member].to_dict('records'):
            out.append(f"membership({'here' if r['All_Proven'] else 'summary'} only, "
                       f"corr={r['Corrections'] or 'none'})")
        same = cell[~member & cell['All_Proven']]
        d = same['VoD_pct'] - same['VoD_pct_summary']
        for r, dv in zip(same.to_dict('records'), d):
            if abs(dv) <= 1e-9:
                continue
            if r['Floor_Applied']:
                why = 'floor'
            elif r['VoD_summary'] == 0 and 0 < r['VoD'] <= 100:
                why = 'threshold100'
            elif r['Corrections']:
                why = f"correction({r['Corrections']})"
            else:
                why = 'other'
            out.append(f"{why}({dv:+.4f}pp)")
        return '; '.join(out)

    rows = []
    specs = [('T1', t1, 'exp_base', ['DI_Scenario']),
             ('T2', t2, None, ['TC_Scale', 'DI_Scenario']),
             ('T3', t3, 'exp_gamma', ['Gamma', 'DI_Scenario'])]
    for name, table, group, by in specs:
        for r in table.to_dict('records'):
            g = group or ('exp_base' if r['TC_Scale'] == 1.0 else 'exp_cost')
            s = sums[g]
            mask = pd.Series(True, index=s.index)
            for c in by:
                mask &= s[c] == r[c]
            if mask.sum() != 1:
                raise RuntimeError(f"{name}: {mask.sum()} summary rows for {r}")
            srow = s[mask].iloc[0]
            cell = both[(both['Group'] == g)]
            for c in by:
                cell = cell[cell[c] == r[c]]
            diff = r['AP_Mean_VoD_pct'] - srow['Mean_VoD_pct']
            rows.append({'Table': name, **{c: r[c] for c in by}, 'Group': g,
                         'AP_N_here': r['All_Proven'], 'AP_N_summary': int(srow['Instances_Proven']),
                         'AP_Mean_VoD_pct_here': r['AP_Mean_VoD_pct'], 'Mean_VoD_pct_summary': srow['Mean_VoD_pct'],
                         'Diff_pp': diff, 'Over_0.01pp': abs(diff) > 0.01,
                         'Reasons': reasons(cell) if abs(diff) > 0.01 else ''})
    return pd.DataFrame(rows)


def check_v3(inst):
    x = inst[inst['Floor_Applied']].copy()
    x['Over_0.25pct'] = x['Floor_Amount_pct'] > 0.25
    x = x.sort_values(['Over_0.25pct', 'Floor_Amount_pct'], ascending=[False, False])
    return x[KEY + ['LB_optimal', 'Fm_Best_LB', 'Best_Uniform', 'Floor_Amount', 'Floor_Amount_pct',
                    'Proven_optimal', 'Corrections', 'Over_0.25pct']]


def check_v4(inst):
    x = inst[inst['UB_Below_Fm_Best_LB'].fillna(False).astype(bool)].copy()
    x['Shortfall'] = x['Fm_Best_LB'] - x['UB_optimal']
    x['Shortfall_pct'] = 100 * x['Shortfall'] / x['Fm_Best_LB']
    return x.sort_values('Shortfall', ascending=False)[
        KEY + ['UB_optimal', 'LB_optimal', 'Fm_Best_LB', 'Best_Uniform', 'Opt_UB', 'Shortfall', 'Shortfall_pct',
               'Proven_optimal', 'Corrections']]


# ----------------------------------------------------------------------------
# Markdown
# ----------------------------------------------------------------------------

def fmt(value, money):
    if value is None or (isinstance(value, float) and math.isnan(value)):
        return ''
    if isinstance(value, bool):
        return 'yes' if value else 'no'
    if isinstance(value, int):
        return f'{value:,}' if money else str(value)
    if isinstance(value, float):
        if money:
            return f'{value:,.0f}'
        return f'{value:.2f}'
    return str(value)


def md_table(df, money=()):
    cols = list(df.columns)
    lines = ['| ' + ' | '.join(cols) + ' |', '|' + '|'.join('---' for _ in cols) + '|']
    for rec in df.to_dict('records'):
        cells = []
        for c in cols:
            v = rec[c]
            if hasattr(v, 'item'):
                v = v.item()
            cells.append(fmt(v, c in money))
        lines.append('| ' + ' | '.join(cells) + ' |')
    return '\n'.join(lines)


VALUE_MONEY = {'Mean_Opt_LB', 'Mean_LB_fm0', 'Mean_LB_fm1', 'Mean_LB_fm2', 'Mean_VoD', 'AP_Mean_VoD',
               'Max_Floor_Amount'}


def main():
    os.makedirs(OUT, exist_ok=True)
    print('[1/5] loading runs', flush=True)
    runs = load_runs()
    n_rerun = apply_reruns(runs)
    n_recalc = apply_lb_recalc(runs)
    runs = finish_runs(runs)
    print(f'      {len(runs)} runs, rerun {n_rerun}, lb_recalc {n_recalc}', flush=True)

    print('[2/5] instance table', flush=True)
    inst = instance_table(runs)
    runs[RUN_COLUMNS].to_csv(os.path.join(OUT, 'runs_final.csv'), index=False)
    inst.to_csv(os.path.join(OUT, 'instances_final.csv'), index=False)

    print('[3/5] value tables T1-T4', flush=True)
    vi = inst[inst['Group'] != 'exp_scale']
    t1 = grouped_values(vi[vi['Group'] == 'exp_base'], ['DI_Scenario'], {'DI_Scenario': DI_ORDER})
    cost = vi[vi['Group'].isin(['exp_base', 'exp_cost']) & (vi['TC_Ref'] == '2.83-5.66-11.3')]
    t2 = grouped_values(cost, ['TC_Scale', 'DI_Scenario'],
                        {'TC_Scale': [0.5, 1.0, 1.5, 2.0], 'DI_Scenario': DI_ORDER})
    t3 = grouped_values(vi[vi['Group'] == 'exp_gamma'], ['Gamma', 'DI_Scenario'],
                        {'Gamma': [15, 30, 45, 60, 75], 'DI_Scenario': DI_ORDER})
    low = vi[(vi['Group'] == 'exp_lowprem') | ((vi['Group'] == 'exp_base') & vi['Seed'].between(1, 10))]
    low = low.assign(Setting=low['Group'].map({'exp_base': 'exp_base (seed 1-10)', 'exp_lowprem': 'exp_lowprem'}))
    t4 = grouped_values(low, ['DI_Scenario', 'Setting'],
                        {'DI_Scenario': DI_ORDER, 'Setting': ['exp_base (seed 1-10)', 'exp_lowprem']})

    print('[4/5] tables T5-T9', flush=True)
    t5 = table_t5(runs)
    t6 = table_t6(runs)
    evals = {g: load_evaluation(g) for g in GROUPS}
    corrected = runs[runs['Correction'] == 'rerun'][['Group', 'Run']]
    eval_note = {g: int((corrected['Group'] == g).sum()) for g in GROUPS}
    t7 = table_t7(evals)
    t8 = table_t8(evals)
    t9a, t9b = table_t9(runs, inst)

    print('[5/5] checks and markdown', flush=True)
    v1 = check_v1(runs, inst)
    v2 = check_v2(inst, t1, t2, t3)
    v3 = check_v3(inst)
    v4 = check_v4(inst)
    tables = [('T1', t1), ('T2', t2), ('T3', t3), ('T4', t4), ('T5', t5), ('T6', t6), ('T7', t7), ('T8', t8),
              ('T9a', t9a), ('T9b', t9b), ('V1', v1), ('V2', v2), ('V3', v3), ('V4', v4)]
    for name, df in tables:
        df.to_csv(os.path.join(OUT, f'{name}.csv'), index=False)

    n_rerun_time = int((runs['Correction'] == 'rerun').sum())
    note_eval = ', '.join(f'{g} {n}' for g, n in eval_note.items() if n)
    rerun_runs = runs[runs['Correction'] == 'rerun']
    recalc_runs = runs[runs['Correction'] == 'lb_recalc']
    md = ['# Final tables', '',
          '## Definitions and data', '',
          '**Data.** One result file per run is read from `result/<group>/` '
          f'(`optimal_*`, `fm0_*`, `fm1_*`, `fm2_*`; iteration files skipped) for the groups {", ".join(GROUPS)}: '
          f'{len(runs):,} runs. The group exp_det is not used. T7 and T8 read `<group>/evaluation.csv`.', '',
          f'**Corrections.** Rerun ({len(rerun_runs)} runs): '
          + ', '.join(f'{g}/{r}' for g, r in zip(rerun_runs['Group'], rerun_runs['Run'])) + '. '
          'In each, one master solve returned as "optimal" a value below the master value of a later '
          'iteration (which has more scenarios and cannot be higher), so the recorded UB was wrong. '
          'The runs were solved again on another computer and replace the original rows. '
          'Evidence: `result/audit/rerun/`, `audit/C1_violations.csv`, '
          '`audit/C6_rerun_summary.csv`.', '',
          f'LB recalculation ({len(recalc_runs)} runs; exp_gamma '
          f'{int((recalc_runs["Group"] == "exp_gamma").sum())}, exp_scale '
          f'{int((recalc_runs["Group"] == "exp_scale").sum())}): runs whose last subproblem stopped at its time '
          'limit, so the recorded LB came from the solver bound. The worst-case profit of the stored design was '
          'computed again; LB = max(LB, that value). The other 17 such runs reached the time limit of the '
          'recalculation and keep their LB. Evidence: `result/audit/E_lb_recalc.csv` (Status ok), '
          '`audit/lb_recalc/`.', '',
          f'**Definitions.** TOL = {TOL}. Gap_pct = 100 (UB - LB) / |UB|. A run is Proven if '
          'UB - LB <= TOL |UB|. An instance is one (group, instance set, seed, DI scenario, Gamma, TC_Scale, '
          'TC_Ref) with the four policies optimal, fm0, fm1, fm2 (exp_scale: optimal only).',
          '- Best_Uniform: the uniform policy with the largest LB (ties: fm0, then fm1, then fm2); '
          'Fm_Best_LB is its LB, Fm_Best_UB = max over the uniform policies of max(UB, LB).',
          '- Opt_LB = max(LB_optimal, Fm_Best_LB): every uniform design is feasible for the optimal policy, '
          'so the optimal value cannot be below Fm_Best_LB. Opt_UB = max(UB_optimal, Opt_LB). '
          'Floor_Applied marks the instances where LB_optimal < Fm_Best_LB.',
          '- VoD = Opt_LB - Fm_Best_LB; VoD_Low = max(0, Opt_LB - Fm_Best_UB); VoD_High = Opt_UB - Fm_Best_LB. '
          'The interval [VoD_Low, VoD_High] holds whether or not the runs are proven. Percentages are relative '
          'to Fm_Best_LB; Gain_fmX_pct = 100 (Opt_LB - LB_fmX) / LB_fmX.',
          '- Positive_Certain: VoD_Low > 0. Positive_Point: VoD_pct > 0.2. All_Proven: all policies of the '
          'instance are Proven. Columns starting with AP_ use All_Proven instances only.', '',
          'Two decimals; money values as integers.', '']
    captions = {
        'T1': 'T1 Base experiment (exp_base), by DI',
        'T2': 'T2 Delivery cost level (TC_Scale 1.0 = exp_base, others = exp_cost)',
        'T3': 'T3 Budget Gamma (exp_gamma, instance s2b)',
        'T4': 'T4 Low premium of the faster options: exp_lowprem vs exp_base, seeds 1-10',
        'T5': 'T5 Scale (exp_scale, optimal policy, time limit 3600 s)',
        'T6': 'T6 Solution statistics',
        'T7': 'T7 Worst-case scenario (evaluation.csv)',
        'T8': 'T8 Cost composition (exp_base evaluation.csv, means)',
        'T9a': 'T9a Facilities (exp_base), by DI and policy',
        'T9b': 'T9b Facilities (exp_base): optimal vs best uniform policy, by DI',
        'V1': 'V1 Counts', 'V2': 'V2 All_Proven mean VoD_pct vs summary.csv',
        'V3': 'V3 Instances with Floor_Applied', 'V4': 'V4 Instances with UB_optimal < Fm_Best_LB',
    }
    notes = {
        'T5': 'Gap_pct, Proven and Time use corrected values; Proven_raw and Gap_raw_max use the values of the '
              'original result files. Times of runs that were not proven are the recorded times.',
        'T6': f'Time statistics leave out the {n_rerun_time} runs with Correction = rerun (they were solved on '
              'another machine); counts, iterations and gaps include them (rerun values).',
        'T7': f'Rows of evaluation.csv are the original ones; the runs replaced by a rerun keep their original '
              f'evaluation row ({note_eval}).',
        'T8': 'exp_base has no corrected run.',
        'T9b': 'Opened_Plants compared as sets per product.',
    }
    money = {'T1': VALUE_MONEY, 'T2': VALUE_MONEY, 'T3': VALUE_MONEY, 'T4': VALUE_MONEY,
             'T8': set(T8_COLUMNS) - {'Nominal_Fill', 'Worst_Fill', 'Nominal_DC_Use', 'Nominal_Lastmile_Share'},
             'V3': {'LB_optimal', 'Fm_Best_LB', 'Floor_Amount'},
             'V4': {'UB_optimal', 'LB_optimal', 'Fm_Best_LB', 'Opt_UB', 'Shortfall'}}
    value_scope = ('Means, medians, maxima and counts over all {n} instances of a row; AP_ columns over the '
                   'All_Proven instances of the row only.')
    scope = {
        'T1': value_scope.format(n=50), 'T2': value_scope.format(n=50), 'T3': value_scope.format(n=10),
        'T4': value_scope.format(n=10),
        'T5': 'All 10 runs of a stage, proven or not.',
        'T6': 'All runs of a row; Unproven_Gap columns over the runs that are not Proven only.',
        'T7': 'All evaluation rows of a row (all runs, proven or not).',
        'T8': 'Means over all evaluation rows of a row (50 runs, proven or not).',
        'T9a': 'All 50 runs of a row.', 'T9b': 'All 50 instances of a DI scenario.',
        'V1': 'Checks.', 'V2': 'All_Proven instances; summary.csv uses the run flags, a threshold of 100 and no floor.',
        'V3': 'All instances with Floor_Applied.', 'V4': 'All instances with UB_optimal < Fm_Best_LB.',
    }
    for name, df in tables:
        md += [f'## {captions[name]}', '', f'Scope: {scope[name]}', '', md_table(df, money.get(name, set())), '']
        if name in notes:
            md += [f'Note: {notes[name]}', '']
    with open(os.path.join(OUT, 'final_tables.md'), 'w', encoding='utf-8') as f:
        f.write('\n'.join(md))
    print(f'Written to {OUT}', flush=True)


if __name__ == '__main__':
    main()
