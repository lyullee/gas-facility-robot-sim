"""Refresh the file integrity manifest after reviewing intentional changes."""
import hashlib
import json
from pathlib import Path

root = Path(__file__).resolve().parents[1]
rows = []
for p in sorted(root.rglob('*')):
    rel = p.relative_to(root)
    if any(x in rel.parts for x in ('.git', '__pycache__', 'work', 'build', 'dist', '.venv', '.pytest_cache', 'wheelhouse')) or any(x.endswith('.egg-info') for x in rel.parts) or p.name == 'release-manifest.json':
        continue
    if p.is_symlink():
        raise SystemExit(f'Refusing a symlink: {rel}')
    if p.is_file():
        rows.append({'path': rel.as_posix(), 'bytes': p.stat().st_size, 'sha256': hashlib.sha256(p.read_bytes()).hexdigest()})
data = {'format': 'SHA-256 file inventory; not a legal clearance, signature, or full simulation replay', 'files': rows}
(root / 'release-manifest.json').write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
print(json.dumps({'manifest_files': len(rows), 'bytes': sum(r['bytes'] for r in rows)}))
