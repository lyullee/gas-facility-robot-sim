"""Load balancing only; Experiment/run_pair retain the exact protocol."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import argparse,fcntl,json,subprocess,sys
from run_resurvey_v6 import Experiment,SEEDS
BASE=Path('/data/rotterdam/gas-facilities-v6-resurvey')
def worker(case,robot,slot,slots,partition_only=False):
 root=BASE/case/robot
 with (root/'initialization.lock').open('a') as lock:
  fcntl.flock(lock,fcntl.LOCK_EX);e=Experiment(case,robot)
 sources=json.loads((e.prior/'selected-sources.json').read_text())+[{'scenario':'none','point_id':None,'effective_release_xyz_m':[0,0,1.],'true_surface_xyz_m':[0,0,1.],'methane_g_h':0.}]
 jobs=[(name,wind,s,seed) for name,wind in e.gas.WINDS.items() for s in sources for seed in SEEDS];jobs=jobs[slot::slots] if partition_only else jobs[slot::slots]+[job for i,job in enumerate(jobs) if i%slots!=slot];designs={};raws={}
 for name,wind,s,seed in jobs:
  dest=root/f"{s['scenario']}-{name}-seed{seed}.json"
  if dest.exists():continue
  with (root/(dest.stem+'.lock')).open('a') as lock:
   try:fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
   except BlockingIOError:continue
   if dest.exists():continue
   if name not in designs:
    with (root/f'design-{name}.lock').open('a') as resource:
     fcntl.flock(resource,fcntl.LOCK_EX);designs[name]=e.fixed_design(name,wind)
   key=(s['scenario'],name)
   if key not in raws:
    with (root/f'raw-{s["scenario"]}-{name}.lock').open('a') as resource:
     fcntl.flock(resource,fcntl.LOCK_EX);raws[key]=e.fixed_raw(s,name,wind)
   r=e.run_pair(s,name,wind,seed,designs[name],raws[key]);print(json.dumps({'scenario':s['scenario'],'wind':name,'seed':seed,'status':r['adaptive']['status'],'wall_s':r['wall_seconds']}),flush=True)
def main(a):
 root=BASE/a.case/a.robot
 def launch(slot):
  with (root/f'balanced-slot-{slot}.log').open('a') as log:subprocess.run([sys.executable,__file__,'--case',a.case,'--robot',a.robot,'--slots',str(a.slots),'--slot',str(slot)],stdout=log,stderr=subprocess.STDOUT,check=True)
 with ThreadPoolExecutor(max_workers=a.slots) as pool:list(pool.map(launch,range(a.slots)))
 # All locks are released. A regular pass collects cached pairs and recovers
 # any missing case before writing the standard canonical summary.
 Experiment(a.case,a.robot).run()
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--case',required=True);p.add_argument('--robot',required=True);p.add_argument('--slot',type=int);p.add_argument('--slots',type=int,default=2);p.add_argument('--partition-only',action='store_true');a=p.parse_args()
 if a.slot is None:main(a)
 else:worker(a.case,a.robot,a.slot,a.slots,a.partition_only)
