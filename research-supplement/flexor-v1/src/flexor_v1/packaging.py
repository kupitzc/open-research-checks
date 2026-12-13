"""Preserving portable source/results exports with coherent SQLite copies."""
from __future__ import annotations

from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import shutil
import sqlite3
import stat
import time
from urllib.parse import unquote
import zipfile

from .errors import FlexorError
from .inspector import generate_inspector

PROJECT_ROOT = Path(__file__).resolve().parents[2]
ALLOWED_DIRS = {'src', 'tests', 'fixtures', 'examples', 'references', 'configs', 'docs', 'scripts', 'runs'}
EXCLUDED_DIRS = {'.git', '.venv', 'venv', 'env', '__pycache__', '.pytest_cache', '.mypy_cache', '.ruff_cache',
                 'node_modules', 'models', 'weights', 'cache', 'caches', 'downloads', 'temp', 'tmp', 'exports', 'dist', 'build',
                 'packaging_test_artifacts'}
EXCLUDED_EXTENSIONS = {'.pyc', '.pyo', '.gguf', '.safetensors', '.pt', '.pth', '.ckpt', '.bin', '.zip', '.7z', '.tar', '.gz', '.exe', '.dll', '.so', '.pem', '.key', '.p12', '.pfx'}
SECRET_NAMES = re.compile(r'(^\.env($|\.)|^browser_sessions$|(^|[_\-.])(credentials?|secrets?|passwords?|api[_-]?keys?|access[_-]?tokens?|refresh[_-]?tokens?|cookies?)([_\-.]|$))', re.I)
TOP_EXTENSIONS = {'.md', '.txt', '.json', '.jsonl', '.toml', '.lock', '.html', '.ps1', '.sh', '.py', '.yaml', '.yml', '.csv'}


def _hash(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b''):
            h.update(block)
    return h.hexdigest()


def _canonical(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(',', ':'), allow_nan=False).encode('utf-8')


def _within(path, root):
    try:
        path.relative_to(root)
        return True
    except ValueError:
        return False


def _safe_zip_path(name):
    if '\\' in name or ':' in name or '\x00' in name:
        return False
    p = PurePosixPath(name)
    return not p.is_absolute() and bool(p.parts) and all(part not in ('..', '.', '') for part in p.parts)


def _excluded(relative, is_directory=False):
    if any(part in EXCLUDED_DIRS for part in relative.parts):
        return 'runtime/cache/environment/nested export or temporary packaging-test artifact'
    if any(SECRET_NAMES.search(part) for part in relative.parts):
        return 'sensitive/account filename excluded without reading'
    if is_directory:
        return None
    if relative.name.endswith(('-wal', '-shm', '-journal')):
        return 'SQLite sidecar omitted; database is exported by coherent backup'
    if relative.suffix.lower() in EXCLUDED_EXTENSIONS:
        return 'model/binary/archive/runtime asset excluded'
    if len(relative.parts) == 1 and relative.suffix.lower() not in TOP_EXTENSIONS:
        return 'root file is not in the source/documentation allowlist'
    return None


def _source_files(root, max_file_bytes):
    selected, excluded = [], []
    for current, directories, files in os.walk(root, followlinks=False):
        current = Path(current)
        keep = []
        for name in sorted(directories):
            path = current / name
            rel = path.relative_to(root)
            reason = 'symlink excluded without following' if path.is_symlink() else _excluded(rel, True)
            if len(rel.parts) == 1 and name not in ALLOWED_DIRS:
                reason = reason or 'directory outside the declared source/results allowlist'
            if reason:
                excluded.append({'path': rel.as_posix(), 'reason': reason, 'directory': True})
            else:
                keep.append(name)
        directories[:] = keep
        for name in sorted(files):
            path = current / name
            rel = path.relative_to(root)
            reason = 'symlink excluded without following' if path.is_symlink() else _excluded(rel)
            if not reason and not path.is_file():
                reason = 'non-regular file excluded'
            if not reason and path.stat().st_size > max_file_bytes:
                reason = f'file exceeds configured lightweight limit {max_file_bytes} bytes'
            if reason:
                excluded.append({'path': rel.as_posix(), 'reason': reason, 'directory': False})
            else:
                selected.append((path, rel))
    return selected, excluded


def _new_destination(output):
    base = Path(output).resolve()
    if base.exists() and not base.is_dir():
        raise FlexorError('export_not_directory', 'Export destination exists and is not a directory')
    if not base.exists():
        base.mkdir(parents=True)
        return base
    if not any(base.iterdir()):
        return base
    stamp = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')
    destination = base / ('export_' + stamp)
    number = 1
    while destination.exists():
        destination = base / (f'export_{stamp}_{number:02d}')
        number += 1
    destination.mkdir()
    return destination


def _sqlite_backup(source, destination):
    # URI mode=ro does not change journal mode or source schema. SQLite's backup
    # API reads a coherent committed state, including committed WAL contents.
    started = time.monotonic()
    src = sqlite3.connect(source.as_uri() + '?mode=ro', uri=True, timeout=10)
    dst = sqlite3.connect(destination)
    try:
        def progress(status, remaining, total):
            if time.monotonic() - started > 30:
                raise FlexorError('sqlite_export_timeout', 'Database backup exceeded its 30-second budget', 'failed')
        src.backup(dst, pages=256, progress=progress, sleep=0.01)
        check = dst.execute('PRAGMA integrity_check').fetchall()
        if check != [('ok',)]:
            raise FlexorError('sqlite_export_integrity', 'Copied database failed SQLite integrity_check', 'failed', {'result': check})
        return {'method': 'sqlite_readonly_backup', 'integrity_check': 'ok'}
    finally:
        dst.close()
        src.close()


def _copy(source, destination):
    destination.parent.mkdir(parents=True, exist_ok=True)
    if destination.exists():
        raise FlexorError('export_collision', f'Export refuses to overwrite {destination.name}')
    if source.suffix.lower() in {'.sqlite3', '.sqlite', '.db'}:
        receipt = _sqlite_backup(source, destination)
    else:
        before = source.stat()
        shutil.copy2(source, destination)
        after = source.stat()
        if before.st_size != after.st_size or before.st_mtime_ns != after.st_mtime_ns:
            raise FlexorError('source_changed_during_export', f'Source changed while copying {source.name}; preserve this partial export and retry a new destination', 'stale')
        receipt = {'method': 'byte_copy', 'source_sha256': _hash(source)}
        if _hash(destination) != receipt['source_sha256']:
            raise FlexorError('export_hash_mismatch', f'Copied bytes differ for {source.name}', 'failed')
    return receipt


def _rebase_return_links(source, destination, root):
    """Rebase the convenient top-level copy; original source copy is unchanged."""
    original = source.read_text(encoding='utf-8')
    changes, unresolved = [], []
    top_level = {'OPEN_ME_FIRST.html', 'RETURN_FOR_MIRA.md', 'external_assets.json', 'EXPORT_MANIFEST.json', 'handoff_summary.json', 'export_receipt.json', 'export_run_manifest.json', 'Flexor_V1_source_results.zip'}
    def target(value):
        angle = value.startswith('<') and value.endswith('>')
        raw = value[1:-1] if angle else value
        if not raw or raw.startswith('#') or re.match(r'^[a-z][a-z0-9+.-]*:', raw, re.I):
            return value
        path_part, separator, fragment = raw.partition('#')
        if path_part in top_level or path_part.startswith('flexor_v1/'):
            return value
        path = Path(unquote(path_part))
        resolved = (source.parent / path).resolve() if not path.is_absolute() else path.resolve()
        if not _within(resolved, root):
            unresolved.append({'target': raw, 'reason': 'link outside portable project; unchanged'})
            return value
        relative = resolved.relative_to(root)
        if _excluded(relative):
            unresolved.append({'target': raw, 'reason': 'link target excluded by export policy; unchanged'})
            return value
        if not resolved.exists():
            unresolved.append({'target': raw, 'reason': 'target missing in source tree; portable prefix retained for visibility'})
        replacement = 'flexor_v1/' + relative.as_posix() + (separator + fragment if separator else '')
        if angle or ' ' in replacement:
            replacement = '<' + replacement + '>'
        changes.append({'before': value, 'after': replacement})
        return replacement
    # Preserve link titles and labels. Fenced shell commands are left alone.
    pieces = re.split(r'(```[\s\S]*?```|~~~[\s\S]*?~~~)', original)
    for i in range(0, len(pieces), 2):
        pieces[i] = re.sub(r'(\]\()(<[^>]+>|[^\s)]+)([^)]*\))', lambda m: m[1] + target(m[2]) + m[3], pieces[i])
        pieces[i] = re.sub(r'(^\s*\[[^\]]+\]:\s*)(<[^>]+>|\S+)', lambda m: m[1] + target(m[2]), pieces[i], flags=re.M)
    rebased = ''.join(pieces)
    destination.write_text(rebased, encoding='utf-8')
    return {'method': 'markdown_link_rebase_of_convenience_copy', 'source_sha256': _hash(source), 'link_changes': changes, 'unresolved_links': unresolved}


def _summary_for(run, root, supplied):
    if supplied is not None:
        if isinstance(supplied, dict):
            return supplied
        p = Path(supplied).resolve()
        if not _within(p, root) or p.suffix != '.json' or SECRET_NAMES.search(p.name):
            raise FlexorError('summary_outside_scope', 'Handoff summary must be a JSON file within the scoped project')
        return json.loads(p.read_text(encoding='utf-8'))
    candidates = [run / 'handoff_summary.json', root / 'handoff_summary.json']
    for p in candidates:
        if p.is_file():
            return json.loads(p.read_text(encoding='utf-8'))
    return {'status': 'unverified', 'reason': 'No handoff_summary.json was supplied. Packaging does not infer completion.',
            'commands': {}, 'capabilities': [], 'verification': {}, 'demonstrations': [],
            'limitations': ['No completion or test verdict is inferred from an export operation.'],
            'paths': {'selected_run': str(run), 'project': str(root)}}


def verify_export(package_directory, archive_path=None):
    """Check path safety, CRC, manifest hashes and file-set agreement."""
    destination = Path(package_directory).resolve()
    manifest_path = destination / 'EXPORT_MANIFEST.json'
    manifest = json.loads(manifest_path.read_text())
    expected = {entry['path']: entry for entry in manifest['files']}
    for name, entry in expected.items():
        if not _safe_zip_path(name):
            raise FlexorError('unsafe_manifest_path', f'Unsafe export manifest path: {name}', 'failed')
        path = destination / name
        if not path.is_file() or path.is_symlink() or _hash(path) != entry['sha256'] or path.stat().st_size != entry['bytes']:
            raise FlexorError('manifest_verification_failed', f'File/hash mismatch: {name}', 'failed')
    archive = Path(archive_path) if archive_path else destination / manifest['archive_name']
    with zipfile.ZipFile(archive) as zf:
        names = zf.namelist()
        if len(names) != len(set(names)) or any(not _safe_zip_path(name) for name in names):
            raise FlexorError('unsafe_zip_path', 'ZIP contains unsafe or duplicate entry paths', 'failed')
        if set(names) != set(expected) | {'EXPORT_MANIFEST.json'}:
            raise FlexorError('zip_manifest_mismatch', 'ZIP file set differs from its export manifest', 'failed')
        if any(stat.S_ISLNK(info.external_attr >> 16) for info in zf.infolist()):
            raise FlexorError('zip_symlink', 'ZIP contains a symlink entry', 'failed')
        bad = zf.testzip()
        if bad is not None:
            raise FlexorError('zip_crc_failure', f'ZIP CRC failed: {bad}', 'failed')
        for name, entry in expected.items():
            if hashlib.sha256(zf.read(name)).hexdigest() != entry['sha256']:
                raise FlexorError('zip_content_hash', f'ZIP content hash mismatch: {name}', 'failed')
        if hashlib.sha256(zf.read('EXPORT_MANIFEST.json')).hexdigest() != _hash(manifest_path):
            raise FlexorError('zip_manifest_hash', 'ZIP manifest bytes differ from disk', 'failed')
    return {'status': 'verified', 'manifest_files': len(expected), 'zip_entries': len(names), 'crc': 'passed',
            'path_safety': 'passed', 'content_hashes': 'passed', 'archive_sha256': _hash(archive), 'manifest_sha256': _hash(manifest_path), 'archive_bytes': archive.stat().st_size}


def export_run(run, output, *, project_root=None, summary=None, max_file_bytes=32 * 1024 * 1024):
    """Export only this project; never claim the mission itself is complete."""
    root = Path(project_root or PROJECT_ROOT).resolve()
    run = Path(run).resolve()
    if run.is_file():
        if run.name != 'handoff_summary.json':
            raise FlexorError('invalid_run_path', 'Run file must be handoff_summary.json')
        summary = summary if summary is not None else run
        run = run.parent
    if not root.is_dir() or not run.is_dir() or not _within(run, root):
        raise FlexorError('run_outside_scope', 'Run must be an existing directory inside the scoped project')
    output = Path(output).resolve()
    if _within(output, root):
        raise FlexorError('recursive_export', 'Export destination must be outside the source project tree')
    if not isinstance(max_file_bytes, int) or isinstance(max_file_bytes, bool) or max_file_bytes < 1:
        raise FlexorError('invalid_export_budget', 'Lightweight file limit must be a positive integer')
    selected, exclusions = _source_files(root, max_file_bytes)
    handoff = _summary_for(run, root, summary)
    destination = _new_destination(output)
    receipts = {}
    try:
        for source, relative in selected:
            target = destination / 'flexor_v1' / relative
            receipts[target.relative_to(destination).as_posix()] = _copy(source, target)
        for name in ['RETURN_FOR_MIRA.md', 'external_assets.json']:
            source = root / name
            if not source.is_file():
                source = run / name
            if source.is_file() and not source.is_symlink() and not _excluded(source.relative_to(root)):
                receipts[name] = _copy(source, destination / name)
                if name == 'RETURN_FOR_MIRA.md':
                    receipts[name] = _rebase_return_links(source, destination / name, root)
        if not (destination / 'external_assets.json').exists():
            assets = {'status': 'not_supplied', 'reason': 'No external_assets.json was present; runtime/model requirements must be checked before rerun.', 'model_weights_included': False, 'environments_included': False}
            (destination / 'external_assets.json').write_bytes(_canonical(assets) + b'\n')
            receipts['external_assets.json'] = {'method': 'explicit_missing_assets_receipt'}
        trace_inputs = {}
        for index, demo in enumerate(handoff.get('demonstrations', [])):
            if not isinstance(demo, dict):
                continue
            value = demo.get('trace', demo.get('trace_path'))
            if isinstance(value, str) and not Path(value).is_absolute() and not (root / value).is_file() and (run / value).is_file():
                trace_inputs[demo.get('id', demo.get('name', f'D{index+1}'))] = str((run / value).resolve())
        inspector = generate_inspector(handoff, destination / 'OPEN_ME_FIRST.html', traces=trace_inputs, base_dir=root)
        receipts['OPEN_ME_FIRST.html'] = {'method': 'offline_inspector_from_recorded_summary', 'trace_errors': inspector['trace_errors']}
        (destination / 'handoff_summary.json').write_bytes(_canonical(handoff) + b'\n')
        receipts['handoff_summary.json'] = {'method': 'supplied_summary_copy'}
        source_hashes = {name: _hash(destination / name) for name in receipts if name.startswith('flexor_v1/')}
        code_hashes = {k: v for k, v in source_hashes.items() if k.startswith('flexor_v1/src/')}
        config_hashes = {k: v for k, v in source_hashes.items() if k.startswith('flexor_v1/configs/') or k.endswith(('pyproject.toml', 'requirements.lock'))}
        aggregate = lambda values: hashlib.sha256(_canonical(values)).hexdigest()
        run_manifest = {'schema_version': '1.0.0', 'generated_utc': datetime.now(timezone.utc).isoformat(), 'artifact_status': 'prepared_for_verification',
                        'handoff_status': handoff.get('status', 'not supplied'), 'run_relative_path': run.relative_to(root).as_posix(),
                        'source_root': str(root), 'source_sha256': aggregate(source_hashes), 'code_sha256': aggregate(code_hashes), 'config_sha256': aggregate(config_hashes),
                        'source_file_count': len(source_hashes), 'code_files': code_hashes, 'config_files': config_hashes,
                        'no_completion_inferred': True, 'no_model_weights_or_environments': True,
                        'source_snapshot_rule': 'ordinary files checked for concurrent changes; each SQLite database copied as a coherent committed snapshot'}
        (destination / 'export_run_manifest.json').write_bytes(_canonical(run_manifest) + b'\n')
        receipts['export_run_manifest.json'] = {'method': 'export_source_config_hash_receipt'}
        entries = [{'path': name, 'bytes': (destination / name).stat().st_size, 'sha256': _hash(destination / name), **receipt} for name, receipt in sorted(receipts.items())]
        archive_name = 'Flexor_V1_source_results.zip'
        manifest = {'schema_version': '1.0.0', 'algorithm': 'sha256', 'archive_name': archive_name, 'files': entries, 'excluded': exclusions,
                    'max_file_bytes': max_file_bytes, 'excluded_self_references': ['EXPORT_MANIFEST.json', archive_name, 'export_receipt.json'],
                    'scope': 'only scoped Flexor source, documentation, reference seeds and lightweight own results; no canonical siblings',
                    'state': 'export transport object; Git source history is unchanged', 'archive_root': 'flexor_v1/ plus top-level handoff files'}
        (destination / 'EXPORT_MANIFEST.json').write_bytes(_canonical(manifest) + b'\n')
        archive = destination / archive_name
        with zipfile.ZipFile(archive, 'x', compression=zipfile.ZIP_DEFLATED, compresslevel=6) as zf:
            for name in sorted(receipts):
                if not _safe_zip_path(name):
                    raise FlexorError('unsafe_export_path', f'Unsafe path before archive write: {name}', 'failed')
                zf.write(destination / name, arcname=name)
            zf.write(destination / 'EXPORT_MANIFEST.json', arcname='EXPORT_MANIFEST.json')
        verification = verify_export(destination, archive)
        result = {'status': 'packaged', 'mission_status': handoff.get('status', 'not supplied'), 'package_directory': str(destination),
                  'archive': str(archive), 'inspector': str(destination / 'OPEN_ME_FIRST.html'), 'manifest': str(destination / 'EXPORT_MANIFEST.json'),
                  'included_files': len(entries), 'excluded_entries': len(exclusions), 'uncompressed_bytes': sum(x['bytes'] for x in entries),
                  'verification': verification, 'trace_errors': inspector['trace_errors'], 'previous_exports_preserved': True}
        (destination / 'export_receipt.json').write_bytes(_canonical(result) + b'\n')
        return result
    except Exception as exc:
        # Preserve partial outputs for diagnosis; never delete or overwrite them.
        failure = {'status': 'failed', 'error_type': type(exc).__name__, 'reason': str(exc), 'partial_directory': str(destination), 'preserved': True}
        (destination / 'EXPORT_FAILED.json').write_bytes(_canonical(failure) + b'\n')
        raise
