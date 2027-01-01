"""Physical alarm-driven resurvey; source truth is not supplied to the planner."""
import argparse
import csv
import json
import math
import time
import numpy as np
import mujoco
from review_mobility import ROOT,OUT,LOW,STEP,prepare,make_scene,AssessmentRobot,waypoint_reached
from review_planning import free_grid,astar
from review_wind import ReviewGas,potential_wind
from review_gas import WINDS,ray,shape_matrix,fit


def make_prefix(robot,model,task):
    """Share the identical physical prefix until an alarm changes the commands.

    Full MuJoCo integration state and previous ONNX action are saved. After an
    alarm the simulation branches from that physical state and resumes dynamics.
    No-alarm cases reference the physically executed baseline trajectory.
    """
    path=OUT/f"closedloop-prefix-{robot}.npz"
    if path.exists():return dict(np.load(path))
    rob=AssessmentRobot(model,robot,task,.25);goalindex=0
    spec=mujoco.mjtState.mjSTATE_INTEGRATION;size=mujoco.mj_stateSize(model,spec)
    states=[];actions=[];status="timeout";stagnant=0;last_progress_position=rob.data.qpos[:2].copy()
    for tick in range(round(task['seconds']/rob.dt)):
        if tick%round(1/rob.dt)==0:
            state=np.empty(size);mujoco.mj_getState(model,rob.data,state,spec)
            states.append(state);actions.append(rob.action.copy())
        goal=task['goals'][goalindex] if rob.data.time>1 else None
        upright=rob.tick(goal)
        if rob.data.qpos[2]<rob.fall_height*.82 or upright<.3:status="fell";break
        if rob.bad_contacts:status="body_collision";break
        if goal is not None and waypoint_reached(task,goalindex,rob.data.qpos[:2]):
            goalindex+=1
            if goalindex==len(task['goals']):status='patrol_complete';break
        if rob.data.time>20 and tick%round(5/rob.dt)==0:
            movement=np.linalg.norm(rob.data.qpos[:2]-last_progress_position)
            stagnant=stagnant+1 if movement<.06 else 0;last_progress_position=rob.data.qpos[:2].copy()
            if stagnant>=3:status='stalled';break
    final=np.empty(size);mujoco.mj_getState(model,rob.data,final,spec)
    np.savez_compressed(path,states=np.array(states),actions=np.array(actions),final=final,
                        final_action=rob.action,final_time=rob.data.time,status=status)
    print(json.dumps({"prefix_robot":robot,"seconds":rob.data.time,"status":status}),flush=True)
    return dict(np.load(path))


def main():
    parser=argparse.ArgumentParser();parser.add_argument("--robot",required=True);args=parser.parse_args()
    robot=args.robot;original,occupied=prepare();basis=potential_wind(occupied)
    taskfile=f'{robot}-improved-ground-task.json'
    task=json.loads((OUT/taskfile).read_text());model,folder,_=make_scene(robot,task,original)
    prefix=make_prefix(robot,model,task)
    points=json.loads((ROOT/"leak-candidates.json").read_text())["points"]
    candidates=np.array([p["position_zup_m"] for p in points]);order=np.random.default_rng(571).permutation(len(points))
    sources=json.loads((OUT/"selected-sources.json").read_text())
    sources.append({"scenario":"none","point_id":None,"effective_release_xyz_m":[0,0,1.],"true_surface_xyz_m":[0,0,1.],"methane_g_h":0.})
    if task.get('controller')=='improved':
        from improve_routes import improved_free
        free=improved_free(robot,0.,occupied)
    else:free=free_grid(robot,0.,occupied)
    cells=np.argwhere(free);xy=LOW[:2]+(cells+.5)*STEP
    records=[]
    for windname,wind in WINDS.items():
        field=basis["wx"]*wind[0]+basis["wy"]*wind[1]
        for source in sources:
            dest=OUT/f"closedloop-{robot}-{source['scenario']}-{windname}.json"
            if dest.exists():records.append(json.loads(dest.read_text()));continue
            wall=time.time();speed=.25
            rob=AssessmentRobot(model,robot,task,speed)
            gas=ReviewGas(source["effective_release_xyz_m"],source["methane_g_h"],occupied,field);gas.advance(600)
            route=[p[:2] for p in task["goals"]];stage="patrol";status="timeout";events=[];retests=0;distance=0.;last=rob.data.qpos[:2].copy()
            rngp=np.random.default_rng(17);rngb=np.random.default_rng(17)
            fixed_stem=f"{robot}-matched_ground-rep0"
            fixed=np.genfromtxt(OUT/(fixed_stem+".csv"),delimiter=",",names=True)
            count_fixed=int(np.floor(fixed["t_s"][-1]));rngb.normal(0,.05,count_fixed)
            point_value=0.;streak=0;alarm=False;alarms={"point":None,"tdlas":None}
            H=[];y=[];channel_H={"point":[],"tdlas":[]};channel_y={"point":[],"tdlas":[]};samples=[]
            visited=[];last_progress_position=rob.data.qpos[:2].copy();stagnant=0;current_time=0.
            def nearest_cell(pos):return tuple(cells[np.argmin(np.linalg.norm(xy-pos,axis=1))])
            def ranking():
                A=np.asarray(H);v=np.asarray(y);dots=A.T@v;norms=np.sum(A*A,axis=0)+1e-12
                scores=np.maximum(dots,0)**2/norms
                top=np.argsort(scores)[-4:][::-1]
                amplitudes=np.maximum(dots[top],0)/norms[top]
                return top,amplitudes
            def choose_route(pos):
                top,amplitudes=ranking();hypotheses=candidates[top]
                # Candidate stations depend only on the current hypothesis set,
                # geometry and travel distance, never the true emitting source.
                distances=np.min(np.linalg.norm(xy[:,None,:]-hypotheses[None,:,:2],axis=2),axis=1)
                pool=np.argsort(distances)[:250]
                pool=pool[::max(1,len(pool)//30)]
                current=nearest_cell(pos);best=None;bestscore=-1.
                height=float(rob.data.site_xpos[rob.sensor][2])
                for k in pool:
                    station=xy[k]
                    if np.linalg.norm(station-pos)<.8 or any(np.linalg.norm(station-v)<.7 for v in visited):continue
                    path=astar(free,current,tuple(cells[k]))
                    if path is None:continue
                    predictions=[]
                    for target in hypotheses:
                        loc,weights=ray(np.r_[station,height],target,occupied)
                        if len(loc):predictions.append((weights@shape_matrix(loc,hypotheses,wind))*amplitudes)
                    variance=float(np.max(np.std(predictions,axis=1))) if predictions else 0.
                    pathlength=len(path)*STEP;score=(variance+.001)/(1+pathlength)
                    if score>bestscore:bestscore=score;best=(station,path)
                if best is None:return None
                station,path=best;visited.append(station.copy())
                # Retain all turn points, rather than connecting through objects.
                corners=[]
                for i in range(1,len(path)-1):
                    if tuple(np.subtract(path[i],path[i-1]))!=tuple(np.subtract(path[i+1],path[i])):corners.append(path[i])
                corners.append(path[-1]);return[(LOW[:2]+(np.array(p)+.5)*STEP).tolist() for p in corners]
            try:
                for tick in range(round(180/rob.dt)):
                    if not alarm:
                        if tick%round(1/rob.dt)!=0:continue
                        sec=tick//round(1/rob.dt)
                        if sec>=len(prefix["states"]):
                            mujoco.mj_setState(model,rob.data,prefix["final"],mujoco.mjtState.mjSTATE_INTEGRATION)
                            mujoco.mj_forward(model,rob.data);status=str(prefix["status"]);break
                        mujoco.mj_setState(model,rob.data,prefix["states"][sec],mujoco.mjtState.mjSTATE_INTEGRATION)
                        rob.action=prefix["actions"][sec].copy();mujoco.mj_forward(model,rob.data)
                    current_time=rob.data.time
                    if tick==0:continue # first measured frame is 1s, matching fixed replay
                    if tick%round(1/rob.dt)==0:
                        if tick:gas.advance(10)
                        pos=rob.data.site_xpos[rob.sensor].copy();ideal=float(gas.sample([pos])[0])
                        point_value+=(1-np.exp(-1.))*(ideal-point_value)
                        pv=max(0.,point_value+rngp.normal(0,.05));ph=shape_matrix(pos[None],candidates,wind)[0]
                        H.append(ph/.05);y.append(pv/.05);channel_H["point"].append(ph);channel_y["point"].append(pv)
                        streak=streak+1 if pv>=.55 else 0
                        if streak>=2 and alarms["point"] is None:alarms["point"]=current_time
                        maxima=0.
                        scan_index=max(0,int(round(current_time))-1)
                        for j in range(8):
                            target=candidates[order[(scan_index*8+j)%len(points)]]
                            loc,weights=ray(pos,target,occupied)
                            if not len(loc):continue
                            value=max(0.,float(weights@gas.sample(loc))+rngb.normal(0,.3));maxima=max(maxima,value)
                            bh=weights@shape_matrix(loc,candidates,wind)
                            H.append(bh/.3);y.append(value/.3);channel_H["tdlas"].append(bh);channel_y["tdlas"].append(value)
                            if value>=5. and alarms["tdlas"] is None:alarms["tdlas"]=current_time
                        samples.append([current_time,*rob.data.qpos[:3],*pos,pv,maxima,stage,retests])
                        if not alarm and any(v is not None for v in alarms.values()):
                            alarm=True;events.append({"event":"alarm","t_s":current_time,"channels":dict(alarms)})
                            nextpath=choose_route(rob.data.qpos[:2])
                            if nextpath:
                                route=nextpath;stage="retest";stagnant=0;progress=math.inf
                                events.append({"event":"retest_route_selected","t_s":current_time,"target_xy":route[-1]})
                            else:status="no_retest_route";break
                    if not alarm:
                        pos=rob.data.qpos[:3];distance+=np.linalg.norm(pos[:2]-last);last=pos[:2].copy()
                        continue
                    if route and np.linalg.norm(rob.data.qpos[:2]-route[0])<task.get('goal_tolerance_m',.23):route.pop(0)
                    if not route and current_time>1.:
                        if stage=="patrol":status="patrol_complete";break
                        if stage=="retest":
                            retests+=1;events.append({"event":"retest_station_reached","t_s":current_time,"index":retests})
                            if retests>=3:status="retests_complete";break
                            nextpath=choose_route(rob.data.qpos[:2])
                            if nextpath:route=nextpath;progress=math.inf;stagnant=0
                            else:status="no_retest_route";break
                    upright=rob.tick(route[0] if route and current_time>1. else None)
                    pos=rob.data.qpos[:3];distance+=np.linalg.norm(pos[:2]-last);last=pos[:2].copy()
                    if pos[2]<rob.fall_height*.82 or upright<.3:status="fell";break
                    if rob.bad_contacts:status="body_collision";break
                    if current_time>20 and tick%round(5/rob.dt)==0 and route:
                        movement=float(np.linalg.norm(pos[:2]-last_progress_position))
                        stagnant=stagnant+1 if movement<.06 else 0
                        last_progress_position=pos[:2].copy()
                        if stagnant>=3:status="stalled";break
            finally:gas.close()
            estimates={}
            for sensor in("point","tdlas"):
                estimate=fit(np.asarray(channel_H[sensor]),np.asarray(channel_y[sensor]),candidates) if alarms[sensor] is not None else None
                err=float(np.linalg.norm(np.array(estimate[1])-source["true_surface_xyz_m"])) if estimate and source["point_id"] else None
                estimates[sensor]={"detected":alarms[sensor] is not None,"alarm_s":alarms[sensor],"estimated_id":points[estimate[0]]["id"] if estimate else None,
                                   "location_error_m":err,"correct_component":bool(estimate and points[estimate[0]]["id"]==source["point_id"])}
            row={"robot":robot,"scenario":source["scenario"],"source_id":source["point_id"],"wind":windname,"status":status,
                 "mode":"alarm-driven physical resurvey","trigger":"either installed sensor alarms","seed":17,"retests_reached":retests,
                 "sim_seconds":rob.data.time,"travel_m":distance,"events":events,"sensors":estimates,"wall_seconds":time.time()-wall,
                 "truth_used_by_planner":False,"autonomous_multifloor":False}
            row["physical_prefix_reused"]=True
            dest.write_text(json.dumps(row,indent=2))
            with dest.with_suffix(".csv").open("w",newline="") as f:
                w=csv.writer(f);w.writerow(["t_s","x_m","y_m","base_z_m","sensor_x_m","sensor_y_m","sensor_z_m","point_ppm","scan_max_ppm_m","phase","retests"]);w.writerows(samples)
            records.append(row);(OUT/f"closedloop-{robot}-summary.json").write_text(json.dumps(records,indent=2))
            print(json.dumps(row),flush=True)


if __name__=="__main__":main()
