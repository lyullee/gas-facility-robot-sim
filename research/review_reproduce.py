"""Replay the frozen final routes; avoid changing the assessed task mid-review."""
import json
from review_mobility import OUT,prepare,trial

if __name__=="__main__":
    original,_=prepare()
    for robot in("go2","g1"):
        for floor in("ground","mid","upper"):
            if robot=="go2" and floor=="ground":
                task=json.loads((OUT/"go2-footaware_ground-task.json").read_text())
                trial(robot,task,original,.25,label="replanned")
            else:
                task=json.loads((OUT/f"{robot}-planned_{floor}-task.json").read_text())
                trial(robot,task,original,.30 if robot=="go2" else .25,label="planned")
