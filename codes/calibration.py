"""
calibration.py  -  Setting applied to an instance after it is loaded

An instance file holds coordinates, distances, demands, capacities, fixed
costs and the raw unit production costs. The values below are not stored in
the file; they are applied at load time, so one instance file serves every
setting.

What a setting controls:
  f_shift   constant added to every unit production cost F_ki
  tc_b      part of the last-mile unit cost that does not depend on distance
            (stops and travel inside the zone), the same for every option
  tc_ref    last-mile unit cost of each option at the reference distance
            D_ref of the instance set. The distance coefficient of option m is
              a_m = (tc_ref[m] - tc_b) / D_ref
            With tc_ratio = 'fixed' the values (2.83, 5.66, 11.3) make each
            faster option cost twice the previous one. The ratio of the
            fastest to the slowest option is within the range of published
            prices in both settings; the middle option has no matching
            service in those data and is placed around equal ratios.
  tc_ratio  'instance' (baseline): the cost of the slowest option is
            tc_ref[0] and the two faster options cost tc_ref[0] times the
            ratios stored in the instance file. make_instances.py draws them
            per instance (middle 1.5-2.5, fastest 3-5 times the slowest), so
            the results do not rest on one choice of the ratios.
            'fixed': the three values of tc_ref are used as they are in every
            instance (1 : 2 : 4 with the values of the preset).
  tc_a      distance coefficients given directly (used instead of tc_ref)
  tc_scale  multiplies tc_b and all a_m (cost level)
  dev       form of the demand deviation:
              'add'   d = sum_m mu*DI_m*beta_m + eta*mu_hat
              'prop'  d = sum_m (mu + eta*mu_hat)*DI_m*beta_m
  di_mid    exponent of the middle option in the demand factor
              DI_m = 1.6 ** (kappa * e_m),  e = (0, di_mid, 1)
            0.6 corresponds to promised delivery times of 7, 4 and 2 days.

Last-mile unit cost on link (j,r) with option m:
    tc_scale * (tc_b + a_m * D2_jr)

Presets:
  'tre'       baseline of the revised paper (default)
  'prestudy'  setting of the pre-study of 2026-11-23 on the earlier instances
              (cost proportional to distance, middle option at 4.5 days). It
              is kept only to check that this code reproduces those results.

Used by: common.py, main.py, evaluate.py, run_experiments.py
"""

# Constant added to the unit production cost in the 'tre' preset.
# Rule: for every pair (product k, candidate DC j) take the cheapest sourcing
# cost min_i (F_ki + t * D1_kij); the constant puts the average of this cost
# over the 50 instances of the set 'base' at 55% of the selling price
# (gross margin 45%). make_instances.py computes it (f_shift_rule in
# data_v2/base/set_info.json): the average sourcing cost is 18.07, so
# 150 * 0.55 - 18.07 = 64.43, rounded to 64. The same constant is used for
# every instance set.
F_SHIFT_TRE = 64.0

PRESETS = {
    'tre': dict(f_shift=F_SHIFT_TRE, tc_b=1.415, tc_ref=(2.83, 5.66, 11.3), tc_a=None,
                tc_ratio='instance', tc_scale=1.0, dev='prop', di_mid=0.6),
    'prestudy': dict(f_shift=63.0, tc_b=0.0, tc_ref=None, tc_a=(0.1, 0.2, 0.4),
                     tc_ratio='fixed', tc_scale=1.0, dev='prop', di_mid=0.5),
}
DEFAULT_PRESET = 'tre'

_KEYS = ['f_shift', 'tc_b', 'tc_ref', 'tc_a', 'tc_ratio', 'tc_scale', 'dev', 'di_mid']
_SHORT = {'f_shift': 'fshift', 'tc_b': 'tcb', 'tc_ref': 'tcref', 'tc_a': 'tca',
          'tc_ratio': 'tcratio', 'tc_scale': 'tcs', 'dev': 'dev', 'di_mid': 'dimid'}
_FLAGS = {'f_shift': '--f-shift', 'tc_b': '--tc-b', 'tc_ref': '--tc-ref', 'tc_a': '--tc-a',
          'tc_ratio': '--tc-ratio', 'tc_scale': '--tc-scale', 'dev': '--dev', 'di_mid': '--di-mid'}


def _triple(text):
    values = tuple(float(v) for v in text.split(','))
    if len(values) != 3:
        raise ValueError("three comma-separated numbers are needed, e.g. 2.83,3.54,11.3")
    return values


def add_calibration_args(parser):
    """Add the setting options to an argparse parser."""
    parser.add_argument('--calib', default=DEFAULT_PRESET, choices=sorted(PRESETS),
                        help="Preset: 'tre' (baseline, default) or 'prestudy' (reproduction check)")
    parser.add_argument('--f-shift', dest='f_shift', type=float, default=None,
                        help='Override: constant added to every unit production cost')
    parser.add_argument('--tc-b', dest='tc_b', type=float, default=None,
                        help='Override: distance-independent part of the last-mile unit cost')
    parser.add_argument('--tc-ref', dest='tc_ref', type=_triple, default=None,
                        help='Override: last-mile unit cost of the three options at the '
                             'reference distance, e.g. 2.83,3.54,11.3')
    parser.add_argument('--tc-a', dest='tc_a', type=_triple, default=None,
                        help='Override: distance coefficients of the three options, given directly')
    parser.add_argument('--tc-ratio', dest='tc_ratio', default=None, choices=['fixed', 'instance'],
                        help="Override: 'fixed' uses tc_ref as given; 'instance' takes the cost "
                             "ratios of the two faster options from the instance file")
    parser.add_argument('--tc-scale', dest='tc_scale', type=float, default=None,
                        help='Override: multiplier of the whole last-mile unit cost')
    parser.add_argument('--dev', dest='dev', default=None, choices=['add', 'prop'],
                        help='Override: form of the demand deviation')
    parser.add_argument('--di-mid', dest='di_mid', type=float, default=None,
                        help='Override: exponent of the middle option in the demand factor')


def resolve(args):
    """Return the setting in force: the preset with any overrides applied."""
    setting = dict(PRESETS[args.calib])
    for key in _KEYS:
        value = getattr(args, key, None)
        if value is not None:
            setting[key] = value
    # tc_ref and tc_a are two ways to give the same thing; the one given on
    # the command line wins over the one of the preset.
    if getattr(args, 'tc_ref', None) is not None and getattr(args, 'tc_a', None) is None:
        setting['tc_a'] = None
    if getattr(args, 'tc_a', None) is not None:
        setting['tc_ref'] = None
    # Three reference costs given on the command line are used as they are
    if getattr(args, 'tc_ref', None) is not None and getattr(args, 'tc_ratio', None) is None:
        setting['tc_ratio'] = 'fixed'
    setting['calib'] = args.calib
    return setting


def setting_from(calib=DEFAULT_PRESET, **overrides):
    """Setting built in code (used by the experiment runner)."""
    setting = dict(PRESETS[calib])
    setting.update(overrides)
    if 'tc_ref' in overrides and 'tc_a' not in overrides:
        setting['tc_a'] = None
    if 'tc_a' in overrides:
        setting['tc_ref'] = None
    if 'tc_ref' in overrides and 'tc_ratio' not in overrides:
        setting['tc_ratio'] = 'fixed'
    setting['calib'] = calib
    return setting


def command_flags(overrides):
    """Command-line arguments that produce the given overrides."""
    out = []
    for key, value in overrides.items():
        text = ",".join(f"{v:g}" for v in value) if isinstance(value, (tuple, list)) else str(value)
        out += [_FLAGS[key], text]
    return out


def reference_costs(setting, data):
    """Unit cost of each option at the reference distance, before tc_scale."""
    if setting['tc_ref'] is None:
        raise ValueError("the setting needs tc_ref or tc_a")
    if setting.get('tc_ratio', 'fixed') == 'instance':
        ratios = getattr(data, 'tc_ratio', None)
        if ratios is None:
            raise ValueError("this instance file has no option cost ratios (tc_ratio)")
        return tuple(setting['tc_ref'][0] * r for r in ratios)
    return tuple(setting['tc_ref'])


def distance_coefficients(setting, d_ref, data=None):
    """Distance coefficient a_m of each option, before tc_scale."""
    if setting['tc_a'] is not None:
        return tuple(setting['tc_a'])
    return tuple((c - setting['tc_b']) / d_ref for c in reference_costs(setting, data))


def apply_calibration(data, setting, d_ref):
    """
    Apply a setting to a loaded instance, in place.

    Must be called exactly once per loaded instance, before any model is built.

    Args:
        d_ref: reference distance of the instance set (see common.py)
    """
    if getattr(data, 'calibration', None) is not None:
        raise RuntimeError("apply_calibration() was already called on this instance")
    if data.M != 3:
        raise ValueError("the setting is defined for three delivery options")

    # Unit production cost
    for key in data.F:
        data.F[key] = data.F[key] + setting['f_shift']

    # Last-mile unit cost: tc_scale * (tc_b + a_m * distance)
    coeff = distance_coefficients(setting, d_ref, data)
    if min(coeff) < 0 or setting['tc_b'] < 0:
        raise ValueError("last-mile cost coefficients must be nonnegative")
    scale = setting['tc_scale']
    data.tc_a = {m: scale * coeff[m] for m in range(data.M)}
    data.tc_b = {m: scale * setting['tc_b'] for m in range(data.M)}
    data.unit_cost = {(j, r, m): data.tc_b[m] + data.tc_a[m] * data.D2[(j, r)]
                      for j in range(data.J) for r in range(data.R) for m in range(data.M)}
    data.d_ref = d_ref

    # Form of the demand deviation
    data.dev_form = setting['dev']

    data.calibration = dict(setting)
    data.calibration['d_ref'] = d_ref

    print("\n[CALIBRATION] preset = {calib}".format(**setting))
    print(f"  F shift = {setting['f_shift']}, deviation = {setting['dev']}, "
          f"DI middle exponent = {setting['di_mid']}")
    print(f"  Last-mile unit cost = b + a_m * distance, reference distance {d_ref:.4f}")
    print(f"    b = {data.tc_b[0]:.5f}, a = {[round(data.tc_a[m], 5) for m in range(data.M)]}")
    return data


def lastmile_unit_cost(data, j, r, m):
    """Last-mile cost of one unit on link (j,r) with delivery option m."""
    return data.unit_cost[(j, r, m)]


def deviation_is_proportional(data):
    """True if the demand deviation scales with the option-level nominal demand."""
    return getattr(data, 'dev_form', 'add') == 'prop'


def _text(value):
    if value is None:
        return 'none'
    if isinstance(value, str):
        return value
    if isinstance(value, (tuple, list)):
        return "-".join(f"{v:g}" for v in value)
    return f"{value:g}"


def filename_tag(setting):
    """
    Filename parts that identify a setting.

    Nothing is added for the default preset. Every value that differs from the
    preset adds one part, so two different settings never share a name. Only
    letters, digits, '.', '-' and '_' are used (valid on every file system).
    """
    base = PRESETS[setting['calib']]
    parts = []
    if setting['calib'] != DEFAULT_PRESET:
        parts.append(f"calib_{setting['calib']}")
    for key in _KEYS:
        mine = setting[key]
        theirs = base[key]
        if isinstance(mine, list):
            mine = tuple(mine)
        if mine != theirs:
            parts.append(f"{_SHORT[key]}_{_text(mine)}")
    return parts


def csv_columns(data):
    """Columns that record the setting in every result file."""
    setting = data.calibration
    return {
        'Calib': setting['calib'],
        'F_Shift': setting['f_shift'],
        'TC_Scale': setting['tc_scale'],
        'TC_B': setting['tc_b'],
        'TC_Ref': _text(setting['tc_ref']),
        'TC_Ratio': setting.get('tc_ratio', 'fixed'),
        # Cost of the two faster options relative to the slowest one, at the
        # reference distance (nan if the coefficients were given directly)
        'TC_Ratio_Mid': ((data.tc_b[1] + data.tc_a[1] * data.d_ref)
                         / (data.tc_b[0] + data.tc_a[0] * data.d_ref)),
        'TC_Ratio_Fast': ((data.tc_b[2] + data.tc_a[2] * data.d_ref)
                          / (data.tc_b[0] + data.tc_a[0] * data.d_ref)),
        'Dev_Form': setting['dev'],
        'DI_Mid': setting['di_mid'],
        'D_Ref': setting['d_ref'],
        # Coefficients in force (after tc_scale)
        'TC_B_Eff': data.tc_b[0],
        'TC_A0': data.tc_a[0],
        'TC_A1': data.tc_a[1],
        'TC_A2': data.tc_a[2],
    }
