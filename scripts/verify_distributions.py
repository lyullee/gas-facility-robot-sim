"""Verify release hashes and exact reviewed source/data inside wheel and sdist."""
from email.parser import BytesParser
import hashlib
import json
from pathlib import Path
import sys
import tarfile
import tomllib
import zipfile

root = Path(__file__).resolve().parents[1]
folder = Path(sys.argv[1])
tag = sys.argv[2]
version = tomllib.loads((root / 'pyproject.toml').read_text(encoding='utf-8-sig'))['project']['version']
assert tag == 'v' + version, 'Version/tag mismatch'
manifest = json.loads((root / 'release-manifest.json').read_text(encoding='utf-8-sig'))
checksums = {}
for line in (folder / 'SHA256SUMS').read_text(encoding='utf-8-sig').splitlines():
    digest, name = line.split(None, 1)
    name = name.strip().lstrip('*')
    assert Path(name).name == name, 'Invalid artifact name'
    checksums[name] = digest
artifacts = [*folder.glob('*.whl'), *folder.glob('*.tar.gz')]
assert len(artifacts) == 2 and set(checksums) == {p.name for p in artifacts}
for p in artifacts:
    assert hashlib.sha256(p.read_bytes()).hexdigest() == checksums[p.name], 'Artifact digest mismatch'
wheel = next(folder.glob('*.whl'))
with zipfile.ZipFile(wheel) as z:
    assert z.testzip() is None
    metadata_path = next(n for n in z.namelist() if n.endswith('.dist-info/METADATA'))
    metadata = BytesParser().parsebytes(z.read(metadata_path))
    assert metadata['Name'] == 'gas-facility-robot-sim' and metadata['Version'] == version
    assert metadata['License-Expression'] == 'GPL-3.0-only' and not metadata.get_all('Requires-Dist')
    assert not any(n.endswith(('.onnx', '.so', '.dll', '.ttf', '.otf', '.ifc')) for n in z.namelist())
    prefix = 'gas_facility_robot_sim/_bundle/'
    assert z.read(prefix + 'release-manifest.json') == (root / 'release-manifest.json').read_bytes()
    for item in manifest['files']:
        assert hashlib.sha256(z.read(prefix + item['path'])).hexdigest() == item['sha256'], item['path']
with tarfile.open(next(folder.glob('*.tar.gz')), 'r:gz') as t:
    top = t.getmembers()[0].name.split('/')[0] + '/'
    for item in manifest['files']:
        f = t.extractfile(top + item['path'])
        assert f is not None and hashlib.sha256(f.read()).hexdigest() == item['sha256'], item['path']
print(json.dumps({'verified_distributions': 2, 'version': version, 'reviewed_files_per_distribution': len(manifest['files']), 'external_engine_or_weights_bundled': False}))
