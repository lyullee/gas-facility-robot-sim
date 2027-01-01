"""Versioned visual detail layer; frozen v3 physical results are not rewritten.

The detail geometry is hypothetical visualization, not a new collision/CFD run.
All dimensions are metres; source analytic equipment axes are reused.
"""
import os
os.environ['PYOPENGL_PLATFORM']='osmesa'
os.environ['MUJOCO_GL']='osmesa'
import argparse
import hashlib
import json
from pathlib import Path
import xml.etree.ElementTree as ET
import numpy as np
np.infty=np.inf
import trimesh
from PIL import Image, ImageDraw, ImageFont, ImageFilter

BASE=Path('/data/rotterdam/gas-facilities-v3')
OUT=BASE/'realistic-v4'
CASES=['gas_pipeline','regulation_metering','tank_storage','compression_station','vaporizer_supply']
COLORS={
 'pipe':([.63,.69,.66,1],.45,.53), 'steel':([.36,.40,.43,1],.72,.43),
 'zinc':([.58,.63,.66,1],.76,.43), 'bolts':([.34,.35,.35,1],.82,.38),
 'dark':([.055,.066,.07,1],.25,.75), 'valve':([.20,.32,.29,1],.45,.54),
 'red':([.53,.12,.075,1],.35,.63), 'yellow':([.79,.57,.16,1],.1,.58),
 'white':([.79,.80,.77,1],.22,.64), 'tank':([.71,.73,.70,1],.35,.68),
 'blue':([.12,.23,.32,1],.48,.50), 'concrete':([.50,.51,.48,1],0,.98),
 'asphalt':([.13,.145,.15,1],0,.98), 'gravel':([.33,.34,.31,1],0,1),
}
RNG=np.random.default_rng(4091)

def material(name):
 c,m,r=COLORS.get(name,COLORS['steel'])
 return trimesh.visual.material.PBRMaterial(name=name,baseColorFactor=c,metallicFactor=m,roughnessFactor=r,doubleSided=False)

class Builder:
 def __init__(self,case):
  self.case=case;self.parts={};self.materials={};self.counts={};self.notes=[]
 def add(self,mesh,mat,name='detail'):
  if len(mesh.faces)==0:return
  self.parts.setdefault(mat,[]).append(mesh);self.counts[name]=self.counts.get(name,0)+1
 def box(self,p,s,mat='steel',name='box'):
  m=trimesh.creation.box(extents=np.asarray(s)*2);m.apply_translation(p);self.add(m,mat,name)
 def cyl(self,a,b,r,mat='pipe',sections=32,name='tube'):
  a=np.asarray(a,float);b=np.asarray(b,float);d=b-a
  if np.linalg.norm(d)<1e-6:return
  t=trimesh.geometry.align_vectors([0,0,1],d/np.linalg.norm(d));t[:3,3]=(a+b)/2
  self.add(trimesh.creation.cylinder(r,np.linalg.norm(d),sections=sections,transform=t),mat,name)
 def ball(self,p,scale,mat='pipe'):
  m=trimesh.creation.icosphere(subdivisions=2);m.apply_scale(scale);m.apply_translation(p);self.add(m,mat,'formed_head')
 def ring(self,p,normal,r,tube,mat='steel',name='ring'):
  # Closed tubular torus, with no dependency on optional torus backends.
  u=np.linspace(0,2*np.pi,49)[:-1];v=np.linspace(0,2*np.pi,9)[:-1]
  vv=np.array([[(r+tube*np.cos(b))*np.cos(a),(r+tube*np.cos(b))*np.sin(a),tube*np.sin(b)] for a in u for b in v]);ff=[]
  for i in range(48):
   for j in range(8):
    a=i*8+j;b=((i+1)%48)*8+j;c=((i+1)%48)*8+(j+1)%8;d=i*8+(j+1)%8;ff.extend([[a,b,c],[a,c,d]])
  m=trimesh.Trimesh(vv,np.asarray(ff),process=False);t=trimesh.geometry.align_vectors([0,0,1],normal);t[:3,3]=p;m.apply_transform(t);self.add(m,mat,name)
 def path(self,points,r,mat='pipe'):
  # Filleted pipe centreline with quarter bend approximations.
  pts=np.asarray(points,float);out=[pts[0]]
  for i in range(1,len(pts)-1):
   a,b,c=pts[i-1:i+2];u=(a-b)/np.linalg.norm(a-b);v=(c-b)/np.linalg.norm(c-b)
   rr=min(r*4,np.linalg.norm(a-b)*.30,np.linalg.norm(c-b)*.30)
   if abs(u@v)>.99:out.append(b);continue
   q1=b+u*rr;q2=b+v*rr;centre=b+(u+v)*rr
   for ang in np.linspace(0,np.pi/2,7):out.append(centre-v*rr*np.cos(ang)-u*rr*np.sin(ang))
  out.append(pts[-1])
  for a,b in zip(out,out[1:]):self.cyl(a,b,r,mat,24,'connected_pipe')
 def flange(self,p,axis,r=.1143,width=.0476):
  p=np.asarray(p,float);axis=np.asarray(axis,float);axis/=np.linalg.norm(axis)
  u=np.cross(axis,[0,0,1.])
  if np.linalg.norm(u)<.1:u=np.array([1.,0,0])
  u/=np.linalg.norm(u);v=np.cross(axis,u)
  self.cyl(p-axis*.002,p+axis*.002,r*.91,'dark',48,'gasket')
  for sign in [-1,1]:
   self.cyl(p+axis*sign*.004,p+axis*sign*width*.5,r,'zinc',48,'flange_pair')
   self.cyl(p+axis*sign*width*.5,p+axis*sign*(width*.5+.022),r*.63,'pipe',32,'flange_neck')
  for a in np.linspace(0,2*np.pi,9)[:-1]:
   q=p+(np.cos(a)*u+np.sin(a)*v)*r*.78
   self.cyl(q-axis*(width*.5+.012),q+axis*(width*.5+.012),max(.005,r*.045),'bolts',12,'stud')
   for sign in [-1,1]:self.cyl(q+axis*sign*(width*.5+.002),q+axis*sign*(width*.5+.013),max(.009,r*.078),'bolts',6,'hex_nut')
 def wheel(self,p,r=.13):
  p=np.asarray(p,float);self.ring(p,[0,0,1],r,.012,'red','handwheel')
  for a in [0,np.pi/2,np.pi,3*np.pi/2]:self.cyl(p,p+np.array([r*np.cos(a),r*np.sin(a),0]),.009,'red',12,'wheel_spoke')
  self.cyl(p-[0,0,.015],p+[0,0,.015],.025,'bolts',12)
 def valve(self,p,axis='x'):
  starts={k:len(v) for k,v in self.parts.items()}
  p=np.asarray(p,float);self.ball(p,[.14,.105,.13],'valve')
  self.cyl(p+[0,0,.03],p+[0,0,.19],.071,'valve',32,'bonnet')
  self.flange(p+[0,0,.15],[0,0,1],.084,.022)
  self.cyl(p+[0,0,.18],p+[0,0,.305],.012,'zinc',16,'valve_stem');self.wheel(p+[0,0,.315])
  self.flange(p+[-.15,0,0],[1,0,0]);self.flange(p+[.15,0,0],[1,0,0])
  if axis=='y':
   rot=trimesh.transformations.rotation_matrix(np.pi/2,[0,0,1],p)
   for key,parts in self.parts.items():
    for mesh in parts[starts.get(key,0):]:mesh.apply_transform(rot)
 def label(self,p,text,w=.40,h=.15,normal=(0,-1,0),kind='id'):
  key='label_'+text.replace('/','_');img=Image.new('RGB',(768,256),(222,220,203));d=ImageDraw.Draw(img)
  d.rectangle((7,7,760,248),outline=(43,47,47),width=7)
  try:f=ImageFont.truetype('/tmp/arialbd.ttf',80)
  except OSError:f=ImageFont.load_default(size=80)
  box=d.textbbox((0,0),text,font=f);tw=box[2]-box[0];d.text(((768-tw)/2,68),text,font=f,fill=(28,32,32))
  self.materials[key]=trimesh.visual.material.PBRMaterial(name=key,baseColorTexture=img,metallicFactor=.1,roughnessFactor=.8,doubleSided=True)
  verts=np.array([[-w/2,-h/2,0],[w/2,-h/2,0],[w/2,h/2,0],[-w/2,h/2,0]])
  m=trimesh.Trimesh(verts,[[0,1,2],[0,2,3]],process=False);m.visual=trimesh.visual.TextureVisuals(uv=[[0,0],[1,0],[1,1],[0,1]],material=self.materials[key])
  t=np.eye(4);t[:3,:3]=[[1,0,0],[0,0,-1],[0,1,0]];t[:3,3]=p;m.apply_transform(t);self.add(m,key,kind)
 def gauge(self,p,r=.085):
  p=np.array(p,float);self.cyl(p+[0,.018,0],p-[0,.018,0],r,'zinc',48,'gauge_case')
  key='gauge_face';img=Image.new('RGB',(256,256),(228,229,219));d=ImageDraw.Draw(img)
  d.ellipse((5,5,251,251),outline=(41,46,46),width=10)
  for i,a in enumerate(np.linspace(-.75*np.pi,.75*np.pi,37)):
   x,y=np.sin(a),-np.cos(a);d.line((128+x*104,128+y*104,128+x*(85 if i%3==0 else 95),128+y*(85 if i%3==0 else 95)),fill=(36,39,39),width=3)
  d.line((128,128,177,68),fill=(161,43,28),width=5);d.ellipse((119,119,137,137),fill=(35,35,35));d.text((94,170),'bar',fill=(40,40,40))
  self.materials[key]=trimesh.visual.material.PBRMaterial(name=key,baseColorTexture=img,roughnessFactor=.50,metallicFactor=.12,doubleSided=True)
  m=trimesh.Trimesh([[-r,0,-r],[r,0,-r],[r,0,r],[-r,0,r]],[[0,1,2],[0,2,3]],process=False)
  m.visual=trimesh.visual.TextureVisuals(uv=[[0,0],[1,0],[1,1],[0,1]],material=self.materials[key]);m.apply_translation(p-[0,.019,0]);self.add(m,key,'gauge_face')
 def ibeam(self,p,half,axis='z'):
  p=np.array(p);a,b,h=half
  # I-section fits the original obstacle envelope.
  if axis=='z':
   self.box(p,[a*.16,b,h],'steel','I_web')
   for s in [-1,1]:self.box(p+[0,s*(b-.015),0],[a,.015,h],'steel','I_flange')
  else:
   self.box(p,[a,.012,h],'steel','I_web')
   for s in [-1,1]:self.box(p+[0,0,s*(h-.012)],[a,b,.012],'steel','I_flange')
 def ground(self,hx,hy):
  self.box([0,0,-.24],[hx+7,hy+7,.12],'asphalt','surrounding_apron')
  # Connected concrete pad at the exact old walking plane, with visible joints.
  for x in np.arange(-hx,hx,2):
   for y in np.arange(-hy,hy,2):
    sx=min(2,hx-x)/2;sy=min(2,hy-y)/2
    self.box([x+sx,y+sy,-.065],[sx-.004,sy-.004,.065],'concrete','paving_panel')
  # A reproducible fine aggregate material with world-space UV scaling.
  noise=np.random.default_rng(78).normal(0,8,(512,512,1));rgb=np.clip(np.array([145,146,139])[None,None,:]+noise,0,255).astype(np.uint8)
  texture=Image.fromarray(rgb);self.materials['concrete']=trimesh.visual.material.PBRMaterial(name='weathered concrete',baseColorTexture=texture,roughnessFactor=.98,metallicFactor=0)
  for m in self.parts['concrete']:m.visual=trimesh.visual.TextureVisuals(uv=m.vertices[:,:2]/2,material=self.materials['concrete'])
  # Perimeter fence remains beyond the old walking pad, with a 4 m gate at south.
  yy=hy+1.6;xx=hx+1.6
  for x in np.arange(-xx,xx+.1,2.5):self.cyl([x,yy,-.12],[x,yy,2.05],.027,'zinc',12,'fence_post')
  for y in np.arange(-yy,yy+.1,2.5):
   for x in [-xx,xx]:self.cyl([x,y,-.12],[x,y,2.05],.027,'zinc',12,'fence_post')
  for z in [.05,1.0,2.0]:
   self.cyl([-xx,yy,z],[xx,yy,z],.015,'zinc',12,'fence_rail')
   for x in [-xx,xx]:self.cyl([x,-yy,z],[x,yy,z],.015,'zinc',12,'fence_rail')
  for x in np.arange(-xx,xx,.18):self.cyl([x,yy,.10],[min(x+.85,xx),yy,1.98],.003,'steel',6,'wire_mesh')
  for x in np.arange(-xx,xx,.18):self.cyl([x,yy,1.98],[min(x+.85,xx),yy,.10],.003,'steel',6,'wire_mesh')
  for side in [-xx,xx]:
   for y in np.arange(-yy,yy,.2):self.cyl([side,y,.10],[side,min(y+.85,yy),1.98],.003,'steel',6,'wire_mesh')
  for x in [-hx+1,hx-1]:
   self.box([x,-hy+.6,.45],[.055,.055,.45],'yellow','bollard')
   for z in [.25,.55]:self.box([x,-hy+.6,z],[.057,.057,.045],'dark','bollard_stripe')
  self.label([0,yy-.04,1.5],self.case.replace('_',' ').upper(),2.3,.36)
  # Drain gratings beside, rather than across, the walking corridor.
  self.box([0,-hy+.20,.003],[hx-.7,.10,.005],'dark','drain_channel')
  for x in np.arange(-hx+.8,hx-.7,.10):self.box([x,-hy+.20,.011],[.012,.105,.008],'zinc','drain_grate')
  for y in [-hy+.65,hy-.65]:self.box([0,y,.005],[hx-.6,.025,.006],'yellow','pad_edge_line')
 def anchors(self,p,half):
  for sx in [-1,1]:
   for sy in [-1,1]:
    q=np.array(p)+[sx*half[0]*.72,sy*half[1]*.72,half[2]+.008]
    self.cyl(q,q+[0,0,.035],.012,'bolts',6,'foundation_anchor')
 def cabinet(self,p,s,name):
  self.box(p,s,'white','cabinet');p=np.asarray(p);s=np.asarray(s)
  self.box(p+[0,-s[1]-.006,0],[s[0]*.91,.008,s[2]*.92],'zinc','cabinet_door')
  for z in np.linspace(-s[2]*.65,-s[2]*.15,7):self.box(p+[0,-s[1]-.016,z],[s[0]*.70,.006,.008],'dark','vent_louvre')
  self.box(p+[s[0]*.68,-s[1]-.027,.10],[.018,.016,.08],'dark','cabinet_handle')
  self.label(p+[0,-s[1]-.025,s[2]*.55],name,min(.65,s[0]*1.6),min(.17,s[2]*.35))
 def tank(self,p,r,h,ident):
  x,y,z=p;top=z+h
  self.cyl([x,y,z],[x,y,top],r,'tank',96,'tank_shell')
  # Very shallow cone is a declared visual roof, not a changed tested fluid domain.
  roof=trimesh.creation.cone(r,.22,sections=96);roof.apply_translation([x,y,top]);self.add(roof,'tank','conical_roof')
  self.ring([x,y,z+.06],[0,0,1],r+.012,.022,'zinc','bottom_chime')
  for zz in [z+h/3,z+2*h/3,top]:self.ring([x,y,zz],[0,0,1],r+.006,.009,'zinc','shell_weld')
  for a in np.linspace(0,2*np.pi,13)[:-1]:
   xx=x+(r+.006)*np.cos(a);yy=y+(r+.006)*np.sin(a)
   self.cyl([xx,yy,z+.04],[xx,yy,top-.02],.004,'zinc',8,'vertical_weld')
  # Shell manway faces the south service apron.
  self.cyl([x,y-r+.04,z+.65],[x,y-r-.13,z+.65],.235,'tank',48,'manway_neck')
  self.flange([x,y-r-.13,z+.65],[0,-1,0],.27,.045)
  self.cyl([x,y-r-.155,z+.65],[x,y-r-.18,z+.65],.224,'tank',48,'manway_cover')
  self.label([x,y-r-.015,z+2.1],f'TK-{ident:03d}',.75,.29)
  # Tank rear access ladder and safety cage. Outside the shell; not scored as traversed.
  ly=y+r+.17
  for dx in [-.23,.23]:self.cyl([x+dx,ly,z],[x+dx,ly,top+.86],.023,'zinc',16,'ladder_rail')
  for zz in np.arange(z+.18,top+.3,.28):self.cyl([x-.23,ly,zz],[x+.23,ly,zz],.014,'zinc',12,'ladder_rung')
  for zz in np.arange(z+1.9,top+.8,.75):self.ring([x,ly+.24,zz],[0,0,1],.40,.016,'zinc','ladder_cage')
  for a in np.linspace(0,np.pi,6):
   xx=x+.40*np.cos(a);yy=ly+.24+.40*np.sin(a);self.cyl([xx,yy,z+1.9],[xx,yy,top+.85],.012,'zinc',12,'cage_stringer')
  # Roof access handrail, manhole and vents.
  for zz in [top+.58,top+1.04]:self.ring([x,y,zz],[0,0,1],r*.91,.019,'yellow','roof_guardrail')
  for a in np.linspace(0,2*np.pi,17)[:-1]:
   q=[x+r*.91*np.cos(a),y+r*.91*np.sin(a)];self.cyl([*q,top+.02],[*q,top+1.04],.019,'yellow',12,'guardrail_post')
  self.cyl([x+.55,y,top+.05],[x+.55,y,top+.23],.24,'zinc',48,'roof_hatch');self.ring([x+.55,y,top+.24],[0,0,1],.25,.012,'bolts')
  self.cyl([x,y,top],[x,y,top+.5],.05715,'pipe',32,'vent_riser')
  self.cyl([x,y,top+.49],[x,y,top+.55],.12,'zinc',32,'vent_weather_cap')
  self.cyl([x-.65,y,top+.03],[x-.65,y,top+.42],.038,'pipe',24,'roof_instrument')
 def scene(self):
  scene=trimesh.Scene()
  for key,parts in self.parts.items():
   if not parts:continue
   mat=self.materials.get(key,material(key))
   if key.startswith('label_') or key=='gauge_face' or key=='concrete':
    # Concatenation preserves texture UVs when they share the material.
    mesh=trimesh.util.concatenate(parts)
   else:
    mesh=trimesh.util.concatenate(parts);mesh.visual=trimesh.visual.TextureVisuals(material=mat)
   scene.add_geometry(mesh,node_name=key,geom_name=key)
  return scene

def build(case):
 b=Builder(case);path=BASE/case/'heavy-plant-geometry.xml';geoms=list(ET.parse(path).find('worldbody'));ground=geoms[0];half=np.fromstring(ground.get('size'),sep=' ')
 b.ground(*half[:2]);tanks=[]
 # Retain source axes/envelopes; replace low-detail visual forms in place.
 for e in geoms[1:]:
  n=e.get('name');typ=e.get('type')
  if n.startswith('leak_port'):continue  # source marker is not hardware
  if typ=='box':
   p=np.fromstring(e.get('pos'),sep=' ');s=np.fromstring(e.get('size'),sep=' ')
   if 'fin_' in n:continue
   if ('valve' in n and ('body' in n or n.startswith('valve_body'))):b.valve(p,axis='y' if case=='tank_storage' else 'x');continue
   if any(k in n for k in ['cabinet','service_box','maintenance_box']):b.cabinet(p,s,'JB-101' if 'service' in n else 'MCC-01');continue
   if 'cooler' in n:
    b.box(p,s,'steel','cooler_frame')
    for z in np.linspace(-s[2]*.92,s[2]*.92,26):b.box(p+[0,-s[1]-.004,z],[s[0]*.94,.010,.009],'zinc','cooler_louvre')
    continue
   if 'support' in n or 'rack_post' in n:b.ibeam(p,s);b.box([p[0],p[1],.026],[s[0]*1.5,s[1]*1.4,.022],'steel','base_plate');continue
   if 'rack_beam' in n:b.ibeam(p,s,'x');continue
   mat='concrete' if any(k in n for k in ['base','foundation','pad','curb']) else 'steel'
   b.box(p,s,mat,n);b.anchors(p,s) if mat=='concrete' and s[2]>.07 else None
   if 'skid' in n:
    for sign in [-1,1]:b.box(p+[0,sign*s[1]*.85,s[2]+.09],[s[0],.045,.09],'blue','skid_rail')
   continue
  a,c=np.fromstring(e.get('fromto'),sep=' ').reshape(2,3);r=float(e.get('size'));p=(a+c)/2;length=np.linalg.norm(c-a);axis=(c-a)/length
  if any(k in n for k in ['valve_']) and any(k in n for k in ['stem','wheel']):continue
  if n.startswith('flange') or '_flange' in n:
   if case!='tank_storage' or not n.startswith('outlet_flange'):b.flange(p,axis,r,length)
   continue
  if n.startswith('tank_') and not any(k in n for k in ['drain','outlet']):
   b.tank(a,r,length,101+len(tanks));tanks.append((a,r,length));continue
  if n.startswith('vessel_'):
   b.cyl(a,c,r,'white',64,n);b.ball(c,[r,r,.21],'white');b.ball(a,[r,r,.20],'white')
   for zz in [a[2]+.1,c[2]-.1]:b.ring([a[0],a[1],zz],[0,0,1],r+.012,.025,'zinc','vessel_seam')
   b.label([a[0],a[1]-r-.01,(a[2]+c[2])/2],f'V-{101+int(n.split("_")[-1])}',.43,.18);continue
  if n.startswith('vaporizer_core'):continue
  mat='pipe'
  if 'motor' in n:
   mat='blue';b.cyl(a,c,r,mat,48,n)
   u=np.array([0.,1,0]);v=np.cross(axis,u)
   for ang in np.linspace(0,2*np.pi,21)[:-1]:
    radial=(np.cos(ang)*u+np.sin(ang)*v)*r
    b.cyl(a+radial,c+radial,.014,'blue',8,'motor_cooling_fin')
   b.cyl(c,c+axis*.07,r*.98,'dark',48,'fan_endcap');b.box(p+[0,0,r+.05],[.13,.11,.065],'blue','motor_terminal_box')
   continue
  if n.startswith('compressor_') and 'motor' not in n:
   b.cyl(a,c,r,'blue',64,n);b.ball(a,[.14,r,r],'blue');b.ball(c,[.14,r,r],'blue')
   for t in [.08,.92]:b.flange(a+(c-a)*t,axis,r*1.05,.04)
   b.path([p+[0,0,r],p+[0,0,r+.35],p+[.8,0,r+.35],p+[.8,.85,r+.35]],.05)
   b.gauge(p+[.25,-r-.05,.12]);b.label(p+[0,-r-.015,0],'K-101',.45,.15);continue
  if n.startswith('drum_'):
   b.cyl(a,c,r,'white',64,n);b.ball(a,[.20,r,r],'white');b.ball(c,[.20,r,r],'white')
   b.flange(c+axis*.12,axis,r*.60,.035);b.cyl(c+axis*.12,c+axis*.16,r*.47,'white',48,'drum_end_cover');b.label(p+[0,-r-.01,0],'D-101',.45,.18);continue
  if 'pump_casing' in n:
   b.cyl(a,c,r,'blue',48,n);b.flange(c,axis,r*.75,.035)
   b.path([p+[0,0,r*.8],p+[0,0,r+.25],p+[0,.7,r+.25]],.055);continue
  if 'filter' in n and length>.7:
   b.cyl(a,c,r,'white',48,n);b.ball(c,[r,r,.11],'white');b.flange(c,axis,r*1.08,.035)
   b.label(p+[0,-r-.012,0],'F-101',.25,.12);continue
  if 'regulator' in n:
   b.cyl(a,c,r*.64,'valve',48,n);b.ball(c,[r*1.1,r*1.1,.065],'valve');b.gauge(c+[.25,-.10,.07],.07)
   b.path([p+[.13,0,.1],p+[.35,0,.1],p+[.35,-.2,-.18]],.006,'zinc');continue
  b.cyl(a,c,r,mat,48,n)
  if length>4 and r<.12:
   # Weld rings and small pipe shoes, all on the old pipe centreline.
   for frac in np.arange(.12,.95,.18):b.ring(a+(c-a)*frac,axis,r+.002,.004,'zinc','pipe_weld')
  if 'impulse' in n or 'instrument' in n or 'pressure_tap' in n:b.gauge(c+[0,-.03,.08]);b.path([c,c+[0,0,.08]],.008,'zinc')
  if 'meter' in n:
   b.flange(a,axis,r*1.3,.03);b.flange(c,axis,r*1.3,.03);b.box(p+[0,0,r+.08],[.09,.075,.075],'blue','meter_transmitter')
 # Pipe support clamps, applied at known supports.
 for e in geoms:
  n=e.get('name','')
  if 'pipe_support' in n:
   p=np.fromstring(e.get('pos'),sep=' ');s=np.fromstring(e.get('size'),sep=' ')
   b.box([p[0],p[1],.78],[.15,.13,.018],'zinc','pipe_shoe')
   for dx in [-.09,.09]:
    b.ring([p[0]+dx,p[1],.85],[1,0,0],.063,.007,'zinc','pipe_clamp')
 # Complete visual equipment connections using existing locations.
 if case=='gas_pipeline':
  for x in [-8,8]:b.flange([x,0,.85],[1,0,0]);b.cyl([x,0,.85],[x+np.sign(x)*.05,0,.85],.066,'steel',32,'end_blind')
  for x in [-5,1,7]:b.label([x,-.075,.86],'CH4  >',.33,.10)
 if case=='regulation_metering':
  for y in [-.8,.8]:
   for x in [-6,0,6]:
    b.ibeam([x,y,.43],[.06,.18,.32]);b.ring([x,y,.85],[1,0,0],.063,.007,'zinc','pipe_clamp')
  for x in [-8,8]:b.path([[x,-.8,.85],[x,.8,.85]],.05715)
  b.label([-7,1.68,1.4],'GAS PRS-01',.80,.25)
 if case=='tank_storage':
  for x in [-7.5,-2.5,2.5,7.5]:
   b.box([x,0,.12],[.23,.22,.12],'concrete','header_footing');b.ibeam([x,0,.40],[.05,.10,.16]);b.box([x,0,.58],[.13,.10,.025],'zinc','header_shoe')
   b.ring([x,0,.65],[1,0,0],.064,.008,'zinc','header_clamp')
  for i,x in enumerate([-5,0,5]):
   # Correct visible flange orientation on north/south outlet pipes, keeping old leak coordinates frozen.
   b.flange([x,0,.65],[0,1,0]);b.label([x,3-1.84,3.35],'METHANE',.65,.16)
   b.path([[x,1.17,.65],[x,.65,.65],[x,0,.65]],.05715)
   b.gauge([x+.32,.50,1.13]);b.path([[x,.5,.65],[x+.32,.5,.65],[x+.32,.5,1.05]],.008,'zinc')
  b.cabinet([-3,-3,.55],[.5,.35,.55],'GAS F&G')
 if case=='vaporizer_supply':
  for i,x in enumerate([-5,0,5]):
   # Multiple vertical extruded fin tubes on a steel frame, rather than eight isolated slabs.
   for dx in [-.45,0,.45]:
    for dy in [-.40,0,.40]:
     xx,yy=x+dx,1+dy;b.cyl([xx,yy,.40],[xx,yy,3.40],.035,'zinc',16,'vaporizer_tube')
     for ang in np.linspace(0,np.pi,5)[:-1]:
      m=trimesh.creation.box(extents=[.28,.006,2.95]);m.apply_transform(trimesh.transformations.rotation_matrix(ang,[0,0,1]));m.apply_translation([xx,yy,1.90]);b.add(m,'zinc','extruded_fin')
   for yy in [.48,1.52]:
    b.box([x,yy,.34],[.80,.035,.07],'steel','vaporizer_frame');b.box([x,yy,3.45],[.80,.035,.035],'steel','vaporizer_frame')
   b.path([[x,-1,.65],[x,.15,.65],[x,.15,.40],[x,1,.40]],.05715)
   b.path([[x,1,3.4],[x,3,3.4]],.05715)
   b.label([x,.20,2.40],f'AV-{101+i}',.55,.16)
 # Cable tray at equipment-side boundary. New detail is explicitly not collision validated.
 edge=half[1]+.6
 for x in np.arange(-half[0]+1,half[0],3):
  b.box([x,edge,.06],[.025,.20,.18],'steel','tray_support')
 for z in [.35,.43]:b.box([0,edge,z],[half[0]-.5,.14,.012],'zinc','cable_tray')
 for x in np.arange(-half[0]+.6,half[0]-.5,.22):b.box([x,edge,.39],[.015,.14,.045],'zinc','tray_rung')
 for y in [edge-.06,edge,edge+.06]:b.cyl([-half[0]+.5,y,.45],[half[0]-.5,y,.45],.012,'dark',12,'cable')
 scene=b.scene();dest=OUT/case;dest.mkdir(parents=True,exist_ok=True)
 scene.apply_transform([[1,0,0,0],[0,0,1,0],[0,-1,0,0],[0,0,0,1]]);scene.export(dest/'facility.glb')
 meta={'case':case,'visual_revision':'v4','units':'metres','visual_only':True,'new_collision_or_gas_validation':False,
  'source_geometry_sha256':hashlib.sha256(path.read_bytes()).hexdigest(),'components':b.counts,'triangles':sum(len(m.faces) for m in scene.geometry.values()),
  'note':'Reuses original axes, shell radii, support locations and robot snapshot poses. Added fittings, roofs, access and perimeter are hypothetical visual detail; new physical influence is untested. Original v3 files are preserved.'}
 (dest/'visual-manifest.json').write_text(json.dumps(meta,indent=2));print(json.dumps({'built':case,'triangles':meta['triangles'],'bytes':(dest/'facility.glb').stat().st_size}),flush=True)

def robot_scene(case,robot):
 import mujoco
 ds=json.loads((BASE/'datasets.json').read_text())[case];folder=Path(ds['improved'])/'models'/f'{robot}-global'
 model=mujoco.MjModel.from_binary_path(str(folder/'global.mjb'));data=mujoco.MjData(model)
 state=np.load(BASE/'report-captures'/f'{case}_{robot}_ground_state.npz');data.qpos[:]=state['qpos'];data.qvel[:]=state['qvel'];mujoco.mj_forward(model,data)
 scene=trimesh.Scene()
 for i in range(model.ngeom):
  if model.geom_bodyid[i]==0 or model.geom_contype[i]!=0:continue
  if model.geom_type[i]!=mujoco.mjtGeom.mjGEOM_MESH:continue
  mid=model.geom_dataid[i];va=model.mesh_vertadr[mid];vn=model.mesh_vertnum[mid];fa=model.mesh_faceadr[mid];fn=model.mesh_facenum[mid]
  m=trimesh.Trimesh(model.mesh_vert[va:va+vn].copy(),model.mesh_face[fa:fa+fn].copy(),process=False)
  matid=model.geom_matid[i];color=model.mat_rgba[matid] if matid>=0 else model.geom_rgba[i]
  m.visual=trimesh.visual.TextureVisuals(material=trimesh.visual.material.PBRMaterial(baseColorFactor=color,metallicFactor=.22,roughnessFactor=.48))
  t=np.eye(4);t[:3,:3]=data.geom_xmat[i].reshape(3,3);t[:3,3]=data.geom_xpos[i];m.apply_transform(t);scene.add_geometry(m,node_name=f'{robot}_{i}',geom_name=f'{robot}_{i}')
 base=data.qpos[:3].copy();del data,model
 scene.apply_transform([[1,0,0,0],[0,0,1,0],[0,-1,0,0],[0,0,0,1]]);scene.export(OUT/case/f'{robot}-snapshot.glb')
 return base

def pose(eye,target):
 eye=np.asarray(eye,float);z=eye-np.asarray(target);z/=np.linalg.norm(z);x=np.cross([0,0,1],z);x/=np.linalg.norm(x);y=np.cross(z,x)
 t=np.eye(4);t[:3,:3]=np.column_stack([x,y,z]);t[:3,3]=eye;return t

def render(case,robot=None):
 import pyglet
 pyglet.options['headless']=True;pyglet.options['shadow_window']=False
 import pyrender
 folder=OUT/case;tm=trimesh.load(folder/'facility.glb',force='scene',process=False)
 tm.apply_transform([[1,0,0,0],[0,0,-1,0],[0,1,0,0],[0,0,0,1]])
 if robot:
  rr=trimesh.load(folder/f'{robot}-snapshot.glb',force='scene',process=False);rr.apply_transform([[1,0,0,0],[0,0,-1,0],[0,1,0,0],[0,0,0,1]])
  tm=trimesh.util.concatenate([]) if False else tm
  for node in rr.graph.nodes_geometry:
   t,key=rr.graph[node];tm.add_geometry(rr.geometry[key],node_name=node,geom_name=node,transform=t)
 view=pyrender.Scene(bg_color=[.70,.76,.80,1],ambient_light=[.36,.36,.35])
 for node in tm.graph.nodes_geometry:
  t,key=tm.graph[node];m=tm.geometry[key].copy();m.apply_transform(t)
  view.add(pyrender.Mesh.from_trimesh(m,smooth=False))
 if robot:
  rec=json.loads((BASE/'report-captures'/f'{case}_{robot}_ground.json').read_text());p=np.array(rec['base_xyz_m']);target=p+[0,0,.45]
  if case=='tank_storage':eye=p+[3.5,.1,1.8];target=p+[0,-1.5,.50]
  elif case=='vaporizer_supply':eye=p+[3.5,.1,1.8];target=p+[0,-1.5,.50]
  elif case=='compression_station':eye=p+[5.0,-6.7,3.1];target=p+[.3,1.7,.60]
  else:eye=p+[4.1,-5.4,2.45];target=p+[0,1.0,.50]
  name=f'{robot}-test-view.png'
 else:
  if case=='tank_storage':eye=[8,-11,7.8];target=[0,2.2,2.6]
  elif case=='gas_pipeline':eye=[10,-11,6.0];target=[0,0,.3]
  elif case=='regulation_metering':eye=[10,-11,6.0];target=[0,0,.65]
  else:eye=[12,-13,9];target=[0,1,1.4]
  name='facility-preview.png'
 cam=pyrender.PerspectiveCamera(yfov=np.deg2rad(65 if robot and case in ['tank_storage','vaporizer_supply'] else 44),znear=.04,zfar=180);view.add(cam,pose=pose(eye,target))
 sun=pyrender.DirectionalLight(color=[1.,.96,.88],intensity=2.6);view.add(sun,pose=pose([8,-12,20],[0,0,0]))
 fill=pyrender.DirectionalLight(color=[.78,.86,1.],intensity=.55);view.add(fill,pose=pose([-10,6,10],[0,0,0]))
 renderer=pyrender.OffscreenRenderer(1920,1080)
 try:
  rgba,_=renderer.render(view,flags=pyrender.RenderFlags.SHADOWS_DIRECTIONAL);Image.fromarray(rgba).save(folder/name,dpi=(300,300))
 finally:renderer.delete()
 print(json.dumps({'rendered':case,'robot':robot,'image':name}),flush=True)

if __name__=='__main__':
 ap=argparse.ArgumentParser();ap.add_argument('--case',choices=CASES);ap.add_argument('--render-only',action='store_true');args=ap.parse_args()
 for case in ([args.case] if args.case else CASES):
  if not args.render_only:
   build(case)
   for robot in ['go2','g1']:robot_scene(case,robot)
  render(case)
  for robot in ['go2','g1']:render(case,robot)
