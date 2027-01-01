import csv
import json
import math
from collections import Counter
import numpy as np
import mujoco
from review_mobility import ROOT,OUT,prepare,make_scene,AssessmentRobot


def describe(model,data):
    result=[]
    for i,con in enumerate(data.contact[:data.ncon]):
        a,b=con.geom1,con.geom2
        if (model.geom_bodyid[a]==0)==(model.geom_bodyid[b]==0):continue
        static,dynamic=(a,b) if model.geom_bodyid[a]==0 else (b,a)
        force=np.empty(6);mujoco.mj_contactForce(model,data,i,force)
        result.append({'obstacle':model.geom(static).name,'body':model.body(model.geom_bodyid[dynamic]).name,
                       'dynamic_geom':model.geom(dynamic).name,'distance_m':float(con.dist),'xyz_m':con.pos.tolist(),'normal_force_N':float(force[0])})
    return result


def main():
    original,_=prepare();previous=ROOT/'deployment-review-v2';results={}
    for robot,level in [('go2','ground'),('g1','mid')]:
        task=json.loads((previous/f'matched-{level}-task.json').read_text());model,_,_=make_scene(robot,task,original)
        rob=AssessmentRobot(model,robot,task,.25);rows=[];contacts=[];goalindex=0
        for tick in range(round(40/rob.dt)):
            goal=task['goals'][goalindex] if rob.data.time>1 else None
            if goal is not None:
                delta=np.array(goal[:2])-rob.data.qpos[:2];rotation=rob.data.xmat[rob.base].reshape(3,3)
                turn=math.remainder(math.atan2(delta[1],delta[0])-math.atan2(rotation[1,0],rotation[0,0]),2*math.pi)
            else:turn=0.
            rob.tick(goal)
            if tick%5==0:
                rows.append([rob.data.time,*rob.data.qpos[:3],float(np.linalg.norm(rob.data.qvel[:2])),turn,goalindex])
                if rob.data.time>25 or rob.bad_contacts:contacts.extend(describe(model,rob.data))
            if goal is not None and np.linalg.norm(rob.data.qpos[:2]-np.array(goal[:2]))<.23:
                goalindex+=1
                if goalindex==len(task['goals']):break
            if rob.bad_contacts:contacts.extend(describe(model,rob.data));break
        with (OUT/f'diagnosis-{robot}-{level}.csv').open('w',newline='') as stream:
            writer=csv.writer(stream);writer.writerow(['t_s','x_m','y_m','base_z_m','base_xy_speed_m_s','heading_error_rad','goal_index']);writer.writerows(rows)
        joints=[]
        for i,joint in enumerate(rob.q):
            for jid in range(model.njnt):
                if model.jnt_qposadr[jid]==joint:joints.append({'joint':model.joint(jid).name,'qposadr':int(joint),'nominal':float(rob.nominal[i])})
        result={'robot':robot,'level':level,'time_s':rob.data.time,'goals_reached':goalindex,'contacts':contacts,
                'contact_obstacles':dict(Counter(c['obstacle'] for c in contacts)),
                'final_heading_error_rad':rows[-1][-2],'final_xy_speed_m_s':rows[-1][4],
                'first_nonfoot_contact':rob.bad_contacts[:1],'nominal_joints':joints,
                'static_voxel_916_center':model.geom_pos[model.geom('SOURCE_VOXEL_916').id].tolist(),
                'static_voxel_916_halfsize':model.geom_size[model.geom('SOURCE_VOXEL_916').id].tolist()}
        results[robot]=result
        print(json.dumps({k:v for k,v in result.items() if k not in ('contacts','nominal_joints')}),flush=True)
    (OUT/'failure-diagnosis-raw.json').write_text(json.dumps(results,indent=2))


if __name__=='__main__':main()
