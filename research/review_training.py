"""CPU cross-entropy policy search for a small locomotion residual controller.

The public ONNX network remains frozen. Search is trained on the first flight;
the second stage and perturbed starts are held out for validation.
"""
import json
import math
import time
import numpy as np
from review_mobility import OUT,TASKS,prepare,make_scene,AssessmentRobot,trial


def episode(robot,task,model,theta):
    speed=float(theta[0]);rob=AssessmentRobot(model,robot,task,speed)
    rob.residual=theta[1:].tolist();best=0.;height=0.;fell=False
    for i in range(round(22/rob.dt)):
        upright=rob.tick(task["goals"][-1] if rob.data.time>1. else None)
        p=rob.data.qpos[:3]
        best=max(best,float(p[1]-task["start"][1]));height=max(height,float(p[2]-task["start"][2]))
        floor=task["start"][2]+max(0,math.ceil((p[1]+7)/.32))*.145238095
        if not np.isfinite(p).all() or upright<.3 or p[2]-floor<rob.fall_height*.82:
            fell=True;break
    fitness=best+2*max(0,height-(.4 if robot=="go2" else .8))-(2 if fell else 0)-.002*min(300,len(rob.bad_contacts))
    return float(fitness),{"sim_seconds":rob.data.time,"progress_y_m":best,"max_relative_base_z_m":height,"fell":fell,
                           "nonfoot_contacts":len(rob.bad_contacts),"end_xyz_m":rob.data.qpos[:3].tolist()}


def main():
    original,_=prepare();allresults={}
    for robot in("go2","g1"):
        wall=time.time();task=TASKS[3];model,_,_=make_scene(robot,task,original)
        rng=np.random.default_rng(341 if robot=="go2" else 342)
        mean=np.array([.22,.35,0.,0.,.5 if robot=="go2" else .6])
        std=np.array([.10,.25,.10,.8,.08]);low=np.array([.08,0.,-.2,-np.pi,.35]);high=np.array([.45,.95,.2,np.pi,.85])
        episodes=[];best=(-math.inf,None)
        for generation in range(3):
            candidates=np.clip(rng.normal(mean,std,(8,5)),low,high)
            if generation==0:candidates[0]=[.25,0.,0.,0.,.5 if robot=="go2" else .6]
            ranked=[]
            for index,theta in enumerate(candidates):
                score,stats=episode(robot,task,model,theta)
                item={"generation":generation,"index":index,"theta":theta.tolist(),"score":score,**stats}
                episodes.append(item);ranked.append((score,theta))
                if score>best[0]:best=(score,theta.copy())
                print(json.dumps({"training_robot":robot,**item}),flush=True)
            elite=np.array([t for _,t in sorted(ranked,key=lambda q:q[0],reverse=True)[:3]])
            mean=elite.mean(axis=0);std=np.maximum(elite.std(axis=0),[.025,.07,.025,.2,.025])
        checkpoint={"method":"cross-entropy evolutionary residual-controller policy search",
            "parameter_order":["speed_m_s","swing_amplitude_rad","hip_bias_rad","phase_offset_rad","period_s"],
            "parameters":best[1].tolist(),"training_episodes":24,"training_task":"stair_first_flight",
            "base_onnx_frozen":True,"neural_network_retraining":False,"fitness":best[0],"episodes":episodes}
        (OUT/f"{robot}-trained-residual.json").write_text(json.dumps(checkpoint,indent=2))
        tests=[]
        for i,dx in enumerate((-.03,0.,.03)):
            held=dict(TASKS[4]);held["start"]=list(held["start"]);held["start"][0]+=dx
            tests.append(trial(robot,held,original,float(best[1][0]),label=f"trained-heldout-{i}",residual=best[1][1:].tolist()))
        allresults[robot]={"checkpoint":f"{robot}-trained-residual.json","validation":tests,"wall_seconds":time.time()-wall}
        (OUT/"training-summary.json").write_text(json.dumps(allresults,indent=2))


if __name__=="__main__":main()
