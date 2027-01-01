"""Generate auditable summaries and scientific plots from completed trials."""
from collections import defaultdict
import csv
import hashlib
import json
from pathlib import Path
import subprocess
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from review_mobility import ROOT,OUT


def load(name):return json.loads((OUT/name).read_text())


def main():
    results=load("gas-results.json");sources=load("selected-sources.json");summary={"gas":[],"mobility":[],"case_counts":{}}
    for robot in("go2","g1"):
        for floor in("ground","mid","upper"):
            stem=f"{robot}-matched_{floor}-rep0"
            m=load(stem+".json");m["floor"]=floor
            # Completing a clipped connected component is not a full-bay patrol.
            m["full_bay_target_reached"]=(m["status"]=="completed" and m["end_xyz_m"][0]>9.)
            if m["status"]=="completed" and not m["full_bay_target_reached"]:m["assessment_status"]="partial_component_only"
            else:m["assessment_status"]=m["status"]
            summary["mobility"].append(m)
            for sensor in("point","tdlas"):
                rows=[r for r in results if r["robot"]==robot and r["floor"]==floor and r["sensor"]==sensor and r["source_id"]]
                grouped=defaultdict(list)
                for row in rows:grouped[(row["scenario"],row["wind"])].append(row)
                # A source/wind condition is detected when >=2/3 noise seeds alarm.
                detected=[];errors=[];alarms=[];within=0;correct=0
                for case,vals in grouped.items():
                    hit=[r for r in vals if r["detected"]]
                    if len(hit)>=2:
                        detected.append(case)
                        es=[r["location_error_m"] for r in hit if r["location_error_m"] is not None]
                        if es:
                            err=float(np.median(es));errors.append(err);within+=err<=1.
                        alarms.append(float(np.median([r["first_alarm_s"] for r in hit])))
                        correct+=sum(r["correct_component"] for r in hit)>=2
                controls=[r for r in results if r["robot"]==robot and r["floor"]==floor and r["sensor"]==sensor and not r["source_id"]]
                summary["gas"].append({"robot":robot,"floor":floor,"sensor":sensor,"source_wind_conditions":len(grouped),
                    "detected_conditions":len(detected),"noise_runs_detected":sum(r["detected"] for r in rows),"noise_runs":len(rows),
                    "missed_conditions":len(grouped)-len(detected),"mean_error_m_detected_only":float(np.mean(errors)) if errors else None,
                    "median_error_m_detected_only":float(np.median(errors)) if errors else None,"errors_detected_m":errors,
                    "within_1m_conditions_all_denominator":int(within),"correct_component_conditions":int(correct),
                    "median_alarm_s_detected_only":float(np.median(alarms)) if alarms else None,
                    "false_alarms_noise_runs":sum(r["detected"] for r in controls),"no_leak_noise_runs":len(controls)})
    training=load("training-summary.json")
    summary["training"]={robot:{"training_episodes":24,"heldout_episodes":len(v["validation"]),
        "heldout_completed":sum(t["status"]=="completed" for t in v["validation"]),
        "heldout_statuses":[t["status"] for t in v["validation"]],"base_network_retrained":False,
        "learned_controller":"5-parameter residual controller, CEM policy search"} for robot,v in training.items()}
    summary['matched_repetitions']={robot:load(f'matched-{robot}-results.json') for robot in ('go2','g1')}
    summary['facility_interference']=load('facility-interference-audit.json')
    summary['collision_coverage']=load('collision-coverage.json')
    summary["case_counts"]={"physical_floor_patrols_final":18,"baseline_stair_tasks":4,
        "residual_training_episodes":48,"heldout_stair_episodes":6,"source_wind_forward_cases":24,
        "no_leak_forward_cases":2,"sensor_rows":len(results),"sensor_noise_seeds":3}
    (OUT/"summary.json").write_text(json.dumps(summary,indent=2))
    with(OUT/"gas-summary.csv").open("w",newline="") as f:
        w=csv.DictWriter(f,fieldnames=list(summary["gas"][0]));w.writeheader();w.writerows(summary["gas"])
    # Figure 1: physical routes, with all sources on each plan view.
    fig,axes=plt.subplots(1,3,figsize=(15,5))
    for ax,floor in zip(axes,("ground","mid","upper")):
        for robot,color in(("go2","#227a9d"),("g1","#bd613d")):
            m=next(m for m in summary["mobility"] if m["robot"]==robot and m["floor"]==floor)
            a=np.genfromtxt(OUT/m["trajectory_csv"],delimiter=",",names=True)
            ax.plot(a["x_m"],a["y_m"],color=color,label=f"{robot.upper()} / {m['assessment_status']}")
            ax.scatter(a["x_m"][0],a["y_m"][0],marker="o",color=color,s=30)
            ax.scatter(a["x_m"][-1],a["y_m"][-1],marker="x",color=color,s=40)
        for i,s in enumerate(sources,1):
            x,y,z=s["true_surface_xyz_m"];ax.scatter(x,y,c="#555555",s=12);ax.text(x+.15,y+.1,str(i),fontsize=8)
        ax.set(xlim=(-14,14),ylim=(-10,11),title=floor.capitalize(),xlabel="x (m)",ylabel="y (m)",aspect="equal")
        ax.grid(alpha=.2);ax.legend(fontsize=7,loc="lower left")
    fig.suptitle("Physically simulated floor routes; floors separately initialized",fontsize=13)
    fig.tight_layout();fig.savefig(OUT/"mobility-routes.png",dpi=170);plt.close(fig)
    # Figure 2: baseline stair height traces, plus held-out learned controllers.
    fig,axes=plt.subplots(1,2,figsize=(12,4.4))
    for ax,robot in zip(axes,("go2","g1")):
        for label,title in(("baseline","Flat policy"),("trained-heldout-1","Learned residual / held out")):
            a=np.genfromtxt(OUT/f"{robot}-stair_second_stage-{label}.csv",delimiter=",",names=True)
            ax.plot(a["t_s"],a["base_z_m"]-6.1,label=title)
        ax.axhline(2.275+(.38 if robot=="go2" else .79),ls="--",color="#999999",label="Upper landing + standing height")
        ax.set(title=robot.upper(),xlabel="time (s)",ylabel="base height above 6.1 m floor (m)")
        ax.legend(fontsize=8);ax.grid(alpha=.2)
    fig.suptitle("Stair ascent was not completed by either controller")
    fig.tight_layout();fig.savefig(OUT/"stairs-results.png",dpi=170);plt.close(fig)
    # Figure 3: selected source/wind detections in ground deployment only.
    matrix=np.zeros((len(sources),8));labels=[]
    for j,(robot,sensor,wind) in enumerate((r,s,w) for r in("go2","g1") for s in("point","tdlas") for w in("metec-se","metec-nw")):
        labels.append(robot.upper()+"\n"+sensor+"\n"+wind[-2:].upper())
        for i,source in enumerate(sources):
            rows=[r for r in results if r["robot"]==robot and r["sensor"]==sensor and r["wind"]==wind and r["scenario"]==source["scenario"] and r["floor"]=="ground"]
            matrix[i,j]=sum(r["detected"] for r in rows)/3
    fig,ax=plt.subplots(figsize=(11,6.4));im=ax.imshow(matrix,cmap="YlGnBu",vmin=0,vmax=1,aspect="auto")
    ax.set_yticks(range(12),[f"{i+1:02d}  {s['scenario']}" for i,s in enumerate(sources)])
    ax.set_xticks(range(8),labels);ax.tick_params(labelsize=9)
    for i in range(12):
        for j in range(8):ax.text(j,i,f"{int(round(matrix[i,j]*3))}/3",ha="center",va="center",fontsize=9,color="white" if matrix[i,j]>.6 else"#333333")
    ax.set_title("Ground-route detection / three sensor-noise realizations\nIdentical waypoint commands; mobility failures shorten the executed route.")
    fig.colorbar(im,ax=ax,label="fraction of noise realizations detecting")
    fig.tight_layout();fig.savefig(OUT/"gas-detection-matrix.png",dpi=170);plt.close(fig)
    # Figure 4: detection vs unconditional 1 m localization success.
    ground=[g for g in summary["gas"] if g["floor"]=="ground"]
    fig,ax=plt.subplots(figsize=(9,4.2));x=np.arange(4)
    ax.bar(x-.18,[g["detected_conditions"] for g in ground],.35,label="Detected / 24")
    ax.bar(x+.18,[g["within_1m_conditions_all_denominator"] for g in ground],.35,label="Localized within 1 m / 24")
    ax.set_xticks(x,[g["robot"].upper()+" "+g["sensor"] for g in ground]);ax.set(ylim=(0,24),ylabel="source/wind conditions",title="Missed cases remain in the denominator")
    ax.legend();ax.grid(axis="y",alpha=.2);fig.tight_layout();fig.savefig(OUT/"gas-summary.png",dpi=170);plt.close(fig)
    # Run manifest pins inputs and active policies without copying large assets.
    manifest={"inputs":{},"runtime":{},"note":"No raw model or learned policy was deleted. Original source scan geometry is a surface-voxel collision approximation."}
    paths=[ROOT/"heavy-plant-geometry.xml",ROOT/"plant-leak-candidates.glb",ROOT/"leak-candidates.json",
           *Path(__file__).parent.glob('*.py'),OUT/'full-authored-geometry.xml',OUT/'extra-hulls.json',OUT/'occupancy-v3.npz',
           OUT/"review_gaden_bridge.cpp",Path("/opt/policy/policy.onnx"),Path("/opt/policy/policy.onnx.data"),Path("/opt/policy-g1/policy.onnx")]
    for p in paths:
        if p.exists():manifest["inputs"][str(p)]={"sha256":hashlib.sha256(p.read_bytes()).hexdigest(),"bytes":p.stat().st_size}
    from review_mobility import ROBOT_FILES
    paths.extend([Path('/app/mission.py')])
    for robot,definition in ROBOT_FILES.items():
        files,model_file,meshdir,policy,*_=definition
        paths.extend(files.rglob('*.xml'));paths.extend((policy/'deploy.yaml',))
    for p in paths:
        if p.exists() and str(p) not in manifest['inputs']:
            manifest['inputs'][str(p)]={'sha256':hashlib.sha256(p.read_bytes()).hexdigest(),'bytes':p.stat().st_size}
    import mujoco,onnxruntime,scipy
    manifest["runtime"]={"mujoco":mujoco.__version__,"onnxruntime":onnxruntime.__version__,"scipy":scipy.__version__}
    (OUT/"run-manifest.json").write_text(json.dumps(manifest,indent=2))
    print(json.dumps({"summary":summary["case_counts"],"ground":ground,"training":summary["training"]}),flush=True)


if __name__=="__main__":main()
