"""Frozen forward-only R2 experiment. No EC search, network, or GPU use."""
import csv
import json
import math
import random
from pathlib import Path

REPLICATES = 2000
SEED = 20260920
TARGETS = tuple(range(95, 140, 5))
METHODS = ('fused_2pct', 'fused_top96', 'gap5_2pct')


def root9(k):
    lo, hi = 0, 1 << ((k.bit_length()+8)//9)
    while hi-lo > 1:
        m = (lo+hi)//2
        if m**9 <= k:
            lo = m
        else:
            hi = m
    assert lo**9 <= k < (lo+1)**9
    return lo


def regression(n, roots, local=False):
    pairs = [(m, math.log2(r), math.exp(-((m-n)/20)**2) if local else 1.0)
             for m, r in roots.items() if 67 <= m < n]
    sw = sum(w for m, y, w in pairs)
    mx = sum(m*w for m, y, w in pairs)/sw
    my = sum(y*w for m, y, w in pairs)/sw
    slope = sum(w*(m-mx)*(y-my) for m, y, w in pairs)/sum(w*(m-mx)**2 for m, y, w in pairs)
    return 2**(my+slope*(n-mx))


def predict(n, roots, method):
    if method == 'gap5_2pct':
        return roots[n-5]**2/roots[n-10]
    anchor = math.sqrt(regression(n, roots)*regression(n, roots, local=True))
    numerator, denominator = 3*anchor, 3.0
    for gap in range(1, (n-1)//2+1):
        if n-gap in roots and n-2*gap in roots:
            w = 1/(gap*gap)
            numerator += w*roots[n-gap]**2/roots[n-2*gap]
            denominator += w
    return numerator/denominator


def window(n, center, method):
    if method == 'fused_top96':
        first, last = root9(1 << (n-1)), root9((1 << n)-1)
        # 96 nearest feasible integer roots, ties favor smaller roots.
        lower = max(first, min(last-95, math.ceil(center-48)))
        a, b = lower, min(last, lower+95)
    else:
        half = max(2, int(center*0.02))
        a, b = max(1, int(center)-half), int(center)+half
    lo = max(1 << (n-1), a**9)
    hi = min(1 << n, (b+1)**9)  # exclusive
    return a, b, lo, hi


def evaluate(keys, roots):
    output = {}
    for method in METHODS:
        rows = []
        for n in TARGETS:
            center = predict(n, roots, method)
            a, b, lo, hi = window(n, center, method)
            hit = lo <= keys[n] < hi
            assert hit == (a <= roots[n] <= b)
            mass = max(0, hi-lo)/(1 << (n-1))
            rows.append({'n': n, 'hit': hit, 'uniform_mass': mass})
        hits = sum(row['hit'] for row in rows)
        mass = sum(row['uniform_mass'] for row in rows)
        output[method] = {'hits': hits, 'uniform_expected_hits': mass,
                          'excess_hits': hits-mass, 'rows': rows}
    return output


def main():
    data = list(csv.DictReader(Path('data/puzzle_targets.csv').open()))
    keys = {int(r['bits']): int(r['private_key'], 16) for r in data if r['private_key']}
    assert all(n in keys for n in TARGETS)
    roots = {n: root9(k) for n, k in keys.items()}
    # Explicit dependency test: changing target and every future root leaves predictions unchanged.
    for n in TARGETS:
        altered = {m: r if m < n else r+123456 for m, r in roots.items()}
        for method in METHODS:
            assert predict(n, roots, method) == predict(n, altered, method)
    observed = evaluate(keys, roots)
    rng = random.Random(SEED)
    tails = {method: 0 for method in METHODS}
    sum_hits = {method: 0 for method in METHODS}
    sum_mass = {method: 0.0 for method in METHODS}
    for _ in range(REPLICATES):
        synthetic = {n: (1 << (n-1))+rng.getrandbits(n-1) for n in keys}
        sr = {n: root9(k) for n, k in synthetic.items()}
        result = evaluate(synthetic, sr)
        for method, row in result.items():
            tails[method] += row['excess_hits'] >= observed[method]['excess_hits']
            sum_hits[method] += row['hits']
            sum_mass[method] += row['uniform_expected_hits']
    for method in METHODS:
        observed[method]['null_tail_count'] = tails[method]
        observed[method]['null_tail_fraction_plus_one'] = (1+tails[method])/(1+REPLICATES)
        observed[method]['null_mean_hits'] = sum_hits[method]/REPLICATES
        observed[method]['null_mean_expected_hits'] = sum_mass[method]/REPLICATES
    forecast = {}
    for method in METHODS:
        center = predict(140, roots, method)
        a, b, lo, hi = window(140, center, method)
        forecast[method] = {'r2_center': center, 'r2_bounds': [a,b],
                            'scalar_bounds_inclusive_hex': [hex(lo), hex(hi-1)],
                            'width_bits': math.log2(hi-lo),
                            'uniform_mass': (hi-lo)/(1 << 139),
                            'guaranteed_containment': False}
    r = round(predict(140, roots, 'fused_2pct'))
    width = min(1 << 140, (r+1)**9)-max(1 << 139, r**9)
    output = {
        'replicates': REPLICATES, 'seed': SEED, 'target_indices': TARGETS,
        'primary_method': 'fused_2pct',
        'dependency_test': 'target and later roots changed; all predictions unchanged',
        'observed_and_null': observed, 'p140_forecasts_not_guarantees': forecast,
        'even_if_exact_r2_were_known': {'representative_r2': r, 'remaining_width': width,
                                       'remaining_width_bits': math.log2(width)},
        'limitations': [
            'Uniform independent synthetic keys are a null model, not a fact about the creator.',
            'Historical model selection and choice of high-N evaluation remain retrospective.',
            'Monte Carlo tail fractions are descriptive; not prospective proof or calibrated puzzle odds.',
            'Forward FUSED refits global coefficients; this is a specified variant, not unmodified production.',
            'No scalar key search or private key recovery.'
        ]}
    print(json.dumps(output, indent=2))


if __name__ == '__main__':
    main()
