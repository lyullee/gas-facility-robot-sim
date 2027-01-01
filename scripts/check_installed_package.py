"""Run with an isolated interpreter, outside the checkout, after wheel install."""
import json
from pathlib import Path
import sys
import tempfile
from gas_facility_robot_sim import __version__, archive_root, facility_catalog, load_trials, summarize_trials, verify_archive, write_report

root = archive_root()
assert root.name == '_bundle', 'Expected wheel data, not a source-checkout fallback'
result = summarize_trials(load_trials())
assert result['paired_comparisons'] == 780 and result['procedure_confirmed'] == 632
assert result['majority_fused_detected'] == {'fixed': 224, 'adaptive': 224}
assert len(facility_catalog()) == 5
assert verify_archive()['ok']
assert 'mujoco' not in sys.modules and 'onnxruntime' not in sys.modules
assert (root / 'LICENSES/Unitree-BSD-3-Clause.txt').is_file()
assert not list(root.rglob('*.onnx')) and not list(root.rglob('*.so'))
with tempfile.TemporaryDirectory() as folder:
    report = write_report(Path(folder) / 'report.html')
    assert 'data:image/png;base64,' in report.read_text(encoding='utf-8')
print(json.dumps({'installed_version': __version__, 'paired_comparisons': 780, 'facilities': 5, 'bundled_hashes_valid': True, 'physics_runtime_imported': False}))
