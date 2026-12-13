"""Build exact typed value exports, scientific plots and an offline explorer."""
import csv
import hashlib
import json
import math
import re
from collections import defaultdict
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path
import sys

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
from scipy.stats import spearmanr

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from kangaroo_solver.ec_decompose import glv_split_scalar_direct
from kangaroo_solver.secp256k1 import N, P

OUT = ROOT / 'output/value_atlas_20260920'
JS_MAX_ABS = 2 ** 53
MAX_ARCHIVE_GROUP = 2500
MAX_ARCHIVE_POINTS = 40000


def iroot(x, p=3):
    a, b = 0, 1 << ((x.bit_length() + p - 1) // p)
    while b - a > 1:
        c = (a + b) // 2
        if c ** p <= x:
            a = c
        else:
            b = c
    assert a ** p <= x < (a + 1) ** p
    return a


def jfloat(x):
    try:
        value = float(x)
    except (TypeError, ValueError, OverflowError):
        return None
    return value if math.isfinite(value) else None


def csv_write(path, rows, fields=None):
    fields = fields or (list(rows[0]) if rows else [])
    with path.open('w', newline='') as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def plottable(exact, kind, normal):
    if normal not in (None, ''):
        return jfloat(normal)
    if kind == 'integer':
        try:
            value = int(exact)
        except (TypeError, ValueError):
            return None
        if abs(value) > JS_MAX_ABS:
            return None
        return float(value)
    return jfloat(exact)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    source_csv = ROOT / 'data/puzzle_targets.csv'
    targets = list(csv.DictReader(source_csv.open()))
    values, records, inventory = [], [], []
    definitions = {}

    def add(n, name, value, meaning, normal=None):
        definitions[name] = meaning
        kind = 'integer' if isinstance(value, int) and not isinstance(value, bool) else 'decimal'
        values.append({
            'puzzle': n,
            'value_type': name,
            'exact_value': str(value),
            'numeric_kind': kind,
            'normalized_for_plot': '' if normal is None else str(normal),
            'source': 'data/puzzle_targets.csv + stated exact derivation',
        })

    for row in targets:
        n = int(row['bits'])
        for key in ('range_min', 'range_max', 'hash160_compressed'):
            add(n, key, int(row[key], 16), 'Recorded ' + key)
        add(n, 'hash160_normalized', int(row['hash160_compressed'], 16) / 2 ** 160,
            'HASH160 interpreted as an integer in [0, 1)', int(row['hash160_compressed'], 16) / 2 ** 160)
        pub = row['public_key']
        point = None
        if pub:
            x = int(pub[2:], 16)
            y = pow((x * x * x + 7) % P, (P + 1) // 4, P)
            if y % 2 != int(pub[:2], 16) % 2:
                y = P - y
            assert (y * y - x * x * x - 7) % P == 0
            point = (x, y)
            add(n, 'public_x', x, 'Public-key field x coordinate', x / P)
            add(n, 'public_x_normalized', x / P, 'Public-key x divided by the field prime', x / P)
            add(n, 'public_y', y, 'Public-key field y coordinate', y / P)
            add(n, 'public_y_normalized', y / P, 'Public-key y divided by the field prime', y / P)
            add(n, 'public_y_parity', y % 2, 'Parity of point y, not private-key parity', y % 2)
        if not row['private_key']:
            continue
        k = int(row['private_key'], 16)
        lo, hi = int(row['range_min'], 16), int(row['range_max'], 16)
        position = (k - lo) / (hi - lo + 1)
        pop_frac = k.bit_count() / n
        add(n, 'k', k, 'Known private scalar in public puzzle dataset', position)
        add(n, 'key_position', position, 'k as a fraction of its advertised interval', position)
        add(n, 'key_popcount', k.bit_count(), 'Number of 1 bits in k', pop_frac)
        add(n, 'popcount_fraction', pop_frac, 'Hamming weight of k divided by bit length N', pop_frac)
        rec = {'n': n, 'k': k, 'key_position': position, 'popcount_fraction': pop_frac}
        current = k
        for level in range(1, 10):
            r = iroot(current)
            c, d = divmod(current - r ** 3, r * r)
            assert current == r ** 3 + c * r * r + d
            if level == 1:
                names = ('R1', 'C1', 'D1')
            elif level == 2:
                names = ('R2', 'C2', 'Delta2')
            else:
                names = (f'S{level}', f'gamma{level}', f'delta{level}')
            norm = r / 2 ** (n / (3 ** level))
            ratio = d / (r * r)
            add(n, names[0], r, f'Canonical integer cube root at level {level}', norm)
            add(n, names[0] + '_normalized', norm,
                f'{names[0]} divided by 2^(N / 3^{level})', norm)
            add(n, names[1], c, f'Quotient digit at level {level}', c)
            add(n, names[2], d, f'Remainder at level {level}', ratio)
            add(n, names[2] + '_ratio', ratio,
                f'{names[2]} divided by the square of the cube root at level {level}', ratio)
            rec[names[0]], rec[names[1]], rec[names[2]] = r, c, d
            rec[names[0] + '_normalized'] = norm
            rec[names[2] + '_ratio'] = ratio
            current = r
        a, b, c1, c2 = glv_split_scalar_direct(k)
        rec['GLV_rounding_c1'] = c1
        rec['GLV_rounding_c2'] = c2
        for name, v in (('GLV_a', a), ('GLV_b', b)):
            signed = v if v <= N // 2 else v - N
            add(n, name, v, 'GLV scalar residue modulo subgroup order')
            add(n, name + '_signed', signed, 'Signed representative of GLV scalar', signed / 2 ** 128)
            add(n, name + '_signed_norm', signed / 2 ** 128,
                'Signed GLV representative divided by 2^128', signed / 2 ** 128)
            rec[name + '_signed'] = signed
            rec[name + '_signed_norm'] = signed / 2 ** 128
        add(n, 'GLV_rounding_c1', c1, 'Direct lattice split rounding coefficient', c1)
        add(n, 'GLV_rounding_c2', c2, 'Direct lattice split rounding coefficient', c2)
        if point:
            rec['public_x_normalized'], rec['public_y_normalized'] = point[0] / P, point[1] / P
        rec['hash160_normalized'] = int(row['hash160_compressed'], 16) / 2 ** 160
        records.append(rec)

    csv_write(OUT / 'puzzle_values_exact.csv', values)
    wide_fields = sorted(set().union(*(r.keys() for r in records))) if records else []
    csv_write(OUT / 'known_puzzles_wide.csv', records, wide_fields)
    (OUT / 'value_dictionary.json').write_text(json.dumps(definitions, indent=2) + '\n')

    sources = sorted((ROOT / 'output').glob('*.json'))
    sources += sorted((ROOT / 'output/cpu_band_d1_p140_batch2_runpod').rglob('run_summary.json'))
    sources += sorted((ROOT / 'checks/artifacts').glob('ctheory_*/stdout.txt'))
    archive_fields = ['source', 'json_pointer', 'value_type', 'puzzle_context', 'member_index', 'kind', 'exact_value']
    groups = defaultdict(list)
    counts = defaultdict(int)
    errors = []
    leaf_count = 0
    with (OUT / 'saved_values_exact.csv').open('w', newline='') as handle:
        writer = csv.DictWriter(handle, fieldnames=archive_fields)
        writer.writeheader()

        def walk(value, source, pointer='', family='', context='', member=0):
            nonlocal leaf_count
            if isinstance(value, dict):
                ctx = context
                for field in ('n', 'N', 'puzzle', 'number', 'bits', 'puzzle_number'):
                    found = value.get(field)
                    if isinstance(found, int) and not isinstance(found, bool) and 1 <= found <= 160:
                        ctx = found
                        break
                for key, item in value.items():
                    escaped = key.replace('~', '~0').replace('/', '~1')
                    walk(item, source, pointer + '/' + escaped, family + '/' + escaped, ctx, member)
                return
            if isinstance(value, list):
                for i, item in enumerate(value):
                    walk(item, source, pointer + '/' + str(i), family + '/[]', context, i)
                if not value:
                    counts['empty_lists'] += 1
                return
            if value is None:
                kind, exact = 'null', 'null'
            elif isinstance(value, bool):
                kind, exact = 'boolean', str(value).lower()
            elif isinstance(value, int):
                kind, exact = 'integer', str(value)
            elif isinstance(value, Decimal):
                kind, exact = 'decimal', str(value)
            else:
                kind, exact = 'text', str(value)
                if re.fullmatch(r'[-+]?0[xX][0-9a-fA-F]+', exact):
                    kind = 'hexadecimal_text'
                elif re.fullmatch(r'[-+]?\d+(\.\d+)?([eE][-+]?\d+)?', exact):
                    kind = 'numeric_text'
            writer.writerow(dict(zip(archive_fields, [source, pointer, family, context, member, kind, exact])))
            leaf_count += 1
            counts[kind] += 1
            if kind in ('integer', 'decimal', 'numeric_text', 'hexadecimal_text'):
                try:
                    parsed = int(exact, 16) if kind == 'hexadecimal_text' else Decimal(exact)
                    if math.isfinite(float(parsed)):
                        groups[(source, family)].append([context, exact, str(parsed), member])
                except (ValueError, OverflowError, ArithmeticError):
                    pass

        for source in sources:
            rel = str(source.relative_to(ROOT))
            raw = source.read_bytes()
            inventory.append({'source': rel, 'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()})
            try:
                data = json.loads(raw, parse_float=Decimal)
                walk(data, rel)
            except (ValueError, UnicodeDecodeError) as exc:
                errors.append({'source': rel, 'error': str(exc)})
    inventory.append({
        'source': 'data/puzzle_targets.csv',
        'bytes': source_csv.stat().st_size,
        'sha256': hashlib.sha256(source_csv.read_bytes()).hexdigest(),
    })
    csv_write(OUT / 'source_inventory.csv', inventory)

    summaries = []
    archive_all = {}
    for (source, family), members in groups.items():
        vals = sorted(Decimal(item[2]) for item in members)
        size = len(vals)
        median = vals[size // 2] if size % 2 else (vals[size // 2 - 1] + vals[size // 2]) / 2
        summaries.append({
            'source': source,
            'value_type': family,
            'member_count': size,
            'minimum': str(vals[0]),
            'median_decimal': str(median),
            'maximum': str(vals[-1]),
            'mean_decimal': str(sum(vals) / size),
        })
        archive_all.setdefault(source, {})[family] = members
    csv_write(OUT / 'set_summaries.csv', summaries, [
        'source', 'value_type', 'member_count', 'minimum', 'median_decimal', 'maximum', 'mean_decimal',
    ])

    ranked_groups = sorted(groups.items(), key=lambda item: (len(item[1]), item[0][0], item[0][1]))
    archive_plot = {}
    skipped_archive_groups = 0
    embedded_points = 0
    for (source, family), members in ranked_groups:
        if len(members) > MAX_ARCHIVE_GROUP or embedded_points + len(members) > MAX_ARCHIVE_POINTS:
            skipped_archive_groups += 1
            continue
        archive_plot.setdefault(source, {})[family] = members
        embedded_points += len(members)

    typed = defaultdict(list)
    for row in values:
        plotted = plottable(row['exact_value'], row['numeric_kind'], row['normalized_for_plot'])
        if plotted is None:
            continue
        typed[row['value_type']].append([row['puzzle'], row['exact_value'], plotted])
    catalog = [{
        'value_type': name,
        'puzzle_count': len(typed.get(name, [])),
        'meaning': meaning,
    } for name, meaning in sorted(definitions.items())]

    plt.rcParams.update({'font.size': 10, 'axes.spines.top': False, 'axes.spines.right': False})
    high = [r for r in records if r['n'] >= 67]
    fig, ax = plt.subplots(2, 3, figsize=(15, 8), layout='constrained')
    for field in ('k', 'R1', 'R2', 'D1', 'Delta2'):
        ax[0, 0].plot(
            [r['n'] for r in records],
            [math.log2(r[field]) if r[field] > 0 else np.nan for r in records],
            '.-', label=field, ms=3,
        )
    ax[0, 0].set(title='Raw magnitudes grow with puzzle size', xlabel='Puzzle N', ylabel='log2(value)')
    ax[0, 0].legend(ncol=3, fontsize=8)
    specifications = [
        ('key_position', 'Key position within its interval'),
        ('R2_normalized', 'R2 / 2^(N/9)'),
        ('D1_ratio', 'D1 / R1²'),
        ('Delta2_ratio', 'Delta2 / R2²'),
        ('public_x_normalized', 'Public x / field prime'),
    ]
    for axes, (field, title) in zip(ax.flat[1:], specifications):
        selected = [r for r in records if field in r]
        axes.scatter(
            [r['n'] for r in selected],
            [r[field] for r in selected],
            s=18,
            c=['#176b9a' if r['n'] >= 67 else '#b6c9d5' for r in selected],
        )
        axes.set(title=title, xlabel='Puzzle N')
        if field != 'R2_normalized':
            axes.set_ylim(-.04, 1.04)
    fig.suptitle(f'Known puzzle values | {len(records)} keys | darker points: N ≥ 67', fontsize=16)
    for suffix in ('png', 'svg'):
        fig.savefig(OUT / f'overview.{suffix}', dpi=150)
    plt.close(fig)

    features = [
        'key_position', 'R1_normalized', 'R2_normalized', 'D1_ratio', 'Delta2_ratio',
        'C1', 'C2', 'public_x_normalized', 'public_y_normalized', 'hash160_normalized',
        'popcount_fraction', 'GLV_a_signed_norm', 'GLV_b_signed_norm',
    ]
    complete = [r for r in high if all(field in r and jfloat(r[field]) is not None for field in features)]
    matrix = np.array([[float(r[field]) for field in features] for r in complete], dtype=float)
    pairs = []
    tests = len(features) * (len(features) - 1) // 2
    if len(complete) >= 3:
        corr, pvals = spearmanr(matrix, axis=0)
        corr = np.array(corr, dtype=float)
        pvals = np.array(pvals, dtype=float)
        algebraic = {'key_position', 'R1_normalized', 'R2_normalized'}
        for i in range(len(features)):
            for j in range(i + 1, len(features)):
                rho = jfloat(corr[i, j])
                p_raw = jfloat(pvals[i, j])
                pairs.append({
                    'type_x': features[i],
                    'type_y': features[j],
                    'sample_count': len(complete),
                    'spearman_rho': rho,
                    'approx_p': p_raw,
                    'bonferroni_p': None if p_raw is None else min(1.0, p_raw * tests),
                    'known_algebraic_link': features[i] in algebraic and features[j] in algebraic,
                })
        labels = [
            'Key position', 'R1 scaled', 'R2 scaled', 'D1 ratio', 'Delta2 ratio', 'C1', 'C2',
            'Public x', 'Public y', 'HASH160', '1-bit fraction', 'GLV a', 'GLV b',
        ]
        fig, axes = plt.subplots(figsize=(12, 11), layout='constrained')
        im = axes.imshow(np.nan_to_num(corr, nan=0.0), vmin=-1, vmax=1, cmap='RdBu_r')
        axes.set_xticks(range(len(labels)), labels, rotation=45, ha='right')
        axes.set_yticks(range(len(labels)), labels)
        for i in range(len(labels)):
            for j in range(len(labels)):
                cell = jfloat(corr[i, j])
                text = '—' if cell is None else f'{cell:.2f}'
                axes.text(j, i, text, ha='center', va='center', fontsize=8,
                          color='white' if cell is not None and abs(cell) > .65 else '#202b36')
        fig.colorbar(im, ax=axes, label='Spearman rank correlation')
        axes.set_title(
            f'Normalized relationships | {len(complete)} known keys, N ≥ 67\n'
            'Exploratory; algebraic correlations are not predictors',
            pad=18,
        )
        for suffix in ('png', 'svg'):
            fig.savefig(OUT / f'relationships.{suffix}', dpi=150)
        plt.close(fig)
    csv_write(OUT / 'relationships.csv', sorted(
        pairs, key=lambda row: abs(row['spearman_rho'] or 0), reverse=True,
    ))

    if high:
        fig, axs = plt.subplots(1, 3, figsize=(15, 4.8), layout='constrained')
        for axes, x, y, title in zip(
            axs,
            ['key_position', 'Delta2_ratio', 'public_x_normalized'],
            ['R2_normalized', 'D1_ratio', 'key_position'],
            ['Expected algebraic relationship', 'Remainder relationship', 'Public coordinate versus key position'],
        ):
            selected = [r for r in high if x in r and y in r]
            sc = axes.scatter(
                [r[x] for r in selected], [r[y] for r in selected],
                c=[r['n'] for r in selected], cmap='viridis', s=45,
            )
            for r in selected:
                axes.annotate(str(r['n']), (r[x], r[y]), xytext=(3, 3), textcoords='offset points', fontsize=7)
            axes.set(xlabel=x, ylabel=y, title=title)
        fig.colorbar(sc, ax=axs, label='Puzzle N', shrink=.8)
        for suffix in ('png', 'svg'):
            fig.savefig(OUT / f'pair_plots.{suffix}', dpi=150)
        plt.close(fig)

    payload = {
        'generated_at': datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'),
        'typed': {name: rows for name, rows in typed.items()},
        'definitions': definitions,
        'catalog': catalog,
        'relationships': sorted(pairs, key=lambda row: abs(row['spearman_rho'] or 0), reverse=True),
        'archive': archive_plot,
        'skipped_archive_groups': skipped_archive_groups,
    }
    template = (ROOT / 'checks/value_atlas_template.html').read_text()
    if '__DATA__' not in template:
        raise SystemExit('value_atlas_template.html is missing the __DATA__ placeholder')
    embedded = json.dumps(payload, separators=(',', ':'), allow_nan=False).replace('<', '\\u003c')
    (OUT / 'explorer.html').write_text(template.replace('__DATA__', embedded))

    notable = [
        row for row in pairs
        if not row['known_algebraic_link']
        and row['bonferroni_p'] is not None
        and row['bonferroni_p'] < 0.05
    ]
    result = {
        'puzzle_rows': len(targets),
        'known_keys': len(records),
        'canonical_values': len(values),
        'plottable_types': len(typed),
        'source_files': len(sources),
        'saved_scalar_leaves': leaf_count,
        'numeric_groups': len(groups),
        'archive_groups_in_explorer': sum(len(fields) for fields in archive_plot.values()),
        'skipped_archive_groups': skipped_archive_groups,
        'kinds': dict(counts),
        'parse_errors': errors,
        'high_n_sample_count': len(complete),
        'exploratory_comparisons': tests,
        'non_algebraic_pairs_adjusted_p_below_005': notable,
        'scope': (
            'All top-level output/*.json, saved band-shard summaries, prior ctheory check stdout JSON; '
            'nested unrelated scans and binaries excluded. Large archive groups remain in CSV only.'
        ),
        'limitations': [
            'Historical exports may duplicate or contradict one another; archive observations are not independent.',
            'Only canonical known puzzles used for correlations; no predicted #140 key inserted.',
            'P-values approximate and exploratory, with Bonferroni across displayed pairs.',
            'Exact individual values retained; Decimal aggregate arithmetic uses 28-digit context.',
            'Plot coordinates rounded to floating point; CSV value strings preserve input values.',
        ],
    }
    (OUT / 'summary.json').write_text(json.dumps(result, indent=2, allow_nan=False) + '\n')
    print(json.dumps(result, indent=2, allow_nan=False))


if __name__ == '__main__':
    main()
