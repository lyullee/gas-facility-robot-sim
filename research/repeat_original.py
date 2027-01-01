import argparse
import copy
import json
import shutil
from review_mobility import ROOT,OUT,prepare,trial


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--robot',required=True);args=parser.parse_args();robot=args.robot
    level='ground' if robot=='go2' else 'mid';task=json.loads((OUT/f'{robot}-improved-{level}-task.json').read_text());original,_=prepare()
    results=[json.loads((OUT/f'{robot}-matched_{level}-rep0.json').read_text())]
    for rep,dy in [(1,-.03),(2,.03)]:
        current=copy.deepcopy(task);current['start'][1]+=dy
        results.append(trial(robot,current,original,.25,label=f'rep{rep}'))
    (OUT/f'improved-{robot}-results.json').write_text(json.dumps(results,indent=2))
    prior=ROOT/'deployment-review-v2'
    for floor in ('ground','mid','upper'):
        if floor==level:continue
        for rep in range(3):
            stem=f'{robot}-matched_{floor}-rep{rep}'
            for ext in ('.json','.csv'):shutil.copy2(prior/(stem+ext),OUT/(stem+ext))
        if floor=='ground':
            frozen=json.loads((prior/'matched-ground-task.json').read_text());frozen['controller']='baseline';frozen['arm_tuck_rad']=None
            (OUT/f'{robot}-improved-ground-task.json').write_text(json.dumps(frozen,indent=2))
    print(json.dumps({'robot':robot,'new_validation_trials':3,'unaffected_floor_trials_reused':6,'completed':sum(r['status']=='completed' for r in results)}),flush=True)
