#!/usr/bin/env python3
"""Add measured serialization/heap/archive costs to an existing experiment.

Preserves original result files. This is a storage audit, not a new numerical
experiment or revised query policy. Reported old array-equivalent totals omitted
archive metadata and were lower bounds; corrected serialized totals are separate.
"""
from __future__ import annotations
from collections import defaultdict
import hashlib
import json
from pathlib import Path
import sys
import numpy as np
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))
from flexor_v1.representations import moments
from flexor_v1.representations._common import json_bytes


def deep_size(value, seen=None):
    seen = set() if seen is None else seen
    if id(value) in seen:
        return 0
    seen.add(id(value))
    n = sys.getsizeof(value)
    if isinstance(value, dict):
        n += sum(deep_size(k, seen) + deep_size(v, seen) for k, v in value.items())
    elif isinstance(value, (list, tuple)):
        n += sum(deep_size(v, seen) for v in value)
    return n


def write_shared_code_audit(directory):
    groups = {
        'sparse_query_shared_modules': ['src/flexor_v1/errors.py', 'src/flexor_v1/representations/__init__.py', 'src/flexor_v1/representations/_common.py', 'src/flexor_v1/representations/moments.py', 'src/flexor_v1/representations/payload_worker.py'],
        'exact_factor_shared_modules': ['src/flexor_v1/errors.py', 'src/flexor_v1/inference/__init__.py', 'src/flexor_v1/inference/_validation.py', 'src/flexor_v1/inference/finite.py'],
    }
    result = {'scope': 'First-party imported source files; shared installed Python/NumPy/SciPy binary/runtime costs remain separate. Source byte counts are not resident memory.',
              'correction': 'The original manifest source-byte aggregate included the comparison script and unused representation modules due to its filename filter. This audit separates actual query-module source files; original measurement is preserved.', 'groups': {}}
    for group, files in groups.items():
        entries = [{'file': f, 'bytes': (ROOT/f).stat().st_size, 'sha256': hashlib.sha256((ROOT/f).read_bytes()).hexdigest()} for f in files]
        result['groups'][group] = {'files': entries, 'source_bytes': sum(e['bytes'] for e in entries)}
    destination = Path(directory) / 'shared_code_audit.json'
    if destination.exists():
        raise SystemExit('Shared-code audit exists; preserve it.')
    destination.write_text(json.dumps(result, indent=2))
    return result


def main(directory):
    directory = Path(directory)
    rows = json.loads((directory / 'rows.json').read_text())
    inputs = {(x['family'], x['environment']): x for x in json.loads((directory / 'inputs.json').read_text())}
    audit = []
    groups = defaultdict(list)
    for row in rows:
        if row['status'] == 'failed':
            continue
        component = inputs[row['family'], row['environment']]['components'][str(row['revision'])]
        if row['variant'] == 'exact_factor':
            payload = dict(component, dtype='float64', shape=list(np.asarray(component['probabilities']).shape))
        else:
            payload = moments.encode(component, 1 if row['variant'] == 'marginal_only' else 2, {'model_revision': row['revision']})
            payload.pop('cost', None)
            for access in row.get('recovery', []):
                if access['resolved']:
                    payload['moments'][str(access['mask'])] = access['value']
                    payload['radii'][str(access['mask'])] = 0.0
            payload['loss']['missing'] = [m for m in range(2 ** len(component['axes'])) if str(m) not in payload['moments']]
            payload['loss']['recovery_used'] = bool(row.get('recovery'))
        archive = None
        if row['regime'] == 'recoverable' and row['variant'] != 'exact_factor':
            archive = dict(component, dtype='float64', shape=list(np.asarray(component['probabilities']).shape),
                           source_ref=f"model:{row['family']}:{row['environment']}:v{row['revision']}", anchor={'model_revision': row['revision']}, recovery_method='model_recompute')
        payload_wire = json_bytes(payload)
        archive_wire = json_bytes(archive) if archive else b''
        payload_heap = deep_size(json.loads(payload_wire))
        archive_heap = deep_size(json.loads(archive_wire)) if archive else 0
        item = {k: row[k] for k in ['family', 'environment', 'query', 'revision', 'regime', 'variant']}
        item.update(serialized_view_bytes=len(payload_wire), serialized_archive_bytes=len(archive_wire),
                    total_serialized_view_and_archive_bytes=len(payload_wire) + len(archive_wire),
                    decoded_python_view_heap_bytes=payload_heap, decoded_python_archive_heap_bytes=archive_heap,
                    total_decoded_python_heap_bytes=payload_heap + archive_heap,
                    original_array_equivalent_total_lower_bound=row['storage']['total_retained_bytes_without_shared_code'],
                    explicit_basis_bytes=0, implicit_basis_decoder='Boolean bit-mask convention in shared source')
        audit.append(item)
        groups[row['family'], row['regime'], row['variant']].append(item)
    summary = []
    for key, group in groups.items():
        item = dict(zip(['family', 'regime', 'variant'], key))
        for metric in ['serialized_view_bytes', 'serialized_archive_bytes', 'total_serialized_view_and_archive_bytes', 'decoded_python_view_heap_bytes', 'decoded_python_archive_heap_bytes', 'total_decoded_python_heap_bytes', 'original_array_equivalent_total_lower_bound']:
            item['mean_' + metric] = sum(x[metric] for x in group) / len(group)
        summary.append(item)
    manifest = json.loads((directory / 'manifest.json').read_text())
    result = {'method': 'reconstruct identical wire payload from recorded inputs/recovery receipts, count UTF-8 JSON and read-back Python heap; no outcomes changed',
              'correction': 'Original total_retained_bytes_without_shared_code counts numeric archive bytes but omits archive metadata/container and Python-object overhead. Treat that field as an array-equivalent lower bound, not physical total storage.',
              'shared_decoder_source_bytes': manifest['shared_decoder_source_bytes'],
              'basis_storage': 'Zero explicit basis arrays for these variants. The separately tested diffusion hierarchy charges all Q/R/B/C/D arrays in its cost receipt.',
              'excluded_from_per_view': ['shared installed Python/NumPy/SciPy binaries', 'immutable experimental receipts/logs', 'SQLite/container overhead absent from this comparison'],
              'rows': audit, 'summary': summary}
    destination = directory / 'storage_audit.json'
    if destination.exists():
        raise SystemExit('Storage audit already exists; choose a new report name instead of overwriting.')
    destination.write_text(json.dumps(result, indent=2))
    lines = ['# Storage audit and correction', '', result['correction'], '',
             'The table below measures actual serialized view and recovery archive bytes, including axis/domain/source/version metadata. Numeric-array equivalents and Python heap are separately available in storage_audit.json. Do not add serialized bytes to array-equivalent bytes: they are alternative representations of the same state.', '',
             '| Family | Access | Variant | Mean serialized view bytes | Mean serialized archive bytes | Mean total serialized bytes | Mean decoded Python heap bytes |',
             '|---|---|---|---:|---:|---:|---:|']
    for x in summary:
        lines.append(f"| {x['family']} | {x['regime']} | {x['variant']} | {x['mean_serialized_view_bytes']:.0f} | {x['mean_serialized_archive_bytes']:.0f} | {x['mean_total_serialized_view_and_archive_bytes']:.0f} | {x['mean_total_decoded_python_heap_bytes']:.0f} |")
    lines += ['', 'The scientific conclusion is unchanged: these small examples do not show a storage advantage for sparse views once their metadata and recovery source are included. Higher-order ambiguity also remains broad under the one-term greedy budget. All raw outcomes/failures and original reports were preserved.']
    (directory / 'STORAGE_AUDIT.md').write_text('\n'.join(lines) + '\n')
    write_shared_code_audit(directory)
    print(json.dumps({'audit': str(destination), 'rows': len(audit), 'summary_groups': len(summary)}))


if __name__ == '__main__':
    main(sys.argv[1])
