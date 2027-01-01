"""Install only from production PyPI into a new venv and exercise public examples."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import subprocess
import sys
import urllib.request
import venv

p = argparse.ArgumentParser(description=__doc__)
p.add_argument('--version', required=True)
p.add_argument('--work', required=True, type=Path)
p.add_argument('--output', required=True, type=Path)
args = p.parse_args()
work = args.work.resolve()
if work.exists() and any(work.iterdir()):
    p.error('--work must be a new or empty directory')
work.mkdir(parents=True, exist_ok=True)
envdir = work / 'env'
venv.EnvBuilder(with_pip=True).create(envdir)
python = envdir / ('Scripts/python.exe' if os.name == 'nt' else 'bin/python')
clean = work / 'outside-checkout'
clean.mkdir()
package = 'gas-facility-robot-sim==' + args.version

def run(arguments):
    result = subprocess.run([str(python), '-I', *arguments], cwd=clean, check=True, capture_output=True, text=True, encoding='utf-8')
    return result.stdout

run(['-m', 'pip', '--isolated', 'install', '--no-cache-dir', '--index-url', 'https://pypi.org/simple', package])
downloads = work / 'downloaded-from-pypi'
downloads.mkdir()
run(['-m', 'pip', '--isolated', 'download', '--no-cache-dir', '--no-deps', '--index-url', 'https://pypi.org/simple', '--dest', str(downloads), package])
request = urllib.request.Request('https://pypi.org/pypi/gas-facility-robot-sim/' + args.version + '/json', headers={'User-Agent': 'gas-facility-registry-verification'})
with urllib.request.urlopen(request, timeout=30) as response:
    registry = json.load(response)
wheel = next(downloads.glob('*.whl'))
expected = next(item for item in registry['urls'] if item['filename'] == wheel.name)
digest = hashlib.sha256(wheel.read_bytes()).hexdigest()
assert digest == expected['digests']['sha256'], 'PyPI wheel hash mismatch'
code = '''
import importlib.metadata as md,json,sys
from pathlib import Path
from gas_facility_robot_sim import __version__,archive_root,facility_catalog,load_trials,summarize_trials,verify_archive,write_report
assert __version__ == sys.argv[1]
assert archive_root().name == '_bundle'
assert archive_root().is_relative_to(Path(sys.prefix))
assert md.requires('gas-facility-robot-sim') in (None, [])
r = summarize_trials(load_trials())
assert r['paired_comparisons'] == 780
assert r['majority_fused_detected'] == {'fixed':224,'adaptive':224}
assert r['procedure_confirmed'] == 632 and r['verified_3d_approaches'] == 441
assert len(facility_catalog()) == 5 and verify_archive()['ok']
report = write_report('registry-example.html')
assert report.read_text(encoding='utf-8').count('data:image/png;base64,') == 15
assert 'mujoco' not in sys.modules and 'onnxruntime' not in sys.modules
print(json.dumps({'version':__version__,'paired_comparisons':780,'majority_fused_detected':r['majority_fused_detected'],'procedure_confirmed':632,'verified_3d_approaches':441,'facilities':5,'report_embedded_images':15,'physics_runtime_imported':False,'payload_hashes_valid':True}))
'''
example = json.loads(run(['-c', code, args.version]))
cli = run(['-m', 'gas_facility_robot_sim', '--version']).strip()
assert cli == args.version
proof = {'registry': 'https://pypi.org/simple', 'package': 'gas-facility-robot-sim', 'version': args.version,
         'python': platform.python_version(), 'platform': platform.system(), 'fresh_venv': True,
         'source_checkout_used_for_import': False, 'pip_cache_used': False,
         'wheel': wheel.name, 'pypi_file_url': expected['url'], 'sha256': digest,
         'pypi_digest_matches': True, 'cli_version': cli, 'example': example}
args.output.parent.mkdir(parents=True, exist_ok=True)
args.output.write_text(json.dumps(proof, indent=2) + '\n', encoding='utf-8')
print(json.dumps(proof, indent=2))
