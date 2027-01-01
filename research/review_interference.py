"""Whole-scene group-pair triangle intersection screen (not CAD certification)."""
import csv
import hashlib
import json
import time
import fcl
import numpy as np
import trimesh
from full_geometry import ROOT,OUT


def run():
    wall=time.time();scene=trimesh.load(ROOT/'plant-leak-candidates.glb',force='scene',process=False)
    scene.apply_transform([[1,0,0,0],[0,0,-1,0],[0,1,0,0],[0,0,0,1]])
    objects=[];inventory=[]
    for node in scene.graph.nodes_geometry:
        transform,key=scene.graph[node]
        if key.startswith('LEAK_CANDIDATE_MARKERS_') or 'DISPLAY_FLOOR' in key:continue
        mesh=scene.geometry[key].copy();mesh.apply_transform(transform)
        bvh=fcl.BVHModel();bvh.beginModel(len(mesh.vertices),len(mesh.faces))
        bvh.addSubModel(np.asarray(mesh.vertices),np.asarray(mesh.faces,dtype=np.int32));bvh.endModel()
        objects.append((key,fcl.CollisionObject(bvh),mesh.bounds))
        inventory.append({'name':key,'triangles':len(mesh.faces),'watertight':bool(mesh.is_watertight),'bounds':mesh.bounds.tolist()})
    pairs=[];tested=0
    for i,(a,oa,ba) in enumerate(objects):
        for b,ob,bb in objects[i+1:]:
            overlap=np.minimum(ba[1],bb[1])-np.maximum(ba[0],bb[0])
            if np.any(overlap < -1e-7):continue
            tested+=1;result=fcl.CollisionResult()
            count=fcl.collide(oa,ob,fcl.CollisionRequest(num_max_contacts=1,enable_contact=True),result)
            if count:
                pos=result.contacts[0].pos
                pairs.append({'group_a':a,'group_b':b,'contact_x_m':float(pos[0]),'contact_y_m':float(pos[1]),'contact_z_m':float(pos[2]),
                              'classification':'unreviewed triangle intersection; may be intentional joint/support'})
        if i%40==0:print(json.dumps({'groups_processed':i,'candidate_pairs_tested':tested,'intersecting_pairs':len(pairs)}),flush=True)
    with (OUT/'facility-intersections.csv').open('w',newline='') as stream:
        writer=csv.DictWriter(stream,fieldnames=['group_a','group_b','contact_x_m','contact_y_m','contact_z_m','classification'])
        writer.writeheader();writer.writerows(pairs)
    report={'scope':'Every physical non-display GLB node, no spatial culling; every AABB-overlapping group pair independently tested with FCL triangle meshes',
            'scene_sha256':hashlib.sha256((ROOT/'plant-leak-candidates.glb').read_bytes()).hexdigest(),
            'groups':len(objects),'all_possible_group_pairs':len(objects)*(len(objects)-1)//2,'aabb_candidate_pairs_tested':tested,
            'triangle_intersection_pairs':len(pairs),'watertight_groups':sum(x['watertight'] for x in inventory),
            'runtime_s':time.time()-wall,'fcl_version':fcl.__version__,'inventory':inventory,
            'limitations':['Surface intersection includes intended flange/pipe and support joints; pairs require engineering review.',
                           'Mesh surfaces cannot detect full containment without surface crossing; this is not volumetric CAD clash certification.',
                           'Whole robot trajectories use the global conservative collision proxy, not these visual triangle meshes.'],
            'decision':'Unresolved intersecting groups: facility is not certified clash-free or as-built.'}
    (OUT/'facility-interference-audit.json').write_text(json.dumps(report,indent=2));print(json.dumps({k:v for k,v in report.items() if k!='inventory'}),flush=True)


if __name__=='__main__':run()
