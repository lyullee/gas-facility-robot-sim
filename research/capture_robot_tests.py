"""Render articulated robot poses by deterministic replay of accepted trials.

No position-marker avatars or synthesized gas clouds. Camera/lighting changes
are display-only. Compare replayed base and sensor poses with saved CSV.
"""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys

BASE=Path('/data/rotterdam/gas-facilities-v3');CODE=Path(__file__).parent
SETTINGS={
    'gas_pipeline':{'roi':[0,-2],'azimuth':115,'elevation':-15,'look_forward':.4,'fovy':50},
    'regulation_metering':{'roi':[0,-3],'azimuth':115,'elevation':-15,'look_forward':.5,'fovy':50},
    'tank_storage':{'roi':[0,7.1],'azimuth':270,'elevation':-7,'look_forward':-1.,'fovy':65},
    'compression_station':{'roi':[-4,-2],'azimuth':115,'elevation':-15,'look_forward':.6,'fovy':50},
    'vaporizer_supply':{'roi':[0,5],'azimuth':270,'elevation':-7,'look_forward':-.8,'fovy':65},
    'congested_plant':{'roi':[0,-9.3],'azimuth':105,'elevation':-7,'look_forward':.5,'fovy':65},
}


def worker(args):
    os.environ['MUJOCO_GL']='osmesa'
    definitions=json.loads((BASE/'datasets.json').read_text());ds=definitions[args.facility];out=Path(ds['improved'])
    os.environ['ROBOT_REVIEW_ROOT']=ds['root'];os.environ['ROBOT_REVIEW_OUT']=str(out)
    import numpy as np
    import mujoco
    from PIL import Image
    from review_mobility import ROOT,prepare,make_scene,AssessmentRobot,waypoint_reached
    floor=args.floor;robot=args.robot;settings=dict(SETTINGS[args.facility])
    if floor=='mid':settings.update(roi=[0,-.1],azimuth=0,elevation=-12,look_forward=0,fovy=65)
    tracefile=out/f'{robot}-matched_{floor}-rep0.csv';trace=np.genfromtxt(tracefile,delimiter=',',names=True)
    allowed=(trace['t_s']>5)&(trace['t_s']<trace['t_s'][-1]-3)
    distance=np.hypot(trace['x_m']-settings['roi'][0],trace['y_m']-settings['roi'][1]);index=int(np.argmin(np.where(allowed,distance,np.inf)))
    target=trace[index];capture_time=float(target['t_s'])
    taskfile=out/f'{robot}-improved-{floor}-task.json'
    if not taskfile.exists():taskfile=Path(ds['baseline'])/f'matched-{floor}-task.json'
    task=json.loads(taskfile.read_text());original,_=prepare();model,_,count=make_scene(robot,task,original)
    destination=BASE/'report-captures';destination.mkdir(exist_ok=True);stem=f'{args.facility}_{robot}_{floor}'
    saved=destination/(stem+'_state.npz')
    replay=AssessmentRobot(model,robot,task,.25);goalindex=0
    for _ in range(0 if saved.exists() else round(capture_time/replay.dt)):
        goal=task['goals'][goalindex] if replay.data.time>1 else None;replay.tick(goal)
        if goal is not None and waypoint_reached(task,goalindex,replay.data.qpos[:2]):
            goalindex=min(goalindex+1,len(task['goals'])-1)
    if saved.exists():
        state=np.load(saved);replay.data.qpos[:]=state['qpos'];replay.data.qvel[:]=state['qvel'];replay.data.time=float(state['time']);mujoco.mj_forward(model,replay.data)
    expected=np.array([target[k] for k in ('x_m','y_m','base_z_m')]);error=float(np.linalg.norm(replay.data.qpos[:3]-expected))
    expected_sensor=np.array([target[k] for k in ('sensor_x_m','sensor_y_m','sensor_z_m')]);sensor_error=float(np.linalg.norm(replay.data.site_xpos[replay.sensor]-expected_sensor))
    assert error<.01 and sensor_error<.01,(args.facility,robot,error,sensor_error)
    model.vis.global_.offwidth=1920;model.vis.global_.offheight=1080
    model.vis.global_.fovy=settings['fovy'];model.vis.quality.shadowsize=2048
    model.vis.headlight.ambient[:]=[.4,.4,.4];model.vis.headlight.diffuse[:]=[.65,.65,.65];model.vis.headlight.specular[:]=[.08,.08,.08]
    model.vis.rgba.haze[:]=[.92,.95,.97,1.]
    camera=mujoco.MjvCamera();camera.type=mujoco.mjtCamera.mjCAMERA_FREE
    p=replay.data.qpos[:3];level=float(task['start'][2]);camera.lookat[:]=[p[0],p[1]+settings['look_forward'],level+(1.25 if args.facility=='tank_storage' else .45 if robot=='go2' else .70)]
    camera.distance=(5.0 if robot=='go2' else 5.8) if args.facility in ('tank_storage','vaporizer_supply') else (3.5 if robot=='go2' else 4.2)
    if floor=='mid':camera.distance=2.5
    camera.azimuth=settings['azimuth'];camera.elevation=settings['elevation']
    option=mujoco.MjvOption();option.geomgroup[:]=[1,1,1,0,0,0]
    renderer=mujoco.Renderer(model,height=1080,width=1920,max_geom=50000)
    destination=BASE/'report-captures';destination.mkdir(exist_ok=True);stem=f'{args.facility}_{robot}_{floor}'
    try:
        renderer.update_scene(replay.data,camera=camera,scene_option=option)
        # Decorative backdrop is outside the facility and is absent from physics.
        backdrop=renderer.scene.geoms[renderer.scene.ngeom]
        ang=np.deg2rad(camera.azimuth);c=float(np.cos(ang));s=float(np.sin(ang))
        mujoco.mjv_initGeom(backdrop,mujoco.mjtGeom.mjGEOM_BOX,np.array([.1,1000.,1000.]),np.array([p[0]+120*c,p[1]+120*s,0.]),np.array([[c,-s,0.],[s,c,0.],[0.,0.,1.]]).flatten(),np.array([.82,.87,.91,1.],dtype=np.float32))
        backdrop.emission=1;backdrop.category=mujoco.mjtCatBit.mjCAT_DECOR;renderer.scene.ngeom+=1
        pixels=renderer.render();Image.fromarray(pixels).save(destination/(stem+'_raw.png'))
    finally:renderer.close()
    np.savez_compressed(destination/(stem+'_state.npz'),qpos=replay.data.qpos,qvel=replay.data.qvel,time=replay.data.time)
    record={'facility':args.facility,'robot':robot,'floor':floor,'variant':'improved','repeat':0,'capture_time_s':replay.data.time,
            'base_xyz_m':replay.data.qpos[:3].tolist(),'sensor_xyz_m':replay.data.site_xpos[replay.sensor].tolist(),
            'reference_trajectory':str(tracefile),'reference_task':str(taskfile),'replay_base_error_m':error,'replay_sensor_error_m':sensor_error,
            'static_collision_geoms':count,'camera':{'lookat':camera.lookat.tolist(),'distance_m':camera.distance,'azimuth_deg':camera.azimuth,'elevation_deg':camera.elevation,'vertical_fov_deg':settings['fovy']},
            'image':stem+'_raw.png','pixel_size':[1920,1080],'renderer':'MuJoCo articulated visual meshes, OSMesa','physical_geometry_modified':False,
            'note':'Separate robot runs; display lighting, camera and nonphysical neutral backdrop only. Gas concentration not visualized. Dense source uses the assessed voxel/primitive scene.'}
    (destination/(stem+'.json')).write_text(json.dumps(record,indent=2));print(json.dumps(record),flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--robot',required=True,choices=['go2','g1']);parser.add_argument('--facility');parser.add_argument('--floor',default='ground');parser.add_argument('--all',action='store_true');args=parser.parse_args()
    if args.all:
        for facility in SETTINGS:subprocess.run([sys.executable,__file__,'--robot',args.robot,'--facility',facility],check=True)
        if args.robot=='g1':subprocess.run([sys.executable,__file__,'--robot','g1','--facility','congested_plant','--floor','mid'],check=True)
    else:worker(args)
