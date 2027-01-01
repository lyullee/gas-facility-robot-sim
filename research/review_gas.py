"""Paired GADEN sensor replay on actual separately initialised floor trajectories.

This is a sensing comparison, not proof of autonomous multi-floor operation.
All 977 source candidates are visible to the estimator; only the simulator is
given the selected true source. Point/laser inverse models are steady Gaussian
heuristics and intentionally differ from obstacle-aware forward transport.
"""
import csv
import json
import math
import os
import time
import numpy as np
from review_mobility import ROOT,OUT,LOW,STEP,prepare
from review_wind import ReviewGas,potential_wind

WINDS={"metec-se":[.7396,-.3259],"metec-nw":[-.8675,1.0693]}


def cell_free(points,occupied):
    ids=np.floor((np.asarray(points)-LOW)/STEP).astype(int)
    valid=np.all((ids>=0)&(ids<occupied.shape),axis=1)
    free=np.zeros(len(ids),bool);free[valid]=~occupied[tuple(ids[valid].T)]
    return free


def effective_source(p,occupied):
    true=np.array(p["position_zup_m"]);n=np.array(p["outward_normal_zup"])
    for dist in np.arange(.04,1.01,.04):
        q=true+n*dist
        if cell_free([q],occupied)[0]:return q,float(dist)
    # Do not silently carve an opening through the equipment.
    candidates=true+np.array(np.meshgrid(*[np.arange(-1.,1.01,.2)]*3)).reshape(3,-1).T
    valid=candidates[cell_free(candidates,occupied)]
    if not len(valid):raise ValueError("No fluid cell near source "+p["id"])
    q=valid[np.argmin(np.linalg.norm(valid-true,axis=1))]
    return q,float(np.linalg.norm(q-true))


def select_sources(points,occupied):
    frozen=OUT/"selected-sources-v1-frozen.json"
    if frozen.exists():
        result=json.loads(frozen.read_text());byid={p["id"]:p for p in points}
        for row in result:
            q,shift=effective_source(byid[row["point_id"]],occupied)
            row["previous_effective_release_xyz_m"]=row["effective_release_xyz_m"]
            row["effective_release_xyz_m"]=q.tolist();row["source_offset_m"]=shift
            row["source_selection"]="Frozen v1 point ID; no reselection based on v2 detector performance"
        (OUT/"selected-sources.json").write_text(json.dumps(result,indent=2));return result
    specs=[("flange_ground_front","flange_gasket",[6.,5.5,.8]),
           ("flange_ground_rear","flange_gasket",[-7.,-7.,1.5]),
           ("flange_mid_rear","flange_gasket",[-6.,-7.,7.5]),
           ("flange_high_rack","flange_gasket",[5.,4.3,9.5]),
           ("valve_ground","valve_packing",[1.,5.4,1.8]),
           ("valve_mid","valve_packing",[-3.,3.8,6.7]),
           ("pump_seal","pump_seal",[5.,7.,.7]),
           ("compressor_seal","compressor_seal",[8.7,-6.3,.7]),
           ("instrument_mid","instrument_connection",[0.,3.,7.]),
           ("drum_manway","manway_gasket",[2.5,8.,1.2]),
           ("drain_ground","drain_cap",[-9.4,2.8,.6]),
           ("vent_high","vent_cap",[-9.,3.,9.])]
    result=[];chosen=set()
    for name,kind,target in specs:
        options=sorted([p for p in points if p["type"]==kind and p["id"] not in chosen],
                       key=lambda p:np.linalg.norm(np.array(p["position_zup_m"])-target))
        for p in options:
            q,shift=effective_source(p,occupied)
            if shift<=.240001:break
        else:raise ValueError("No unobstructed surface candidate for "+name)
        chosen.add(p["id"])
        result.append({"scenario":name,"point_id":p["id"],"type":kind,"component":p["host_component"],
            "true_surface_xyz_m":p["position_zup_m"],"effective_release_xyz_m":q.tolist(),"source_offset_m":shift,
            "methane_g_h":30.,"fluid_service":"methane assigned for this hypothetical scenario only"})
    (OUT/"selected-sources.json").write_text(json.dumps(result,indent=2));return result


def ray(sender,target,occupied):
    delta=target-sender;length=np.linalg.norm(delta)
    if length<.4:return np.empty((0,3)),np.empty(0)
    length=min(length+.4,30.);unit=delta/np.linalg.norm(delta)
    ds=min(.10,STEP/2);distance=np.arange(ds/2,length,ds);xyz=sender+distance[:,None]*unit
    free=cell_free(xyz,occupied);hits=np.flatnonzero(~free)
    if not len(hits):return np.empty((0,3)),np.empty(0) # no modelled reflector
    stop=int(hits[0])
    if stop<4:return np.empty((0,3)),np.empty(0)
    return xyz[:stop],np.full(stop,ds)


def traces(points,occupied,counterfactual=False):
    result=[];targets=np.array([p["position_zup_m"] for p in points])
    order=np.random.default_rng(571).permutation(len(points));targets=targets[order]
    for robot in(("height_0.70","height_1.20") if counterfactual else("go2","g1")):
        for level in(("ground",) if counterfactual else tuple(os.environ.get('ROBOT_REVIEW_LEVELS','ground,mid,upper').split(','))):
            stem=f"{robot}-matched_{level}-rep0"
            if counterfactual:stem="g1-matched_ground-rep0"
            a=np.genfromtxt(OUT/(stem+".csv"),delimiter=",",names=True)
            meta=json.loads((OUT/(stem+".json")).read_text())
            times=np.arange(1.,float(a["t_s"][-1])+.001,1.)
            xyz=np.column_stack([np.interp(times,a["t_s"],a[k]) for k in("sensor_x_m","sensor_y_m","sensor_z_m")])
            if counterfactual:xyz[:,2]=float(robot.split("_")[1])
            beams=[];beam_time=[];owner=[];counts=[]
            for i,(t,p) in enumerate(zip(times,xyz)):
                for j in range(8):
                    target=targets[(i*8+j)%len(targets)]
                    samples,weights=ray(p,target,occupied)
                    if not len(samples):continue
                    beams.append((samples,weights));beam_time.append(t);owner.append(i);counts.append(len(samples))
            result.append({"id":robot+"-"+level,"robot":robot,"level":level,"times":times,"xyz":xyz,
                "beams":beams,"beam_time":np.array(beam_time),"beam_owner":np.array(owner,int),"counts":counts,
                "mobility":meta,"ray_points":np.vstack([b[0] for b in beams]) if beams else np.empty((0,3))})
    return result


def shape_matrix(locations,candidates,wind):
    wx,wy=np.array(wind)/np.linalg.norm(wind);result=np.empty((len(locations),len(candidates)),np.float32)
    for start in range(0,len(candidates),24):
        delta=locations[:,None,:]-candidates[None,start:start+24,:]
        down=delta[:,:,0]*wx+delta[:,:,1]*wy;cross=-delta[:,:,0]*wy+delta[:,:,1]*wx
        width=.24+.13*np.maximum(down,0);height=.27+.07*np.maximum(down,0)
        result[:,start:start+24]=np.where(down>0,np.exp(-.5*((cross/width)**2+(delta[:,:,2]/height)**2))/(width*height),0.)
    return result


def designs(trace,candidates,wind):
    point=shape_matrix(trace["xyz"],candidates,wind)
    beam=[]
    # A beam is integrated before building the candidate prediction matrix.
    for start in range(0,len(trace["beams"]),20):
        batch=trace["beams"][start:start+20];loc=np.vstack([b[0] for b in batch]);H=shape_matrix(loc,candidates,wind)
        at=0
        for locs,weights in batch:
            beam.append(weights@H[at:at+len(locs)]);at+=len(locs)
    return point,np.array(beam,dtype=np.float32)


def fit(H,values,candidates):
    if len(values)<3 or not np.any(values>0):return None
    dots=H.T@values;norms=np.sum(H*H,axis=0)+1e-12
    improvement=np.maximum(dots,0)**2/norms
    index=int(np.argmax(improvement))
    if improvement[index]<1e-12:return None
    return index,candidates[index].tolist(),float(np.sqrt(max(0,np.sum(values**2)-improvement[index])/len(values)))


def main():
    global OUT
    import sys
    counterfactual="--counterfactual" in sys.argv
    wall=time.time();_,occupied=prepare();points=json.loads((ROOT/"leak-candidates.json").read_text())["points"]
    sources=select_sources(points,occupied);ts=traces(points,occupied,counterfactual);basis=potential_wind(occupied)
    if counterfactual:
        OUT=OUT/"counterfactual-height";OUT.mkdir(exist_ok=True)
    candidates=np.array([p["position_zup_m"] for p in points]);results=[]
    config={"source_count":12,"source_rate_g_h":30.,"winds":WINDS,"prewarm_s":60.,"gas_dt_s":.1,
            "point_response_tau_s":1.,"point_noise_std_ppm":.05,"point_threshold_ppm":.55,
            "tdlas_range_m":30.,"tdlas_threshold_ppm_m":5.,"tdlas_noise_std_ppm_m":.3,
            "ray_step_m":min(.1,STEP/2),"rays_per_scan_frame":8,"scan_frame_s":1.,"random_seeds":[17,43,89],
            "estimator":"single-source steady Gaussian template fit over all 977 catalogue points, unknown nonnegative amplitude",
            "tdlas_assumptions":"First opaque voxel is an ideal diffuse reflector; no reflectivity, power budget or vibration model.",
            "sensor_assumptions":"Noise and point response time are declared test assumptions, not calibrated device specifications.",
            "replay_scope":"Each floor trajectory is physically simulated but separately initialized. No autonomous stair transfer is credited.",
            "noise_repeats":"Three sensor-noise realizations on one deterministic GADEN field; not independent wind/turbulence trials."}
    if counterfactual:
        config["replay_scope"]="Counterfactual sensors at 0.70m and 1.20m on the SAME G1 ground sensor XY trajectory; not physical Go2 traversal or payload validation."
    (OUT/"gas-config.json").write_text(json.dumps(config,indent=2))
    traces_meta=[]
    for trace in ts:
        traces_meta.append({"id":trace["id"],"trajectory":trace["mobility"]["trajectory_csv"],
                           "seconds":len(trace["times"]),"valid_rays":len(trace["beams"]),"mobility_status":trace["mobility"]["status"]})
    (OUT/"sensor-replay-traces.json").write_text(json.dumps(traces_meta,indent=2))
    for windname,wind in WINDS.items():
        matrices={trace["id"]:designs(trace,candidates,wind) for trace in ts}
        field=basis["wx"]*wind[0]+basis["wy"]*wind[1]
        for scenario_index,source in enumerate([*sources,{"scenario":"none","point_id":None,"effective_release_xyz_m":[0,0,1.],"true_surface_xyz_m":[0,0,1.],"methane_g_h":0}]):
            start=time.time();rawfile=OUT/f"gas-{source['scenario']}-{windname}.npz"
            raw={}
            if rawfile.exists():raw=dict(np.load(rawfile))
            else:
                gas=ReviewGas(source["effective_release_xyz_m"],source["methane_g_h"],occupied,field)
                gas.advance(600)
                for trace in ts:
                    raw[trace["id"]+"_point"]=np.zeros(len(trace["times"]))
                    raw[trace["id"]+"_beam"]=np.zeros(len(trace["beams"]))
                try:
                    maxsec=max(len(t["times"]) for t in ts)
                    for second in range(maxsec):
                        gas.advance(10)
                        for trace in ts:
                            if second>=len(trace["times"]):continue
                            ident=trace["id"]
                            raw[ident+"_point"][second]=gas.sample([trace["xyz"][second]])[0]
                            rayids=np.flatnonzero(trace["beam_owner"]==second)
                            if len(rayids):
                                locs=np.vstack([trace["beams"][k][0] for k in rayids]);vals=gas.sample(locs);offset=0
                                for k in rayids:
                                    loc,weights=trace["beams"][k];raw[ident+"_beam"][k]=weights@vals[offset:offset+len(loc)];offset+=len(loc)
                finally:gas.close()
                np.savez_compressed(rawfile,**raw)
            for trace in ts:
                ident=trace["id"];Hp,Hb=matrices[ident]
                for seed in config["random_seeds"]:
                    rng=np.random.default_rng(seed);ideal=raw[ident+"_point"]
                    filtered=np.zeros_like(ideal);value=0.
                    for i,v in enumerate(ideal):value+=(1-np.exp(-1.))*(v-value);filtered[i]=value
                    observed={"point":np.maximum(0,filtered+rng.normal(0,.05,len(ideal))),
                              "tdlas":np.maximum(0,raw[ident+"_beam"]+rng.normal(0,.3,len(raw[ident+"_beam"])))}
                    for sensor,H,times,threshold in[("point",Hp,trace["times"],.55),("tdlas",Hb,trace["beam_time"],5.)]:
                        values=observed[sensor]
                        above=values>=threshold
                        if sensor=="point":above=np.r_[False,above[1:]&above[:-1]]
                        hits=np.flatnonzero(above);detected=bool(len(hits));estimate=fit(H,values,candidates) if detected else None
                        estimated=estimate[1] if estimate else None
                        err=float(np.linalg.norm(np.array(estimated)-source["true_surface_xyz_m"])) if estimated and source["point_id"] else None
                        row={"robot":trace["robot"],"floor":trace["level"],"scenario":source["scenario"],"source_id":source["point_id"],
                            "wind":windname,"sensor":sensor,"seed":seed,"detected":detected,"first_alarm_s":float(times[hits[0]]) if detected else None,
                            "max_reading":float(np.max(values)) if len(values) else 0.,"estimated_id":points[estimate[0]]["id"] if estimate else None,
                            "estimated_xyz_m":estimated,"location_error_m":err,"correct_component":bool(estimate and source["point_id"]==points[estimate[0]]["id"]),
                            "mobility_status":trace["mobility"]["status"],"observed_seconds":len(trace["times"]),
                            "valid_measurements":len(values),"source_offset_m":source.get("source_offset_m",0.),"autonomous_multifloor":False}
                        results.append(row)
            (OUT/"gas-results.json").write_text(json.dumps(results,indent=2))
            print(json.dumps({"gas_case":source["scenario"],"wind":windname,"wall_seconds":time.time()-start,
                "rows":len(results),"case_detections":sum(x["detected"] for x in results[-36:])}),flush=True)
    fields=list(results[0])
    with(OUT/"gas-results.csv").open("w",newline="") as f:
        w=csv.DictWriter(f,fieldnames=fields);w.writeheader();w.writerows(results)
    (OUT/"gas-runtime.json").write_text(json.dumps({"wall_seconds":time.time()-wall,"forward_cases":26,"sensor_comparisons":len(results)},indent=2))


if __name__=="__main__":main()
