"""Final completeness, timing, provenance and saved-pose audit."""
from pathlib import Path
import csv,hashlib,json,shutil,itertools
import numpy as np
import mujoco,onnxruntime
from PIL import Image
BASE=Path('/data/rotterdam/gas-facilities-v6-resurvey');V5=BASE.with_name('gas-facilities-v5');CODE=Path(__file__).parent
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def dump(p,v):p.write_text(json.dumps(v,indent=2))
def main():
 R=json.loads((BASE/'paired-results-enriched.json').read_text());cases=list(json.loads((V5/'datasets.json').read_text()));expected=set();files=[];maxpose=0.;branches=0;checks=[]
 for case in cases:
  scenarios=[s['scenario'] for s in json.loads((V5/case/'run/selected-sources.json').read_text())]+['none']
  expected.update(itertools.product([case],['go2','g1'],scenarios,['metec-se','metec-nw'],[17,43,89]))
  for name in ['collision.xml','facility.glb','leak-candidates.json','run/occupancy-v3.npz','run/volume-fraction.npz','run/wind-fields-fine.npz','run/selected-sources.json','run/gas-config.json']:
   p=V5/case/name;files.append({'role':'unchanged_v5_input','path':str(p),'bytes':p.stat().st_size,'sha256':sha(p)})
  for robot in ['go2','g1']:
   root=BASE/case/robot;p=V5/case/'run/models'/f'{robot}-global/global.mjb';files.append({'role':'unchanged_full_physics_model','path':str(p),'bytes':p.stat().st_size,'sha256':sha(p)})
   assert (root/'complete.json').exists();prefix=np.load(root/'fixed-physical-prefix.npz');dump(root/'fixed-route.json',prefix['bases'][::2].tolist())
   check=json.loads((root/'prefix-restore-check.json').read_text());assert max(check['base_errors_m'])<.005;checks.append(check)
 got={(r['facility'],r['robot'],r['scenario'],r['wind'],r['seed']) for r in R};assert got==expected and len(R)==len(got)==780
 assert json.loads((BASE/'learning-data-schema.json').read_text())['episodes']==1560
 with (BASE/'learning-episode-index.csv').open() as f:assert len(list(csv.DictReader(f)))==1560
 for r in R:
  root=BASE/r['facility']/r['robot'];stem=f"{r['scenario']}-{r['wind']}-seed{r['seed']}";a=r['adaptive'];f=r['fixed'];alarm=f['sensors']['fused']['alarm_s'];assert f['sensors']['fused']['detected']==a['sensors']['fused']['detected'];assert alarm==a['sensors']['fused']['alarm_s'];assert a['sim_seconds']<=240.0001;assert a['resurvey_stations']<=3
  assert r.get('truth_used_by_planner',r.get('protocol',{}).get('truth_used_by_planner')) is False
  if a['status']=='approach_station_confirmed':
   assert a['resurvey_stations']==3 and a['approach_navigation_completed'];events=a['events'];selected=[e for e in events if e['event']=='resurvey_route_selected'];reached=[e for e in events if e['event']=='resurvey_station_reached'];assert len(selected)==len(reached)==3
   for index,(selection,arrival) in enumerate(zip(selected,reached)):
    assert np.linalg.norm(np.array(selection['target_xy'])-arrival['xy'])<=.180001
    nexttime=selected[index+1]['t_s'] if index<2 else next(e['t_s'] for e in events if e['event']=='approach_route_selected')
    assert nexttime-arrival['t_s']>=3.-1e-6
   arrived=next(e for e in events if e['event']=='estimated_observation_position_reached');confirmed=next(e for e in events if e['event']=='approach_confirmation_complete');assert confirmed['t_s']-arrived['t_s']>=5.-1e-6
   pose=np.load(root/(stem+'-poses.npz'));index=int(np.argmin(abs(pose['time_s']-arrived['t_s'])));assert np.linalg.norm(pose['qpos'][index,:2]-arrived['plan']['xy'])<=.180001
  for item in [a,f]:
   for s in item['sensors'].values():
    assert s['alarm_s'] is None or s['alarm_s']<=item['sim_seconds']+1e-4
    if not s['detected']:assert s['location_error_m'] is None
  if a.get('physical_branch_seconds',0)>0:
   branches+=1;poses=np.load(root/(stem+'-poses.npz'));error=abs(float(poses['time_s'][-1])-a['sim_seconds']);maxpose=max(maxpose,error);assert error<1e-6
   rows=list(csv.DictReader((root/(stem+'.csv')).open()));times=[float(x['t_s']) for x in rows];assert all(y>x for x,y in zip(times,times[1:]));assert all(t>alarm and t<=a['sim_seconds']+1e-4 for t in times)
 captures=json.loads((BASE/'report-captures/capture-manifest.json').read_text());assert len(captures)==32
 for rec in captures:
  assert rec['time_match_error_s']<.025
  assert rec['model_sha256']==sha(Path(rec['physics_model']))
  name=f"{rec['facility']}_{rec['robot']}_{'vent_' if rec['scenario']=='03_vent_cap' else ''}{rec['stage']}";saved=np.load(BASE/'report-captures'/(name+'-state.npz'));original=np.load(rec['source_pose_file'])
  index=int(np.argmin(abs(original['time_s']-rec['capture_time_s']))) if 'time_s' in original else int(round(rec['capture_time_s']))
  assert np.max(abs(saved['qpos']-original['qpos'][index]))<1e-10
  assert np.linalg.norm(saved['qpos'][:3]-rec['base_xyz_m'])<1e-10
 images=list((BASE/'report-images').glob('*.png'));assert len(images)==32
 for p in images:
  with Image.open(p) as im:assert im.size==(1920,1080);im.verify()
 runtime={'mujoco':mujoco.__version__,'onnxruntime':onnxruntime.__version__,'new_training':False,'policies':{r:sha(Path(p)) for r,p in [('go2','/opt/policy/policy.onnx'),('g1','/opt/policy-g1/policy.onnx')]}}
 assert runtime['policies']==json.loads((V5/'runtime-provenance.json').read_text())['policies']
 for path in ['/opt/policy/policy.onnx','/opt/policy/policy.onnx.data','/opt/policy/deploy.yaml','/opt/policy-g1/policy.onnx','/opt/policy-g1/deploy.yaml','/opt/build/gaden/libgaden.so']:
  p=Path(path)
  if p.exists():files.append({'role':'preserved_runtime_policy_or_gas_library','path':str(p),'bytes':p.stat().st_size,'sha256':sha(p)})
 source=BASE/'source';source.mkdir(exist_ok=True)
 for name in ['run_resurvey_v6.py','analyze_resurvey_v6.py','capture_resurvey_v6.py','validate_resurvey_v6.py','plot_resurvey_v6.py','parallel_resurvey_case_v6.py','resume_resurvey_v6.py','v5_runtime.py','review_mobility.py','review_gas.py','review_wind.py']:
  p=CODE/name;shutil.copyfile(p,source/name);files.append({'role':'execution_or_evaluation_code','path':str(p),'bytes':p.stat().st_size,'sha256':sha(p)})
 manifest={'version':'v6 paired physical alarm/resurvey/approach','base_version':'v5 accepted detailed facilities, continuous support slab','active_facilities':cases,'excluded':['congested_plant'],'paired_cases':780,'positive_pairs':720,'negative_pairs':60,'shared_physical_prefixes':10,'physical_branches':branches,'seeds':[17,43,89],'runtime':runtime,'files':files,'reproduction':{'container':'plant-model-review','bind':'results/plant-models -> /data','command':'OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python /data/rotterdam/review-v3/run_resurvey_v6.py','analysis':'python /data/rotterdam/review-v3/analyze_resurvey_v6.py'},'archived_raw_results':'Individual CSV/NPZ and original v5 assets remain in project; review ZIP excludes large duplicate raw trajectories and forward design caches.'}
 dump(BASE/'run-manifest.json',manifest);validation={'paired_cases_complete':len(got),'prefix_checks':len(checks),'maximum_pose_end_time_error_s':maxpose,'maximum_prefix_restore_error_m':max(x for c in checks for x in c['base_errors_m']),'capture_images':len(images),'capture_states':len(captures),'policies_match_v5':True,'expected_matrix_exact':True,'fused_alarm_pairing_exact':True,'physics_branches':branches,'image_pixels':[1920,1080]};dump(BASE/'delivery-validation.json',validation);print(json.dumps(validation))
if __name__=='__main__':main()
