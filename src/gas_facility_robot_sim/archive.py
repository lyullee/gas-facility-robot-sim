"""Explicit data access and byte-integrity checking for source/wheel installs."""
import hashlib
import json
from pathlib import Path
from .analysis import FACILITIES


def archive_root(root=None):
    """Resolve an explicitly supplied project, checkout, or installed public bundle."""
    candidates = [Path(root)] if root is not None else [Path(__file__).parents[2], Path(__file__).parent / '_bundle']
    for candidate in candidates:
        if (candidate / 'data/results/paired-results-enriched.json').is_file() and (candidate / 'release-manifest.json').is_file():
            return candidate.resolve()
    raise FileNotFoundError('Public study data not found. Install a built wheel, use a source checkout, or pass root= explicitly.')


def load_trials(path=None, *, root=None):
    """Read a v6 JSON list. A supplied path overrides the bundled study archive."""
    path = Path(path) if path is not None else archive_root(root) / 'data/results/paired-results-enriched.json'
    records = json.loads(path.read_text(encoding='utf-8-sig'))
    if not isinstance(records, list):
        raise ValueError('Expected a JSON list of paired trial records')
    return records


def facility_catalog(*, root=None):
    """Return five source definitions and scene paths. Coordinates/lengths use m."""
    base = archive_root(root)
    result = []
    for name in FACILITIES:
        folder = base / 'data/facilities' / name
        result.append({'id': name,
                       'definition': json.loads((folder / 'facility-definition.json').read_text(encoding='utf-8-sig')),
                       'sources': json.loads((folder / 'run/selected-sources.json').read_text(encoding='utf-8-sig')),
                       'scene_path': str(folder / 'facility.glb'),
                       'collision_path': str(folder / 'collision.xml')})
    return result


def verify_archive(*, root=None):
    """Check the declared public payload; hashes are integrity checks, not signatures."""
    base = archive_root(root)
    manifest = json.loads((base / 'release-manifest.json').read_text(encoding='utf-8-sig'))
    errors = []
    for item in manifest['files']:
        p = base / item['path']
        if not p.resolve().is_relative_to(base) or p.is_symlink():
            errors.append('Invalid path: ' + item['path']); continue
        if not p.is_file() or hashlib.sha256(p.read_bytes()).hexdigest() != item['sha256']:
            errors.append('Missing or changed file: ' + item['path'])
    return {'ok': not errors, 'checked_files': len(manifest['files']), 'errors': errors}
