"""Frozen-policy transfer tests on one synthetic facility and variant."""
import argparse
import copy
import json
import math
import numpy as np
from review_mobility import ROOT,OUT,prepare,trial
from review_planning import free_grid
from improve_routes import improved_free,route


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--variant',choices=['baseline','improved'],required=True);args=parser.parse_args()
    original,occupied=prepare();records=[]
    for robot in ('go2','g1'):
        free=improved_free(robot,0.,occupied) if args.variant=='improved' else free_grid(robot,0.,occupied)
        meta=json.loads((ROOT/'facility-definition.json').read_text())
        mission=meta.get('mission',{'start':[-9.5,-6.,0.],'targets':[[-9.,-2.,0.],[9.,-2.,0.],[9.,6.5,0.],[-9.,6.5,0.]],'seconds':240})
        start=mission['start'];targets=mission['targets'];goals=[];previous=start
        for target in targets:
            points=route(free,previous,target)
            if points is None:raise RuntimeError(f'Unreachable full facility target: {robot}, {args.variant}, {target}')
            # Route planner must not silently clip to a short component.
            if np.linalg.norm(np.array(points[-1][:2])-target[:2])>.5:
                raise RuntimeError(f'Target is occupied, nearest goal shift exceeds 0.5m: {robot}, {target}, {points[-1]}')
            goals.extend(points);previous=points[-1]
        task={'name':'matched_ground','start':start,'goals':goals,'yaw':0.,'seconds':mission['seconds'],
              'controller':args.variant,'goal_tolerance_m':.18 if args.variant=='improved' else .23,
              'arm_tuck_rad':None,
              'mission_region_targets':targets,'common_speed_m_s':.25,
              'planner':'foot/full-height projected solids A*' if args.variant=='improved' else 'v2 body-slice A*',
              'source_truth_used_by_planner':False}
        (OUT/f'{robot}-improved-ground-task.json').write_text(json.dumps(task,indent=2))
        for rep,dy in enumerate((0.,-.03,.03)):
            variant=copy.deepcopy(task);variant['start'][1]+=dy
            records.append(trial(robot,variant,original,.25,label=f'rep{rep}'))
            (OUT/'facility-mobility.json').write_text(json.dumps(records,indent=2))
    print(json.dumps({'facility':ROOT.name,'variant':args.variant,'trials':len(records),'completed':sum(x['status']=='completed' for x in records)}),flush=True)


if __name__=='__main__':main()
