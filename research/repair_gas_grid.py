"""Finite flat-ended cylinder SDF, conservative cell-sphere overlap.

Preserve visual/physical geometry and frozen physically executed routes.
Retire old capsule occupancy and recompute BOTH sensing comparisons.
"""
import json
from pathlib import Path
import shutil
import xml.etree.ElementTree as ET
import numpy as np
from scipy.spatial import ConvexHull

ROOT=Path('/data/rotterdam');BASE=ROOT/'gas-facilities-v3'


def raster(xml,original,low,step):
    occupied=original.copy();shape=np.array(original.shape);tree=ET.parse(xml)
    meshes={e.get('name'):np.fromstring(e.get('vertex'),sep=' ').reshape(-1,3) for e in tree.findall('.//asset/mesh')}
    for e in tree.getroot().find('worldbody'):
        typ=e.get('type')
        if typ=='box':p=np.fromstring(e.get('pos'),sep=' ');s=np.fromstring(e.get('size'),sep=' ');a,b=p-s,p+s
        elif typ=='cylinder':ends=np.fromstring(e.get('fromto'),sep=' ').reshape(2,3);r=float(e.get('size'));a,b=ends.min(axis=0)-r,ends.max(axis=0)+r
        elif typ=='mesh':v=meshes[e.get('mesh')];a,b=v.min(axis=0),v.max(axis=0)
        else:raise ValueError(typ)
        ia=np.maximum(0,np.floor((a-low)/step).astype(int));ib=np.minimum(shape,np.ceil((b-low)/step).astype(int))
        if np.any(ib<=ia):continue
        ids=np.array(np.meshgrid(*[np.arange(u,w) for u,w in zip(ia,ib)],indexing='ij')).reshape(3,-1).T;xyz=low+(ids+.5)*step
        if typ=='cylinder':
            direction=ends[1]-ends[0];length=np.linalg.norm(direction);u=direction/length;relative=xyz-ends[0];t=relative@u
            radial=np.linalg.norm(relative-t[:,None]*u,axis=1)-r
            axial=np.maximum(-t,t-length)
            distances=np.sqrt(np.maximum(radial,0)**2+np.maximum(axial,0)**2)+np.minimum(np.maximum(radial,axial),0)
            ids=ids[distances<=step*np.sqrt(3)/2]
        elif typ=='mesh':
            planes=ConvexHull(v).equations;valid=np.all(xyz@planes[:,:3].T+planes[:,3]<=step*.5*abs(planes[:,:3]).sum(axis=1)+1e-8,axis=1);ids=ids[valid]
        if len(ids):occupied[tuple(ids.T)]=True
    return occupied


if __name__=='__main__':
    datasets={}
    for name in ('gas_pipeline','regulation_metering','tank_storage','compression_station','vaporizer_supply','congested_plant'):
        root=ROOT if name=='congested_plant' else BASE/name
        prior={v:ROOT/('deployment-review-v2' if v=='baseline' else 'deployment-review-v3') for v in ('baseline','improved')} if name=='congested_plant' else {v:root/v for v in ('baseline','improved')}
        new={v:ROOT/f'deployment-review-v3-{v}-r2' for v in prior} if name=='congested_plant' else {v:root/(v+'-r2') for v in prior}
        src=ROOT/'deployment-review-v3' if name=='congested_plant' else prior['baseline'];cached=np.load(src/'occupancy-v3.npz');low=cached['low'];step=float(cached['step']);original=cached['original']
        corrected=raster(src/'full-authored-geometry.xml',original,low,step)
        for variant,out in new.items():
            out.mkdir(exist_ok=True)
            for file in ('full-authored-geometry.xml','collision-coverage.json','extra-hulls.json','selected-sources-v1-frozen.json'):
                shutil.copy2(src/file,out/file)
            np.savez_compressed(out/'occupancy-v3.npz',original=original,occupied=corrected,low=low,step=step)
            for pattern in ('*-matched_*-rep*.json','*-matched_*-rep*.csv','*improved*task.json','matched-*-task.json','facility-mobility.json'):
                for file in prior[variant].glob(pattern):shutil.copy2(file,out/file.name)
            if name=='congested_plant' and variant=='baseline':
                task=json.loads((prior[variant]/'matched-ground-task.json').read_text());task['controller']='baseline';task['arm_tuck_rad']=None
                for robot in ('go2','g1'):(out/f'{robot}-improved-ground-task.json').write_text(json.dumps(task,indent=2))
            modelsrc=ROOT/'deployment-review-v3/models' if name=='congested_plant' else prior[variant]/'models'
            for binary in modelsrc.glob('*/global.mjb'):
                target=out/'models'/binary.parent.name;target.mkdir(parents=True,exist_ok=True);shutil.copy2(binary,target/binary.name)
            if variant=='improved' and name in ('gas_pipeline','congested_plant'):
                for file in prior[variant].glob('closedloop-prefix-*.npz'):shutil.copy2(file,out/file.name)
            change={'revision':'r2 finite flat-ended cylinders','old_occupied_cells':int(cached['occupied'].sum()),'new_occupied_cells':int(corrected.sum()),
                    'removed_cells':int(np.sum(cached['occupied']&~corrected)),'added_cells':int(np.sum(~cached['occupied']&corrected)),
                    'physical_geometry_changed':False,'frozen_physical_routes_reused_from':str(prior[variant]),
                    'voxelization':'Finite-cylinder signed distance <= half voxel diagonal; component hulls retained. Not an exact cell/polyhedron intersection.'}
            (out/'gas-grid-correction.json').write_text(json.dumps(change,indent=2))
        datasets[name]={'root':str(root),'baseline':str(new['baseline']),'improved':str(new['improved']),'levels':'ground,mid,upper' if name=='congested_plant' else 'ground'}
        print(json.dumps({'facility':name,'removed_false_solid_cells':int(np.sum(cached['occupied']&~corrected))}),flush=True)
    (BASE/'datasets.json').write_text(json.dumps(datasets,indent=2))
