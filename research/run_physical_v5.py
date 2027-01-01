"""New physical execution and matched gas control for five retained cases."""
import argparse
import copy
import csv
import json
import os
from pathlib import Path
import subprocess
import sys
import time
import numpy as np

BASE=Path('/data/rotterdam/gas-facilities-v5');CODE=Path(__file__).parent

def mobility_run(mobility,planning):
 original,occupied=mobility.prepare();root=mobility.ROOT;out=mobility.OUT;meta=json.loads((root/'facility-definition.json').read_text());mission=meta.get('mission',{'start':[-9.5,-6.,0.],'targets':[[-9.,-2.,0.],[9.,-2.,0.],[9.,6.5,0.],[-9.,6.5,0.]],'seconds':240});records=[]
 for robot in ['go2','g1']:
  free=planning.improved_free(robot,0.,occupied);previous=mission['start'];goals=[]
  for target in mission['targets']:
   points=planning.route(free,previous,target)
   if points is None:raise RuntimeError(f'No route for {root.name} {robot} target {target}')
   if np.linalg.norm(np.array(points[-1][:2])-target[:2])>.5:raise RuntimeError('Nearest mission target shifted >0.5 m')
   goals.extend(points);previous=points[-1]
  task={'name':'matched_ground','start':mission['start'],'goals':goals,'yaw':0.,'seconds':mission['seconds'],'controller':'improved','goal_tolerance_m':.18,'arm_tuck_rad':None,'mission_region_targets':mission['targets'],'common_speed_m_s':.25,'planner':'A* full-detail foot-to-body projected collision solids; original support and .55/.38 m footprint clearances','source_truth_used_by_planner':False,'physical_revision':'v5'}
  (out/f'{robot}-improved-ground-task.json').write_text(json.dumps(task,indent=2))
  for rep,dy in enumerate([0.,-.03,.03]):
   stem=f'{robot}-matched_ground-rep{rep}'
   if (out/(stem+'.json')).exists():records.append(json.loads((out/(stem+'.json')).read_text()));continue
   t=copy.deepcopy(task);t['start'][1]+=dy;model,_,count=mobility.make_scene(robot,t,original);rob=mobility.AssessmentRobot(model,robot,t,.25)
   wall=time.time();rows=[];poses=[];vel=[];times=[];goalindex=0;status='timeout';distance=0.;last=rob.data.qpos[:3].copy();maxz=last[2];lastprogress=last[:2].copy();stagnant=0
   for i in range(round(t['seconds']/rob.dt)):
    goal=t['goals'][goalindex] if rob.data.time>1 else None;upright=rob.tick(goal);p=rob.data.qpos[:3].copy();distance+=np.linalg.norm(p[:2]-last[:2]);last=p;maxz=max(maxz,float(p[2]))
    if i%5==0:
     rows.append([rob.data.time,*p,*rob.data.site_xpos[rob.sensor],upright,*rob.data.qpos[3:7]])
     poses.append(rob.data.qpos.copy());vel.append(rob.data.qvel.copy());times.append(rob.data.time)
    if not np.isfinite(p).all() or p[2]<rob.fall_height*.82 or upright<.3:status='fell';break
    if rob.bad_contacts:status='body_collision';break
    if goal is not None and mobility.waypoint_reached(t,goalindex,p[:2]):
     goalindex+=1
     if goalindex==len(t['goals']):status='completed';break
    if rob.data.time>20 and i%round(5/rob.dt)==0:
     movement=np.linalg.norm(p[:2]-lastprogress);stagnant=stagnant+1 if movement<.06 else 0;lastprogress=p[:2].copy()
     if stagnant>=3:status='stalled';break
   with (out/(stem+'.csv')).open('w',newline='') as f:
    w=csv.writer(f);w.writerow(['t_s','x_m','y_m','base_z_m','sensor_x_m','sensor_y_m','sensor_z_m','upright','qw','qx','qy','qz']);w.writerows(rows)
   if rep==0:np.savez_compressed(out/(stem+'-poses.npz'),time_s=times,qpos=poses,qvel=vel)
   result={'robot':robot,'task':'matched_ground','variant':f'rep{rep}','status':status,'speed_command_m_s':.25,'simulated_seconds':rob.data.time,'travel_m':distance,'max_base_z_m':maxz,'end_xyz_m':p.tolist(),'goals_completed':goalindex,'goals_total':len(t['goals']),'nonfoot_contact_count':len(rob.bad_contacts),'first_nonfoot_contact':next(iter(rob.bad_contacts),None),'collision_geoms':count,'wall_seconds':time.time()-wall,'trajectory_csv':stem+'.csv','policy':'unchanged public ONNX','training_performed':False,'physical_revision':'v5'}
   (out/(stem+'.json')).write_text(json.dumps(result,indent=2));records.append(result);(out/'facility-mobility.json').write_text(json.dumps(records,indent=2));print(json.dumps(result),flush=True)
 (out/'facility-mobility.json').write_text(json.dumps(records,indent=2))

def worker(args):
 ds=json.loads((BASE/'datasets.json').read_text())[args.case];control=args.variant=='control';root=ds['control_root'] if control else ds['root'];out=ds['control'] if control else ds['run']
 os.environ.update(ROBOT_REVIEW_ROOT=root,ROBOT_REVIEW_OUT=out,ROBOT_REVIEW_LEVELS='ground',MUJOCO_GL='osmesa')
 from v5_runtime import configure
 mobility,wind,gas,planning=configure()
 if args.stage=='mobility':mobility_run(mobility,planning)
 elif args.stage=='wind':wind.potential_wind(mobility.prepare()[1]);wind.build_bridge()
 elif args.stage=='gas':
  gas.main()
  config=json.loads((Path(out)/'gas-config.json').read_text());config.update({'physical_geometry_revision':'v5 individual parts' if not control else 'v3 control','ray_geometry':'MuJoCo first static geometry intersection, ideal opaque diffuse reflection; all v4 component solids included','gas_subgrid':'Partial solid fraction modifies harmonic wind conductivity. GADEN binary threshold 0.5; no subcell scattering.','paired_control':'Same fractional grid and wind method for old/new geometry, with fixed source IDs and thresholds.'});(Path(out)/'gas-config.json').write_text(json.dumps(config,indent=2))
 elif args.stage=='validate':
  import validate_facility_gas as check
  check.potential_wind=wind.potential_wind;check.main()

def batch():
 datasets=json.loads((BASE/'datasets.json').read_text());start=time.time();records=[]
 from concurrent.futures import ThreadPoolExecutor
 def launch_mobility(entry):
  case,ds=entry;out=Path(ds['run']);stamp=out/'mobility-complete.json'
  if stamp.exists():return
  with (out/'mobility.log').open('a') as log:
   subprocess.run([sys.executable,__file__,'--case',case,'--variant','physical','--stage','mobility'],stdout=log,stderr=subprocess.STDOUT,check=True)
  stamp.write_text(json.dumps({'case':case,'stage':'mobility','finished_unix':time.time()},indent=2))
 (BASE/'progress.json').write_text(json.dumps({'stage':'physical mobility in five independent facilities','started_unix':start},indent=2))
 with ThreadPoolExecutor(max_workers=5) as executor:list(executor.map(launch_mobility,datasets.items()))
 for case,ds in datasets.items():
  for variant,stages in [('physical',['mobility','wind','gas','validate']),('control',['wind','gas','validate'])]:
   out=Path(ds['run'] if variant=='physical' else ds['control'])
   for stage in stages:
    stamp=out/(stage+'-complete.json');state={'facility':case,'variant':variant,'stage':stage,'elapsed_s':time.time()-start}
    (BASE/'progress.json').write_text(json.dumps(state,indent=2))
    if stamp.exists():continue
    print(json.dumps(state),flush=True)
    with (out/(stage+'.log')).open('a') as f:
     subprocess.run([sys.executable,__file__,'--case',case,'--variant',variant,'--stage',stage],stdout=f,stderr=subprocess.STDOUT,check=True)
    stamp.write_text(json.dumps(state|{'finished_unix':time.time()},indent=2));records.append(state)
  (BASE/'completed-cases.json').write_text(json.dumps([*datasets][:list(datasets).index(case)+1],indent=2))
 (BASE/'execution-complete.json').write_text(json.dumps({'wall_seconds':time.time()-start,'stages':records},indent=2))

if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--case');p.add_argument('--variant',choices=['physical','control'],default='physical');p.add_argument('--stage',choices=['mobility','wind','gas','validate']);args=p.parse_args()
 if args.case:worker(args)
 else:batch()
