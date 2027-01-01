"""Balance the long tank/G1 cases across three CPU workers.

Exclusive per-design, per-forward-raw and per-pair locks prevent duplicate writes.
Experiment and run_pair are unchanged: same dynamics, observations and protocol.
Already completed results are reused. The interrupted incomplete branch is rerun.
"""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import argparse,fcntl,json,subprocess,sys,time,os
from run_resurvey_v6 import Experiment,SEEDS,dump
ROOT=Path('/data/rotterdam/gas-facilities-v6-resurvey/tank_storage/g1')
def worker(slot):
 with (ROOT/'initialization.lock').open('a') as initlock:
  fcntl.flock(initlock,fcntl.LOCK_EX);e=Experiment('tank_storage','g1')
 sources=json.loads((e.prior/'selected-sources.json').read_text());sources.append({'scenario':'none','point_id':None,'effective_release_xyz_m':[0,0,1.],'true_surface_xyz_m':[0,0,1.],'methane_g_h':0.})
 jobs=[(name,wind,s,seed) for name,wind in e.gas.WINDS.items() for s in sources for seed in SEEDS];jobs=jobs[slot::3]+[job for i,job in enumerate(jobs) if i%3!=slot];designs={};raws={}
 for name,wind,s,seed in jobs:
  dest=ROOT/f"{s['scenario']}-{name}-seed{seed}.json"
  if dest.exists():continue
  with (ROOT/(dest.stem+'.lock')).open('a') as pairlock:
   try:fcntl.flock(pairlock,fcntl.LOCK_EX|fcntl.LOCK_NB)
   except BlockingIOError:continue
   if dest.exists():continue
   if name not in designs:
    with (ROOT/f'design-{name}.lock').open('a') as lock:
     fcntl.flock(lock,fcntl.LOCK_EX);designs[name]=e.fixed_design(name,wind)
   key=(s['scenario'],name)
   if key not in raws:
    with (ROOT/f'raw-{s["scenario"]}-{name}.lock').open('a') as lock:
     fcntl.flock(lock,fcntl.LOCK_EX);raws[key]=e.fixed_raw(s,name,wind)
   r=e.run_pair(s,name,wind,seed,designs[name],raws[key]);print(json.dumps({'slot':slot,'scenario':s['scenario'],'wind':name,'seed':seed,'status':r['adaptive']['status'],'wall_s':r['wall_seconds']}),flush=True)
   dump(ROOT/f'parallel-progress-{slot}.json',{'last':dest.stem})
def main():
 def launch(slot):
  with (ROOT/f'parallel-slot-{slot}.log').open('a') as log:subprocess.run([sys.executable,__file__,'--slot',str(slot)],stdout=log,stderr=subprocess.STDOUT,check=True)
 with ThreadPoolExecutor(max_workers=3) as pool:list(pool.map(launch,range(3)))
 # The regular driver now reads every completed case to produce its ordinary
 # canonical 78-row summary and completion marker, without rerunning branches.
 e=Experiment('tank_storage','g1');e.run()
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--slot',type=int);a=p.parse_args()
 if a.slot is None:main()
 else:worker(a.slot)
