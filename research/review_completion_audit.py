"""Check actual evidence against the five requested computational tasks."""
import hashlib
import json
from pathlib import Path
import numpy as np
from review_mobility import OUT,ROOT


def read(name):return json.loads((OUT/name).read_text())


def normalize_provenance(obj):
    if isinstance(obj,dict):
        if 'residual_parameters' in obj and 'trajectory_csv' in obj:
            applied=obj['residual_parameters'] is not None
            obj['training_performed']=False;obj['residual_controller_applied']=applied
            obj['controller_training_origin']='v1 bounded CEM search; v2 evaluation only' if applied else None
        for value in obj.values():normalize_provenance(value)
    elif isinstance(obj,list):
        for value in obj:normalize_provenance(value)


def main():
    # Rays are co-temporal evaluations on each 1 Hz GADEN snapshot. Earlier
    # display offsets j*0.1 did not delay decisions or alter trajectories.
    # Correct only their timestamps to the actual snapshot/decision frame.
    for robot in ('go2','g1'):
        records=[]
        for path in sorted(OUT.glob(f'closedloop-{robot}-*-metec-*.json')):
            row=json.loads(path.read_text())
            alarm=row['sensors']['tdlas']['alarm_s']
            if alarm is not None:row['sensors']['tdlas']['alarm_s']=float(np.floor(alarm+1e-5))
            for event in row['events']:
                if event.get('channels',{}).get('tdlas') is not None:
                    event['channels']['tdlas']=float(np.floor(event['channels']['tdlas']+1e-5))
            row['laser_timing']='8 co-temporal rays at each 1 Hz snapshot; no serial scan latency simulated'
            row['travel_metric']='1 Hz prefix chord length, then 50 Hz branch path length; not a uniform-rate odometry metric'
            path.write_text(json.dumps(row,indent=2));records.append(row)
        assert len(records)==26
        (OUT/f'closedloop-{robot}-summary.json').write_text(json.dumps(records,indent=2))
    for path in [*OUT.glob('*trained-heldout-*.json'),OUT/'training-summary.json']:
        value=json.loads(path.read_text());normalize_provenance(value);path.write_text(json.dumps(value,indent=2))
    training=read('training-summary.json')
    for robot,value in training.items():
        value['training_geometry_origin']='deployment-review v1 scoped geometry; 24 CEM episodes, frozen base ONNX'
        value['v2_training_episodes']=0;value['v2_evaluation_geometry']='full global collision model'
        assert len(value['validation'])==3
        for result in value['validation']:assert (OUT/result['trajectory_csv']).exists()
    (OUT/'training-summary.json').write_text(json.dumps(training,indent=2))
    matches={robot:read(f'matched-{robot}-results.json') for robot in ('go2','g1')}
    assert all(len(vals)==9 for vals in matches.values())
    for vals in matches.values():
        assert all(m['speed_command_m_s']==.25 and m['collision_geoms']==16814 for m in vals)
        assert all((OUT/m['trajectory_csv']).exists() for m in vals)
        assert {m['task'] for m in vals}=={'matched_ground','matched_mid','matched_upper'}
    sources=read('selected-sources.json');frozen=read('selected-sources-v1-frozen.json')
    assert len(sources)==12 and {s['point_id'] for s in sources}=={s['point_id'] for s in frozen}
    assert all(s['methane_g_h']==30 for s in sources)
    coverage=read('collision-coverage.json');interference=read('facility-interference-audit.json')
    assert coverage['global_culling'] is False and coverage['no_physical_authored_group_omitted']
    assert coverage['scene_sha256']==interference['scene_sha256']==hashlib.sha256((ROOT/'plant-leak-candidates.glb').read_bytes()).hexdigest()
    gas=read('gas-results.json');common=read('counterfactual-height/gas-results.json')
    assert len(gas)==936 and len(common)==312
    assert len({(r['scenario'],r['wind']) for r in gas if r['source_id']})==24
    assert all(r['location_error_m'] is None for r in gas if not r['detected'])
    for file in OUT.glob('gas-none-*.npz'):
        with np.load(file) as d:assert all(np.all(v==0) for v in d.values())
    forward=read('forward-pipeline-checks.json')
    assert len(forward)==24 and all(r['free_source_cell'] and r['near_source_ppm_at_60s']>0 and r['live_filaments_at_60s']>0 for r in forward)
    assert all(s['cg_info']==0 for s in read('wind-validation.json')['linear_checks'])
    prefixes={}
    for robot in ('go2','g1'):
        rows=read(f'closedloop-{robot}-summary.json');assert len(rows)==26
        assert all(not r['truth_used_by_planner'] and r['physical_prefix_reused'] for r in rows)
        d=np.load(OUT/f'closedloop-prefix-{robot}.npz');a=np.genfromtxt(OUT/f'{robot}-matched_ground-rep0.csv',delimiter=',',names=True)
        times=d['states'][:,0];q=d['states'][:,1:4]
        v=np.column_stack([np.interp(times,a['t_s'],a[k]) for k in ('x_m','y_m','base_z_m')])
        error=float(np.linalg.norm(q-v,axis=1).max())
        assert error<.01,(robot,error)
        baseline=read(f'{robot}-matched_ground-rep0.json')
        assert abs(float(d['final_time'])-baseline['simulated_seconds'])<.025
        prefixes[robot]={'max_1Hz_prefix_vs_interpolated_fixed_position_error_m':error,'duration_s':float(d['final_time']),
                        'status':str(d['status']),'states':len(times)}
    audit={'assessment':'v2 requested computational scope executed; negative findings retained',
           'facility_model':{'evidence':['collision-coverage.json','facility-interference-audit.json','facility-intersections.csv'],
                             'screened_physical_groups':interference['groups'],'unresolved_intersecting_group_pairs':interference['triangle_intersection_pairs'],
                             'limitation':'Surface screen, intended joints not adjudicated; containment and as-built CAD correctness not certified.'},
           'mobility_comparison':{'evidence':['matched-go2-results.json','matched-g1-results.json','matched-ground-task.json','matched-mid-task.json','matched-upper-task.json'],
                                  'physical_trials':18,'same_waypoints_speed_and_perturbations':True,'global_static_geoms_per_trial':16814,
                                  'limitation':'Three start perturbations per floor; floors separately initialized. No all-path or physical robot validation.'},
           'representative_leaks':{'evidence':['selected-sources.json','gas-config.json','forward-pipeline-checks.json'],
                                  'fixed_source_IDs':12,'winds':2,'rate_g_h':30,'forward_positive_checks':24,
                                  'limitation':'Potential-flow/GADEN model; source displacement up to 0.56m; no field-calibrated CFD.'},
           'sensors_and_localization':{'evidence':['gas-results.csv','fixed-vs-adaptive.csv','supplement-summary.json','counterfactual-height/gas-results.csv','ray-integration-check.json'],
                                      'fixed_sensor_rows':936,'joint_sensor_closedloop_cases':52,'height_control_rows':312,
                                      'prefix_consistency':prefixes,
                                      'limitation':'Synthetic noise and ideal opaque-surface reflection; inverse selects among 977 known points; no continuous tomographic or field precision claim.'},
           'stairs_and_training':{'evidence':['training-summary.json','go2-trained-residual.json','g1-trained-residual.json'],
                                  'v2_baseline_trials':4,'v2_heldout_controller_trials':6,'prior_CEM_training_episodes':48,'v2_new_training_episodes':0,
                                  'limitation':'Prior small residual search evaluated on global geometry; full locomotion network not retrained. No complete stair circuit or descent validation.'},
           'adoption_decision':'No robot-wide superiority or autonomous multi-floor adoption approval established.'}
    (OUT/'requirement-audit.json').write_text(json.dumps(audit,indent=2))
    print(json.dumps({'scope_checks_passed':True,'prefixes':prefixes,'counts':{'physical_floor_trials':18,'fixed_rows':len(gas),'closedloop_cases':52,'height_rows':len(common)}}),flush=True)


if __name__=='__main__':main()
