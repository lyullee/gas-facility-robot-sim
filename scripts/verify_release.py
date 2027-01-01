"""Offline artifact checks. Not a legal opinion or an exhaustive secret detector."""
import ast
import hashlib
import itertools
import json
from pathlib import Path
import re
import sys
import xml.etree.ElementTree as ET
import zipfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
from summarize_results import summarize, FACILITIES

FORBIDDEN = {'.onnx', '.pt', '.pth', '.mjb', '.so', '.dll', '.exe', '.vhdx', '.fbx', '.ifc', '.stl', '.obj', '.dae', '.gltf', '.bin', '.ttf', '.otf', '.woff', '.woff2', '.pem', '.key', '.pdf', '.docx', '.zip', '.7z'}
TEXT = {'.py', '.cpp', '.md', '.json', '.csv', '.yml', '.yaml', '.txt', '.toml', '.cff'}
SECRET_PATTERNS = [re.compile(x) for x in (
    r'-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----',
    r'gh[pousr]_[A-Za-z0-9]{30,}', r'github_pat_[A-Za-z0-9_]{50,}',
    r'AKIA[0-9A-Z]{16}', r'hf_[A-Za-z0-9]{30,}', r'sk-[A-Za-z0-9_-]{32,}',
)]


def generated_path(relative):
    return any(x in relative.parts for x in ('.git', '__pycache__', 'work', 'build', 'dist', '.venv', '.pytest_cache', 'wheelhouse')) or any(x.endswith('.egg-info') for x in relative.parts)


def verify(root=ROOT):
    errors, checked = [], 0
    for p in sorted(root.rglob('*')):
        relative = p.relative_to(root)
        if generated_path(relative):
            continue
        if p.is_symlink():
            errors.append(f'symlink prohibited: {relative}'); continue
        if not p.is_file():
            continue
        checked += 1
        if relative.parts[0] in ('vendor', 'third_party', 'downloads', 'private'):
            errors.append(f'external/private directory prohibited: {relative}')
        if p.suffix.lower() in FORBIDDEN or p.name.endswith('.onnx.data') or p.name.startswith('.env'):
            errors.append(f'excluded artifact present: {relative}')
        if p.stat().st_size >= 20 * 1024 * 1024:
            errors.append(f'file >=20 MiB: {relative}')
        if p.suffix in TEXT:
            text = p.read_text(encoding='utf-8-sig')
            if any(pattern.search(text) for pattern in SECRET_PATTERNS):
                errors.append(f'potential credential: {relative}')
            if re.search(r'[A-Za-z]:[/\\]Users[/\\]', text):
                errors.append(f'personal absolute home path: {relative}')
        if p.suffix == '.py':
            ast.parse(p.read_text(encoding='utf-8-sig'), filename=str(relative))
        if p.suffix == '.xml':
            tree = ET.parse(p)
            if relative.parts[:2] == ('data', 'facilities') and tree.findall('.//include'):
                errors.append(f'facility unexpectedly includes external XML: {relative}')
        if p.suffix == '.npz':
            with zipfile.ZipFile(p) as archive:
                if archive.testzip() is not None:
                    errors.append(f'corrupt NPZ archive: {relative}')
    manifest = json.loads((root / 'release-manifest.json').read_text(encoding='utf-8-sig'))
    expected_paths = set()
    for row in manifest['files']:
        p = root / row['path']; expected_paths.add(row['path'])
        if not p.is_file() or hashlib.sha256(p.read_bytes()).hexdigest() != row['sha256']:
            errors.append(f'hash mismatch or missing: {row["path"]}')
    actual_paths = {p.relative_to(root).as_posix() for p in root.rglob('*') if p.is_file() and not generated_path(p.relative_to(root)) and p.name != 'release-manifest.json'}
    if actual_paths != expected_paths:
        errors.append('release manifest file set mismatch')
    records = json.loads((root / 'data/results/paired-results-enriched.json').read_text(encoding='utf-8-sig'))
    expected = set()
    for facility in FACILITIES:
        sources = json.loads((root / f'data/facilities/{facility}/run/selected-sources.json').read_text(encoding='utf-8-sig'))
        assert len(sources) == 12
        expected.update(itertools.product([facility], ['go2', 'g1'], [s['scenario'] for s in sources] + ['none'], ['metec-se', 'metec-nw'], [17, 43, 89]))
    keys = [(r['facility'], r['robot'], r['scenario'], r['wind'], r['seed']) for r in records]
    if len(keys) != len(set(keys)) or set(keys) != expected:
        errors.append('incomplete or duplicated experiment matrix')
    if any(r.get('truth_used_by_planner', r.get('protocol', {}).get('truth_used_by_planner')) is not False for r in records):
        errors.append('unexpected truth-used-by-planner marker')
    source_manifest = json.loads((root / 'data/results/run-manifest.json').read_text(encoding='utf-8-sig'))
    omitted = json.loads((root / 'docs/evidence/omitted-runtime-inputs.json').read_text(encoding='utf-8-sig'))['files']
    omitted_by_path = {r['path']: r for r in omitted}
    encountered_omissions = set()
    for row in source_manifest['files']:
        if row['role'] == 'unchanged_v5_input':
            rel = row['path'].split('/gas-facilities-v5/', 1)[1]
            if rel in omitted_by_path:
                if row['sha256'] != omitted_by_path[rel]['sha256']:
                    errors.append('omission manifest differs from original input hash: ' + rel)
                encountered_omissions.add(rel)
                continue
            p = root / 'data/facilities' / rel
            if not p.exists() or hashlib.sha256(p.read_bytes()).hexdigest() != row['sha256']:
                errors.append('original experiment input hash differs: ' + rel)
    if encountered_omissions != set(omitted_by_path):
        errors.append('unaccounted omitted input declarations')
    summary = summarize(root)
    expected_counts = {'paired_comparisons': 780, 'positive_pairs': 720, 'negative_pairs': 60, 'majority_detection_conditions': 240, 'procedure_confirmed': 632, 'verified_3d_approaches': 441, 'episode_index_rows': 1560, 'paired_alarm_mismatches': 0}
    for key, value in expected_counts.items():
        if summary[key] != value:
            errors.append(f'aggregate mismatch: {key}')
    if summary['majority_fused_detected'] != {'fixed': 224, 'adaptive': 224} or summary['false_alarms'] != {'fixed': 0, 'adaptive': 0}:
        errors.append('detection aggregate mismatch')
    return {'ok': not errors, 'checked_files': checked, 'manifest_files': len(expected_paths), 'matrix_pairs': len(keys), 'declared_omitted_wind_caches': len(encountered_omissions), 'errors': errors}


if __name__ == '__main__':
    result = verify()
    print(json.dumps(result, ensure_ascii=False, indent=2))
    raise SystemExit(0 if result['ok'] else 1)
