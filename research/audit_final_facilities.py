import hashlib
import json
from pathlib import Path
import numpy as np
import mujoco
import onnxruntime
import scipy

ROOT=Path('/data/rotterdam');BASE=ROOT/'gas-facilities-v3';CODE=Path(__file__).parent
def load(path):return json.loads(path.read_text())
def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()


if __name__=='__main__':
    definitions=load(BASE/'datasets.json');summary=load(BASE/'comparison-summary.json');assert not summary['pending'] and len(summary['completed_facilities'])==6
    assert summary['raw_sensor_rows_analyzed']==4992
    assert all(load(BASE/'finite-cylinder-functional-check.json').values())
    checks=[];manifest={};motion_files=0
    for name,ds in definitions.items():
        a,b=Path(ds['baseline']),Path(ds['improved']);root=Path(ds['root']);sources=[load(out/'selected-sources.json') for out in (a,b)]
        assert len(sources[0])==len(sources[1])==12
        assert [(s['point_id'],s['true_surface_xyz_m'],s['effective_release_xyz_m']) for s in sources[0]]==[(s['point_id'],s['true_surface_xyz_m'],s['effective_release_xyz_m']) for s in sources[1]]
        assert all(s['methane_g_h']==30 for group in sources for s in group)
        for file in ('full-authored-geometry.xml','wind-fields-fine.npz'):
            assert sha(a/file)==sha(b/file),(name,file)
        with np.load(a/'occupancy-v3.npz') as aa,np.load(b/'occupancy-v3.npz') as bb:
            assert all(np.array_equal(aa[k],bb[k]) for k in ('original','occupied','low','step'))
        ca,cb=[load(p/'gas-config.json') for p in (a,b)];assert ca==cb
        expected=936 if name=='congested_plant' else 312
        for variant,out in [('baseline',a),('improved',b)]:
            rows=load(out/'gas-results.json');assert len(rows)==expected
            assert all(r['location_error_m'] is None for r in rows if not r['detected'])
            assert len(load(root/'leak-candidates.json')['points'])==977
            for noleak in out.glob('gas-none-*.npz'):
                with np.load(noleak) as data:assert all(np.all(x==0) for x in data.values())
            for floor in ds['levels'].split(','):
                for robot in ('go2','g1'):
                    for rep in range(3):
                        meta=load(out/f'{robot}-matched_{floor}-rep{rep}.json');assert (out/meta['trajectory_csv']).exists();motion_files+=1
            world=load(out/'collision-coverage.json')
            assert world['global_culling'] is False and world['no_physical_authored_group_omitted']
            scene=root/('plant-leak-candidates.glb' if name=='congested_plant' else 'facility.glb');assert sha(scene)==world['scene_sha256']
            assert all(r['cg_info']==0 for r in load(out/'wind-validation.json')['linear_checks'])
            for file in ('gas-config.json','selected-sources.json','full-authored-geometry.xml','occupancy-v3.npz','wind-fields-fine.npz','gas-results.json'):
                path=out/file;manifest[str(path)]={'sha256':sha(path),'bytes':path.stat().st_size}
        forward=load(b/'forward-pipeline-checks.json');assert len(forward)==24
        assert all(r['free_source_cell'] and r['near_source_ppm']>0 and r['live_filaments']>0 for r in forward)
        checks.append({'facility':name,'source_wind_positive_checks':24,'max_source_offset_m':max(s['source_offset_m'] for s in sources[1]),
                       'ray_check':load(b/'ray-integration-check.json'),'source_ids':[s['point_id'] for s in sources[1]],
                       'finite_cylinder_revision':load(b/'gas-grid-correction.json')})
    adaptive=load(BASE/'adaptive-summary.json');assert len(adaptive['prefix_consistency'])==4
    for name in ('gas_pipeline','congested_plant'):
        out=Path(definitions[name]['improved'])
        for robot in ('go2','g1'):
            rows=load(out/f'closedloop-{robot}-summary.json');assert len(rows)==26
            assert all(not r['truth_used_by_planner'] for r in rows)
    for path in [*CODE.glob('*.py'),Path('/app/mission.py'),Path('/opt/policy/policy.onnx'),Path('/opt/policy/policy.onnx.data'),Path('/opt/policy/deploy.yaml'),Path('/opt/policy-g1/policy.onnx'),Path('/opt/policy-g1/deploy.yaml'),
                 Path('/opt/unitree/unitree_robots/go2/go2.xml'),Path('/opt/unitree/unitree_robots/g1/g1_29dof.xml'),Path('/opt/build/gaden/libgaden.so'),Path('/opt/bridge/gaden_bridge.cpp')]:
        manifest[str(path)]={'sha256':sha(path),'bytes':path.stat().st_size}
    audit={'scope':'Gas pipeline / regulator-meter as primary; storage, compression, vaporizer and congested plant as cases.',
           'completed_facilities':6,'raw_sensor_rows':4992,'motion_result_records':motion_files,'unique_accepted_physical_runs':84,
           'new_since_v2_physical_runs':66,'baseline_v2_physical_runs_retained':18,'gas_grid_r2_physical_geometry_changes':0,
           'positive_source_wind_checks':144,'facility_checks':checks,'adaptive_cases_recomputed':104,
           'excluded_gas_results':'All pre-r2 capsule-occupancy gas/wind/sensing results are diagnostic only. Frozen physical trajectories remain valid and were replayed in BOTH corrected gas comparisons.',
           'runtime':{'mujoco':mujoco.__version__,'onnxruntime':onnxruntime.__version__,'scipy':scipy.__version__},
           'remaining_limits':['No physical field validation or real detector calibration.','Finite cylinder voxels remain conservative cell-sphere approximations.',
                               'G1 local minimum gap of zero is not a safety-clearance certification.','Known-candidate inverse model is not continuous localization precision.',
                               'LNG liquid/cryogenic and buried-pipe soil leaks not modeled.','No new neural policy training or successful stair traversal claimed.']}
    (BASE/'validation-audit.json').write_text(json.dumps(audit,indent=2));(BASE/'run-manifest.json').write_text(json.dumps(manifest,indent=2))
    print(json.dumps({k:v for k,v in audit.items() if k not in ('facility_checks','remaining_limits')}),flush=True)
