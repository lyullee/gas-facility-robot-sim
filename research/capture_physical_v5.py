"""Render saved joint states from the newly executed full-detail trials."""
import hashlib
import json
from pathlib import Path
import numpy as np
import mujoco
import trimesh
import realistic_facilities as visual

BASE=Path('/data/rotterdam/gas-facilities-v5');OLD=Path('/data/rotterdam/gas-facilities-v3');CAP=BASE/'report-captures'
CAP.mkdir(exist_ok=True)

def snapshot(case,robot):
 root=BASE/case;out=root/'run';stem=f'{robot}-matched_ground-rep0';poses=np.load(out/(stem+'-poses.npz'))
 trace=np.genfromtxt(out/(stem+'.csv'),delimiter=',',names=True);prior=json.loads((OLD/'report-captures'/f'{case}_{robot}_ground.json').read_text());roi=np.array(prior['base_xyz_m'])[:2]
 distance=np.linalg.norm(poses['qpos'][:,:2]-roi,axis=1);allowed=(poses['time_s']>5)&(poses['time_s']<poses['time_s'][-1]-3)
 index=int(np.argmin(np.where(allowed,distance,np.inf)));qpos=poses['qpos'][index];qvel=poses['qvel'][index];time=float(poses['time_s'][index])
 modelpath=out/'models'/f'{robot}-global/global.mjb';model=mujoco.MjModel.from_binary_path(str(modelpath));data=mujoco.MjData(model);data.qpos[:]=qpos;data.qvel[:]=qvel;mujoco.mj_forward(model,data)
 scene=trimesh.Scene()
 for i in range(model.ngeom):
  if model.geom_bodyid[i]==0 or model.geom_contype[i]!=0 or model.geom_type[i]!=mujoco.mjtGeom.mjGEOM_MESH:continue
  mid=model.geom_dataid[i];va=model.mesh_vertadr[mid];vn=model.mesh_vertnum[mid];fa=model.mesh_faceadr[mid];fn=model.mesh_facenum[mid]
  mesh=trimesh.Trimesh(model.mesh_vert[va:va+vn].copy(),model.mesh_face[fa:fa+fn].copy(),process=False)
  matid=model.geom_matid[i];color=(model.mat_rgba[matid] if matid>=0 else model.geom_rgba[i]).copy();mesh.visual=trimesh.visual.TextureVisuals(material=trimesh.visual.material.PBRMaterial(baseColorFactor=color,metallicFactor=.22,roughnessFactor=.48))
  t=np.eye(4);t[:3,:3]=data.geom_xmat[i].reshape(3,3);t[:3,3]=data.geom_xpos[i];mesh.apply_transform(t);scene.add_geometry(mesh,node_name=f'{robot}_{i}',geom_name=f'{robot}_{i}')
 scene.apply_transform([[1,0,0,0],[0,0,1,0],[0,-1,0,0],[0,0,0,1]]);scene.export(root/f'{robot}-snapshot.glb')
 row=trace[index];base_error=float(np.linalg.norm(qpos[:3]-[row[k] for k in ['x_m','y_m','base_z_m']]))
 assert base_error<1e-8
 record={'facility':case,'robot':robot,'floor':'ground','variant':'v5 full-detail physical','repeat':0,'capture_time_s':time,'base_xyz_m':qpos[:3].tolist(),'reference_trajectory':str(out/(stem+'.csv')),'reference_poses':str(out/(stem+'-poses.npz')),'reference_model':str(modelpath),'model_sha256':hashlib.sha256(modelpath.read_bytes()).hexdigest(),'replay_base_error_m':base_error,'physical_geometry_revision':'v5 individual part solids','trial_status':json.loads((out/(stem+'.json')).read_text())['status'],'source':'New physics run; saved joint state, no old trial pose reused. Gas concentration not painted into the scene.'}
 (CAP/f'{case}_{robot}_ground.json').write_text(json.dumps(record,indent=2));np.savez_compressed(CAP/f'{case}_{robot}_ground_state.npz',qpos=qpos,qvel=qvel,time=time)
 return record

if __name__=='__main__':
 datasets=json.loads((BASE/'datasets.json').read_text());visual.OUT=BASE;visual.BASE=BASE;records=[]
 for case in datasets:
  if not (BASE/case/'run/mobility-complete.json').exists():raise RuntimeError('Physical trials incomplete: '+case)
  for robot in ['go2','g1']:records.append(snapshot(case,robot))
  visual.render(case)
  for robot in ['go2','g1']:visual.render(case,robot)
 (CAP/'capture-manifest.json').write_text(json.dumps(records,indent=2));print(json.dumps({'new_trial_captures':len(records),'base_pose_max_error_m':max(r['replay_base_error_m'] for r in records)}),flush=True)
