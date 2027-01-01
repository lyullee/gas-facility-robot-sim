"""Runtime adapters for full-detail v5 geometry, sensors and planning."""
import json
import os
from pathlib import Path
import time
import xml.etree.ElementTree as ET
import numpy as np
from scipy import sparse,ndimage
from scipy.sparse.linalg import cg,LinearOperator

def configure():
 import review_mobility as mobility
 import review_wind as wind
 import review_gas as gas
 import improve_routes as planning
 ROOT=mobility.ROOT;OUT=mobility.OUT;LOW=mobility.LOW;STEP=mobility.STEP

 def potential(occupied):
  save=OUT/'wind-fields-fine.npz'
  if save.exists():return dict(np.load(save))
  wall=time.time();solid=np.load(OUT/'volume-fraction.npz')['solid'];permeability=np.maximum(.02,(1-solid)**3).astype(np.float32)
  fluid=~occupied;ids=np.full(fluid.shape,-1,np.int32);ids[fluid]=np.arange(fluid.sum(),dtype=np.int32);N=int(fluid.sum())
  edge=np.zeros(fluid.shape,bool)
  for d in range(3):
   a=[slice(None)]*3;a[d]=0;edge[tuple(a)]=True;a[d]=-1;edge[tuple(a)]=True
  positions=LOW+(np.argwhere(fluid)+.5)*STEP;rows=[];cols=[];vals=[];diag=np.zeros(N,np.float32);face_weights=[]
  for d in range(3):
   a=[slice(None)]*3;b=[slice(None)]*3;a[d]=slice(None,-1);b[d]=slice(1,None)
   ia=ids[tuple(a)];ib=ids[tuple(b)];valid=(ia>=0)&(ib>=0);u=ia[valid];v=ib[valid]
   ka=permeability[tuple(a)];kb=permeability[tuple(b)];w=np.where(valid,2*ka*kb/(ka+kb+1e-12),0).astype(np.float32);weights=w[valid]
   rows.extend([u,v]);cols.extend([v,u]);vals.extend([-weights,-weights]);np.add.at(diag,u,weights);np.add.at(diag,v,weights);face_weights.append(w)
  anchored=edge[fluid];diag+=anchored*8;diag=np.maximum(diag,1e-8)
  rows.append(np.arange(N,dtype=np.int32));cols.append(np.arange(N,dtype=np.int32));vals.append(diag)
  A=sparse.csr_matrix((np.concatenate(vals),(np.concatenate(rows),np.concatenate(cols))),shape=(N,N));del rows,cols,vals
  M=LinearOperator((N,N),matvec=lambda x:x/diag);basis=[];checks=[]
  for axis in range(2):
   boundary=positions[:,axis].astype(np.float32);rhs=8*anchored*boundary
   phi,info=cg(A,rhs,x0=boundary,rtol=2e-5,atol=1e-8,maxiter=1600,M=M)
   residual=float(np.linalg.norm(A@phi-rhs)/(np.linalg.norm(rhs)+1e-12));assert info==0 and residual<3e-5,(info,residual)
   scalar=np.zeros(fluid.shape,np.float32);scalar[fluid]=phi;velocity=np.zeros((*fluid.shape,3),np.float32)
   for d in range(3):
    a=[slice(None)]*3;b=[slice(None)]*3;a[d]=slice(None,-1);b[d]=slice(1,None)
    flux=face_weights[d]*(scalar[tuple(b)]-scalar[tuple(a)])/STEP
    velocity[(*a,d)]+=.5*flux;velocity[(*b,d)]+=.5*flux
   velocity[edge&fluid]=np.eye(3)[axis];velocity[occupied]=0;basis.append(velocity)
   checks.append({'basis_axis':axis,'cg_info':int(info),'relative_linear_residual':residual});print(json.dumps({'v5_wind_basis':axis,**checks[-1]}),flush=True)
  np.savez_compressed(save,wx=basis[0],wy=basis[1]);report={'solver':'Variable-conductivity steady harmonic potential, no-flux binary solids, anchored ambient outer boundary',
   'wind_grid_m':STEP,'gas_grid_m':STEP,'fluid_unknowns':N,'wall_seconds':time.time()-wall,'linear_checks':checks,
   'subgrid_law':'Assumed k=max(0.02,(1-solid_fraction)^3), harmonic face mean. Not a calibrated screen drag model.',
   'limitations':['No turbulence, buoyancy, recirculation or pressure-system physics.','GADEN binary solid threshold 0.5; thin partial cells affect transport via resolved wind, without subcell wall scattering.','Linear convergence is not experimental or CFD validation.']}
  (OUT/'wind-validation.json').write_text(json.dumps(report,indent=2));return {'wx':basis[0],'wy':basis[1]}

 def free(robot,level,occupied,radius=None):
  height=.8 if robot=='go2' else 1.4;blocked=np.zeros(occupied.shape[:2],bool)
  tree=ET.parse(OUT/'full-authored-geometry.xml');mesh={e.get('name'):np.fromstring(e.get('vertex'),sep=' ').reshape(-1,3) for e in tree.findall('.//asset/mesh')}
  from scipy.spatial.transform import Rotation
  for e in tree.find('worldbody'):
   kind=e.get('type')
   if kind=='box':
    p=np.fromstring(e.get('pos'),sep=' ');s=np.fromstring(e.get('size'),sep=' ');q=np.fromstring(e.get('quat','1 0 0 0'),sep=' ');rot=Rotation.from_quat([*q[1:],q[0]]).as_matrix();extent=abs(rot)@s;lo,hi=p-extent,p+extent
   elif kind=='cylinder':
    ends=np.fromstring(e.get('fromto'),sep=' ').reshape(2,3);r=float(e.get('size'));lo,hi=ends.min(axis=0)-r,ends.max(axis=0)+r
   else:v=mesh[e.get('mesh')];lo,hi=v.min(axis=0),v.max(axis=0)
   if hi[2]<=level+.04 or lo[2]>=level+height:continue
   a=np.maximum(0,np.floor((lo[:2]-LOW[:2])/STEP).astype(int));b=np.minimum(blocked.shape,np.ceil((hi[:2]-LOW[:2])/STEP).astype(int))
   if np.any(b<=a):continue
   ids=np.array(np.meshgrid(*[np.arange(i,j) for i,j in zip(a,b)],indexing='ij')).reshape(2,-1).T
   if kind=='cylinder':
    d=ends[1]-ends[0]
    if abs(d[2])>1e-8:
     t=sorted([(level+.04-r-ends[0,2])/d[2],(level+height+r-ends[0,2])/d[2]]);ends=np.array([ends[0]+np.clip(t[0],0,1)*d,ends[0]+np.clip(t[1],0,1)*d])
    x=LOW[:2]+(ids+.5)*STEP;d=ends[1,:2]-ends[0,:2];t=np.clip((x-ends[0,:2])@d/max(d@d,1e-12),0,1)
    ids=ids[np.linalg.norm(x-(ends[0,:2]+t[:,None]*d),axis=1)<=r+STEP*.7072]
   if len(ids):blocked[tuple(ids.T)]=True
  available=ndimage.distance_transform_edt(~blocked)*STEP>(radius if radius else (.55 if robot=='go2' else .38))
  # The assigned mission remains on the original continuous concrete support.
  meta=json.loads((ROOT/'facility-definition.json').read_text());support=np.zeros_like(available)
  e=ET.parse(ROOT/'heavy-plant-geometry.xml').find('worldbody')[0];p=np.fromstring(e.get('pos'),sep=' ');s=np.fromstring(e.get('size'),sep=' ')
  xy=LOW[:2]+(np.indices(support.shape).transpose(1,2,0)+.5)*STEP
  support=np.all((xy>=p[:2]-s[:2]+.35)&(xy<=p[:2]+s[:2]-.35),axis=2)
  return available&support

 # Sensor rays intersect the actual individual static geometry, not an inflated voxel.
 import mujoco
 ray_model=mujoco.MjModel.from_xml_path(str(ROOT/'collision.xml'));ray_data=mujoco.MjData(ray_model);mujoco.mj_forward(ray_model,ray_data)
 def ray(sender,target,occupied):
  sender=np.asarray(sender,np.float64);target=np.asarray(target,np.float64)
  if not gas.cell_free([sender],occupied)[0]:return np.empty((0,3)),np.empty(0)
  delta=target-sender;norm=np.linalg.norm(delta)
  if norm<.4:return np.empty((0,3)),np.empty(0)
  unit=delta/norm;geom=np.array([-1],np.int32);distance=mujoco.mj_ray(ray_model,ray_data,sender,unit,None,1,-1,geom)
  if distance<.2 or distance>30:return np.empty((0,3)),np.empty(0)
  end=sender+distance*unit;high=LOW+np.array(occupied.shape)*STEP
  if np.any(end<=LOW+.0001) or np.any(end>=high-.0001):return np.empty((0,3)),np.empty(0)
  ds=min(.1,STEP/2);num=int(np.floor(distance/ds))
  if num<4:return np.empty((0,3)),np.empty(0)
  spacing=distance/num;xyz=sender+(np.arange(num)+.5)[:,None]*spacing*unit
  return xyz,np.full(num,spacing)
 wind.potential_wind=potential;gas.potential_wind=potential;gas.ray=ray;planning.improved_free=free
 return mobility,wind,gas,planning
