"""Summarize only accepted full-detail and matched-control output files."""
from collections import defaultdict
import csv
import hashlib
import json
from pathlib import Path
import numpy as np

BASE=Path('/data/rotterdam/gas-facilities-v5')

def grouped(rows):
 groups=defaultdict(list)
 for r in rows:groups[(r['scenario'],r['wind'])].append(r)
 result={}
 for key,values in groups.items():
  hits=[r for r in values if r['detected']];errors=[r['location_error_m'] for r in hits if r['location_error_m'] is not None]
  result[key]={'detected':len(hits)>=2,'error_m':float(np.mean(errors)) if errors and len(hits)>=2 else None,'alarm_s':float(np.mean([r['first_alarm_s'] for r in hits])) if hits and len(hits)>=2 else None,'votes':len(hits)}
 return result

def main():
 ds=json.loads((BASE/'datasets.json').read_text());mob=[];summary=[];details=[];audits=[];all_motion=[];raw_count=0
 for case,paths in ds.items():
  stored={};sources={}
  for variant,key in [('control','control'),('physical','run')]:
   out=Path(paths[key]);rows=json.loads((out/'gas-results.json').read_text());assert len(rows)==312;raw_count+=len(rows)
   cfg=json.loads((out/'gas-config.json').read_text());assert cfg['source_rate_g_h']==30 and cfg['random_seeds']==[17,43,89]
   checks=json.loads((out/'forward-pipeline-checks.json').read_text());assert len(checks)==24 and all(r['free_source_cell'] and r['near_source_ppm']>0 and r['live_filaments']>0 for r in checks)
   stored[variant]=rows;sources[variant]=json.loads((out/'selected-sources.json').read_text())
   motions=json.loads((out/'facility-mobility.json').read_text());assert len(motions)==6;all_motion.extend([r|{'facility':case,'geometry':variant} for r in motions])
   geometry=json.loads((out/'geometry-audit-v5.json').read_text());wind=json.loads((out/'wind-validation.json').read_text());quad=json.loads((out/'ray-integration-check.json').read_text());audit={'facility':case,'variant':variant,'geometry':geometry,'wind':wind,'quadrature':quad,'max_release_offset_m':max(r['source_offset_m'] for r in sources[variant])}
   for robot in ['go2','g1']:
    m=[r for r in motions if r['robot']==robot];positive=[r for r in m if r['status']=='completed']
    mob.append({'facility':case,'robot':robot,'geometry':variant,'completed':len(positive),'trials':3,'body_collisions':sum(r['status']=='body_collision' for r in m),'falls':sum(r['status']=='fell' for r in m),'mean_seconds':float(np.mean([r['simulated_seconds'] for r in m])),'mean_travel_m':float(np.mean([r['travel_m'] for r in m])),'representative_status':next(r['status'] for r in m if r['variant']=='rep0')})
    trace=np.genfromtxt(out/f'{robot}-matched_ground-rep0.csv',delimiter=',',names=True);grid=np.load(out/'occupancy-v3.npz');p=np.column_stack([trace[k] for k in ['sensor_x_m','sensor_y_m','sensor_z_m']]);ids=np.floor((p-grid['low'])/float(grid['step'])).astype(int);valid=np.all((ids>=0)&(ids<grid['occupied'].shape),axis=1)
    audit[robot+'_sensor_outside_domain_frames']=int(np.sum(~valid));audit[robot+'_sensor_binary_solid_frames']=int(np.sum(grid['occupied'][tuple(ids[valid].T)]));assert np.all(valid)
   for log in ['gas.log','validate.log']:
    text=(out/log).read_text(errors='replace')
    assert '[ERROR]' not in text,(case,variant,log)
   audits.append(audit)
  assert [(r['point_id'],r['true_surface_xyz_m']) for r in sources['control']]==[(r['point_id'],r['true_surface_xyz_m']) for r in sources['physical']]
  assert hashlib.sha256((Path(paths['root'])/'leak-candidates.json').read_bytes()).hexdigest()==hashlib.sha256((Path(paths['control_root'])/'leak-candidates.json').read_bytes()).hexdigest()
  for robot in ['go2','g1']:
   for sensor in ['point','tdlas']:
    pairs={}
    for variant in stored:
     selected=[r for r in stored[variant] if r['robot']==robot and r['sensor']==sensor and r['source_id']]
     pairs[variant]=grouped(selected);assert len(pairs[variant])==24
    common=[k for k in pairs['control'] if pairs['control'][k]['error_m'] is not None and pairs['physical'][k]['error_m'] is not None]
    row={'facility':case,'robot':robot,'sensor':sensor,'conditions':24,'common_detected_conditions':len(common)}
    for variant in stored:
     g=pairs[variant];hits=[v for v in g.values() if v['detected']];errors=[v['error_m'] for v in hits if v['error_m'] is not None]
     false=[r for r in stored[variant] if r['robot']==robot and r['sensor']==sensor and not r['source_id']]
     row.update({variant+'_detected':len(hits),variant+'_mean_error_m':float(np.mean(errors)) if errors else None,variant+'_median_error_m':float(np.median(errors)) if errors else None,
      variant+'_localized_within_1m':sum(v['error_m'] is not None and v['error_m']<=1 for v in g.values()),variant+'_false_alarm_noise_rows':sum(r['detected'] for r in false),variant+'_no_leak_rows':len(false),variant+'_common_mean_error_m':float(np.mean([g[k]['error_m'] for k in common])) if common else None})
    row['detection_change_pp']=(row['physical_detected']-row['control_detected'])/24*100
    row['common_error_change_m']=row['physical_common_mean_error_m']-row['control_common_mean_error_m'] if common else None;summary.append(row)
    for scenario,wind in pairs['control']:
     details.append({'facility':case,'robot':robot,'sensor':sensor,'scenario':scenario,'wind':wind,**{variant+'_'+k:v for variant in pairs for k,v in pairs[variant][(scenario,wind)].items()}})
 for filename,rows in [('sensor-summary.csv',summary),('mobility-summary.csv',mob),('case-comparison.csv',details)]:
  with (BASE/filename).open('w',newline='') as f:w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
 (BASE/'comparison-summary.json').write_text(json.dumps({'sensor_summary':summary,'mobility_summary':mob,'motion_trials':all_motion,'audit':audits,'counts':{'new_motion_trials':30,'prior_motion_control_records':30,'sensor_result_rows':raw_count,'positive_source_wind_checks':240,'physical_forward_cases':130,'matched_control_forward_cases':130},'comparison_scope':'New full-detail dynamics and replanned paths versus unchanged old geometry and frozen old physical paths; both gas runs use identical new domain, fractional raster, wind method, source IDs, noise and exact optical ray rules.'},indent=2))
 coarse=BASE/'tank_storage/run';fine=BASE/'tank_storage/refinement-010/run'
 assert (fine.parent/'complete.json').exists()
 refined=[];coarse_rows=json.loads((coarse/'gas-results.json').read_text());fine_rows=json.loads((fine/'gas-results.json').read_text());assert len(fine_rows)==312
 for robot in ['go2','g1']:
  assert hashlib.sha256((coarse/f'{robot}-matched_ground-rep0.csv').read_bytes()).digest()==hashlib.sha256((fine/f'{robot}-matched_ground-rep0.csv').read_bytes()).digest()
  for sensor in ['point','tdlas']:
   row={'robot':robot,'sensor':sensor}
   for tag,rr in [('coarse',coarse_rows),('fine',fine_rows)]:
    g=grouped([r for r in rr if r['robot']==robot and r['sensor']==sensor and r['source_id']]);hits=[v for v in g.values() if v['detected']];ee=[v['error_m'] for v in hits if v['error_m'] is not None]
    row[tag+'_detected']=len(hits);row[tag+'_mean_error_m']=float(np.mean(ee)) if ee else None
   refined.append(row)
 ref={'summary':refined,'same_physical_paths':True,'new_motion_trials':0,'fine_result_rows':312,'fine_wind':json.loads((fine/'wind-validation.json').read_text()),'fine_quadrature':json.loads((fine/'ray-integration-check.json').read_text()),'scope':'Same fixed surface source IDs and actual robot paths; grid-dependent effective source offset and ray quadrature also change with refinement.'}
 (BASE/'tank_storage/refinement-summary.json').write_text(json.dumps(ref,indent=2))
 with (BASE/'tank-grid-sensitivity.csv').open('w',newline='') as f:w=csv.DictWriter(f,fieldnames=list(refined[0]));w.writeheader();w.writerows(refined)
 print(json.dumps({'rows':raw_count,'summary_rows':len(summary),'new_completions':sum(r['completed'] for r in mob if r['geometry']=='physical'),'new_trials':30,'max_release_offset_m':max(r['max_release_offset_m'] for r in audits)}),flush=True)

if __name__=='__main__':main()
