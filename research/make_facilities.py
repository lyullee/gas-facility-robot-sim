"""Three explicit synthetic facility archetypes, shared visual/collision solids.

Dimensions are declared test fixtures, not engineering design or as-built data.
Twelve corresponding leak types, 977 catalogue points, no source-aware planner.
"""
import hashlib
import json
from pathlib import Path
import xml.etree.ElementTree as ET
import numpy as np
import trimesh
from review_mobility import LOW,STEP,SHAPE,geom_bounds

BASE=Path('/data/rotterdam/facility-diversity-v3')


def create(kind):
    root=BASE/kind;out=root/'baseline';root.mkdir(parents=True,exist_ok=True);out.mkdir(exist_ok=True)
    xml=ET.Element('mujoco',model=kind);world=ET.SubElement(xml,'worldbody');scene=trimesh.Scene();fluid_meshes=[];definitions=[]
    def box(name,pos,size,fluid=False):
        e=ET.SubElement(world,'geom',name=name,type='box',pos=' '.join(map(str,pos)),size=' '.join(map(str,size)),rgba='.55 .62 .67 1',friction='1 .005 .0001')
        mesh=trimesh.creation.box(extents=np.array(size)*2);mesh.apply_translation(pos);add(name,mesh,fluid);return e
    def cylinder(name,a,b,r,fluid=True):
        a=np.array(a,float);b=np.array(b,float);T=trimesh.geometry.align_vectors([0,0,1],(b-a)/np.linalg.norm(b-a));T[:3,3]=(a+b)/2
        e=ET.SubElement(world,'geom',name=name,type='cylinder',fromto=' '.join(map(str,np.r_[a,b])),size=str(r),rgba='.55 .62 .67 1',friction='1 .005 .0001')
        mesh=trimesh.creation.cylinder(r,np.linalg.norm(b-a),sections=24,transform=T);add(name,mesh,fluid);return e
    def add(name,mesh,fluid):
        scene.add_geometry(mesh,node_name=name,geom_name=name)
        if fluid:fluid_meshes.append((name,mesh))
    def port(number,typ,q,n,host):
        q=np.array(q,float);n=np.array(n,float);cylinder(f'leak_port_{number:02}',q-n*.12,q,.035)
        definitions.append({'scenario':f'{number:02}_{typ}','point_id':f'{kind[:3].upper()}-{number:02}',
                            'type':typ,'component':host,'true_surface_xyz_m':q.tolist(),'methane_g_h':30.,
                            'outward_normal_zup':n.tolist()})

    box('ASSUMED_level_ground_1',[0,0,-.12],[12,8.5,.12])
    if kind=='tank_storage':
        tanks=[(-5,3),(0,3),(5,3)];radius=1.25;height=4.6;drums=[(-4,-3),(4,-3)];pumps=[(-7,-3),(7,-3)];compressors=[(0,-4.5)]
    elif kind=='compression_station':
        tanks=[(-7,4),(0,5),(7,4)];radius=.85;height=3.8;drums=[(-3,4),(3,4)];pumps=[(-5,-3),(5,-3)];compressors=[(-4,0),(4,0)]
    else:
        tanks=[(-7,4),(0,5),(7,4)];radius=.8;height=3.8;drums=[(-6,-3),(6,-3)];pumps=[(-3,-4),(3,-4)];compressors=[(0,-3)]
    for i,(x,y) in enumerate(tanks):
        cylinder(f'vessel_{i}',[x,y,.3],[x,y,height],radius);box(f'vessel_base_{i}',[x,y,.15],[radius+.2,radius+.2,.15])
        cylinder(f'vent_{i}',[x,y,height],[x,y,height+.5],.06)
    for i,(x,y) in enumerate(drums):
        cylinder(f'drum_{i}',[x-1.4,y,1.2],[x+1.4,y,1.2],.6)
        for sign in (-1,1):box(f'drum_saddle_{i}_{sign}',[x+sign*.9,y,.35],[.15,.5,.35])
    for i,(x,y) in enumerate(pumps):
        box(f'pump_pad_{i}',[x,y,.10],[.85,.5,.1]);cylinder(f'pump_motor_{i}',[x-.6,y,.65],[x+.6,y,.65],.24)
        cylinder(f'pump_casing_{i}',[x+.4,y,.65],[x+.7,y,.65],.34)
    for i,(x,y) in enumerate(compressors):
        box(f'compressor_skid_{i}',[x,y,.12],[1.25,.7,.12]);cylinder(f'compressor_{i}',[x-1,y,1.1],[x+1,y,1.1],.45)
        cylinder(f'compressor_motor_{i}',[x-.8,y,.48],[x+.7,y,.48],.22)
        box(f'compressor_cooler_{i}',[x,y+.9,1.2],[.75,.2,.9])
    for j,(y,z) in enumerate([(1,.6),(1,.95),(4,2.4),(4,3.4)]):
        cylinder(f'header_{j}',[-8,y,z],[8,y,z],.065)
        for k,x in enumerate((-7,-5,-2,0,2,5,7)):
            cylinder(f'flange_{j}_{k}',[x-.04,y,z],[x+.04,y,z],.11)
    for i,x in enumerate((-8,-4,0,4,8)):
        for j,y in enumerate((3.2,4.8)):box(f'rack_post_{i}_{j}',[x,y,1.9],[.10,.10,1.9])
        box(f'rack_beam_{i}',[x,4,3.8],[.10,.95,.10])
    if kind=='compression_station':
        for i,x in enumerate((-4,4)):
            for j in range(4):cylinder(f'cooler_tube_{i}_{j}',[x-1.0,-1.4,1.7+j*.18],[x+1,-1.4,1.7+j*.18],.05)
        box('maintenance_box',[-8,0,.45],[.5,1.4,.45])
    if kind=='pipe_rack':
        # Overhead clearance 1.45 m, plus low pipes on the south side.
        for i,y in enumerate((-1.2,-.8,-.4,0,.4)):
            cylinder(f'low_overhead_run_{i}',[-7,y,1.50],[7,y,1.50],.05)
        for i,x in enumerate((-6,-2,2,6)):
            cylinder(f'low_crossing_{i}',[x,-5.6,.22],[x,-2.6,.22],.07)
            box(f'overhead_post_{i}',[x,-1.6,.8],[.07,.07,.8])
    # Corresponding leak types on real surfaces of the fixture solids.
    port(1,'flange_gasket',[5,.89,.95],[0,-1,0],'flange_1_5')
    port(2,'flange_gasket',[-5,.89,.6],[0,-1,0],'flange_0_1')
    port(3,'flange_gasket',[-5,3.89,2.4],[0,-1,0],'flange_2_1')
    port(4,'flange_gasket',[5,3.89,3.4],[0,-1,0],'flange_3_5')
    for index,(x,y,z) in enumerate([(0,1,.95),(-2,4,2.4)]):
        box(f'valve_body_{index}',[x,y,z],[.12,.12,.12],fluid=True)
        cylinder(f'valve_stem_{index}',[x,y,z],[x,y,z+.28],.035)
    port(5,'valve_packing',[0,1,1.23],[0,0,1],'valve_stem_0')
    port(6,'valve_packing',[-2,4,2.68],[0,0,1],'valve_stem_1')
    x,y=pumps[0];port(7,'pump_seal',[x+.70,y,.65],[1,0,0],'pump_casing_0')
    x,y=compressors[0];port(8,'compressor_seal',[x+1,y,1.1],[1,0,0],'compressor_0')
    cylinder('instrument_tap',[1,4,2.4],[1,3.5,2.7],.025);port(9,'instrument_connection',[1,3.5,2.7],[0,-1,0],'instrument_tap')
    x,y=drums[0];port(10,'manway_gasket',[x+1.4,y,1.2],[1,0,0],'drum_0')
    x,y=tanks[0];cylinder('tank_drain',[x,y-radius,.45],[x,y-radius-.3,.45],.035)
    port(11,'drain_cap',[x,y-radius-.3,.45],[0,-1,0],'tank_drain')
    x,y=tanks[1];port(12,'vent_cap',[x,y,height+.5],[0,0,1],'vent_1')
    ET.ElementTree(xml).write(root/'heavy-plant-geometry.xml');ET.ElementTree(xml).write(out/'full-authored-geometry.xml')
    points=[]
    for s in definitions:
        points.append({'id':s['point_id'],'type':s['type'],'host_component':s['component'],'position_zup_m':s['true_surface_xyz_m'],
                       'outward_normal_zup':s['outward_normal_zup']})
    # Add plausible shell/pipe surface-defect candidates, independent of gas.
    rng=np.random.default_rng(710);weights=np.array([m.area for _,m in fluid_meshes]);weights/=weights.sum()
    for k in range(965):
        ident=int(rng.choice(len(fluid_meshes),p=weights));name,mesh=fluid_meshes[ident]
        face=int(rng.choice(len(mesh.faces),p=mesh.area_faces/mesh.area));uv=rng.random(2)
        if uv.sum()>1:uv=1-uv
        t=mesh.triangles[face];q=t[0]+uv[0]*(t[1]-t[0])+uv[1]*(t[2]-t[0])
        points.append({'id':f'{kind[:3].upper()}-C{k:04}','type':'surface_defect_candidate','host_component':name,
                       'position_zup_m':q.tolist(),'outward_normal_zup':mesh.face_normals[face].tolist()})
    (root/'leak-candidates.json').write_text(json.dumps({'points':points},indent=2))
    occupied=np.zeros(SHAPE,bool)
    for e in world:
        a,b=geom_bounds(e);ia=np.maximum(0,np.floor((a-LOW)/STEP).astype(int));ib=np.minimum(SHAPE,np.ceil((b-LOW)/STEP).astype(int))
        if np.any(ib<=ia):continue
        ids=np.array(np.meshgrid(*[np.arange(u,v) for u,v in zip(ia,ib)],indexing='ij')).reshape(3,-1).T
        if e.get('type')=='cylinder':
            ends=np.fromstring(e.get('fromto'),sep=' ').reshape(2,3);d=ends[1]-ends[0];xyz=LOW+(ids+.5)*STEP
            fraction=np.clip((xyz-ends[0])@d/(d@d),0,1);dist=np.linalg.norm(xyz-(ends[0]+fraction[:,None]*d),axis=1)
            ids=ids[dist<=float(e.get('size'))+STEP*.8661]
        if len(ids):occupied[tuple(ids.T)]=True
    np.savez_compressed(out/'occupancy-v3.npz',original=np.zeros(SHAPE,bool),occupied=occupied,low=LOW,step=STEP)
    (out/'extra-hulls.json').write_text('[]')
    scene.apply_transform([[1,0,0,0],[0,0,1,0],[0,-1,0,0],[0,0,0,1]]);scene.export(root/'facility.glb')
    coverage={'global_culling':False,'no_physical_authored_group_omitted':True,'original_geom_count':len(world),'added_group_count':0,'added_convex_geoms':0,
              'physical_scene_groups':len(world),'scene_sha256':hashlib.sha256((root/'facility.glb').read_bytes()).hexdigest(),'source_geometry_collision':'Exact shared box/cylinder primitives, no scan voxels',
              'fixture_not_asbuilt':True}
    (out/'collision-coverage.json').write_text(json.dumps(coverage,indent=2))
    # effective_source is computed later, after selecting the fixture context.
    for s in definitions:s['effective_release_xyz_m']=s['true_surface_xyz_m'];s['source_offset_m']=0.
    (out/'selected-sources-v1-frozen.json').write_text(json.dumps(definitions,indent=2))
    metadata={'facility':kind,'coordinate_units':'metres','floor_extent_m':[24,17],'vessel_radius_m':radius,'vessel_height_m':height,
              'drum_diameter_m':1.2,'drum_length_m':2.8,'source_types':definitions,'candidate_count':len(points),'collision_geometry_count':len(world),
              'construction':'Synthetic engineering-scale test fixture; not a surveyed plant, standards-compliant layout or manufacturer design.',
              'measurement_targets':'Same 12 leak types, 30g/h and two wind vectors; coordinates and catalogue distribution differ by facility, so do not pool with original plant rates.'}
    (root/'facility-definition.json').write_text(json.dumps(metadata,indent=2));print(json.dumps({k:metadata[k] for k in ('facility','collision_geometry_count','candidate_count')}),flush=True)


if __name__=='__main__':
    for kind in ('tank_storage','compression_station','pipe_rack'):create(kind)
