"""
make_instances.py  -  Instance sets of the revised paper

Writes ../data_v2/<set>/seed<n>.pkl, ../data_v2/<set>/set_info.json and
../data_v2/MANIFEST.csv (file list with checksums).

Every instance is first drawn by data_gen.generate_supply_chain_data() with
the dimensions of its set, so coordinates, demands, deviations, unit costs
and the raw draws of capacities and fixed costs follow the earlier rules.
Then capacities and fixed costs are tied to the demand of the instance:

  DC capacity      MC_j  = (total base demand) * s_j, with the share s_j drawn
                   uniformly from [DC_SHARE_MIN, DC_SHARE_MAX] = [0.8, 1.1]
                   (the earlier draw U(1500, 1800) mapped linearly to this
                   interval). One DC holds about the base demand in every
                   set, so one or two DCs are opened whatever the number of
                   candidates, and the DCs of an instance differ in size. The
                   level was set so that the instances of the set 'base' can
                   be solved to proven optimality within the time limit; with
                   a share of 0.25 or 0.6 they could not.
  DC fixed cost    (C_dc_j + O_j) = (earlier draw) * MC_j / 1645. 1645 is the
                   mean DC capacity of the earlier instances, so the fixed cost
                   per unit of capacity is unchanged.
  Plant capacity   MP_ki = (base demand of product k) * v_ki,
                   v_ki = (earlier draw U(900,1800)) / 600, i.e. U(1.5, 3.0).
  Plant fixed cost C_plant_ki = (earlier draw U(3500, 7000)) * MP_ki / 1350.
                   1350 is the mean plant capacity of the earlier rule, so the
                   fixed cost per unit of capacity is unchanged and a plant
                   stays larger and more expensive than a DC in every set.

Base demand = demand under the slowest delivery option, Sum_r mu_rk.

Each instance also stores cost ratios of the two faster delivery options
relative to the slowest one, tc_ratio = (1, r_mid, r_fast), drawn uniformly
from TC_RATIO_MID and TC_RATIO_FAST with a random stream of their own (the
other values of the instance do not depend on them). They are used only with
the setting tc_ratio = 'instance' (calibration.py); with 'fixed' every
instance has the same ratios.
Link fixed costs are not used by the model and are not stored.

The Mixed demand-sensitivity scenario gives product k the sensitivity class
HD, MD, LD for k = 0, 1, 2 and repeats this pattern for more products.

Set constants written to set_info.json:
  d_ref           distance from a customer zone to the nearest candidate DC,
                  averaged over the zones and instances of the set
  sourcing_cost   average over (product, candidate DC) of the cheapest
                  min_i (F_ki + t * D1_kij), raw unit costs
  f_shift_rule    150 * 0.55 - sourcing_cost (the constant that puts the
                  sourcing cost at 55% of the price). The value of the set
                  'base' is the one used for all sets (calibration.py).

Usage (from codes/):
  python make_instances.py                 # all sets (existing files are kept)
  python make_instances.py --sets base     # one set
  python make_instances.py --force         # overwrite
  python make_instances.py --verify        # compare the files with MANIFEST.csv
"""

import os
import io
import csv
import sys
import json
import hashlib
import argparse
import contextlib

import numpy as np

from config import ProblemConfig, DataParameters
from data_gen import generate_supply_chain_data
from common import DATA_V2_DIR

# (products, candidate plants per product, candidate DCs, customer zones), instances
SETS = {
    'base': ((3, 5, 10, 50), 50),     # main experiments; its first 10 are scale set 1
    's2':   ((3, 5, 10, 100), 10),
    's2b':  ((3, 5, 10, 150), 10),    # added 2026-11-24: steps up to 150 zones
    's3':   ((5, 5, 15, 100), 10),
    's3b':  ((5, 5, 15, 150), 10),
    's4':   ((5, 5, 20, 200), 10),
    's5':   ((8, 5, 30, 200), 10),
    's6':   ((8, 5, 30, 400), 10),
    'r200': ((3, 5, 10, 200), 10),    # Gamma sensitivity
}

DC_SHARE_MIN = 0.8        # capacity of one DC / total base demand: lower end
DC_SHARE_MAX = 1.1        # and upper end of the uniform draw
MC_DRAW_MEAN = 1650.0     # mean of the earlier capacity draw U(1500, 1800)
MC_COST_BASE = 1645.0     # mean DC capacity of the earlier instances
MP_DRAW_UNIT = 600.0      # earlier draw U(900, 1800) / 600 = U(1.5, 3.0)
MP_COST_BASE = 1350.0     # mean of the earlier plant capacity draw U(900, 1800)
TC_RATIO_MID = (1.5, 2.5)   # middle option cost / slowest option cost
TC_RATIO_FAST = (3.0, 5.0)  # fastest option cost / slowest option cost
SELLING_PRICE_SHARE = 0.55


def _plain(value):
    """Plain Python numbers, so the files do not depend on the numpy version."""
    if isinstance(value, dict):
        return {key: _plain(v) for key, v in value.items()}
    if isinstance(value, (list, tuple)):
        return type(value)(_plain(v) for v in value)
    if isinstance(value, (bool, int, str)) or value is None:
        return value
    if isinstance(value, np.integer):
        return int(value)
    return float(value)


def make_instance(set_name, dims, seed):
    """One instance of a set."""
    params = DataParameters()
    assert (params.MC_min + params.MC_max) / 2 == MC_DRAW_MEAN
    assert params.MP_min / MP_DRAW_UNIT == 1.5 and params.MP_max / MP_DRAW_UNIT == 3.0

    config = ProblemConfig(instance_type=set_name, dims=dims)
    with contextlib.redirect_stdout(io.StringIO()):
        data = generate_supply_chain_data(config, seed=seed)
    K, I, J, R = dims

    base_k = {k: sum(data.mu[(r, k)] for r in range(R)) for k in range(K)}
    base_total = sum(base_k.values())

    # DC capacity and DC fixed cost
    for j in range(J):
        position = (data.MC[j] - params.MC_min) / (params.MC_max - params.MC_min)   # in [0, 1]
        new_cap = base_total * (DC_SHARE_MIN + position * (DC_SHARE_MAX - DC_SHARE_MIN))
        factor = new_cap / MC_COST_BASE
        data.MC[j] = new_cap
        data.C_dc[j] = data.C_dc[j] * factor
        data.O[j] = data.O[j] * factor

    # Plant capacity and plant fixed cost
    for k in range(K):
        for i in range(I):
            data.MP[(k, i)] = base_k[k] * (data.MP[(k, i)] / MP_DRAW_UNIT)
            data.C_plant[(k, i)] = data.C_plant[(k, i)] * (data.MP[(k, i)] / MP_COST_BASE)

    # Mixed scenario for any number of products
    classes = ('HD', 'MD', 'LD')
    data.DI_scenarios['Mixed'] = [data.DI_scenarios[classes[k % 3]][k] for k in range(K)]
    data.DI_k_params['Mixed'] = [data.DI_k_params[classes[k % 3]][k] for k in range(K)]

    # Cost ratios of the faster delivery options (own random stream)
    stream = np.random.RandomState(seed + 5000)
    data.tc_ratio = (1.0, stream.uniform(*TC_RATIO_MID), stream.uniform(*TC_RATIO_FAST))

    # Not part of the model
    data.L1 = {}
    data.L2 = {}
    # The configuration object holds paths of the computer that made the file
    # and is rebuilt from set_info.json when the instance is loaded.
    data.config = None

    for name, value in list(vars(data).items()):
        if name != 'config':
            setattr(data, name, _plain(value))
    return data


def instance_stats(data):
    K, I, J, R = data.K, data.I, data.J, data.R
    base_k = {k: sum(data.mu[(r, k)] for r in range(R)) for k in range(K)}
    base_total = sum(base_k.values())
    nearest = [min(data.D2[(j, r)] for j in range(J)) for r in range(R)]
    sourcing = [min(data.F[(k, i)] + data.t * data.D1[(k, i, j)] for i in range(I))
                for k in range(K) for j in range(J)]
    return {
        'base_demand': base_total,
        'dc_total_cap_ratio': sum(data.MC.values()) / base_total,
        'dc_cap_ratio': [data.MC[j] / base_total for j in range(J)],
        'plant_cap_ratio': [data.MP[(k, i)] / base_k[k] for k in range(K) for i in range(I)],
        'dc_fixed_cost': [data.C_dc[j] + data.O[j] for j in range(J)],
        'plant_fixed_cost': list(data.C_plant.values()),
        'nearest': nearest,
        'sourcing': sourcing,
        'pairs_with_demand': sum(1 for v in data.mu.values() if v > 0),
    }


def sha256(path):
    digest = hashlib.sha256()
    with open(path, 'rb') as f:
        for block in iter(lambda: f.read(1 << 20), b''):
            digest.update(block)
    return digest.hexdigest()


def make_set(name, force):
    dims, n = SETS[name]
    folder = os.path.join(DATA_V2_DIR, name)
    os.makedirs(folder, exist_ok=True)
    stats = []
    for seed in range(1, n + 1):
        path = os.path.join(folder, f"seed{seed}.pkl")
        if os.path.exists(path) and not force:
            from data_gen import SupplyChainData
            data = SupplyChainData.load(path)
        else:
            data = make_instance(name, dims, seed)
            with contextlib.redirect_stdout(io.StringIO()):
                data.save(path)
        stats.append(instance_stats(data))

    def pooled(key):
        values = [v for s in stats for v in (s[key] if isinstance(s[key], list) else [s[key]])]
        return {'mean': float(np.mean(values)), 'min': float(np.min(values)),
                'max': float(np.max(values))}

    d_ref = float(np.mean([v for s in stats for v in s['nearest']]))
    sourcing = float(np.mean([v for s in stats for v in s['sourcing']]))
    info = {
        'name': name,
        'dims': list(dims),
        'dims_meaning': ['products K', 'candidate plants per product I',
                         'candidate DCs J', 'customer zones R'],
        'instances': n,
        'rules': {'dc_share_min': DC_SHARE_MIN, 'dc_share_max': DC_SHARE_MAX,
                  'mc_cost_base': MC_COST_BASE, 'mp_draw_unit': MP_DRAW_UNIT,
                  'mp_cost_base': MP_COST_BASE},
        'd_ref': d_ref,
        'd_ref_median': float(np.median([v for s in stats for v in s['nearest']])),
        'sourcing_cost': sourcing,
        'f_shift_rule': DataParameters.S * SELLING_PRICE_SHARE - sourcing,
        'stats': {key: pooled(key) for key in
                  ('base_demand', 'dc_total_cap_ratio', 'dc_cap_ratio', 'plant_cap_ratio',
                   'dc_fixed_cost', 'plant_fixed_cost', 'pairs_with_demand')},
    }
    with open(os.path.join(folder, 'set_info.json'), 'w', encoding='utf-8') as f:
        json.dump(info, f, indent=2)
    return info


def manifest_rows():
    rows = []
    for name in sorted(os.listdir(DATA_V2_DIR)):
        folder = os.path.join(DATA_V2_DIR, name)
        if not os.path.isdir(folder):
            continue
        for filename in sorted(os.listdir(folder)):
            if filename.startswith('.'):
                continue
            path = os.path.join(folder, filename)
            rows.append({'set': name, 'file': filename, 'bytes': os.path.getsize(path),
                         'sha256': sha256(path)})
    return rows


def write_manifest():
    path = os.path.join(DATA_V2_DIR, 'MANIFEST.csv')
    rows = manifest_rows()
    with open(path, 'w', newline='', encoding='utf-8') as f:
        writer = csv.DictWriter(f, fieldnames=['set', 'file', 'bytes', 'sha256'])
        writer.writeheader()
        writer.writerows(rows)
    return path, len(rows)


def verify():
    path = os.path.join(DATA_V2_DIR, 'MANIFEST.csv')
    with open(path, newline='', encoding='utf-8') as f:
        expected = {(row['set'], row['file']): row['sha256'] for row in csv.DictReader(f)}
    found = {(row['set'], row['file']): row['sha256'] for row in manifest_rows()}
    missing = sorted(set(expected) - set(found))
    extra = sorted(set(found) - set(expected))
    changed = sorted(key for key in expected if key in found and expected[key] != found[key])
    print(f"Files in MANIFEST.csv: {len(expected)}   found: {len(found)}")
    print(f"Missing: {len(missing)}   not listed: {len(extra)}   changed: {len(changed)}")
    for key in (missing + changed)[:20]:
        print("  ", key)
    ok = not missing and not changed
    print("OK" if ok else "MISMATCH")
    return ok


def main():
    parser = argparse.ArgumentParser(description='Make the instance sets')
    parser.add_argument('--sets', default=None, help="comma-separated set names (default: all)")
    parser.add_argument('--force', action='store_true', help='overwrite existing instance files')
    parser.add_argument('--verify', action='store_true', help='check the files against MANIFEST.csv')
    args = parser.parse_args()

    if args.verify:
        sys.exit(0 if verify() else 1)

    names = args.sets.split(',') if args.sets else list(SETS)
    for name in names:
        info = make_set(name, args.force)
        st = info['stats']
        print(f"{name:5s} dims={info['dims']} n={info['instances']}  d_ref={info['d_ref']:.3f}  "
              f"sourcing={info['sourcing_cost']:.3f}  f_shift_rule={info['f_shift_rule']:.2f}")
        print(f"      base demand {st['base_demand']['mean']:.0f}  "
              f"DC cap total/demand {st['dc_total_cap_ratio']['mean']:.3f} "
              f"[{st['dc_total_cap_ratio']['min']:.3f}, {st['dc_total_cap_ratio']['max']:.3f}]  "
              f"one DC/demand {st['dc_cap_ratio']['mean']:.3f}")
        print(f"      plant cap/product demand {st['plant_cap_ratio']['mean']:.2f} "
              f"[{st['plant_cap_ratio']['min']:.2f}, {st['plant_cap_ratio']['max']:.2f}]  "
              f"DC fixed cost {st['dc_fixed_cost']['mean']:.0f}  "
              f"plant fixed cost {st['plant_fixed_cost']['mean']:.0f}")
    path, count = write_manifest()
    print(f"Manifest: {path} ({count} files)")


if __name__ == '__main__':
    main()
