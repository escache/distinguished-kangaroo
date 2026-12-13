"""Exact forward-only remainder prediction errors, granting the true roots."""
import csv
import json
from pathlib import Path


def cube_root(k):
    lo, hi = 0, 1 << ((k.bit_length()+2)//3)
    while hi-lo > 1:
        mid = (lo+hi)//2
        if mid**3 <= k:
            lo = mid
        else:
            hi = mid
    assert lo**3 <= k < (lo+1)**3
    return lo


def main():
    keys = {int(r['bits']): int(r['private_key'], 16)
            for r in csv.DictReader(Path('data/puzzle_targets.csv').open()) if r['private_key']}
    digits = {}
    for n, k in keys.items():
        r1 = cube_root(k)
        c1, d1 = divmod(k-r1**3, r1*r1)
        r2 = cube_root(r1)
        c2, d2 = divmod(r1-r2**3, r2*r2)
        assert k == r1**3+c1*r1*r1+d1
        digits[n] = {'D1': (d1, r1*r1), 'D2': (d2, r2*r2)}
    result = {}
    for label in ('D1','D2'):
        rows = []
        for n in range(105,140,5):
            actual, scale = digits[n][label]
            prior_d, prior_scale = digits[n-5][label]
            gap5 = prior_d*scale//prior_scale
            previous = [(m, d[label][0]*scale//d[label][1])
                        for m,d in digits.items() if 67 <= m < n]
            best_n, best = min(previous, key=lambda item: abs(item[1]-actual))
            # Oracle chooses the closest earlier ratio: favorable to the hypothesis.
            row = {'n': n, 'candidate_ratio_count': len(previous),
                   'gap5_error': abs(gap5-actual),
                   'gap5_normalized_error': abs(gap5-actual)/scale,
                   'best_prior_ratio_source': best_n,
                   'best_prior_ratio_error': abs(best-actual),
                   'best_prior_ratio_normalized_error': abs(best-actual)/scale}
            if label == 'D1':
                row['gap5_in_centered_2pow40_band'] = gap5-(1 << 39) <= actual < gap5+(1 << 39)
                row['any_prior_ratio_in_centered_2pow40_band'] = any(c-(1 << 39) <= actual < c+(1 << 39) for _,c in previous)
                center97 = 97*scale//100
                row['center97_in_2pow40_band'] = center97-(1 << 39) <= actual < center97+(1 << 39)
            else:
                row['gap5_exact'] = gap5 == actual
                row['any_prior_ratio_exact'] = best == actual
                row['any_prior_ratio_within_10000'] = abs(best-actual) <= 10000
            rows.append(row)
        result[label] = rows
    print(json.dumps({'oracle_assumption': 'True R1 and R2 supplied at every target; ratio candidates use only earlier indices >=67.',
                      'arithmetic': 'integer roots, integer ratio scaling, exact error and membership comparisons',
                      'rows': result,
                      'summary': {
                          'D2_exact_prior_ratio_hits': sum(r['any_prior_ratio_exact'] for r in result['D2']),
                          'D2_prior_ratio_within10000_hits': sum(r['any_prior_ratio_within_10000'] for r in result['D2']),
                          'D1_prior_ratio_band_hits': sum(r['any_prior_ratio_in_centered_2pow40_band'] for r in result['D1']),
                          'D1_gap5_band_hits': sum(r['gap5_in_centered_2pow40_band'] for r in result['D1']),
                          'D1_center97_band_hits': sum(r['center97_in_2pow40_band'] for r in result['D1'])},
                      'non_claims': ['No universal impossibility conclusion', 'No known roots for #140', 'No key search']}, indent=2))


if __name__ == '__main__':
    main()
