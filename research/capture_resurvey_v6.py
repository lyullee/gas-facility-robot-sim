"""Actual saved MuJoCo joint states, three declared stages per facility/robot."""
from pathlib import Path
import hashlib,json,shutil
import numpy as np
import mujoco,trimesh
import realistic_facilities as visual
BASE=Path('/data/rotterdam/gas-facilities-v6-resurvey');V5=BASE.with_name('gas-facilities-v5');CAP=BASE/'report-captures';FIG=BASE/'report-images'
CAP.mkdir(exist_ok=True);FIG.mkdir(exist_ok=True)
def mesh(model,data,robot):
 scene=trimesh.Scene()
 for i in range(model.ngeom):
  if model.geom_bodyid[i]==0 or model.geom_contype[i]!=0 or model.geom_type[i]!=mujoco.mjtGeom.mjGEOM_MESH:continue
  mid=model.geom_dataid[i];va=model.mesh_vertadr[mid];vn=model.mesh_vertnum[mid];fa=model.mesh_faceadr[mid];fn=model.mesh_facenum[mid]
  m=trimesh.Trimesh(model.mesh_vert[va:va+vn].copy(),model.mesh_face[fa:fa+fn].copy(),process=False);matid=model.geom_matid[i];color=(model.mat_rgba[matid] if matid>=0 else model.geom_rgba[i]).copy()
  m.visual=trimesh.visual.TextureVisuals(material=trimesh.visual.material.PBRMaterial(baseColorFactor=color,metallicFactor=.22,roughnessFactor=.48));t=np.eye(4);t[:3,:3]=data.geom_xmat[i].reshape(3,3);t[:3,3]=data.geom_xpos[i];m.apply_transform(t);scene.add_geometry(m,node_name=f'{robot}_{i}',geom_name=f'{robot}_{i}')
 scene.apply_transform([[1,0,0,0],[0,0,1,0],[0,-1,0,0],[0,0,0,1]]);return scene
def capture(case,robot,scenario='01_flange_gasket',extra=False):
 root=BASE/case/robot;stem=f'{scenario}-metec-se-seed17';result=json.loads((root/(stem+'.json')).read_text());a=result['adaptive'];events=a.get('events',[]);alarm=a['sensors']['fused']['alarm_s'];prefix=np.load(root/'fixed-physical-prefix.npz')
 poses=np.load(root/(stem+'-poses.npz')) if (root/(stem+'-poses.npz')).exists() else None
 station=[e for e in events if e['event']=='resurvey_station_reached'];target=station[min(1,len(station)-1)]['t_s'] if station else a['sim_seconds']
 stages=[('alarm',alarm if alarm is not None else 240),('resurvey',target),('final',a['sim_seconds'])]
 if extra:stages=[stages[-1]]
 records=[]
 for stage,wanted in stages:
  name=f'{case}_{robot}_{"vent_" if extra else ""}{stage}';dest=FIG/(name+'.png');metadata=CAP/(name+'.json')
  if metadata.exists() and dest.exists() and json.loads(metadata.read_text()).get('camera_revision')==2:records.append(json.loads(metadata.read_text()));continue
  if poses is not None:
   idx=int(np.argmin(abs(poses['time_s']-wanted)));t=float(poses['time_s'][idx]);q=poses['qpos'][idx];v=poses['qvel'][idx]
  else:
   idx=min(int(wanted),int(prefix['seconds']));t=float(idx);q=prefix['qpos'][idx];v=prefix['qvel'][idx]
  modelpath=V5/case/'run/models'/f'{robot}-global/global.mjb';model=mujoco.MjModel.from_binary_path(str(modelpath));data=mujoco.MjData(model);data.qpos[:]=q;data.qvel[:]=v;mujoco.mj_forward(model,data)
  scratch=BASE/'capture-scenes'/name;folder=scratch/case;folder.mkdir(parents=True,exist_ok=True);(scratch/'report-captures').mkdir(exist_ok=True)
  shutil.copyfile(V5/case/'facility.glb',folder/'facility.glb');mesh(model,data,robot).export(folder/f'{robot}-snapshot.glb')
  rec={'facility':case,'robot':robot,'scenario':scenario,'wind':'metec-se','seed':17,'stage':stage,'requested_time_s':wanted,'capture_time_s':t,'base_xyz_m':q[:3].tolist(),'time_match_error_s':abs(t-wanted),'status':a['status'],'retest_stations':a['resurvey_stations'],'navigation_complete':a['approach_navigation_completed'],'actual_source_3d_approach':a['actual_source_approach_3d'],'source_pose_file':str(root/(stem+'-poses.npz')) if poses is not None else str(root/'fixed-physical-prefix.npz'),'physics_model':str(modelpath),'model_sha256':hashlib.sha256(modelpath.read_bytes()).hexdigest(),'capture_note':'Predetermined scenario 01, SE wind, seed17. Missing intermediate stage uses final state explicitly; no success-based selection.'}
  # Select only the camera, never the physical robot pose. Avoid an accidental
  # foreground pipe or bollard hiding the saved robot in a report capture.
  p=q[:3];preferred=np.arctan2(-4.8,3.0);best=None
  for angle in preferred+np.arange(16)*2*np.pi/16:
   eye=p+np.array([5.5*np.cos(angle),5.5*np.sin(angle),2.4]);visible=0
   for offset in [[0,0,.10],[.25,0,0],[-.25,0,0],[0,.18,0],[0,-.18,0]]:
    aim=p+offset;direction=aim-eye;length=np.linalg.norm(direction);gid=np.array([-1],np.int32);hit=mujoco.mj_ray(model,data,eye,direction/length,None,1,-1,gid)
    visible+=bool(hit<0 or hit>=length-.08 or model.geom_bodyid[gid[0]]!=0)
   score=visible+0.01*np.cos(angle-preferred)
   if best is None or score>best[0]:best=(score,eye)
  eye=best[1];target=p+[0,0,.35];rec.update(camera_revision=2,camera_eye_zup_m=eye.tolist(),camera_target_zup_m=target.tolist(),robot_visibility_samples=int(round(best[0])))
  (scratch/'report-captures'/f'{case}_{robot}_ground.json').write_text(json.dumps(rec));visual.OUT=scratch;visual.BASE=scratch
  original_pose=visual.pose;calls=[0]
  def view_pose(a,b):
   calls[0]+=1
   return original_pose(eye,target) if calls[0]==1 else original_pose(a,b)
  visual.pose=view_pose
  try:visual.render(case,robot)
  finally:visual.pose=original_pose
  shutil.copyfile(folder/f'{robot}-test-view.png',dest);shutil.copyfile(folder/f'{robot}-snapshot.glb',CAP/(name+'.glb'));np.savez_compressed(CAP/(name+'-state.npz'),qpos=q,qvel=v,time_s=t);metadata.write_text(json.dumps(rec,indent=2));records.append(rec)
 return records
if __name__=='__main__':
 records=[]
 for case in json.loads((V5/'datasets.json').read_text()):
  for robot in ['go2','g1']:
   path=BASE/case/robot/'01_flange_gasket-metec-se-seed17.json'
   if path.exists():records.extend(capture(case,robot))
 for robot in ['go2','g1']:
  if (BASE/'tank_storage'/robot/'03_vent_cap-metec-se-seed17.json').exists():records.extend(capture('tank_storage',robot,'03_vent_cap',True))
 (CAP/'capture-manifest.json').write_text(json.dumps(records,indent=2));print(json.dumps({'captured':len(records)}),flush=True)
