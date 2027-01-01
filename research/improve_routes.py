import argparse
import copy
import json
import math
import xml.etree.ElementTree as ET
import numpy as np
from scipy import ndimage
from review_mobility import ROOT,OUT,LOW,STEP,prepare,trial
from review_planning import free_grid,astar


def improved_free(robot,level,occupied,radius=None):
    # Project true authored obstacle heights so that a deck top at 6.10 m is
    # not inflated to a floor-wide 0.20 m obstacle. No physics is changed.
    from full_geometry import GEOMETRY
    from review_mobility import geom_bounds
    original,_=prepare();height=.80 if robot=='go2' else 1.40
    lo=int(np.floor((level+.04-LOW[2])/STEP));hi=int(np.ceil((level+height-LOW[2])/STEP))
    blocked=original[:,:,lo:hi].any(axis=2).copy()
    full=ET.parse(GEOMETRY);hulls={e.get('name'):np.fromstring(e.get('vertex'),sep=' ').reshape(-1,3) for e in full.findall('.//asset/mesh')}
    for e in full.getroot().find('worldbody'):
        if e.get('type')=='mesh':v=hulls[e.get('mesh')];a,b=v.min(axis=0),v.max(axis=0)
        else:a,b=geom_bounds(e)
        if b[2]<=level+.04 or a[2]>=level+height:continue
        ia=np.maximum(0,np.floor((a[:2]-LOW[:2])/STEP).astype(int));ib=np.minimum(blocked.shape,np.ceil((b[:2]-LOW[:2])/STEP).astype(int))
        if np.any(ib<=ia):continue
        ids=np.array(np.meshgrid(*[np.arange(u,v) for u,v in zip(ia,ib)],indexing='ij')).reshape(2,-1).T
        valid=np.ones(len(ids),bool)
        if e.get('type')=='cylinder':
            ends=np.fromstring(e.get('fromto'),sep=' ').reshape(2,3);d=ends[1]-ends[0];r=float(e.get('size'))
            if abs(d[2])>1e-8:
                t=sorted([(level+.04-r-ends[0,2])/d[2],(level+height+r-ends[0,2])/d[2]])
                ends=np.array([ends[0]+np.clip(t[0],0,1)*d,ends[0]+np.clip(t[1],0,1)*d])
            pts=LOW[:2]+(ids+.5)*STEP;delta=ends[1,:2]-ends[0,:2]
            frac=np.clip((pts-ends[0,:2])@delta/max(delta@delta,1e-12),0,1)
            valid=np.linalg.norm(pts-(ends[0,:2]+frac[:,None]*delta),axis=1)<=r+STEP*.7072
        ids=ids[valid]
        if len(ids):blocked[tuple(ids.T)]=True
    free=ndimage.distance_transform_edt(~blocked)*STEP>(radius if radius is not None else (.55 if robot=='go2' else .38))
    # Preserve independently computed support; never invent a bridge/deck.
    support=free_grid(robot,level,np.zeros_like(occupied))
    return free&support


def route(free,start,end):
    coords=np.argwhere(free);xy=LOW[:2]+(coords+.5)*STEP
    if not len(coords):return None
    a=coords[np.argmin(np.linalg.norm(xy-np.array(start[:2]),axis=1))]
    b=coords[np.argmin(np.linalg.norm(xy-np.array(end[:2]),axis=1))]
    path=astar(free,a,b)
    if path is None:return None
    # Record all direction changes; do not join corners through obstacles.
    corners=[path[0]]
    for i in range(1,len(path)-1):
        if tuple(np.subtract(path[i],path[i-1]))!=tuple(np.subtract(path[i+1],path[i])):corners.append(path[i])
    corners.append(path[-1]);return [[*(LOW[:2]+(np.array(k)+.5)*STEP),start[2]] for k in corners]


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--robot',required=True);parser.add_argument('--floor',required=True)
    parser.add_argument('--variant',default='pilot');parser.add_argument('--arm',type=float);parser.add_argument('--no-arm',action='store_true');args=parser.parse_args()
    original,occupied=prepare();task=json.loads((ROOT/'deployment-review-v2'/f'matched-{args.floor}-task.json').read_text())
    task['controller']='improved';task['seconds']=210;task['goal_tolerance_m']=.10
    if args.robot=='g1' and args.floor=='mid':task['fixed_heading_rad']=0.;task['corner_ellipse']=True;task['goal_tolerance_m']=.18
    if args.arm is not None:task['arm_tuck_rad']=args.arm
    if args.no_arm:task['arm_tuck_rad']=None
    if (args.robot,args.floor) in [('go2','ground'),('g1','mid')]:
        free=improved_free(args.robot,task['start'][2],occupied)
        goals=route(free,task['start'],task['goals'][-1])
        if goals is None:raise RuntimeError('No full target route at declared foot/body clearance')
        exact_target=task['goals'][-1]
        if np.linalg.norm(np.asarray(goals[-1])-exact_target)>1e-6:goals.append(exact_target)
        task['goals']=goals;task['planner']='A* foot-to-body occupancy; Go2 0.55m / G1 0.38m clearance; actual model height and deck-top exclusion; original final target retained'
    dest=OUT/f'{args.robot}-improved-{args.floor}-task.json';dest.write_text(json.dumps(task,indent=2))
    trial(args.robot,task,original,.25,label=args.variant)


if __name__=='__main__':main()
