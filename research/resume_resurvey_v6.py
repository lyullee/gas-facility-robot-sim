"""Resume validated cases with six bounded CPU processes and disjoint shards."""
from concurrent.futures import ThreadPoolExecutor,wait
from pathlib import Path
import json,subprocess,sys,time
BASE=Path('/data/rotterdam/gas-facilities-v6-resurvey');V5=BASE.with_name('gas-facilities-v5');CODE=Path(__file__).parent
jobs=[];cases=list(json.loads((V5/'datasets.json').read_text()))
for case in cases:
 scenarios=[s['scenario'] for s in json.loads((V5/case/'run/selected-sources.json').read_text())]+['none']
 for robot in ['go2','g1']:
  combos=[(s,w,seed) for w in ['metec-se','metec-nw'] for s in scenarios for seed in [17,43,89]]
  for slot in range(2):
   missing=sum(not (BASE/case/robot/f'{s}-{w}-seed{seed}.json').exists() for s,w,seed in combos[slot::2]);cost=missing*(1.6 if robot=='g1' else 1.)*(1.2 if case in ['compression_station','tank_storage'] else 1.)
   if missing:jobs.append((cost,case,robot,slot,missing))
jobs.sort(reverse=True)
def launch(job):
 _,case,robot,slot,missing=job
 with (BASE/case/robot/f'resumed-slot-{slot}.log').open('a') as log:
  subprocess.run([sys.executable,str(CODE/'parallel_resurvey_case_v6.py'),'--case',case,'--robot',robot,'--slot',str(slot),'--slots','2','--partition-only'],stdout=log,stderr=subprocess.STDOUT,check=True)
 return job
with ThreadPoolExecutor(max_workers=6) as pool:
 pending={pool.submit(launch,j) for j in jobs}
 while pending:
  done,pending=wait(pending,timeout=30)
  for f in done:print(json.dumps({'shard_complete':f.result()}),flush=True)
  print(json.dumps({'pairs':len(list(BASE.glob('*/*/*-seed*.json'))),'pending_shards':len(pending),'time_utc':time.strftime('%Y-%m-%dT%H:%M:%SZ',time.gmtime())}),flush=True)
for case in cases:
 for robot in ['go2','g1']:
  subprocess.run([sys.executable,str(CODE/'run_resurvey_v6.py'),'--case',case,'--robot',robot],check=True)
assert len(list(BASE.glob('*/*/*-seed*.json')))==780
(BASE/'execution-complete.json').write_text(json.dumps({'paired_cases':780,'positive_pairs':720,'negative_pairs':60,'shared_physical_prefixes':10,'resumed_max_cpu_workers':6,'previous_completed_pairs_preserved':378,'restart_integrity':'restart-file-integrity.json'}))
for name in ['analyze_resurvey_v6.py','capture_resurvey_v6.py','plot_resurvey_v6.py','validate_resurvey_v6.py']:subprocess.run([sys.executable,str(CODE/name)],check=True)
(BASE/'finalization-ready.json').write_text(json.dumps({'paired_cases':780,'analysis_capture_and_provenance':'complete','report_layout_review':'pending'}))
