"""Reproducible mobility assessment on the authored Rotterdam derivative."""
import argparse
from collections import Counter
import copy
import csv
import hashlib
import json
import math
import os
from pathlib import Path
import sys
import time
import xml.etree.ElementTree as ET

import mujoco
import numpy as np
from scipy import ndimage
import trimesh

sys.path.insert(0,"/app")
from mission import Robot, ROBOT_FILES

ROOT=Path(os.environ.get('ROBOT_REVIEW_ROOT','/data/rotterdam'))
OUT=Path(os.environ.get('ROBOT_REVIEW_OUT',str(ROOT/'deployment-review-v3')))
OUT.mkdir(exist_ok=True)
_grid=json.loads((ROOT/'simulation-grid.json').read_text()) if (ROOT/'simulation-grid.json').exists() else {}
LOW=np.array(_grid.get('low',[-14.,-11.,-.4]));STEP=float(_grid.get('step',.2));SHAPE=np.array(_grid.get('shape',[178,118,68]))


def geom_bounds(e):
    if e.get("type")=="box":
        p=np.fromstring(e.get("pos"),sep=" ");s=np.fromstring(e.get("size"),sep=" ")
        return p-s,p+s
    a=np.fromstring(e.get("fromto"),sep=" ").reshape(2,3);r=float(e.get("size"))
    return a.min(axis=0)-r,a.max(axis=0)+r


def mark_points(grid,points):
    idx=np.floor((points-LOW)/STEP).astype(int)
    idx=idx[np.all((idx>=0)&(idx<SHAPE),axis=1)]
    if len(idx):grid[tuple(idx.T)]=True


def prepare():
    from full_geometry import build,add_extra_occupancy
    build()
    path=OUT/"occupancy-v3.npz"
    if path.exists():return np.load(path)["original"],np.load(path)["occupied"]
    original=np.zeros(SHAPE,bool)
    scene=trimesh.load(ROOT/"plant-leak-candidates.glb",force="scene",process=False)
    scene.apply_transform([[1,0,0,0],[0,0,-1,0],[0,1,0,0],[0,0,0,1]])
    faces=0;covered_groups=[]
    for node in scene.graph.nodes_geometry:
        transform,key=scene.graph[node]
        if key.startswith(("ASSUMED","LEAK_CANDIDATE_MARKERS_")):continue
        if "DISPLAY_FLOOR" in key or key in ("Upper_Process_Rack_Walking_Decks",
                "Upper_East_Rear_Platform_Surfaces","Central_East_Upper_Platform_Section"):continue
        m=scene.geometry[key].copy();m.apply_transform(transform)
        covered_groups.append(key)
        # Use a 0.10 m barycentric surface spacing before 0.20 m binning.
        for start in range(0,len(m.faces),50000):
            tri=m.triangles[start:start+50000];faces+=len(tri)
            edge=np.max(np.linalg.norm(tri[:,[1,2,0]]-tri,axis=2),axis=1)
            ns=np.clip(np.ceil(edge/.10).astype(int),1,160)
            for n in np.unique(ns):
                t=tri[ns==n]
                for i in range(n+1):
                    for j in range(n+1-i):
                        mark_points(original,t[:,0]+(t[:,1]-t[:,0])*(i/n)+(t[:,2]-t[:,0])*(j/n))
        print(json.dumps({"voxelized":key,"cells":int(original.sum())}),flush=True)
    occupied=original.copy()
    geoms=list(ET.parse(ROOT/"heavy-plant-geometry.xml").getroot().find("worldbody"))
    # Cell-intersection conservative occupancy for authored boxes; cylinder
    # axis distance + half-cell diagonal for thin pipes.
    for e in geoms:
        lo,hi=geom_bounds(e);a=np.maximum(0,np.floor((lo-LOW)/STEP).astype(int));b=np.minimum(SHAPE,np.ceil((hi-LOW)/STEP).astype(int))
        if np.any(b<=a):continue
        if e.get("type")=="box":occupied[tuple(slice(u,v) for u,v in zip(a,b))]=True;continue
        inds=np.array(np.meshgrid(*[np.arange(u,v) for u,v in zip(a,b)],indexing="ij")).reshape(3,-1).T
        pts=LOW+(inds+.5)*STEP;ends=np.fromstring(e.get("fromto"),sep=" ").reshape(2,3)
        d=ends[1]-ends[0];frac=np.clip((pts-ends[0])@d/(d@d),0,1)
        dist=np.linalg.norm(pts-(ends[0]+frac[:,None]*d),axis=1)
        inds=inds[dist<=float(e.get("size"))+STEP*.8661]
        if len(inds):occupied[tuple(inds.T)]=True
    occupied=add_extra_occupancy(occupied,LOW,STEP)
    np.savez_compressed(path,original=original,occupied=occupied,low=LOW,step=STEP)
    report={"step_m":STEP,"surface_sampling_m":.10,"source_triangles":faces,"original_surface_cells":int(original.sum()),"native_groups_voxelized":covered_groups,
            "combined_occupied_cells":int(occupied.sum()),"source_collision":"surface voxels, not watertight solid reconstruction",
            "thin_geometry":"conservative cell intersection; may close narrow gaps","mesh_edits":"Current full GLB including authored east railing gate opening; three original deck surface groups replaced by authored flat decks"}
    (OUT/"geometry-audit.json").write_text(json.dumps(report,indent=2))
    return original,occupied


def merged_boxes(mask):
    # Merge x-runs and consecutive y spans at each z layer.
    result=[]
    for z in range(mask.shape[2]):
        active={}
        for y in range(mask.shape[1]+1):
            spans=set()
            if y<mask.shape[1]:
                edges=np.diff(np.r_[False,mask[:,y,z],False].astype(int))
                spans=set(zip(np.flatnonzero(edges==1),np.flatnonzero(edges==-1)))
            for span in list(active):
                if span not in spans:result.append((span[0],span[1],active.pop(span),y,z,z+1))
            for span in spans:active.setdefault(span,y)
    return result


def make_scene(robot,task,original):
    files,model_file,meshdir,_,_,sensor_body,sensor_pos,_,_=ROBOT_FILES[robot]
    folder=OUT/"models"/(robot+"-global");folder.mkdir(parents=True,exist_ok=True)
    cached=folder/'global.mjb'
    if cached.exists():
        model=mujoco.MjModel.from_binary_path(str(cached))
        return model,folder,int(np.sum(model.geom_bodyid==0))
    target=folder/meshdir
    if not target.exists():target.symlink_to(files/meshdir,target_is_directory=True)
    rt=ET.parse(files/model_file)
    ET.SubElement(rt.find(f".//body[@name='{sensor_body}']"),"site",name="gas_sensor",pos=sensor_pos,size=".025")
    rt.write(folder/model_file)
    root=ET.Element("mujoco",model="Rotterdam deployment assessment "+robot)
    ET.SubElement(root,"include",file=model_file)
    ET.SubElement(root,"option",timestep="0.002",iterations="30")
    world=ET.SubElement(root,"worldbody")
    from full_geometry import GEOMETRY,build
    build();full=ET.parse(GEOMETRY)
    if full.getroot().find("asset") is not None:root.append(copy.deepcopy(full.getroot().find("asset")))
    count=0
    for e in full.getroot().find("worldbody"):
        item=copy.deepcopy(e);item.set("contype","1");item.set("conaffinity","1")
        world.append(item);count+=1
    # Original source surface voxels are additional conservative collision boxes.
    for i,box in enumerate(merged_boxes(original)):
        a=LOW+STEP*np.array(box)[[0,2,4]];b=LOW+STEP*np.array(box)[[1,3,5]]
        if True:
            ET.SubElement(world,"geom",name=f"SOURCE_VOXEL_{i}",type="box",pos=" ".join(map(str,(a+b)/2)),
                          size=" ".join(map(str,(b-a)/2)),rgba=".48 .54 .57 1",friction="1 .005 .0001")
            count+=1
    ET.SubElement(world,"light",pos="15 -6 15",directional="true",dir="0 0 -1")
    ET.SubElement(root,"visual");ET.SubElement(root.find("visual"),"global",offwidth="960",offheight="640")
    ET.ElementTree(root).write(folder/"scene.xml")
    model=mujoco.MjModel.from_xml_path(str(folder/"scene.xml"))
    mujoco.mj_saveModel(model,str(cached))
    return model,folder,count


class AssessmentRobot(Robot):
    def __init__(self,model,name,task,speed=.3,lift=0.):
        super().__init__(model,name,{"start":task["start"][:2]})
        self.data.qpos[2]+=task["start"][2]
        yaw=task.get("yaw",0.);self.data.qpos[3:7]=[math.cos(yaw/2),0,0,math.sin(yaw/2)]
        mujoco.mj_forward(model,self.data)
        self.speed=speed;self.lift=lift;self.task=task;self.hit=None
        self.static={i for i in range(model.ngeom) if model.geom_bodyid[i]==0}
        self.bad_contacts=[]
        self.improved=task.get('controller','baseline')=='improved'
        self.arm_tuck=task.get('arm_tuck_rad')
        self.command_history=[]

    def tick(self,goal):
        rot=self.data.xmat[self.base].reshape(3,3);ang=np.empty(6)
        mujoco.mj_objectVelocity(self.model,self.data,mujoco.mjtObj.mjOBJ_XBODY,self.base,ang,1)
        command=np.zeros(3)
        if goal is not None:
            delta=np.asarray(goal)[:2]-self.data.qpos[:2];distance=np.linalg.norm(delta)
            velocity=delta/max(distance,1e-6)*min(self.speed,1.5*distance)
            command[:2]=rot[:2,:2].T@velocity
            # Both robots turn towards the path; avoid lateral stair ascent.
            desired_heading=self.task.get('fixed_heading_rad',math.atan2(delta[1],delta[0]))
            turn=math.remainder(desired_heading-math.atan2(rot[1,0],rot[0,0]),2*math.pi)
            command[2]=np.clip(1.5*turn,-.65,.65)
            if self.improved:
                command[:2]*=max(.15,math.cos(min(abs(turn),math.pi/2)))
                if abs(turn)>1.2:command[:2]*=0.
            elif abs(turn)>.7:command[:2]*=.0
        if self.improved and self.name=='go2' and goal is not None:
            command[:2]=np.clip(command[:2],[-.08,-.10],[self.speed,.10])
        gait=[]
        if self.gait_period:
            phase=2*math.pi*(self.data.time+self.dt)/self.gait_period
            gait=[math.sin(phase),math.cos(phase)] if np.linalg.norm(command)>=.1 else[0,0]
        obs=np.concatenate((ang[:3],-rot[2,:],command,gait,self.data.qpos[self.q]-self.nominal,
                            self.data.qvel[self.dq],self.action))
        self.action=self.policy.run(None,{self.input_name:obs.astype(np.float32)[None]})[0][0]
        target=self.nominal+self.scale*self.action
        if self.arm_tuck is not None and self.name=='g1':
            # Deterministic upper-body set-point override; base network frozen.
            # Keep hands near torso by increasing elbow flexion and reducing
            # shoulder roll. The physical arm geometry remains collidable.
            blend=min(1.,max(0.,self.data.time/1.5))
            for side in ('left','right'):
                for suffix,value in [('elbow_joint',float(self.arm_tuck)),('shoulder_roll_joint',0.)]:
                    joint=self.model.joint(side+'_'+suffix).id
                    adr=self.model.jnt_qposadr[joint]
                    matches=np.flatnonzero(self.q==adr)
                    if len(matches):
                        k=matches[0];target[k]=(1-blend)*target[k]+blend*value
        if self.lift and self.name=="go2" and goal is not None:
            # Explicit residual foot-lift command. This is controller tuning,
            # not a newly trained locomotion network.
            for leg in range(4):
                phase=2*np.pi*(self.data.time/.5)+(0 if leg in(0,3) else np.pi)
                swing=max(0.,math.sin(phase))*self.lift
                target[leg*3+1]+=swing*.5;target[leg*3+2]-=swing
        if getattr(self,"residual",None) is not None and goal is not None:
            amp,bias,offset,period=self.residual
            for leg in range(4 if self.name=="go2" else 2):
                phase=2*np.pi*self.data.time/period+offset+(0 if leg in(0,3) else np.pi)
                swing=max(0.,math.sin(phase))*amp
                if self.name=="go2":
                    target[leg*3+1]+=swing*.5+bias;target[leg*3+2]-=swing
                else:
                    target[leg*6]-=swing*.5+bias;target[leg*6+3]+=swing;target[leg*6+4]-=swing*.5
        for _ in range(self.steps):
            torque=self.kp*(target-self.data.qpos[self.q])-self.kd*self.data.qvel[self.dq]
            ranges=self.model.actuator_ctrlrange[self.motor_ids]
            self.data.ctrl[self.motor_ids]=np.clip(torque,ranges[:,0],ranges[:,1])
            mujoco.mj_step(self.model,self.data)
            for con in self.data.contact[:self.data.ncon]:
                if (con.geom1 in self.static)==(con.geom2 in self.static):continue
                dynamic=con.geom2 if con.geom1 in self.static else con.geom1
                static=con.geom1 if con.geom1 in self.static else con.geom2
                body=self.model.body(self.model.geom_bodyid[dynamic]).name
                foot=(self.model.geom(dynamic).name in ("FL","FR","RL","RR")
                      or "foot" in body or self.name=="g1" and "ankle" in body)
                if not foot and con.dist<-.004:
                    self.bad_contacts.append({"t":self.data.time,"body":body,"obstacle":self.model.geom(static).name})
        return rot[2,2]


TASKS=[
 {"name":"ground_aisle","start":[-9.5,.6,0.],"goals":[[-3.,.6,0.],[3.,.6,0.],[10.,.6,0.]],"yaw":0.,"seconds":100},
 {"name":"mid_aisle","start":[-9.5,.6,6.1],"goals":[[-3.,.6,6.1],[3.,.6,6.1],[10.,.6,6.1]],"yaw":0.,"seconds":100},
 {"name":"upper_catwalk","start":[-9.5,-2.35,10.65],"goals":[[9.5,-2.35,10.65]],"yaw":0.,"seconds":100},
 {"name":"stair_first_flight","start":[14.95,-8.05,0.],"goals":[[14.95,-7.15,0.],[14.95,.5,3.05]],"yaw":math.pi/2,"seconds":65},
 {"name":"stair_second_stage","start":[14.95,-7.8,6.1],"goals":[[14.95,-7.15,6.1],[14.95,-1.1,8.375]],"yaw":math.pi/2,"seconds":60},
]


def waypoint_reached(task,index,xy):
    goal=np.asarray(task['goals'][index])[:2];delta=np.asarray(xy)-goal
    if task.get('corner_ellipse') and index+1<len(task['goals']):
        outgoing=np.asarray(task['goals'][index+1])[:2]-goal;length=np.linalg.norm(outgoing)
        if length>.05:
            unit=outgoing/length
            return abs(delta@unit)<.23 and abs(delta@np.array([-unit[1],unit[0]]))<.07
    return np.linalg.norm(delta)<task.get('goal_tolerance_m',.23)


def trial(name,task,original,speed,lift=0.,label="baseline",residual=None):
    wall=time.time();model,folder,geoms=make_scene(name,task,original)
    rob=AssessmentRobot(model,name,task,speed,lift);rob.residual=residual
    rows=[];status="timeout";goalindex=0;distance=0.;last=rob.data.qpos[:3].copy()
    fall_time=None;maxz=float(last[2]);stagnant=0;last_progress_position=last[:2].copy()
    for i in range(round(task["seconds"]/rob.dt)):
        goal=task["goals"][goalindex] if rob.data.time>1. else None
        upright=rob.tick(goal);p=rob.data.qpos[:3].copy();distance+=np.linalg.norm(p[:2]-last[:2]);last=p
        maxz=max(maxz,float(p[2]));floor=task["start"][2]
        if "stair" in task["name"]:
            y=p[1];base=task["start"][2];step=.145238095 if floor==0 else .1421875
            floor=base+max(0,math.ceil((y+7.)/.32))*step
        if i%5==0:
            rows.append([rob.data.time,*p,*rob.data.site_xpos[rob.sensor],upright,*rob.data.qpos[3:7]])
        if not np.isfinite(p).all() or p[2]-floor<rob.fall_height*.82 or upright<.3:
            status="fell";fall_time=rob.data.time;break
        if rob.bad_contacts and "stair" not in task["name"]:
            status="body_collision";break
        if goal is not None and waypoint_reached(task,goalindex,p[:2]):
            goalindex+=1
            if goalindex==len(task["goals"]):status="completed";break
        if rob.data.time>20. and i%round(5/rob.dt)==0:
            movement=np.linalg.norm(p[:2]-last_progress_position)
            stagnant=stagnant+1 if movement<.06 else 0
            last_progress_position=p[:2].copy()
            if stagnant>=3:status="stalled";break
    stem=f"{name}-{task['name']}-{label}"
    with(OUT/(stem+".csv")).open("w",newline="") as f:
        w=csv.writer(f);w.writerow(["t_s","x_m","y_m","base_z_m","sensor_x_m","sensor_y_m","sensor_z_m","upright","qw","qx","qy","qz"]);w.writerows(rows)
    result={"robot":name,"task":task["name"],"variant":label,"status":status,"speed_command_m_s":speed,"residual_lift_rad":lift,
            "simulated_seconds":rob.data.time,"travel_m":distance,"max_base_z_m":maxz,"end_xyz_m":rob.data.qpos[:3].tolist(),
            "goals_completed":goalindex,"goals_total":len(task["goals"]),"nonfoot_contact_count":len(rob.bad_contacts),
            "first_nonfoot_contact":next(iter(rob.bad_contacts),None),"collision_geoms":geoms,"wall_seconds":time.time()-wall,
            "trajectory_csv":stem+".csv","policy":"existing public flat-ground ONNX","training_performed":False,
            "residual_controller_applied":residual is not None,
            "controller_training_origin":"v1 bounded CEM search; current trial is evaluation only" if residual is not None else None,
            "residual_parameters":residual}
    (OUT/(stem+".json")).write_text(json.dumps(result,indent=2));print(json.dumps(result),flush=True)
    return result


def main():
    p=argparse.ArgumentParser();p.add_argument("--prepare-only",action="store_true");p.add_argument("--robot");p.add_argument("--task");p.add_argument("--tune",action="store_true");args=p.parse_args()
    original,_=prepare()
    if args.prepare_only:return
    for robot in([args.robot] if args.robot else["go2","g1"]):
        for task in TASKS:
            if args.task and task["name"]!=args.task:continue
            speed=.3 if robot=="go2" else .25
            result=trial(robot,task,original,speed)
            if args.tune and "stair" in task["name"] and result["status"]!="completed":
                for speed in(.12,.2):
                    trial(robot,task,original,speed,label=f"speed-{speed}")
                if robot=="go2":
                    for lift in(.2,.4):trial(robot,task,original,.15,lift,label=f"lift-{lift}")


if __name__=="__main__":main()
