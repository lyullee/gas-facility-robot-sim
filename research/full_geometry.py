"""Full authored collision coverage, including previously visual-only groups."""
import copy
import hashlib
import json
import os
from pathlib import Path
import re
import xml.etree.ElementTree as ET
import numpy as np
from scipy.spatial import ConvexHull
import trimesh

ROOT=Path(os.environ.get('ROBOT_REVIEW_ROOT','/data/rotterdam'));OUT=Path(os.environ.get('ROBOT_REVIEW_OUT',str(ROOT/'deployment-review-v3')));OUT.mkdir(exist_ok=True)
GEOMETRY=OUT/'full-authored-geometry.xml'


def build():
    if GEOMETRY.exists():return json.loads((OUT/'collision-coverage.json').read_text())
    tree=ET.parse(ROOT/'heavy-plant-geometry.xml');world=tree.getroot().find('worldbody')
    groups={re.sub(r'_\d+$','',g.get('name')) for g in world}
    assets=ET.SubElement(tree.getroot(),'asset')
    scene=trimesh.load(ROOT/'plant-leak-candidates.glb',force='scene',process=False)
    scene.apply_transform([[1,0,0,0],[0,0,-1,0],[0,1,0,0],[0,0,0,1]])
    added=[];hulls=[];ignored=[];inventory=[]
    for node in scene.graph.nodes_geometry:
        transform,key=scene.graph[node];m=scene.geometry[key]
        if key.startswith('LEAK_CANDIDATE_MARKERS_'):
            ignored.append(key);continue
        inventory.append(key)
        if not key.startswith('ASSUMED') or key in groups:continue
        m=m.copy();m.apply_transform(transform);m.merge_vertices()
        parts=m.split(only_watertight=False)
        entry={'group':key,'parts':0,'visual_faces':len(m.faces),'category':m.metadata.get('category')}
        for j,part in enumerate(parts):
            if len(part.vertices)<4 or np.any(part.extents<1e-7):continue
            hull=part.convex_hull;name=f'EXTRA__{key}__{j}'
            ET.SubElement(assets,'mesh',name=name,
                vertex=' '.join(f'{v:.7g}' for v in hull.vertices.ravel()),
                face=' '.join(map(str,hull.faces.ravel())))
            ET.SubElement(world,'geom',name=name,type='mesh',mesh=name,rgba='.45 .55 .58 1',friction='1 .005 .0001')
            hulls.append({'name':name,'vertices':hull.vertices.tolist()})
            entry['parts']+=1
        added.append(entry)
    tree.write(GEOMETRY)
    (OUT/'extra-hulls.json').write_text(json.dumps(hulls))
    report={'input_scene':'plant-leak-candidates.glb','original_primitive_geoms':len(groups),
        'original_geom_count':len(ET.parse(ROOT/'heavy-plant-geometry.xml').getroot().find('worldbody')),
        'added_groups':added,'added_group_count':len(added),'added_convex_geoms':len(hulls),
        'marker_groups_excluded':ignored,'physical_scene_groups':len(inventory),
        'source_geometry_collision':'native source surface voxels; three deck surface groups replaced by authored decks',
        'added_approximation':'component-wise convex hull; annular holes conservatively filled',
        'scene_sha256':hashlib.sha256((ROOT/'plant-leak-candidates.glb').read_bytes()).hexdigest(),
        'global_culling':False,'no_physical_authored_group_omitted':all(x['parts']>0 for x in added)}
    (OUT/'collision-coverage.json').write_text(json.dumps(report,indent=2));print(json.dumps(report),flush=True)
    return report


def add_extra_occupancy(occupied,low,step):
    build();shape=np.array(occupied.shape)
    for item in json.loads((OUT/'extra-hulls.json').read_text()):
        points=np.array(item['vertices']);lo=points.min(axis=0);hi=points.max(axis=0)
        a=np.maximum(0,np.floor((lo-low)/step).astype(int));b=np.minimum(shape,np.ceil((hi-low)/step).astype(int))
        if np.any(b<=a):continue
        ids=np.array(np.meshgrid(*[np.arange(u,v) for u,v in zip(a,b)],indexing='ij')).reshape(3,-1).T
        xyz=low+(ids+.5)*step;planes=ConvexHull(points).equations
        # Conservative cell / convex-halfspace overlap; matches the coarse grid
        # approximation rather than claiming exact voxel-polyhedron intersection.
        valid=np.all(xyz@planes[:,:3].T+planes[:,3]<=step*.5*np.abs(planes[:,:3]).sum(axis=1)+1e-8,axis=1)
        ids=ids[valid]
        if len(ids):occupied[tuple(ids.T)]=True
    return occupied


if __name__=='__main__':build()
