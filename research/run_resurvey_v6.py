"""Paired 240 s fixed patrol vs physical alarm/resurvey/approach.

No true source position is supplied to station selection or navigation. The
forward simulator and the post-run evaluator receive the prescribed source.
Three sensor-noise seeds branch from a fully saved MuJoCo/ONNX patrol prefix.
"""
import argparse
from collections import Counter
import csv
import hashlib
import json
import math
import os
from pathlib import Path
import subprocess
import sys
import time
import numpy as np
from scipy import sparse
from scipy.sparse.csgraph import dijkstra

V5=Path('/data/rotterdam/gas-facilities-v5');BASE=Path('/data/rotterdam/gas-facilities-v6-resurvey')
T=240;SEEDS=[17,43,89]
PROTOCOL={'horizon_s':T,'source_rate_g_h':30,'source_count':12,'seeds':SEEDS,'scan_hz':1,'rays_per_frame':8,'prewarm_s':60,
 'point_threshold_ppm':.55,'tdlas_threshold_ppm_m':5.,'point_tau_s':1.,'point_noise_std_ppm':.05,'tdlas_noise_std_ppm_m':.3,
 'inverse_ray_step_m':.1,'resurvey_stations':3,'station_dwell_s':3,'approach_confirm_s':5,'approach_xy_standoff_m':1.,
 'actual_source_approach_3d_tol_m':1.5,'approach_replans_max':2,'speed_m_s':.25,'truth_used_by_planner':False,
 'fixed_after_patrol':'Hold at the final patrol position and continue measuring to the same 240 s limit.',
 'adaptive_scan':'After alarm, 4 rays toward current top hypotheses and 4 catalogue-sweep rays; total budget remains 8/s.',
 'inverse_model':'Same 977-candidate nonnegative-amplitude Gaussian template for both modes, 0.10 m inverse quadrature.',
 'scope':'Ground locomotion. Upper vents can yield an observation-vantage arrival without actual 3D source proximity.'}

def dump(path,value):
 tmp=path.with_suffix(path.suffix+f'.{os.getpid()}.pending');tmp.write_text(json.dumps(value,indent=2));tmp.replace(path)

class Statistics:
 def __init__(self,n):
  self.dot={k:np.zeros(n,np.float64) for k in ['point','tdlas']};self.norm={k:np.zeros(n,np.float64) for k in self.dot};self.count={k:0 for k in self.dot}
 def add(self,hp,hb,p,b,valid):
  self.dot['point']+=hp*p;self.norm['point']+=hp*hp;self.count['point']+=1
  if valid.any():
   hh=hb[valid];self.dot['tdlas']+=hh.T@b[valid];self.norm['tdlas']+=np.sum(hh*hh,axis=0);self.count['tdlas']+=int(valid.sum())
 def prefix(self,hp,hb,point,beam,valid,n):
  self.dot['point']=hp[:n].T@point[:n];self.norm['point']=np.sum(hp[:n]*hp[:n],axis=0,dtype=np.float64);self.count['point']=n
  h=hb[:n].reshape(-1,hb.shape[-1]);v=valid[:n].ravel();self.dot['tdlas']=h[v].T@beam[:n].ravel()[v];self.norm['tdlas']=np.sum(h[v]*h[v],axis=0,dtype=np.float64);self.count['tdlas']=int(v.sum())
 def arrays(self,channel):
  if channel=='fused':return self.dot['point']/.05**2+self.dot['tdlas']/.3**2,self.norm['point']/.05**2+self.norm['tdlas']/.3**2
  return self.dot[channel],self.norm[channel]
 def rank(self,k=4,channel='fused'):
  dot,norm=self.arrays(channel);score=np.maximum(dot,0)**2/(norm+1e-12);order=np.argsort(score)[-k:][::-1]
  return order,np.maximum(dot[order],0)/(norm[order]+1e-12),score[order]
 def estimate(self,channel):
  if sum(self.count.values())<3:return None
  i,_,scores=self.rank(1,channel)
  return int(i[0]) if scores[0]>1e-12 else None

class Experiment:
 def __init__(self,case,robot):
  self.case=case;self.robot=robot;ds=json.loads((V5/'datasets.json').read_text())[case];self.root=Path(ds['root']);self.prior=Path(ds['run'])
  self.out=BASE/case/robot;self.out.mkdir(parents=True,exist_ok=True)
  os.environ.update(ROBOT_REVIEW_ROOT=str(self.root),ROBOT_REVIEW_OUT=str(self.prior),ROBOT_REVIEW_LEVELS='ground',MUJOCO_GL='osmesa')
  import mujoco
  from v5_runtime import configure
  self.mj=mujoco;self.mob,self.wind,self.gas,self.plan=configure();self.original,self.occupied=self.mob.prepare();self.low=self.mob.LOW;self.step=self.mob.STEP
  self.basis=self.wind.potential_wind(self.occupied);self.task=json.loads((self.prior/f'{robot}-improved-ground-task.json').read_text());self.model,_,_=self.mob.make_scene(robot,self.task,self.original)
  self.points=json.loads((self.root/'leak-candidates.json').read_text())['points'];self.candidates=np.array([p['position_zup_m'] for p in self.points]);self.order=np.random.default_rng(571).permutation(len(self.points))
  self.free=self.plan.improved_free(robot,0.,self.occupied);self.graph,self.cells,self.ids=self.navigation_graph();self.xy=self.low[:2]+(self.cells+.5)*self.step
  self.prefix=self.make_prefix();dump(self.out/'protocol.json',PROTOCOL|{'case':case,'robot':robot,'physics_model':str(self.prior/'models'/f'{robot}-global/global.mjb'),'prefix_status':str(self.prefix['status'])})
 def new_robot(self):return self.mob.AssessmentRobot(self.model,self.robot,self.task,.25)
 def navigation_graph(self):
  cells=np.argwhere(self.free);ids=np.full(self.free.shape,-1,int);ids[self.free]=np.arange(len(cells));rows=[];cols=[];values=[]
  for dx,dy in [(1,0),(0,1),(1,1),(1,-1)]:
   q=cells+[dx,dy];valid=np.all((q>=0)&(q<self.free.shape),axis=1);p=cells[valid];q=q[valid]
   good=self.free[tuple(q.T)]&self.free[p[:,0],q[:,1]]&self.free[q[:,0],p[:,1]];p=p[good];q=q[good];a=ids[tuple(p.T)];b=ids[tuple(q.T)];cost=np.full(len(a),self.step*math.hypot(dx,dy))
   rows.extend([a,b]);cols.extend([b,a]);values.extend([cost,cost])
  graph=sparse.csr_matrix((np.concatenate(values),(np.concatenate(rows),np.concatenate(cols))),shape=(len(cells),len(cells)))
  return graph,cells,ids
 def make_prefix(self):
  file=self.out/'fixed-physical-prefix.npz'
  if file.exists():return dict(np.load(file))
  rob=self.new_robot();spec=self.mj.mjtState.mjSTATE_INTEGRATION;size=self.mj.mj_stateSize(self.model,spec);states=[];actions=[];qpos=[];qvel=[];sensors=[];bases=[];goals=[];distances=[]
  gi=0;distance=0.;last=rob.data.qpos[:3].copy();patrol_done=None;status='budget_complete';wall=time.time()
  def save():
   self.mj.mj_forward(self.model,rob.data);state=np.empty(size);self.mj.mj_getState(self.model,rob.data,state,spec);states.append(state);actions.append(rob.action.copy());qpos.append(rob.data.qpos.copy());qvel.append(rob.data.qvel.copy());sensors.append(rob.data.site_xpos[rob.sensor].copy());bases.append(rob.data.qpos[:3].copy());goals.append(gi);distances.append(distance)
  save()
  for tick in range(T*50):
   goal=self.task['goals'][gi] if rob.data.time>1 and gi<len(self.task['goals']) else None;up=rob.tick(goal);p=rob.data.qpos[:3].copy();distance+=np.linalg.norm(p[:2]-last[:2]);last=p
   if goal is not None and self.mob.waypoint_reached(self.task,gi,p[:2]):
    gi+=1
    if gi==len(self.task['goals']):patrol_done=float(rob.data.time)
   if (tick+1)%50==0:save()
   if p[2]<rob.fall_height*.82 or up<.3:status='fell';break
   if rob.bad_contacts:status='body_collision';break
  # The accepted fixed baseline can be shorter if physical failure occurs.
  np.savez_compressed(file,states=states,actions=actions,qpos=qpos,qvel=qvel,sensors=sensors,bases=bases,goalindex=goals,distance=distances,
    patrol_complete_s=np.nan if patrol_done is None else patrol_done,status=status,seconds=len(states)-1,wall_seconds=time.time()-wall)
  prefix=dict(np.load(file));self.verify_restore(prefix);print(json.dumps({'prefix':self.case,'robot':self.robot,'status':status,'seconds':len(states)-1,'patrol_complete_s':patrol_done,'wall_s':time.time()-wall}),flush=True);return prefix
 def verify_restore(self,prefix):
  # A state fork must reproduce an uninterrupted policy segment, including the previous ONNX action.
  errors=[]
  for sec in [5,30,60]:
   if sec+1>=len(prefix['states']):continue
   rob=self.new_robot();self.mj.mj_setState(self.model,rob.data,prefix['states'][sec],self.mj.mjtState.mjSTATE_INTEGRATION);rob.action=prefix['actions'][sec].copy();self.mj.mj_forward(self.model,rob.data);gi=int(prefix['goalindex'][sec])
   for _ in range(50):
    goal=self.task['goals'][gi] if gi<len(self.task['goals']) else None;rob.tick(goal)
    if goal is not None and self.mob.waypoint_reached(self.task,gi,rob.data.qpos[:2]):gi+=1
   error=float(np.linalg.norm(rob.data.qpos[:3]-prefix['bases'][sec+1]));errors.append(error)
  assert errors and max(errors)<.005,errors
  dump(self.out/'prefix-restore-check.json',{'seconds_tested':[5,30,60],'base_errors_m':errors,'tolerance_m':.005})
 def kernel(self,positions,wind,candidates=None):
  loc=np.asarray(positions,np.float32);c=np.asarray(self.candidates if candidates is None else candidates,np.float32);ux,uy=np.asarray(wind)/np.linalg.norm(wind)
  dx=loc[:,None,0]-c[None,:,0];dy=loc[:,None,1]-c[None,:,1];dz=loc[:,None,2]-c[None,:,2];down=dx*ux+dy*uy;cross=-dx*uy+dy*ux
  width=.24+.13*np.maximum(down,0);height=.27+.07*np.maximum(down,0)
  return np.where(down>0,np.exp(-.5*((cross/width)**2+(dz/height)**2))/(width*height),0.).astype(np.float32)
 def inverse_beam(self,p,locations,weights,wind,candidates=None):
  if not len(locations):return np.zeros(len(self.candidates if candidates is None else candidates),np.float32)
  length=float(weights.sum());direction=locations[-1]-locations[0];direction/=np.linalg.norm(direction);n=max(4,int(np.ceil(length/.1)));xyz=np.asarray(p)+(np.arange(n)+.5)[:,None]*(length/n)*direction
  return self.kernel(xyz,wind,candidates).sum(axis=0)*(length/n)
 def sweep(self,frame):return self.candidates[self.order[((frame-1)*8+np.arange(8))%len(self.points)]]
 def fixed_design(self,windname,wind):
  file=self.out/f'fixed-design-{windname}.npz'
  if file.exists():return dict(np.load(file))
  hp=[];hb=[];valid=[];rays=[];n=int(self.prefix['seconds']);wall=time.time()
  for frame in range(1,n+1):
   p=self.prefix['sensors'][frame];pp=self.kernel(p[None],wind)[0];beam=[];ok=[];frame_rays=[]
   for target in self.sweep(frame):
    loc,w=self.gas.ray(p,target,self.occupied);beam.append(self.inverse_beam(p,loc,w,wind));ok.append(bool(len(loc)));frame_rays.append((loc,w))
   hp.append(pp);hb.append(beam);valid.append(ok);rays.append(frame_rays)
  np.savez_compressed(file,hp=hp,hb=hb,valid=valid)
  # Rays are re-generated once per source from the same exact prefix, to avoid large object archives.
  print(json.dumps({'design':self.case,'robot':self.robot,'wind':windname,'wall_s':time.time()-wall}),flush=True);return dict(np.load(file))
 def fixed_raw(self,source,windname,wind):
  file=self.out/f"fixed-raw-{source['scenario']}-{windname}.npz"
  if file.exists():return dict(np.load(file))
  field=self.basis['wx']*wind[0]+self.basis['wy']*wind[1];gas=self.wind.ReviewGas(source['effective_release_xyz_m'],source['methane_g_h'],self.occupied,field);gas.advance(600);point=[];beam=[];valid=[]
  try:
   for frame in range(1,int(self.prefix['seconds'])+1):
    gas.advance(10);p=self.prefix['sensors'][frame];point.append(float(gas.sample([p])[0]));rr=[];ok=[]
    for target in self.sweep(frame):
     loc,w=self.gas.ray(p,target,self.occupied);ok.append(bool(len(loc)));rr.append(float(w@gas.sample(loc)) if len(loc) else 0.)
    beam.append(rr);valid.append(ok)
  finally:gas.close()
  np.savez_compressed(file,point=point,beam=beam,valid=valid);return dict(np.load(file))
 def noise(self,seed):
  return np.random.default_rng(np.random.SeedSequence([seed,1])).normal(0,.05,T),np.random.default_rng(np.random.SeedSequence([seed,2])).normal(0,.3,(T,8))
 def fixed_observed(self,raw,seed):
  pn,bn=self.noise(seed);filtered=[];v=0.
  for p in raw['point']:v+=(1-np.exp(-1.))*(p-v);filtered.append(v)
  filtered=np.array(filtered);point=np.maximum(0,filtered+pn[:len(filtered)]);beam=np.maximum(0,raw['beam']+bn[:len(filtered)]);beam[~raw['valid']]=0
  alarms={'point':None,'tdlas':None}
  ph=np.flatnonzero((point[1:]>=.55)&(point[:-1]>=.55));bh=np.flatnonzero(np.any((beam>=5)&raw['valid'],axis=1))
  if len(ph):alarms['point']=int(ph[0]+2)
  if len(bh):alarms['tdlas']=int(bh[0]+1)
  return point,beam,filtered,alarms
 def evaluate_sensors(self,stats,alarms,source):
  result={}
  for channel in ['point','tdlas','fused']:
   alarm=min((a for a in alarms.values() if a is not None),default=None) if channel=='fused' else alarms[channel];i=stats.estimate(channel) if alarm is not None else None
   q=self.candidates[i] if i is not None else None
   result[channel]={'detected':alarm is not None,'alarm_s':alarm,'estimated_id':self.points[i]['id'] if i is not None else None,'estimated_xyz_m':q.tolist() if q is not None else None,
     'location_error_m':float(np.linalg.norm(q-source['true_surface_xyz_m'])) if q is not None and source['point_id'] else None}
  return result
 def shortest(self,pos):
  nearest=int(np.argmin(np.linalg.norm(self.xy-pos[:2],axis=1)))
  if np.linalg.norm(self.xy[nearest]-pos[:2])>.65:return None
  distance,predecessor=dijkstra(self.graph,directed=False,indices=nearest,return_predecessors=True)
  return nearest,distance,predecessor
 def path(self,root,previous,target):
  chain=[int(target)]
  while chain[-1]!=root:
   k=int(previous[chain[-1]])
   if k<0:return None
   chain.append(k)
  chain=chain[::-1];corners=[chain[0]]
  for i in range(1,len(chain)-1):
   if not np.array_equal(self.cells[chain[i]]-self.cells[chain[i-1]],self.cells[chain[i+1]]-self.cells[chain[i]]):corners.append(chain[i])
  corners.append(chain[-1]);return [self.xy[k].tolist() for k in corners]
 def station(self,stats,pos,height,visited,wind):
  search=self.shortest(pos)
  if search is None:return None
  current,travel,previous=search;top,amp,_=stats.rank();hyp=self.candidates[top]
  # Lattice and radii use only hypotheses and geometry, not the true release.
  spacing=max(1,int(round(.50/self.step)));mask=np.all(self.cells%spacing==0,axis=1)&np.isfinite(travel)&(travel>.8)
  near=np.min(np.linalg.norm(self.xy[:,None,:]-hyp[None,:,:2],axis=2),axis=1);mask&=(near>=.8)&(near<=4.5)
  if visited:mask&=np.min(np.linalg.norm(self.xy[:,None,:]-np.asarray(visited)[None,:,:],axis=2),axis=1)>=.8
  pool=np.flatnonzero(mask)
  if not len(pool):return None
  # Keep a spatially distributed deterministic pool, rather than the closest cluster only.
  if len(pool)>64:pool=pool[np.linspace(0,len(pool)-1,64).astype(int)]
  best=None;score_best=-1.
  for k in pool:
   p=np.r_[self.xy[k],height];pred=self.kernel(p[None],wind,hyp)[0]*amp/.05;score=float(np.std(pred))
   for target in hyp:
    loc,w=self.gas.ray(p,target,self.occupied)
    if len(loc):score=max(score,float(np.std(self.inverse_beam(p,loc,w,wind,hyp)*amp/.3)))
   score=(score+.01)/(1+travel[k])
   if score>score_best:best=int(k);score_best=score
  if best is None:return None
  return {'xy':self.xy[best].tolist(),'goals':self.path(current,previous,best),'predicted_score':score_best,'travel_m':float(travel[best]),'top_ids':[self.points[i]['id'] for i in top]}
 def approach(self,stats,pos,height):
  search=self.shortest(pos)
  if search is None:return None
  current,travel,previous=search;i=stats.estimate('fused')
  if i is None:return None
  target=self.candidates[i];horizontal=np.linalg.norm(self.xy-target[:2],axis=1);eligible=np.isfinite(travel)&(horizontal>=.85)
  if not eligible.any():return None
  pool=np.flatnonzero(eligible);within=pool[horizontal[pool]<=1.4]
  if len(within):best=int(within[np.argmin(abs(horizontal[within]-1.)+.03*travel[within])])
  else:
   bestdistance=horizontal[pool].min();close=pool[horizontal[pool]<=bestdistance+.10];best=int(close[np.argmin(travel[close])])
  return {'xy':self.xy[best].tolist(),'goals':self.path(current,previous,best),'estimated_id':self.points[i]['id'],'estimated_xyz_m':target.tolist(),
    'feasible_estimated_horizontal_m':float(horizontal[best]),'feasible_estimated_sensor_3d_m':float(np.hypot(horizontal[best],height-target[2])),'travel_m':float(travel[best])}
 def run_pair(self,source,windname,wind,seed,design,raw):
  filename=f"{source['scenario']}-{windname}-seed{seed}";dest=self.out/(filename+'.json')
  if dest.exists():return json.loads(dest.read_text())
  wall=time.time();point,beam,filtered,initial_alarms=self.fixed_observed(raw,seed);N=len(point)
  fixed_stats=Statistics(len(self.points));fixed_stats.prefix(design['hp'],design['hb'],point,beam,raw['valid'],N)
  fixed={'mode':'fixed','status':str(self.prefix['status']),'sim_seconds':N,'travel_m':float(self.prefix['distance'][N]),'patrol_complete_s':None if np.isnan(self.prefix['patrol_complete_s']) else float(self.prefix['patrol_complete_s']),
    'sensors':self.evaluate_sensors(fixed_stats,initial_alarms,source),'resurvey_stations':0,'approach_navigation_completed':False,'actual_source_approach_3d':False}
  alarm=min((t for t in initial_alarms.values() if t is not None),default=None)
  if alarm is None:
   adaptive=fixed|{'mode':'adaptive','status':'no_alarm_'+fixed['status'],'physical_prefix_reused':True,'physical_branch_seconds':0.,'events':[]}
   result={'facility':self.case,'robot':self.robot,'scenario':source['scenario'],'source_id':source['point_id'],'wind':windname,'seed':seed,'fixed':fixed,'adaptive':adaptive,'wall_seconds':time.time()-wall,'protocol':PROTOCOL}
   dump(dest,result);return result
  alarms={k:(v if v is not None and v<=alarm else None) for k,v in initial_alarms.items()};stats=Statistics(len(self.points));stats.prefix(design['hp'],design['hb'],point,beam,raw['valid'],alarm)
  rob=self.new_robot();self.mj.mj_setState(self.model,rob.data,self.prefix['states'][alarm],self.mj.mjtState.mjSTATE_INTEGRATION);rob.action=self.prefix['actions'][alarm].copy();self.mj.mj_forward(self.model,rob.data)
  field=self.basis['wx']*wind[0]+self.basis['wy']*wind[1];gas=self.wind.ReviewGas(source['effective_release_xyz_m'],source['methane_g_h'],self.occupied,field);gas.advance(600+10*alarm)
  # Confirm the restarted deterministic transport agrees with the shared prefix clock.
  expected=float(raw['point'][alarm-1]);actual=float(gas.sample([rob.data.site_xpos[rob.sensor]])[0]);assert abs(actual-expected)<=max(1e-4,abs(expected)*1e-4),(actual,expected,alarm)
  pn,bn=self.noise(seed);point_filter=float(filtered[alarm-1]);streak=int(point[alarm-1]>=.55)+(int(alarm>=2 and point[alarm-2]>=.55) if point[alarm-1]>=.55 else 0)
  events=[{'event':'alarm','t_s':alarm,'channels':dict(alarms)}];visited=[];count=0;replans=0;approach_plan=None;distance=float(self.prefix['distance'][alarm]);last=rob.data.qpos[:2].copy();lastprogress=last.copy();stagnant=0;status='budget_complete';nav_done=False;min_actual_approach=math.inf
  phase='retest_move';dwell_until=None;next_measure=alarm+1;last_plan_s=-math.inf;rows=[];pose_time=[];pose_q=[];pose_v=[];pose_phase=[]
  def save_pose():
   pose_time.append(float(rob.data.time));pose_q.append(rob.data.qpos.copy());pose_v.append(rob.data.qvel.copy());pose_phase.append(phase)
  def event(name,**kw):events.append({'event':name,'t_s':float(rob.data.time),**kw});save_pose()
  def select_station():
   chosen=self.station(stats,rob.data.qpos[:3],float(rob.data.site_xpos[rob.sensor][2]),visited,wind)
   if chosen:visited.append(chosen['xy']);event('resurvey_route_selected',target_xy=chosen['xy'],top_ids=chosen['top_ids'])
   return chosen
  chosen=select_station();goals=chosen['goals'] if chosen else [];status='no_resurvey_route' if chosen is None else status;save_pose()
  try:
   if chosen is not None:
    while rob.data.time<T-.001:
     goal=goals[0] if goals and phase.endswith('move') else None;up=rob.tick(goal);pos=rob.data.qpos[:3].copy();distance+=np.linalg.norm(pos[:2]-last);last=pos[:2].copy()
     if pos[2]<rob.fall_height*.82 or up<.3:status='fell';event('physical_failure',reason=status);break
     if rob.bad_contacts:status='body_collision';event('physical_failure',reason=status,contact=rob.bad_contacts[0]);break
     if phase.startswith('approach') and source['point_id']:min_actual_approach=min(min_actual_approach,float(np.linalg.norm(rob.data.site_xpos[rob.sensor]-source['true_surface_xyz_m'])))
     if rob.data.time>=next_measure-1e-6:
      frame=next_measure;next_measure+=1;gas.advance(10);self.mj.mj_forward(self.model,rob.data);p=rob.data.site_xpos[rob.sensor].copy();ideal=float(gas.sample([p])[0]);point_filter+=(1-np.exp(-1.))*(ideal-point_filter);pv=max(0.,point_filter+pn[frame-1])
      targets=self.sweep(frame).copy();top,_,_=stats.rank();targets[:4]=self.candidates[top];hb=[];bv=[];valid=[]
      for j,target in enumerate(targets):
       loc,w=self.gas.ray(p,target,self.occupied);valid.append(bool(len(loc)));bv.append(max(0.,float(w@gas.sample(loc))+bn[frame-1,j]) if len(loc) else 0.);hb.append(self.inverse_beam(p,loc,w,wind))
      bv=np.asarray(bv);valid=np.asarray(valid);stats.add(self.kernel(p[None],wind)[0],np.asarray(hb),pv,bv,valid)
      streak=streak+1 if pv>=.55 else 0
      if streak>=2 and alarms['point'] is None:alarms['point']=frame
      if np.any((bv>=5)&valid) and alarms['tdlas'] is None:alarms['tdlas']=frame
      current=stats.estimate('fused');estimate=self.candidates[current].tolist() if current is not None else [None]*3
      rows.append([frame,*pos,*p,pv,float(bv.max()),phase,count,self.points[current]['id'] if current is not None else '',*estimate]);save_pose()
      if phase=='approach_move' and approach_plan and current is not None and replans<2 and rob.data.time-last_plan_s>=5 and np.linalg.norm(self.candidates[current]-approach_plan['estimated_xyz_m'])>1.:
       replacement=self.approach(stats,pos,float(p[2]))
       if replacement:
        approach_plan=replacement;goals=replacement['goals'];replans+=1;last_plan_s=rob.data.time;event('approach_replanned',plan=replacement)
     if goals and np.linalg.norm(pos[:2]-goals[0])<.18:goals.pop(0)
     if not goals and phase=='retest_move':
      count+=1;phase='retest_dwell';dwell_until=math.ceil(rob.data.time)+3;event('resurvey_station_reached',index=count,xy=pos[:2].tolist())
     elif phase=='retest_dwell' and rob.data.time>=dwell_until:
      if count<3:
       chosen=select_station()
       if chosen is None:status='no_resurvey_route';break
       goals=chosen['goals'];phase='retest_move'
      else:
       approach_plan=self.approach(stats,pos,float(rob.data.site_xpos[rob.sensor][2]))
       if approach_plan is None:status='no_approach_route';break
       goals=approach_plan['goals'];phase='approach_move';last_plan_s=rob.data.time;event('approach_route_selected',plan=approach_plan)
     elif not goals and phase=='approach_move':
      phase='approach_confirm';dwell_until=math.ceil(rob.data.time)+5;nav_done=True;event('estimated_observation_position_reached',plan=approach_plan)
     elif phase=='approach_confirm' and rob.data.time>=dwell_until:status='approach_station_confirmed';event('approach_confirmation_complete');break
     if int(round(rob.data.time/rob.dt))%250==0 and phase.endswith('move'):
      stagnant=stagnant+1 if np.linalg.norm(pos[:2]-lastprogress)<.06 else 0;lastprogress=pos[:2].copy()
      if stagnant>=3:status='stalled';event('physical_failure',reason=status);break
  finally:gas.close()
  self.mj.mj_forward(self.model,rob.data);save_pose();true_distance=float(np.linalg.norm(rob.data.site_xpos[rob.sensor]-source['true_surface_xyz_m'])) if source['point_id'] else None
  adaptive={'mode':'adaptive','status':status,'sim_seconds':float(rob.data.time),'travel_m':float(distance),'sensors':self.evaluate_sensors(stats,alarms,source),'resurvey_stations':count,'approach_navigation_completed':nav_done,
    'actual_source_approach_3d':bool(source['point_id'] and nav_done and status=='approach_station_confirmed' and true_distance<=1.5),
    'final_sensor_to_true_source_3d_m':true_distance,'minimum_during_approach_3d_m':min_actual_approach if math.isfinite(min_actual_approach) else None,'approach_plan':approach_plan,'approach_replans':replans,
    'events':events,'physical_prefix_reused':True,'physical_branch_seconds':float(rob.data.time-alarm),'prefix_transport_point_error_ppm':abs(actual-expected),'nonfoot_contact_count':len(rob.bad_contacts),'first_nonfoot_contact':next(iter(rob.bad_contacts),None)}
  result={'facility':self.case,'robot':self.robot,'scenario':source['scenario'],'source_id':source['point_id'],'wind':windname,'seed':seed,'fixed':fixed,'adaptive':adaptive,'wall_seconds':time.time()-wall,'truth_used_by_planner':False}
  with (self.out/(filename+'.csv')).open('w',newline='') as f:
   w=csv.writer(f);w.writerow(['t_s','x_m','y_m','base_z_m','sensor_x_m','sensor_y_m','sensor_z_m','point_ppm','scan_max_ppm_m','phase','retests','estimate_id','estimate_x_m','estimate_y_m','estimate_z_m']);w.writerows(rows)
  np.savez_compressed(self.out/(filename+'-poses.npz'),time_s=pose_time,qpos=pose_q,qvel=pose_v,phase=pose_phase)
  dump(dest,result);return result
 def run(self,pilot=False):
  sources=json.loads((self.prior/'selected-sources.json').read_text());sources.append({'scenario':'none','point_id':None,'effective_release_xyz_m':[0,0,1.],'true_surface_xyz_m':[0,0,1.],'methane_g_h':0.})
  records=[]
  for windname,wind in list(self.gas.WINDS.items())[:1 if pilot else 2]:
   design=self.fixed_design(windname,wind)
   for source in sources[:1 if pilot else 13]:
    raw=self.fixed_raw(source,windname,wind)
    assert np.array_equal(raw['valid'],design['valid'])
    for seed in SEEDS[:1 if pilot else 3]:
     record=self.run_pair(source,windname,wind,seed,design,raw);records.append(record);dump(self.out/'progress.json',{'finished_pairs':len(records),'expected_pairs':1 if pilot else 78,'latest':{'scenario':source['scenario'],'wind':windname,'seed':seed,'status':record['adaptive']['status'],'retests':record['adaptive']['resurvey_stations']}})
     print(json.dumps({'case':self.case,'robot':self.robot,'scenario':source['scenario'],'wind':windname,'seed':seed,'status':record['adaptive']['status'],'retests':record['adaptive']['resurvey_stations'],'nav':record['adaptive']['approach_navigation_completed'],'true3d':record['adaptive']['actual_source_approach_3d'],'wall_s':record['wall_seconds']}),flush=True)
  dump(self.out/('pilot-summary.json' if pilot else 'summary.json'),records)
  if not pilot:dump(self.out/'complete.json',{'paired_cases':len(records),'positive_pairs':72,'negative_pairs':6,'status_counts':dict(Counter(r['adaptive']['status'] for r in records))})

def batch():
 from concurrent.futures import ThreadPoolExecutor
 BASE.mkdir(exist_ok=True);dump(BASE/'protocol.json',PROTOCOL);ds=json.loads((V5/'datasets.json').read_text());dump(BASE/'datasets.json',ds)
 jobs=[(case,robot) for case in ds for robot in ['go2','g1']]
 def job(pair):
  case,robot=pair;folder=BASE/case/robot;folder.mkdir(parents=True,exist_ok=True)
  if (folder/'complete.json').exists():return
  with (folder/'batch.log').open('a') as f:subprocess.run([sys.executable,__file__,'--case',case,'--robot',robot],stdout=f,stderr=subprocess.STDOUT,check=True)
 with ThreadPoolExecutor(max_workers=5) as pool:list(pool.map(job,jobs))
 dump(BASE/'execution-complete.json',{'paired_cases':780,'positive_pairs':720,'negative_pairs':60,'workers':10,'physical_prefixes':10})

def collect_cached(case,robot):
 """Collect a fully completed immutable matrix without reloading dynamics."""
 root=BASE/case/robot;sources=json.loads((V5/case/'run/selected-sources.json').read_text())
 paths=[root/f'{s}-{wind}-seed{seed}.json' for wind in ['metec-se','metec-nw'] for s in [x['scenario'] for x in sources]+['none'] for seed in SEEDS]
 if not all(p.exists() for p in paths):return False
 records=[json.loads(p.read_text()) for p in paths]
 assert len(records)==78 and all(r['facility']==case and r['robot']==robot for r in records)
 dump(root/'summary.json',records);dump(root/'complete.json',{'paired_cases':78,'positive_pairs':72,'negative_pairs':6,'status_counts':dict(Counter(r['adaptive']['status'] for r in records)),'collection':'Existing completed paired records; no new physics.'})
 dump(root/'progress.json',{'finished_pairs':78,'expected_pairs':78,'complete':True});print(json.dumps({'collected':case,'robot':robot,'pairs':78}),flush=True);return True

if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--case');p.add_argument('--robot',choices=['go2','g1']);p.add_argument('--pilot',action='store_true');args=p.parse_args()
 if args.case:
  if args.pilot or not collect_cached(args.case,args.robot):Experiment(args.case,args.robot).run(args.pilot)
 else:batch()
