"""Convert individual v4 parts to collision solids and fractional gas cells.

Retain a matched old-geometry control on the same domain and discretization.
Thin details contribute subcell volume to the potential-flow permeability;
binary GADEN solids contain cells with >=50% estimated solid fraction.
This is a declared subgrid approximation, not obstacle-resolved RANS/LES.
"""
import hashlib
import json
import os
from pathlib import Path
import shutil
import xml.etree.ElementTree as ET
import numpy as np
from scipy.spatial import ConvexHull
from scipy.spatial.transform import Rotation
import trimesh
import realistic_facilities as visual

BASE=visual.BASE;DEST=Path('/data/rotterdam/gas-facilities-v5');CODE=Path(__file__).parent

def putgeom(world,assets,item,index):
 name=f"P{index:05d}_{item['label']}";kind=item['type'];kw={'name':name,'friction':'1 .005 .0001','contype':'1','conaffinity':'1','rgba':'.55 .59 .58 1'}
 if kind=='box':
  kw.update(type='box',pos=' '.join(map(str,item['center'])),size=' '.join(map(str,item['half'])),quat=' '.join(map(str,item['quat'])))
 elif kind=='cylinder':kw.update(type='cylinder',fromto=' '.join(map(str,item['a']+item['b'])),size=str(item['radius']))
 else:
  v=np.asarray(item['vertices']);faces=ConvexHull(v).simplices
  # MuJoCo creates a convex collision hull for this individual convex piece.
  ET.SubElement(assets,'mesh',name=name,vertex=' '.join(f'{a:.9g}' for a in v.ravel()),face=' '.join(map(str,faces.ravel())))
  kw.update(type='mesh',mesh=name)
 ET.SubElement(world,'geom',**kw)

def extract(builder):
 parts=[];excluded=[]
 for mat,meshes in builder.parts.items():
  for mi,m in enumerate(meshes):
   if mat.startswith('label_') or mat=='gauge_face':excluded.append(mat);continue
   name=mat;shape=m.metadata.get('shape')
   if len(m.vertices)==384 and len(m.faces)==768 and shape is None:
    # The builder's torus has 48 major sections with 8 minor vertices.
    rings=m.vertices.reshape(48,8,3);centers=rings.mean(axis=1);r=float(np.linalg.norm(rings-centers[:,None,:],axis=2).mean())
    for i in range(48):parts.append({'type':'cylinder','a':centers[i].tolist(),'b':centers[(i+1)%48].tolist(),'radius':r,'label':name+'_ring_segment'})
   elif shape=='box' and len(m.vertices)==8:
    t,ext=trimesh.bounds.oriented_bounds(m);inv=np.linalg.inv(t);rot=inv[:3,:3];q=Rotation.from_matrix(rot).as_quat()
    parts.append({'type':'box','center':inv[:3,3].tolist(),'half':(ext/2).tolist(),'quat':[q[3],*q[:3]],'rotation':rot.tolist(),'label':name})
   elif shape=='cylinder':
    a=m.vertices[0];b=m.vertices[3];radius=float(m.metadata['radius'])
    assert abs(np.linalg.norm(b-a)-float(m.metadata['height']))<1e-5
    parts.append({'type':'cylinder','a':a.tolist(),'b':b.tolist(),'radius':radius,'label':name})
   else:parts.append({'type':'mesh','vertices':m.vertices.tolist(),'label':name})
 return parts,excluded

def from_old(case):
 items=[]
 for e in ET.parse(BASE/case/'heavy-plant-geometry.xml').find('worldbody'):
  n=e.get('name');kind=e.get('type')
  if kind=='box':items.append({'type':'box','center':np.fromstring(e.get('pos'),sep=' ').tolist(),'half':np.fromstring(e.get('size'),sep=' ').tolist(),'rotation':np.eye(3).tolist(),'quat':[1,0,0,0],'label':n})
  elif kind=='cylinder':
   a,b=np.fromstring(e.get('fromto'),sep=' ').reshape(2,3);items.append({'type':'cylinder','a':a.tolist(),'b':b.tolist(),'radius':float(e.get('size')),'label':n})
  else:raise ValueError(kind)
 return items

def bounds(item):
 if item['type']=='box':
  c=np.array(item['center']);half=abs(np.array(item['rotation']))@np.array(item['half']);return c-half,c+half
 if item['type']=='cylinder':
  a=np.array(item['a']);b=np.array(item['b']);r=item['radius'];return np.minimum(a,b)-r,np.maximum(a,b)+r
 v=np.array(item['vertices']);return v.min(axis=0),v.max(axis=0)

def inside(x,item):
 if item['type']=='box':return np.all(abs((x-item['center'])@np.array(item['rotation']))<=np.array(item['half'])+1e-9,axis=-1)
 if item['type']=='cylinder':
  a=np.array(item['a']);b=np.array(item['b']);u=b-a;length=np.linalg.norm(u);u/=length;d=x-a;t=d@u
  return (t>=0)&(t<=length)&(np.sum(d*d,axis=-1)-t*t<=item['radius']**2+1e-12)
 planes=item.get('_planes')
 if planes is None:planes=ConvexHull(np.array(item['vertices'])).equations;item['_planes']=planes
 flat=x.reshape(-1,3);out=np.ones(len(flat),bool)
 for p in planes:out &= flat@p[:3]+p[3]<=1e-8
 return out.reshape(x.shape[:-1])

def volume(item):
 if item['type']=='box':return float(8*np.prod(item['half']))
 if item['type']=='cylinder':return float(np.pi*item['radius']**2*np.linalg.norm(np.array(item['b'])-item['a']))
 return float(ConvexHull(item['vertices']).volume)

def samples(item,step):
 if item['type']=='box':
  h=np.array(item['half']);n=np.maximum(2,np.ceil(2*h/(step*.35)).astype(int));n=np.minimum(n,300)
  p=np.array(np.meshgrid(*[np.linspace(-a+a/k,a-a/k,k) for a,k in zip(h,n)],indexing='ij')).reshape(3,-1).T
  return p@np.array(item['rotation']).T+item['center']
 if item['type']=='cylinder':
  a=np.array(item['a']);b=np.array(item['b']);u=b-a;L=np.linalg.norm(u);u/=L;v=np.cross(u,[0,0,1.])
  if np.linalg.norm(v)<.1:v=np.array([1.,0,0])
  v/=np.linalg.norm(v);w=np.cross(u,v);N=max(2,int(np.ceil(L/(step*.30))));t=(np.arange(N)+.5)/N*L
  r=item['radius'];ang=np.arange(8)*np.pi/4;rad=np.sqrt(.5)*r
  p=a+t[:,None]*u;return (p[:,None,:]+rad*(np.cos(ang)[:,None]*v+np.sin(ang)[:,None]*w)).reshape(-1,3)
 v=np.asarray(item['vertices']);return np.vstack([v,v.mean(axis=0)])

def raster(parts,grid):
 low=np.array(grid['low']);step=grid['step'];shape=np.array(grid['shape']);fraction=np.zeros(shape,np.float32);small=np.zeros(shape,np.float32)
 offsets=np.array(np.meshgrid(*[[-.25,.25]]*3,indexing='ij')).reshape(3,-1).T*step
 subgrid=0;bulk=0
 for num,item in enumerate(parts):
  lo,hi=bounds(item);ia=np.maximum(0,np.floor((lo-low)/step).astype(int));ib=np.minimum(shape,np.ceil((hi-low)/step).astype(int))
  if np.any(ib<=ia):continue
  narrow=(2*item['radius']<step*.65) if item['type']=='cylinder' else (min(np.asarray(item.get('half',[step]*3))*2)<step*.60 if item['type']=='box' else volume(item)<step**3*.30)
  if narrow:
   p=samples(item,step);ids=np.floor((p-low)/step).astype(int);valid=np.all((ids>=0)&(ids<shape),axis=1);ids=ids[valid]
   if len(ids):
    linear=np.ravel_multi_index(ids.T,shape);unique,counts=np.unique(linear,return_counts=True)
    small.ravel()[unique]+=counts*volume(item)/(len(p)*step**3)
   subgrid+=1;continue
  ids=np.array(np.meshgrid(*[np.arange(a,b) for a,b in zip(ia,ib)],indexing='ij')).reshape(3,-1).T
  for start in range(0,len(ids),12000):
   ii=ids[start:start+12000];x=low+(ii+.5)*step
   f=inside(x[:,None,:]+offsets[None,:,:],item).mean(axis=1).astype(np.float32)
   # Max union for large overlapping structural solids, avoids doubled walls.
   ix=tuple(ii.T);fraction[ix]=np.maximum(fraction[ix],f)
  bulk+=1
  if num%1200==0:print(json.dumps({'raster_parts':num,'total':len(parts)}),flush=True)
 fraction=np.clip(fraction+small,0,1);occupied=fraction>=.5
 return fraction,occupied,{'collision_parts':len(parts),'subgrid_parts':subgrid,'bulk_parts':bulk,'occupied_cells':int(occupied.sum()),'partial_cells':int(np.sum((fraction>0)&~occupied)),
  'solid_volume_estimate_m3':float(fraction.sum()*step**3),'method':'2x2x2 volume quadrature for resolved parts; deterministic volume deposition for thin parts; binary GADEN solidity at >=0.5 fraction; open fraction modulates harmonic face conductivity'}

def main():
 DEST.mkdir(exist_ok=True);definitions={};original_scene=visual.Builder.scene
 for case in visual.CASES:
  root=DEST/case;root.mkdir(exist_ok=True);captured={}
  if (root/'run/geometry-audit-v5.json').exists() and (root/'control/run/geometry-audit-v5.json').exists():
   definitions[case]={'root':str(root),'run':str(root/'run'),'control_root':str(root/'control'),'control':str(root/'control/run'),'prior':str(BASE/case/'improved-r2')}
   (DEST/'datasets.json').write_text(json.dumps(definitions,indent=2));continue
  def scene_hook(builder):
   captured['parts'],captured['excluded']=extract(builder);return original_scene(builder)
  visual.Builder.scene=scene_hook;visual.OUT=DEST;visual.build(case);parts=captured['parts'];old=from_old(case)
  half=np.fromstring(ET.parse(BASE/case/'heavy-plant-geometry.xml').find('worldbody')[0].get('size'),sep=' ')
  gridfile=BASE/case/'simulation-grid.json';step=float(json.loads(gridfile.read_text())['step']) if gridfile.exists() else .2;low=np.array([-half[0]-3,-half[1]-3,-.4]);high=np.array([half[0]+3,half[1]+3,7.0 if case=='tank_storage' else 6.2])
  shape=np.ceil((high-low)/step).astype(int);grid={'low':low.tolist(),'step':step,'shape':shape.tolist()}
  for variant,items in [('physical',parts),('control',old)]:
   r=root if variant=='physical' else root/'control';r.mkdir(exist_ok=True);out=r/'run';out.mkdir(exist_ok=True)
   xml=ET.Element('mujoco',model=case+'_'+variant);asset=ET.SubElement(xml,'asset');world=ET.SubElement(xml,'worldbody')
   for i,item in enumerate(items):putgeom(world,asset,item,i)
   ET.ElementTree(xml).write(r/'collision.xml');shutil.copy2(r/'collision.xml',out/'full-authored-geometry.xml')
   # Planner support only, at the unchanged concrete walking plane.
   support=ET.Element('mujoco');wb=ET.SubElement(support,'worldbody');ET.SubElement(wb,'geom',type='box',pos='0 0 -0.1',size=f'{half[0]} {half[1]} .1')
   ET.ElementTree(support).write(r/'heavy-plant-geometry.xml')
   for name in ['facility-definition.json','leak-candidates.json']:shutil.copy2(BASE/case/name,r/name)
   (r/'simulation-grid.json').write_text(json.dumps(grid,indent=2))
   shutil.copy2(BASE/case/'improved-r2/selected-sources-v1-frozen.json',out/'selected-sources-v1-frozen.json')
   (out/'extra-hulls.json').write_text('[]');(out/'collision-coverage.json').write_text(json.dumps({'original_geom_count':len(items),'parts_source':'v4 individual visual solids' if variant=='physical' else 'v3 analytic geometry','new_execution_required':variant=='physical'}))
   fraction,occupied,audit=raster(items,grid);np.savez_compressed(out/'occupancy-v3.npz',original=np.zeros_like(occupied),occupied=occupied,low=low,step=step)
   np.savez_compressed(out/'volume-fraction.npz',solid=fraction,small_fraction_method='deterministic volume deposition',threshold=.5)
   (out/'geometry-audit-v5.json').write_text(json.dumps(audit|{'grid':grid,'excluded_only_2d_ink_decals':list(set(captured['excluded'])) if variant=='physical' else []},indent=2))
   if variant=='control':
    prior=BASE/case/'improved-r2'
    for pattern in ['*-matched_ground-rep*.csv','*-matched_ground-rep*.json','*-improved-ground-task.json','facility-mobility.json']:
     for f in prior.glob(pattern):shutil.copy2(f,out/f.name)
   print(json.dumps({'prepared':case,'variant':variant,**audit}),flush=True)
  definitions[case]={'root':str(root),'run':str(root/'run'),'control_root':str(root/'control'),'control':str(root/'control/run'),'prior':str(BASE/case/'improved-r2')}
  (DEST/'datasets.json').write_text(json.dumps(definitions,indent=2))
  visual.Builder.scene=original_scene
 (DEST/'scope.json').write_text(json.dumps({'active_facilities':visual.CASES,'excluded':['congested_plant'],'methane_g_h':30,'representative_sources':12,'winds':{'metec-se':[.7396,-.3259],'metec-nw':[-.8675,1.0693]},'repeats':3,'control_geometry':'v3, same v5 raster/solver/domain, frozen physically executed v3 trajectories','new_geometry':'v4 individual solids, new physical trajectories','subgrid_limit':'Thin parts affect resolved potential flow through volume fraction. GADEN does not perform subcell particle-wall scattering.'},indent=2))

if __name__=='__main__':main()
