"""Small exact arithmetic checks; no key search or network access."""
import csv
import json
import math
from fractions import Fraction
from pathlib import Path


def root(value, exponent):
    lo, hi = 0, 1 << ((value.bit_length() + exponent - 1) // exponent)
    while hi - lo > 1:
        mid = (lo + hi) // 2
        if mid**exponent <= value:
            lo = mid
        else:
            hi = mid
    return lo


def main():
    rows = list(csv.DictReader(Path('data/puzzle_targets.csv').open()))
    out = {'targets': {}, 'known_keys': {}}
    for bits in (71, 140):
        lo, hi = 1 << (bits - 1), (1 << bits) - 1
        first, last = root(lo, 9), root(hi, 9)
        mass = first_moment = second_moment = 0
        for r in range(first, last + 1):
            weight = min(hi + 1, (r + 1)**9) - max(lo, r**9)
            mass += weight
            first_moment += weight * r
            second_moment += weight * r * r
        assert mass == hi - lo + 1
        mean = Fraction(first_moment, mass)
        variance = Fraction(second_moment, mass) - mean**2
        scale = 2**(bits / 9)
        row = next(r for r in rows if int(r['bits']) == bits)
        out['targets'][bits] = {
            'interval_size': mass, 'public_key_available': bool(row['public_key']),
            'r2_min': first, 'r2_max': last, 'r2_count': last-first+1,
            's3_min': root(lo, 27), 's3_max': root(hi, 27),
            'uniform_normalized_r2_mean': float(mean)/scale,
            'uniform_normalized_r2_sd': math.sqrt(float(variance))/scale,
        }
    normalized = []
    known = 0
    for row in rows:
        if not row['private_key']:
            continue
        k, bits = int(row['private_key'], 16), int(row['bits'])
        r1 = root(k, 3)
        c1, d1 = divmod(k-r1**3, r1*r1)
        r2 = root(r1, 3)
        c2, d2 = divmod(r1-r2**3, r2*r2)
        assert k == r1**3+c1*r1*r1+d1
        assert r1 == r2**3+c2*r2*r2+d2
        assert r2 == root(k, 9)
        known += 1
        if bits >= 67:
            normalized.append(r2/2**(bits/9))
    mean = sum(normalized)/len(normalized)
    out['known_keys'] = {
        'identities_checked': known, 'normalized_sample_size': len(normalized),
        'normalized_r2_mean': mean,
        'normalized_r2_population_sd': math.sqrt(sum((x-mean)**2 for x in normalized)/len(normalized)),
    }
    # Continuous uniform null, U = k/2**N in [1/2,1), X = U**(1/9).
    e1 = 2*9/10*(1-2**(-10/9))
    e2 = 2*9/11*(1-2**(-11/9))
    out['continuous_null'] = {'mean': e1, 'sd': math.sqrt(e2-e1*e1)}
    # An upper bound independent of overlap or out-of-range clipping.
    out['batch2_coverage_upper_bound'] = {
        'slots_reported': 2688, 'width_per_slot': 1 << 40,
        'covered_integers_at_most': 2688*(1 << 40),
        'fraction_of_p140_at_most': str(Fraction(2688*(1 << 40), 1 << 139)),
        'fraction_decimal': 2688*2.0**(-99),
    }
    print(json.dumps(out, indent=2))


if __name__ == '__main__':
    main()
