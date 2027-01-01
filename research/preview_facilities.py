import os
os.environ['PYOPENGL_PLATFORM']='osmesa'
import pyglet
pyglet.options['headless']=True;pyglet.options['shadow_window']=False
from pathlib import Path
import numpy as np
np.infty=np.inf # Compatibility with pyrender's optional shadow bounds on NumPy 2.
import trimesh
import pyrender
from PIL import Image


def render(path,out):
    scene=trimesh.load(path,force='scene',process=False)
    # GLB is Y-up; convert into conventional Z-up for camera setup.
    scene.apply_transform([[1,0,0,0],[0,0,-1,0],[0,1,0,0],[0,0,0,1]])
    view=pyrender.Scene(bg_color=[.95,.96,.97,1],ambient_light=[.18,.18,.18])
    for node in scene.graph.nodes_geometry:
        transform,key=scene.graph[node];mesh=scene.geometry[key].copy();mesh.apply_transform(transform)
        color=([.86,.88,.90,1.] if 'level_ground' in key else [.80,.62,.20,1.] if 'valve' in key else
               [.28,.54,.60,1.] if any(k in key for k in ('pipe','header','manifold','flange','tank','vessel','vent','branch','flange','core')) else [.52,.59,.65,1.])
        material=pyrender.MetallicRoughnessMaterial(baseColorFactor=color,metallicFactor=0.,roughnessFactor=.9)
        view.add(pyrender.Mesh.from_trimesh(mesh,smooth=False,material=material))
    bounds=scene.bounds;target=(bounds[0]+bounds[1])/2
    direction=np.array([1.2,-1.5,1.4]);direction/=np.linalg.norm(direction);eye=target+direction*35
    z=(eye-target)/np.linalg.norm(eye-target);x=np.cross([0,0,1],z);x/=np.linalg.norm(x);y=np.cross(z,x)
    pose=np.eye(4);pose[:3,:3]=np.column_stack([x,y,z]);pose[:3,3]=eye
    corners=np.array(np.meshgrid(*zip(bounds[0],bounds[1]))).reshape(3,-1).T-target
    xmag=max(abs(corners@x).max(),1.6*abs(corners@y).max())*1.07
    camera=pyrender.OrthographicCamera(xmag=xmag,ymag=xmag/1.6,znear=.1,zfar=100);view.add(camera,pose=pose)
    light=pyrender.DirectionalLight(color=np.ones(3),intensity=1.6);view.add(light,pose=pose)
    renderer=pyrender.OffscreenRenderer(1280,800)
    try:color,depth=renderer.render(view,flags=pyrender.RenderFlags.SHADOWS_DIRECTIONAL);Image.fromarray(color).save(out)
    finally:renderer.delete()


if __name__=='__main__':
    for path in Path('/data/rotterdam/gas-facilities-v3').glob('*/facility.glb'):
        render(path,path.with_name('facility-preview.png'));print(path.parent.name,flush=True)
