"""Read-only model audit; writes only uniquely named audit artifacts in output/."""
import hashlib
import json
import math
import platform
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from kangaroo_solver.ctheory import decompose_full, r2_search_window, puzzle_bounded_d1
from kangaroo_solver.puzzle_db import load_puzzles
from kangaroo_solver.wrapped_export import build_focus_slots
import kangaroo_solver.ctheory as ct
from kangaroo_solver.secp256k1 import verify_private_key


def union_size(intervals):
    total = 0
    end = -1
    for a, b in sorted(intervals):
        if b >= a:
            total += max(0, b - max(a, end + 1) + 1)
            end = max(end, b)
    return total


def main():
    start = time.perf_counter()
    started = datetime.now(timezone.utc).isoformat()
    puzzles = load_puzzles()
    rows = []
    for p in puzzles:
        if not p.private_key or p.number < 40:
            continue
        k = int(p.private_key, 16)
        d = decompose_full(k)
        windows = {}
        for pct in (0.01, 0.02, 0.03, 0.05):
            _, lo, hi = r2_search_window(p.number, pct)
            # floor(cuberoot(floor(cuberoot(k)))) = floor(k**(1/9)).
            a, b = max(p.range_min, lo**9), min(p.range_max, (hi+1)**9-1)
            windows[str(pct)] = {
                'hit': lo <= d.r2 <= hi,
                'uniform_mass': max(0, b-a+1)/(p.range_max-p.range_min+1),
                'lo': lo, 'hi': hi,
            }
            assert (lo <= d.r2 <= hi) == (lo**9 <= k < (hi+1)**9)
        rows.append({'n': p.number, 'windows': windows})
    summary = {}
    for minimum in (40, 95, 105):
        selected = [r for r in rows if r['n'] >= minimum]
        summary[str(minimum)] = {
            pct: {'n': len(selected),
                  'hits': sum(r['windows'][pct]['hit'] for r in selected),
                  'uniform_expected_hits': sum(r['windows'][pct]['uniform_mass'] for r in selected)}
            for pct in ('0.01', '0.02', '0.03', '0.05')
        }
    slots_results = []
    for p in puzzles:
        if not p.public_key or not (105 <= p.number <= 140):
            continue
        slots = build_focus_slots(p.number, max_slots=96, exclude_n=p.number)
        intervals = []
        for s in slots:
            assert s['phase3_mode'] == 'd1', 'Audit only implements D1 interval semantics'
            r1, c1 = s['r1'], s['c1']
            a, b = puzzle_bounded_d1(r1, c1, p.range_min, p.range_max)
            base = r1**3 + c1*r1*r1
            intervals.append((base+a, base+b))
        k = int(p.private_key, 16) if p.private_key else None
        slots_results.append({'n': p.number, 'slots': len(slots),
                              'contains_known_key': any(a <= k <= b for a,b in intervals) if k else None,
                              'union_width': union_size(intervals),
                              'uniform_mass': union_size(intervals)/(p.range_max-p.range_min+1)})
    # Refit the global regression separately for each target, using only lower N.
    # This removes direct coefficient leakage, not historical model-selection bias.
    original_regression = ct.r2_linreg
    def past_only_regression(n):
        pairs = [(p.number, math.log2(decompose_full(int(p.private_key,16)).r2))
                 for p in puzzles if p.private_key and 67 <= p.number < n]
        assert len(pairs) >= 2
        mx = sum(x for x,y in pairs)/len(pairs)
        my = sum(y for x,y in pairs)/len(pairs)
        slope = sum((x-mx)*(y-my) for x,y in pairs)/sum((x-mx)**2 for x,y in pairs)
        return 2**(my+slope*(n-mx))
    chronological = []
    try:
        ct.r2_linreg = past_only_regression
        for p in puzzles:
            if not p.private_key or p.number < 95:
                continue
            k = int(p.private_key,16)
            _, lo, hi = ct.r2_search_window(p.number, 0.02)
            mass = max(0,min(p.range_max,(hi+1)**9-1)-max(p.range_min,lo**9)+1)/(p.range_max-p.range_min+1)
            chronological.append({'n': p.number, 'hit_2pct': lo**9 <= k < (hi+1)**9,
                                  'uniform_mass': mass})
    finally:
        ct.r2_linreg = original_regression
    p135 = next(p for p in puzzles if p.number == 135)
    key135_verified = verify_private_key(int(p135.private_key,16),p135.public_key)
    result = {'r2_summary': summary, 'r2_rows': rows, 'focus_slots': slots_results,
              'past_only_refit_2pct': chronological, 'key135_matches_recorded_pubkey': key135_verified,
              'caveats': ['Existing model coefficients include global fitting; not a clean prospective test.',
                          'exclude_n removes target from ratio calibration, but other future solved keys remain.',
                          'Uniform masses are exact interval counts divided using floating arithmetic; not proven puzzle probabilities.',
                          'No GPU searches, network requests, transactions, or existing file changes.']}
    out = ROOT/'output/narrowing_audit_20260908.json'
    out.write_text(json.dumps(result, indent=2)+'\n')
    sources = sorted(set([Path(__file__).resolve(), ROOT/'data/puzzle_targets.csv'] +
                         [Path(m.__file__).resolve() for name,m in sys.modules.items()
                          if name.startswith('kangaroo_solver') and getattr(m,'__file__',None)]))
    manifest = {
        'schema_version': 1, 'claim_id': 'narrowing-coverage-audit-20260908',
        'repository': {'commit': None, 'dirty': None, 'note': 'Directory has no Git metadata.'},
        'command': 'python3 scripts/audit_narrowing_20260908.py',
        'environment': {'software': [sys.version], 'hardware': platform.platform()},
        'mathematics': {'assertion_tested': 'R2 window success versus uniform interval mass; actual focus-slot key containment.',
                        'coefficient_domain': 'Integer interval endpoints; floats for fitted predictions and reported fractions.',
                        'conventions': 'Inclusive key intervals; R2=floor ninth root of key.',
                        'inputs': [{'path': str(p.relative_to(ROOT)), 'sha256': hashlib.sha256(p.read_bytes()).hexdigest()} for p in sources],
                        'bounds': {'r2_min_n': 40, 'focus_min_n': 105, 'focus_max_n': 140, 'max_slots': 96},
                        'non_claims': result['caveats']},
        'randomness': {'used': False, 'generator': '', 'seed': None},
        'run': {'started_at': started, 'runtime_seconds': time.perf_counter()-start, 'exit_status': 0},
        'outputs': [{'path': str(out.relative_to(ROOT)), 'sha256': hashlib.sha256(out.read_bytes()).hexdigest()}],
        'checks': ['R2 window membership independently checked by ninth-power inequalities.', 'D1-only mode asserted.', 'Overlapping intervals merged.'],
        'result': {k:v for k,v in result.items() if k not in ('r2_rows','caveats')},
        'residual_risks': result['caveats'],
    }
    (ROOT/'output/narrowing_audit_20260908.manifest.json').write_text(json.dumps(manifest, indent=2)+'\n')
    print(json.dumps(manifest['result'], indent=2))


if __name__ == '__main__':
    main()
