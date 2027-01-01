"""Gas-facility benchmark: pipelines are primary; dense plant is one case."""
import hashlib
import json
from pathlib import Path
import xml.etree.ElementTree as ET
import numpy as np
import trimesh

BASE=Path('/data/rotterdam/gas-facilities-v3');PR=.05715;FR=.1143;FH=.0238


class Fixture:
    def __init__(self,name,half_floor,grid,mission):
        self.name=name;self.root=BASE/name;self.out=self.root/'baseline';self.out.mkdir(parents=True,exist_ok=True)
        self.low=np.array(grid['low']);self.step=grid['step'];self.shape=np.array(grid['shape']);self.grid=grid;self.mission=mission
        self.xml=ET.Element('mujoco',model=name);self.world=ET.SubElement(self.xml,'worldbody');self.scene=trimesh.Scene();self.fluid=[];self.sources=[]
        self.box('ASSUMED_level_ground_1',[0,0,-.1],[*half_floor,.1])

    def add(self,name,mesh,fluid,color):
        mesh.visual.face_colors=np.tile(np.array(color,dtype=np.uint8),(len(mesh.faces),1));self.scene.add_geometry(mesh,node_name=name,geom_name=name)
        if fluid:self.fluid.append((name,mesh))

    def box(self,name,pos,size,fluid=False,color=(150,160,170,255)):
        ET.SubElement(self.world,'geom',name=name,type='box',pos=' '.join(map(str,pos)),size=' '.join(map(str,size)),friction='1 .005 .0001',rgba=' '.join(str(v/255) for v in color))
        mesh=trimesh.creation.box(extents=np.array(size)*2);mesh.apply_translation(pos);self.add(name,mesh,fluid,color)

    def cyl(self,name,a,b,r=PR,fluid=True,color=(75,143,158,255)):
        a=np.array(a,float);b=np.array(b,float);T=trimesh.geometry.align_vectors([0,0,1],(b-a)/np.linalg.norm(b-a));T[:3,3]=(a+b)/2
        ET.SubElement(self.world,'geom',name=name,type='cylinder',fromto=' '.join(map(str,np.r_[a,b])),size=str(r),friction='1 .005 .0001',rgba=' '.join(str(v/255) for v in color))
        mesh=trimesh.creation.cylinder(r,np.linalg.norm(b-a),sections=24,transform=T);self.add(name,mesh,fluid,color)

    def flange(self,name,x,y,z):self.cyl(name,[x-FH,y,z],[x+FH,y,z],FR,color=(170,180,185,255))

    def valve(self,name,x,y,z):
        self.box(name+'_body',[x,y,z],[.12,.12,.12],True,(210,172,56,255));self.cyl(name+'_stem',[x,y,z],[x,y,z+.28],.025)
        self.cyl(name+'_wheel',[x,y,z+.30],[x,y,z+.32],.13,False,(210,172,56,255))

    def source(self,typ,q,n,host):
        q=np.array(q,float);n=np.array(n,float);i=len(self.sources)+1;ident=f'{self.name[:3].upper()}-{i:02}'
        self.cyl(f'leak_port_{i}',q-n*.10,q,.025)
        self.sources.append({'scenario':f'{i:02}_{typ}','point_id':ident,'type':typ,'component':host,'true_surface_xyz_m':q.tolist(),
                             'effective_release_xyz_m':q.tolist(),'source_offset_m':0.,'outward_normal_zup':n.tolist(),'methane_g_h':30.})

    def finish(self,dimensions,notes):
        assert len(self.sources)==12
        ET.ElementTree(self.xml).write(self.root/'heavy-plant-geometry.xml');ET.ElementTree(self.xml).write(self.out/'full-authored-geometry.xml')
        points=[{'id':s['point_id'],'type':s['type'],'host_component':s['component'],'position_zup_m':s['true_surface_xyz_m'],'outward_normal_zup':s['outward_normal_zup']} for s in self.sources]
        rng=np.random.default_rng(710);weights=np.array([m.area for _,m in self.fluid]);weights/=weights.sum()
        for k in range(965):
            name,m=self.fluid[int(rng.choice(len(self.fluid),p=weights))];f=int(rng.choice(len(m.faces),p=m.area_faces/m.area));uv=rng.random(2)
            if uv.sum()>1:uv=1-uv
            t=m.triangles[f];q=t[0]+uv[0]*(t[1]-t[0])+uv[1]*(t[2]-t[0])
            points.append({'id':f'{self.name[:3].upper()}-C{k:04}','type':'surface_defect_candidate','host_component':name,'position_zup_m':q.tolist(),'outward_normal_zup':m.face_normals[f].tolist()})
        (self.root/'leak-candidates.json').write_text(json.dumps({'points':points},indent=2));(self.out/'selected-sources-v1-frozen.json').write_text(json.dumps(self.sources,indent=2))
        occupied=np.zeros(self.shape,bool)
        for e in self.world:
            if e.get('type')=='box':p=np.fromstring(e.get('pos'),sep=' ');s=np.fromstring(e.get('size'),sep=' ');a,b=p-s,p+s
            else:ends=np.fromstring(e.get('fromto'),sep=' ').reshape(2,3);r=float(e.get('size'));a,b=ends.min(axis=0)-r,ends.max(axis=0)+r
            ia=np.maximum(0,np.floor((a-self.low)/self.step).astype(int));ib=np.minimum(self.shape,np.ceil((b-self.low)/self.step).astype(int))
            if np.any(ib<=ia):continue
            ids=np.array(np.meshgrid(*[np.arange(u,v) for u,v in zip(ia,ib)],indexing='ij')).reshape(3,-1).T
            if e.get('type')=='cylinder':
                d=ends[1]-ends[0];xyz=self.low+(ids+.5)*self.step;frac=np.clip((xyz-ends[0])@d/(d@d),0,1)
                ids=ids[np.linalg.norm(xyz-(ends[0]+frac[:,None]*d),axis=1)<=r+self.step*.8661]
            if len(ids):occupied[tuple(ids.T)]=True
        np.savez_compressed(self.out/'occupancy-v3.npz',original=np.zeros(self.shape,bool),occupied=occupied,low=self.low,step=self.step)
        (self.out/'extra-hulls.json').write_text('[]');(self.root/'simulation-grid.json').write_text(json.dumps(self.grid,indent=2))
        self.scene.apply_transform([[1,0,0,0],[0,0,1,0],[0,-1,0,0],[0,0,0,1]]);self.scene.export(self.root/'facility.glb')
        coverage={'global_culling':False,'no_physical_authored_group_omitted':True,'original_geom_count':len(self.world),'added_group_count':0,'added_convex_geoms':0,'physical_scene_groups':len(self.world),
                  'scene_sha256':hashlib.sha256((self.root/'facility.glb').read_bytes()).hexdigest(),'source_geometry_collision':'Shared analytic boxes and cylinders, no scan voxels','fixture_not_asbuilt':True}
        (self.out/'collision-coverage.json').write_text(json.dumps(coverage,indent=2))
        meta={'facility':self.name,'coordinate_units':'metres','mission':self.mission,'dimensions':dimensions,'notes':notes,'candidate_count':977,'representative_sources':12,
              'collision_geometry_count':len(self.world),'construction':'Declared test fixture, not an as-built plant or certified gas installation layout.'}
        (self.root/'facility-definition.json').write_text(json.dumps(meta,indent=2));print(json.dumps(meta),flush=True)


def pipeline():
    f=Fixture('gas_pipeline',[11,4.5],{'low':[-12,-5,-.3],'step':.1,'shape':[240,100,65]},
              {'start':[-9,-2,0],'targets':[[9,-2,0],[9,2,0],[-9,2,0]],'seconds':240})
    f.cyl('DN100_main',[-8,0,.85],[8,0,.85])
    for x in (-7,-5,-3,-1,1,3,5,7):
        f.flange(f'flange_{x}',x,0,.85);f.source('flange_gasket',[x,-FR,.85],[0,-1,0],f'flange_{x}')
    for x in (-4,4):
        f.valve(f'valve_{x}',x,0,.85);f.source('valve_packing',[x,0,1.13],[0,0,1],f'valve_{x}_stem')
    for x in (-6,6):
        f.cyl(f'pressure_tap_{x}',[x,0,.85],[x,-.25,.85],.018);f.source('instrument_connection',[x,-.25,.85],[0,-1,0],f'pressure_tap_{x}')
    for x in (-6,0,6):
        f.box(f'pipe_support_{x}',[x,0,.4],[.12,.22,.4]);f.box(f'foundation_{x}',[x,0,.12],[.5,.5,.12])
    f.box('service_box',[-2,-1.4,.35],[.5,.35,.35]);f.box('curb',[4,1.5,.12],[.7,.30,.12])
    f.finish({'pipe_OD_m':2*PR,'flange_OD_m':2*FR,'paired_flange_width_m':2*FH,'pipe_height_m':.85,'test_length_m':16},
             ['DN100 / NPS4 dimensional basis reused from the original 4m spool; expanded placement and obstacles are declared assumptions.',
              'Includes aboveground pipe surfaces only; no claim of detecting buried pipe leakage through soil.'])


def regulation():
    f=Fixture('regulation_metering',[10,4],{'low':[-11,-5,-.3],'step':.1,'shape':[220,100,65]},
              {'start':[-9,-3,0],'targets':[[9,-3,0],[9,3,0],[-9,3,0]],'seconds':240})
    for y in (-.8,.8):
        f.cyl(f'DN100_branch_{y}',[-8,y,.85],[8,y,.85])
        for x in (-6,-2,2,6):f.flange(f'flange_{x}_{y}',x,y,.85)
        for x in (-5,4):f.valve(f'valve_{x}_{y}',x,y,.85)
        f.cyl(f'filter_{y}',[-3,y,.3],[-3,y,1.65],.22)
        f.cyl(f'regulator_{y}',[0,y,.85],[0,y,1.35],.20)
        f.cyl(f'meter_{y}',[1,y,.85],[2,y,.85],.12)
        for x in (-6,0,6):f.box(f'base_{x}_{y}',[x,y,.1],[.55,.45,.1])
    for y in (-.8,.8):
        for x in (-6,6):f.source('flange_gasket',[x,y-FR,.85],[0,-1,0],f'flange_{x}_{y}')
        for x in (-5,4):f.source('valve_packing',[x,y,1.13],[0,0,1],f'valve_{x}_{y}_stem')
    for y in (-.8,.8):
        f.cyl(f'impulse_{y}',[2,y,.85],[2,y,1.55],.018);f.source('instrument_connection',[2,y,1.55],[0,0,1],f'impulse_{y}')
    f.cyl('relief_stack',[6,2,.5],[6,2,3.2],.035);f.source('vent_cap',[6,2,3.2],[0,0,1],'relief_stack')
    f.cyl('filter_drain',[-3,-.8,.45],[-3,-1.2,.45],.025);f.source('drain_cap',[-3,-1.2,.45],[0,-1,0],'filter_drain')
    f.box('control_cabinet',[-7,2,1.0],[.6,.3,1.0])
    f.finish({'pipe_OD_m':2*PR,'branch_spacing_m':1.6,'pipe_height_m':.85,'filter_diameter_m':.44,'vent_height_m':3.2},
             ['Representative parallel regulator/meter skid external envelope; no pressure-control, flow-meter function or safety design verification.'])


def vaporizer():
    f=Fixture('vaporizer_supply',[11,7],{'low':[-12,-8,-.4],'step':.2,'shape':[120,80,40]},
              {'start':[-9,-5,0],'targets':[[9,-5,0],[9,5,0],[-9,5,0]],'seconds':240})
    for i,x in enumerate((-5,0,5)):
        f.box(f'vaporizer_base_{i}',[x,1,.12],[1.,1.,.12]);f.cyl(f'vaporizer_core_{i}',[x,1,.4],[x,1,3.4],.3)
        for j in range(8):f.box(f'fin_{i}_{j}',[x-.7+j*.2,1,1.9],[.018,.75,1.5],False,(165,178,185,255))
    for j,(y,z) in enumerate([(-1,.65),(3,3.4)]):
        f.cyl(f'manifold_{j}',[-8,y,z],[8,y,z])
        for x in (-6,-2,2,6):f.flange(f'flange_{j}_{x}',x,y,z);f.source('flange_gasket',[x,y-FR,z],[0,-1,0],f'flange_{j}_{x}')
    for x in (-4,4):
        f.valve(f'gas_valve_{x}',x,-1,.65);f.source('valve_packing',[x,-1,.93],[0,0,1],f'gas_valve_{x}')
    f.cyl('supply_instrument',[6,-1,.65],[6,-1,1.3],.02);f.source('instrument_connection',[6,-1,1.3],[0,0,1],'supply_instrument')
    f.cyl('supply_vent',[7,3,3.4],[7,3,4.0],.035);f.source('vent_cap',[7,3,4.0],[0,0,1],'supply_vent')
    f.finish({'vaporizer_height_m':3.4,'fin_spacing_m':.2,'fin_width_m':1.5,'pipe_OD_m':2*PR},
             ['Only gaseous methane leakage on gas-side manifolds is represented.',
              'No LNG liquid spill, cryogenic evaporation, dense-gas flow, heat-transfer or buoyancy prediction. All module sizes are test assumptions.'])


def tank():
    f=Fixture('tank_storage',[12,8.5],{'low':[-14,-11,-.4],'step':.2,'shape':[140,100,45]},
              {'start':[-9.5,-6,0],'targets':[[-9,-2,0],[9,-2,0],[9,7.1,0],[-9,7.1,0]],'seconds':240})
    radius=1.8288;height=4.572;top=height+.30
    for i,x in enumerate((-5,0,5)):
        f.box(f'tank_base_{i}',[x,3,.15],[radius+.15,radius+.15,.15]);f.cyl(f'tank_{i}',[x,3,.3],[x,3,top],radius)
        f.cyl(f'vent_{i}',[x,3,top],[x,3,top+.5],.05715)
        f.cyl(f'outlet_{i}',[x,3-radius,.65],[x,0,.65]);f.flange(f'outlet_flange_{i}',x,0,.65)
        f.source('flange_gasket',[x,-FR,.65],[0,-1,0],f'outlet_flange_{i}')
        f.valve(f'outlet_valve_{i}',x,.5,.65);f.source('valve_packing',[x,.5,.93],[0,0,1],f'outlet_valve_{i}')
        f.source('vent_cap',[x,3,top+.5],[0,0,1],f'vent_{i}')
        f.cyl(f'drain_{i}',[x-radius,3,.45],[x-radius-.3,3,.45],.025);f.source('drain_cap',[x-radius-.3,3,.45],[-1,0,0],f'drain_{i}')
    f.cyl('collection_header',[-8,0,.65],[8,0,.65])
    f.box('service_cabinet',[-3,-3,.55],[.5,.35,.55])
    f.finish({'tank_diameter_m':2*radius,'nominal_shell_height_m':height,'base_height_m':.3,'vent_tip_m':top+.5,'pipe_OD_m':2*PR},
             ['Three 300bbl-style API12F dimensional envelopes: nominal 12ft diameter and 15ft shell height; placement/nozzles/vents are hypothetical.',
              'Methane-containing gaseous vent release; this is not a reconstruction of an LNG storage tank.'])


if __name__=='__main__':
    for fn in (pipeline,regulation,tank,vaporizer):fn()
    import make_facilities as prior
    prior.BASE=BASE;prior.create('compression_station')
