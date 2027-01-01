import heapq
import json
import math
import xml.etree.ElementTree as ET
import numpy as np
from scipy import ndimage
from review_mobility import ROOT,OUT,LOW,STEP,SHAPE,prepare,TASKS,trial


def free_grid(robot,level,occupied):
    height=.70 if robot=="go2" else 1.65
    ia=int(np.floor((level+.22-LOW[2])/STEP));ib=int(np.ceil((level+height-LOW[2])/STEP))
    mask=occupied[:,:,ia:ib].any(axis=2)
    free=ndimage.distance_transform_edt(~mask)*STEP>(.43 if robot=="go2" else .40)
    support=np.zeros(free.shape,bool)
    for g in ET.parse(ROOT/"heavy-plant-geometry.xml").getroot().find("worldbody"):
        if g.get("type")!="box":continue
        pos=np.fromstring(g.get("pos"),sep=" ");size=np.fromstring(g.get("size"),sep=" ")
        if abs(pos[2]+size[2]-level)>1e-5 or size[0]<.3 or size[1]<.3:continue
        lo=pos[:2]-size[:2]+.35;hi=pos[:2]+size[:2]-.35
        a=np.maximum(0,np.ceil((lo-LOW[:2])/STEP-.5).astype(int));b=np.minimum(SHAPE[:2],np.floor((hi-LOW[:2])/STEP-.5).astype(int)+1)
        if np.all(b>a):support[tuple(slice(x,y) for x,y in zip(a,b))]=True
    return free&support


def astar(free,start,end):
    first=tuple(start);last=tuple(end);queue=[(0.,first)];cost={first:0.};parents={}
    while queue:
        _,p=heapq.heappop(queue)
        if p==last:
            seq=[p]
            while seq[-1]!=first:seq.append(parents[seq[-1]])
            return seq[::-1]
        for dx,dy in((1,0),(-1,0),(0,1),(0,-1),(1,1),(1,-1),(-1,1),(-1,-1)):
            q=(p[0]+dx,p[1]+dy)
            if not(0<=q[0]<free.shape[0] and 0<=q[1]<free.shape[1]):continue
            if not free[q] or not free[p[0],q[1]] or not free[q[0],p[1]]:continue
            n=cost[p]+math.hypot(dx,dy)
            if n<cost.get(q,math.inf):cost[q]=n;parents[q]=p;heapq.heappush(queue,(n+math.dist(q,last),q))
    return None


def task_for(robot,level,occupied):
    free=free_grid(robot,level,occupied);coords=np.argwhere(free)
    def nearest(xy,available=coords):
        pts=LOW[:2]+(available+.5)*STEP
        return available[np.argmin(np.linalg.norm(pts-xy,axis=1))]
    start=nearest([-9.5,.6] if level<10 else[-9.5,-2.35])
    labels,n=ndimage.label(free,np.ones((3,3)))
    coords=np.argwhere(labels==labels[tuple(start)])
    end=nearest([10.,.6] if level<10 else[9.5,-2.35],coords)
    cells=astar(free,start,end)
    if not cells:return None
    # Keep corners; simplify straight grid runs without cutting obstacle corners.
    corners=[cells[0]]
    for i in range(1,len(cells)-1):
        if tuple(np.subtract(cells[i],cells[i-1]))!=tuple(np.subtract(cells[i+1],cells[i])):corners.append(cells[i])
    corners.append(cells[-1]);points=[[* (LOW[:2]+(np.array(c)+.5)*STEP),level] for c in corners]
    return {"name":"planned_"+{0.:"ground",6.1:"mid",10.65:"upper"}[level],"start":points[0],"goals":points[1:],
            "yaw":math.atan2(points[1][1]-points[0][1],points[1][0]-points[0][0]),"seconds":180,
            "planner":"A* 0.2 m, conservative occupied body slice + footprint clearance",
            "free_cells":int(free.sum()),"connected_component_cells":len(coords)}


if __name__=="__main__":
    original,occupied=prepare();records=[]
    for robot in("go2","g1"):
        for level in(0.,6.1,10.65):
            task=task_for(robot,level,occupied)
            if task:
                (OUT/f"{robot}-{task['name']}-task.json").write_text(json.dumps(task,indent=2))
                records.append(trial(robot,task,original,.30 if robot=="go2" else .25,label="planned"))
    (OUT/"planned-mobility.json").write_text(json.dumps(records,indent=2))
