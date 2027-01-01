"""Matched fixed/adaptive and same-path sensor-height analyses."""
import csv
import json
from collections import Counter,defaultdict
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from review_mobility import OUT


def stats(rows):
    detected=[r for r in rows if r["detected"]];errors=[r["location_error_m"] for r in detected if r["location_error_m"] is not None]
    return {"conditions":len(rows),"detected":len(detected),"missed":len(rows)-len(detected),
            "mean_error_detected_m":float(np.mean(errors)) if errors else None,
            "median_error_detected_m":float(np.median(errors)) if errors else None,
            "within_1m_all_conditions":sum(e<=1 for e in errors),
            "correct_component":sum(r["correct_component"] for r in detected)}


def main():
    adaptive=[]
    for robot in("go2","g1"):
        group=json.loads((OUT/f"closedloop-{robot}-summary.json").read_text())
        assert len(group)==26,(robot,len(group))
        adaptive.extend(group)
    fixed=json.loads((OUT/"gas-results.json").read_text())
    common=json.loads((OUT/"counterfactual-height/gas-results.json").read_text())
    result={"physical_closedloop_cases":52,"closedloop_seed":17,
            "closedloop_configuration":"Point + TDLAS carried together; either alarm triggers route adaptation. Sensor channels are shadow-evaluated on the same resulting route.",
            "common_height_scope":"Same G1 ground XY trajectory at fixed 0.70m / 1.20m sensor height; no claim of physical Go2 travel on this path.",
            "strategy":[],"height_control":[],"closedloop_outcomes":{}}
    matched=[]
    for robot in("go2","g1"):
        a=[r for r in adaptive if r["robot"]==robot and r["source_id"]]
        result["closedloop_outcomes"][robot]={"statuses":dict(Counter(r["status"] for r in a)),
            "alarm_conditions":sum(bool(r["events"]) for r in a),"three_retests_completed":sum(r["retests_reached"]==3 for r in a),
            "retest_stations_total":sum(r["retests_reached"] for r in a),
            "median_retest_case_duration_s":float(np.median([r["sim_seconds"] for r in a if r["events"]])) if any(r["events"] for r in a) else None}
        for sensor in("point","tdlas"):
            for mode in("fixed","adaptive"):
                if mode=="fixed":
                    rows=[r for r in fixed if r["robot"]==robot and r["floor"]=="ground" and r["seed"]==17 and r["sensor"]==sensor and r["source_id"]]
                else:
                    rows=[{"scenario":r["scenario"],"wind":r["wind"],**r["sensors"][sensor]} for r in a]
                item={"robot":robot,"sensor":sensor,"mode":mode,**stats(rows)};result["strategy"].append(item)
                for row in rows:matched.append({"robot":robot,"sensor":sensor,"mode":mode,**{k:row.get(k) for k in("scenario","wind","detected","location_error_m","correct_component")}})
    for height in("height_0.70","height_1.20"):
        for sensor in("point","tdlas"):
            # Same source/wind scenario, majority over the three noise repeats.
            groups=defaultdict(list)
            for row in common:
                if row["robot"]==height and row["sensor"]==sensor and row["source_id"]:groups[(row["scenario"],row["wind"])].append(row)
            reduced=[]
            for case,vals in groups.items():
                hit=[r for r in vals if r["detected"]]
                reduced.append({"detected":len(hit)>=2,"location_error_m":float(np.median([r["location_error_m"] for r in hit])) if len(hit)>=2 else None,
                                "correct_component":sum(r["correct_component"] for r in hit)>=2})
            result["height_control"].append({"height_m":float(height.split("_")[1]),"sensor":sensor,**stats(reduced)})
    result["adaptive_false_alarm_channels"]=sum(v["detected"] for r in adaptive if not r["source_id"] for v in r["sensors"].values())
    result["adaptive_no_leak_channel_conditions"]=8
    (OUT/"supplement-summary.json").write_text(json.dumps(result,indent=2))
    with(OUT/"fixed-vs-adaptive.csv").open("w",newline="") as f:
        w=csv.DictWriter(f,fieldnames=list(matched[0]));w.writeheader();w.writerows(matched)
    fig,axes=plt.subplots(1,2,figsize=(12,4.3))
    for ax,metric,title in zip(axes,("detected","within_1m_all_conditions"),("Detected / 24","Localized within 1m / 24")):
        labels=[];v=[[],[]]
        for robot in("go2","g1"):
            for sensor in("point","tdlas"):
                labels.append(robot.upper()+"\n"+sensor)
                for j,mode in enumerate(("fixed","adaptive")):
                    v[j].append(next(x[metric] for x in result["strategy"] if x["robot"]==robot and x["sensor"]==sensor and x["mode"]==mode))
        x=np.arange(4);ax.bar(x-.18,v[0],.35,label="Fixed route");ax.bar(x+.18,v[1],.35,label="Alarm-driven resurvey")
        ax.set_xticks(x,labels);ax.set(ylim=(0,24),title=title);ax.grid(axis="y",alpha=.2);ax.legend(fontsize=8)
    fig.suptitle("Joint point + TDLAS configuration / seed 17 / actual physical resurvey")
    fig.tight_layout();fig.savefig(OUT/"fixed-vs-adaptive.png",dpi=170);plt.close(fig)
    print(json.dumps(result),flush=True)


if __name__=="__main__":main()
