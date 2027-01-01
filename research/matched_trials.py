"""Paired physical robot trials on exactly the same XYZ waypoints and speed."""
import argparse
import copy
import json
from review_mobility import OUT,ROOT,prepare,trial


def tasks():
    origin=ROOT/'deployment-review'
    definitions=[]
    for level,file in [('ground','g1-planned_ground-task.json'),('mid','go2-planned_mid-task.json'),('upper','go2-planned_upper-task.json')]:
        task=json.loads((origin/file).read_text());task['name']='matched_'+level
        task['common_speed_m_s']=.25;task['source_task_file']=file;task['seconds']=210
        (OUT/f'matched-{level}-task.json').write_text(json.dumps(task,indent=2));definitions.append(task)
    return definitions


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--robot',required=True);parser.add_argument('--repeats',type=int,default=3);args=parser.parse_args()
    original,_=prepare();result=[]
    for t in tasks():
        for repeat,dy in enumerate((0.,-.03,.03)[:args.repeats]):
            task=copy.deepcopy(t);task['start'][1]+=dy
            result.append(trial(args.robot,task,original,.25,label=f'rep{repeat}'))
            (OUT/f'matched-{args.robot}-results.json').write_text(json.dumps(result,indent=2))
