"""Read-only presence/hash checks of a separately installed research runtime."""
import hashlib
import importlib.metadata as md
import json
from pathlib import Path

root = Path(__file__).resolve().parents[1]
required = ['/opt/gaden/include/gaden/RunningSimulation.hpp', '/opt/build/gaden/libgaden.so',
            '/opt/unitree/unitree_robots/go2/go2.xml', '/opt/unitree/unitree_robots/g1/g1_29dof.xml',
            '/opt/bridge/gaden_bridge.cpp', '/app/mission.py']
rows = [{'path': s, 'exists': Path(s).is_file()} for s in required]
expected = json.loads((root / 'environment/policy-hashes.json').read_text(encoding='utf-8-sig'))['policies']
for item in expected:
    p = Path(item['path'])
    actual = hashlib.sha256(p.read_bytes()).hexdigest() if p.is_file() else None
    rows.append({'path': str(p), 'exists': p.is_file(), 'hash_matches_recorded_policy': actual == item['sha256']})
versions = {}
for name in ['mujoco', 'onnxruntime', 'numpy', 'scipy', 'trimesh']:
    try:
        versions[name] = md.version(name)
    except md.PackageNotFoundError:
        versions[name] = None
ok = all(r['exists'] and r.get('hash_matches_recorded_policy', True) for r in rows) and all(versions.values())
print(json.dumps({'runtime_presence_and_policy_hashes_ok': ok, 'files': rows, 'versions': versions,
                  'licensing': 'Presence checks do not clear DDA or authorize redistribution of any external runtime.'}, indent=2))
raise SystemExit(0 if ok else 1)
