"""Re-execute one frozen physical trial into a separate review directory."""
import argparse
import json
import os
from pathlib import Path
import shutil

if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--facility',required=True);parser.add_argument('--variant',choices=['baseline','improved'],required=True)
    parser.add_argument('--robot',choices=['go2','g1'],required=True);parser.add_argument('--floor',default='ground');parser.add_argument('--repeat',type=int,choices=[0,1,2],default=0);parser.add_argument('--output',required=True);args=parser.parse_args()
    defs=json.loads(Path('/data/rotterdam/gas-facilities-v3/datasets.json').read_text());ds=defs[args.facility];source=Path(ds[args.variant]);target=Path(args.output)/args.facility/args.variant
    if source.resolve()==target.resolve() or source.resolve() in target.resolve().parents:raise ValueError('Use a separate reproduction directory')
    taskpath=source/f'{args.robot}-improved-{args.floor}-task.json'
    if not taskpath.exists():taskpath=Path(ds['baseline'])/f'matched-{args.floor}-task.json'
    task=json.loads(taskpath.read_text());task['start'][1]+=(0.,-.03,.03)[args.repeat]
    target.mkdir(parents=True,exist_ok=True)
    for file in ('full-authored-geometry.xml','collision-coverage.json','extra-hulls.json','occupancy-v3.npz'):shutil.copy2(source/file,target/file)
    os.environ['ROBOT_REVIEW_ROOT']=ds['root'];os.environ['ROBOT_REVIEW_OUT']=str(target)
    from review_mobility import prepare,trial
    original,_=prepare();trial(args.robot,task,original,.25,label=f'replay-rep{args.repeat}')
