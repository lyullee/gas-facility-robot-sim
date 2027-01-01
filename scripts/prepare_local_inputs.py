"""Copy reviewed synthetic inputs into a new work directory, never the originals."""
import argparse
import json
from pathlib import Path
import shutil

ROOT = Path(__file__).resolve().parents[1]
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--work', required=True, type=Path, help='NEW/empty directory mounted as /data in the external runtime')
args = parser.parse_args()
work = args.work.resolve()
if work.exists() and any(work.iterdir()):
    parser.error('--work must be empty; refusing to overwrite a previous experiment')
if work == ROOT or work in ROOT.parents or (ROOT / 'data') in work.parents:
    parser.error('--work must not overwrite repository inputs')
work.mkdir(parents=True, exist_ok=True)
target = work / 'rotterdam'
target.mkdir()
shutil.copytree(ROOT / 'research', target / 'review-v3', ignore=shutil.ignore_patterns('__pycache__'))
v5 = target / 'gas-facilities-v5'
shutil.copytree(ROOT / 'data/facilities', v5)
datasets = {}
for p in sorted(v5.iterdir()):
    if not p.is_dir():
        continue
    external = '/data/rotterdam/gas-facilities-v5/' + p.name
    datasets[p.name] = {'root': external, 'run': external + '/run'}
(v5 / 'datasets.json').write_text(json.dumps(datasets, indent=2), encoding='utf-8')
print(json.dumps({'work': str(work), 'next': 'Mount this directory at /data in an independently installed runtime. No physics has run.'}, indent=2))
