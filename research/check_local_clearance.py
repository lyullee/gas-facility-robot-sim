import json
import numpy as np
import mujoco
from review_mobility import ROOT,OUT,prepare,make_scene,AssessmentRobot,waypoint_reached


if __name__=='__main__':
    original,_=prepare();results=[]
    for robot,level,obstacle,bodies in [('go2','ground','ASSUMED_foundations_2',('FL_thigh','FL_calf')),('g1','mid','SOURCE_VOXEL_916',('right_wrist_yaw_link',))]:
        for variant in ('baseline','improved'):
            path=ROOT/'deployment-review-v2'/f'matched-{level}-task.json' if variant=='baseline' else OUT/f'{robot}-improved-{level}-task.json'
            task=json.loads(path.read_text());model,_,_=make_scene(robot,task,original);r=AssessmentRobot(model,robot,task,.25);index=0;minimum=1.;history=[]
            other=model.geom(obstacle).id
            ids=[i for i in range(model.ngeom) if model.body(model.geom_bodyid[i]).name in bodies and (model.geom_contype[i]|model.geom_conaffinity[i])]
            for tick in range(round(20/r.dt)):
                goal=task['goals'][index] if r.data.time>1 else None;r.tick(goal)
                if goal is not None and waypoint_reached(task,index,r.data.qpos[:2]):index=min(index+1,len(task['goals'])-1)
                if tick%5==0:
                    distance=min(mujoco.mj_geomDistance(model,r.data,i,other,1.,None) for i in ids);minimum=min(minimum,distance)
                    history.append({'t_s':r.data.time,'base_xyz':r.data.qpos[:3].tolist(),'signed_gap_m':float(distance)})
                if r.bad_contacts:break
            result={'robot':robot,'variant':variant,'obstacle':obstacle,'monitored_bodies':bodies,'seconds':r.data.time,
                    'minimum_signed_gap_m':minimum,'first_body_contact':r.bad_contacts[:1],'history':history}
            results.append(result);print(json.dumps({k:v for k,v in result.items() if k!='history'}),flush=True)
    (OUT/'local-clearance-check.json').write_text(json.dumps(results,indent=2))
