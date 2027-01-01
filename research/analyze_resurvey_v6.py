"""Audit paired trials without changing motion or detector results."""
from pathlib import Path
from collections import Counter
import csv,json,math
import numpy as np
from run_resurvey_v6 import Statistics
BASE=Path('/data/rotterdam/gas-facilities-v6-resurvey');V5=BASE.with_name('gas-facilities-v5')
def dump(p,v):p.write_text(json.dumps(v,indent=2))
def writecsv(p,rows):
 if not rows:return
 with p.open('w',newline='') as f:
  w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
def avg(a):
 a=[x for x in a if x is not None and np.isfinite(x)]
 return float(np.mean(a)) if a else None
def main():
 records=[];flat=[];groups=[];conditions=[];validation=[]
 for case in json.loads((V5/'datasets.json').read_text()):
  sources={s['scenario']:s for s in json.loads((V5/case/'run/selected-sources.json').read_text())}
  points=json.loads((V5/case/'leak-candidates.json').read_text())['points'];xyz=np.array([p['position_zup_m'] for p in points])
  for robot in ['go2','g1']:
   root=BASE/case/robot
   if not (root/'fixed-physical-prefix.npz').exists():continue
   prefix=dict(np.load(root/'fixed-physical-prefix.npz'));designs={};raws={}
   for path in sorted(root.glob('*-seed*.json')):
    r=json.loads(path.read_text());source=sources.get(r['scenario']);truth=np.array(source['true_surface_xyz_m']) if source else None
    alarm=r['fixed']['sensors']['fused']['alarm_s'];a=r['adaptive'];f=r['fixed'];stem=path.stem
    traces=list(csv.DictReader((root/(stem+'.csv')).open())) if (root/(stem+'.csv')).exists() else []
    for mode in ['fixed','adaptive']:
     item=r[mode];sensors=[]
     if source and 'final_sensor_to_true_source_3d_m' not in item:
      last=min(int(math.floor(item['sim_seconds']+1e-5)),int(prefix['seconds']));item['final_sensor_to_true_source_3d_m']=float(np.linalg.norm(prefix['sensors'][last]-truth))
     if alarm is not None:
      if mode=='fixed':sensors=prefix['sensors'][alarm:]
      elif not traces:sensors=prefix['sensors'][alarm:min(int(math.floor(item['sim_seconds']+1e-5)),int(prefix['seconds']))+1]
      else:sensors=np.array([prefix['sensors'][alarm]]+[[float(row[k]) for k in ['sensor_x_m','sensor_y_m','sensor_z_m']] for row in traces])
     mind=float(np.linalg.norm(np.asarray(sensors)-truth,axis=1).min()) if source and len(sensors) else None
     item['after_alarm_minimum_sensor_to_source_3d_m']=mind;item['after_alarm_within_1p5m_3d']=bool(mind is not None and mind<=1.5)
     item['verified_resurvey_and_source_approach_3d']=bool(mode=='adaptive' and item['actual_source_approach_3d']) if mode=='adaptive' else None
    # Compare localization at a common elapsed time, in addition to end-of-mission.
    wind=r['wind'];n=min(int(math.floor(a['sim_seconds']+1e-5)),int(prefix['seconds']))
    if alarm is not None:n=int(float(traces[-1]['t_s'])) if traces else alarm
    f['common_last_measurement_s']=n
    if wind not in designs:designs[wind]=dict(np.load(root/f'fixed-design-{wind}.npz'))
    key=(r['scenario'],wind)
    if key not in raws:raws[key]=dict(np.load(root/f'fixed-raw-{r["scenario"]}-{wind}.npz'))
    raw=raws[key];d=designs[wind];seed=r['seed'];pn=np.random.default_rng(np.random.SeedSequence([seed,1])).normal(0,.05,240);bn=np.random.default_rng(np.random.SeedSequence([seed,2])).normal(0,.3,(240,8))
    filtered=[];v=0.
    for p in raw['point']:v+=(1-np.exp(-1.))*(p-v);filtered.append(v)
    point=np.maximum(0,np.array(filtered)+pn[:len(filtered)]);beam=np.maximum(0,raw['beam']+bn[:len(filtered)]);beam[~raw['valid']]=0
    stats=Statistics(len(points));stats.prefix(d['hp'],d['hb'],point,beam,raw['valid'],n)
    i=stats.estimate('fused');f['fused_error_at_adaptive_end_m']=float(np.linalg.norm(xyz[i]-truth)) if source and alarm is not None and alarm<=n and i is not None else None
    records.append(r)
    for mode in ['fixed','adaptive']:
     item=r[mode]
     for channel,sensor in item['sensors'].items():
      flat.append({'facility':case,'robot':robot,'scenario':r['scenario'],'source_id':r['source_id'],'wind':wind,'seed':seed,'mode':mode,'channel':channel,**sensor,'status':item['status'],'sim_seconds':item['sim_seconds'],'travel_m':item['travel_m'],'resurvey_stations':item['resurvey_stations'],'navigation_completed':item['approach_navigation_completed'],'after_alarm_within_1p5m_3d':item['after_alarm_within_1p5m_3d'],'minimum_after_alarm_distance_m':item['after_alarm_minimum_sensor_to_source_3d_m'],'verified_resurvey_source_approach':item['verified_resurvey_and_source_approach_3d']})
   if (root/'prefix-restore-check.json').exists():validation.append({'facility':case,'robot':robot,**json.loads((root/'prefix-restore-check.json').read_text())})
 for case in json.loads((V5/'datasets.json').read_text()):
  for robot in ['go2','g1']:
   pairs=[r for r in records if r['facility']==case and r['robot']==robot and r['source_id']]
   keys=sorted(set((r['scenario'],r['wind']) for r in pairs))
   for scenario,wind in keys:
    rr=[r for r in pairs if (r['scenario'],r['wind'])==(scenario,wind)]
    if len(rr)!=3:continue
    for channel in ['point','tdlas','fused']:
     vals={}
     for mode in ['fixed','adaptive']:
      ss=[r[mode]['sensors'][channel] for r in rr];det=sum(x['detected'] for x in ss)>=2
      vals[mode]={'detected':det,'error':avg([x['location_error_m'] for x in ss if x['detected']]) if det else None}
     conditions.append({'facility':case,'robot':robot,'scenario':scenario,'wind':wind,'channel':channel,'fixed_detected':vals['fixed']['detected'],'adaptive_detected':vals['adaptive']['detected'],'fixed_mean_error_m':vals['fixed']['error'],'adaptive_mean_error_m':vals['adaptive']['error']})
   for channel in ['point','tdlas','fused']:
    cc=[r for r in conditions if r['facility']==case and r['robot']==robot and r['channel']==channel];common=[r for r in cc if r['fixed_detected'] and r['adaptive_detected']]
    within={}
    for mode in ['fixed','adaptive']:
     total=0
     for scenario,wind in keys:
      trials=[r[mode]['sensors'][channel] for r in pairs if (r['scenario'],r['wind'])==(scenario,wind)]
      if len(trials)==3:total+=sum(s['detected'] and s['location_error_m'] is not None and s['location_error_m']<=1. for s in trials)>=2
     within[mode]=int(total)
    groups.append({'facility':case,'robot':robot,'channel':channel,'conditions':len(cc),'fixed_detected':sum(r['fixed_detected'] for r in cc),'adaptive_detected':sum(r['adaptive_detected'] for r in cc),'fixed_error_m':avg([r['fixed_mean_error_m'] for r in common]),'adaptive_error_m':avg([r['adaptive_mean_error_m'] for r in common]),'common_detected':len(common),
     'fixed_detected_and_located_within_1m':within['fixed'],'adaptive_detected_and_located_within_1m':within['adaptive'],
     'paired_positive_trials':len(pairs),'resurvey3_trials':sum(r['adaptive']['resurvey_stations']==3 for r in pairs),'approach_confirmed_trials':sum(r['adaptive']['status']=='approach_station_confirmed' for r in pairs),'verified_3d_trials':sum(r['adaptive']['verified_resurvey_and_source_approach_3d'] for r in pairs),
     'fixed_post_alarm_near_trials':sum(r['fixed']['after_alarm_within_1p5m_3d'] for r in pairs),'adaptive_post_alarm_near_trials':sum(r['adaptive']['after_alarm_within_1p5m_3d'] for r in pairs),
     'fixed_fused_error_at_adaptive_end_m':avg([r['fixed']['fused_error_at_adaptive_end_m'] for r in pairs if r['fixed']['sensors']['fused']['detected'] and r['adaptive']['sensors']['fused']['detected']]),
     'adaptive_fused_error_at_end_m':avg([r['adaptive']['sensors']['fused']['location_error_m'] for r in pairs if r['fixed']['sensors']['fused']['detected'] and r['adaptive']['sensors']['fused']['detected']]),
     'mean_adaptive_seconds':avg([r['adaptive']['sim_seconds'] for r in pairs]),'mean_fixed_travel_m':avg([r['fixed']['travel_m'] for r in pairs]),'mean_adaptive_travel_m':avg([r['adaptive']['travel_m'] for r in pairs]),'adaptive_status_counts':dict(Counter(r['adaptive']['status'] for r in pairs))})
 positive=[r for r in records if r['source_id']];negative=[r for r in records if not r['source_id']]
 S={'paired_cases':len(records),'positive_pairs':len(positive),'negative_pairs':len(negative),'summary':groups,'prefix_restore_checks':validation,
 'adaptive_status_counts':dict(Counter(r['adaptive']['status'] for r in positive)),
 'confirmed_approaches':sum(r['adaptive']['status']=='approach_station_confirmed' for r in positive),
 'verified_3d_approaches':sum(r['adaptive']['verified_resurvey_and_source_approach_3d'] for r in positive),
 'approach_distance_sensitivity':{str(tol):sum(r['adaptive']['status']=='approach_station_confirmed' and r['adaptive']['final_sensor_to_true_source_3d_m']<=tol for r in positive) for tol in [1.,1.5,2.]},
 'physical_branches':sum(r['adaptive'].get('physical_branch_seconds',0)>0 for r in records),
 'maximum_prefix_transport_error_ppm':max([r['adaptive'].get('prefix_transport_point_error_ppm',0) for r in records],default=0),
 'false_alarms':{m:sum(r[m]['sensors']['fused']['detected'] for r in negative) for m in ['fixed','adaptive']},
 'fused_detection_disagreements':sum(r['fixed']['sensors']['fused']['detected']!=r['adaptive']['sensors']['fused']['detected'] for r in records),
 'detected_without_fused_estimate':{m:sum(r[m]['sensors']['fused']['detected'] and r[m]['sensors']['fused']['location_error_m'] is None for r in positive) for m in ['fixed','adaptive']},
 'notes':['Same gas fields, 3 sensor-noise seeds; no independent turbulent replications.','Two methods share patrol until first alarm, so fused any-sensor detection is identical by construction.','End-of-mission times differ: adaptive may stop early after 3 stations and 5 s confirmation, or fail. Both capped at 240 s.','Post-alarm proximity uses sensor distances at the common 1 Hz sampling frequency, including alarm frame; not a navigation-success metric.','Strict verified approach requires 3 stations, estimated-vantage navigation and confirmation, then actual final 3D sensor distance <=1.5 m.']}
 dump(BASE/'paired-results-enriched.json',records);dump(BASE/'comparison-summary.json',S);writecsv(BASE/'trial-comparison.csv',flat);writecsv(BASE/'condition-comparison.csv',conditions);writecsv(BASE/'sensor-summary.csv',groups)
 episodes=[];source_labels={case:{s['scenario']:s['true_surface_xyz_m'] for s in json.loads((V5/case/'run/selected-sources.json').read_text())} for case in json.loads((V5/'datasets.json').read_text())}
 for r in records:
  root=Path(r['facility'])/r['robot'];stem=f"{r['scenario']}-{r['wind']}-seed{r['seed']}"
  for mode in ['fixed','adaptive']:
   item=r[mode];branch=mode=='adaptive' and (BASE/root/(stem+'.csv')).exists()
   episodes.append({'episode_id':str(root).replace('/','_')+'_'+stem+'_'+mode,'facility':r['facility'],'robot':r['robot'],'scenario':r['scenario'],'wind':r['wind'],'noise_seed':r['seed'],'method':mode,'group_for_split':r['facility']+'/'+str(r['source_id'] or 'no_leak'),
    'shared_physics_prefix_npz':str(root/'fixed-physical-prefix.npz'),'branch_trace_csv':str(root/(stem+'.csv')) if branch else '', 'branch_poses_npz':str(root/(stem+'-poses.npz')) if branch else '', 'result_json':str(root/(stem+'.json')),
    'fixed_raw_measurements_npz':str(root/f"fixed-raw-{r['scenario']}-{r['wind']}.npz"),'state_sample_hz':1,'leak_label':r['source_id'] is not None,'source_id_label':r['source_id'],'source_xyz_label_m':source_labels[r['facility']].get(r['scenario']),'stop_status_label':item['status'],'policy_training_ready':False})
 writecsv(BASE/'learning-episode-index.csv',episodes)
 dump(BASE/'learning-data-schema.json',{'format':'Project mission episode catalogue v1; not a claim of RLDS/ROS bag compliance','episodes':len(episodes),'state':'Saved qpos/qvel at 1 Hz plus phase-event snapshots; fixed prefix also stores integration state and previous ONNX action at 1 Hz.',
  'observations':'Fixed path: raw point and 8 line-integral signals plus deterministic noise specification. Adaptive branch: noisy point and maximum line integral per 1 Hz frame; all 8 branch signals were not retained.',
  'labels':'Offline leak/no-leak, source ID, phase, estimated source and stop outcome. True source labels are not planner observations.',
  'state_conventions':'MuJoCo qpos: floating-base xyz in meters, quaternion wxyz, joint angles in radians; qvel layout and joint order follow the referenced robot MJB. Gas is background-subtracted ppm, line integrals ppm*m.',
  'missing_for_low_level_policy_training':['All 50 Hz controller observations and commands','All adaptive 8-ray raw measurements and beam endpoint metadata','Full synchronized RGB/depth streams; screenshots are representative only','Independent randomized environments and field calibration'],
  'split_guidance':'Keep shared physical prefixes and same facility/source variants together; do not randomly split noise seeds or methods into train/test as independent environments.',
  'scope':'Episode indexing and high-level inspection/localization data preparation. No new policy training was performed.'})
 print(json.dumps({k:v for k,v in S.items() if k not in ['summary','prefix_restore_checks','notes']}),flush=True)
if __name__=='__main__':main()
