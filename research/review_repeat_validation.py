"""Repeat final stair validation with the corrected motion-progress detector."""
import json
from review_mobility import OUT,TASKS,prepare,trial

if __name__=="__main__":
    original,_=prepare();summary=json.loads((OUT/"training-summary.json").read_text())
    for robot in("go2","g1"):
        theta=json.loads((OUT/f"{robot}-trained-residual.json").read_text())["parameters"]
        for task in TASKS[3:]:trial(robot,task,original,.3 if robot=="go2" else .25)
        records=[]
        for i,dx in enumerate((-.03,0.,.03)):
            task=dict(TASKS[4]);task["start"]=list(task["start"]);task["start"][0]+=dx
            records.append(trial(robot,task,original,theta[0],label=f"trained-heldout-{i}",residual=theta[1:]))
        summary[robot]["validation"]=records
        summary[robot]["progress_detector"]="net XY motion across five-second windows; waypoint changes do not cause a stall"
        (OUT/"training-summary.json").write_text(json.dumps(summary,indent=2))
