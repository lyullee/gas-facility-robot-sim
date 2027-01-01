"""Run the remaining five jobs while the original batch coordinator is paused.

The already active five workers continue unchanged. Resume the original
coordinator only after these jobs complete, so its existence check skips them.
"""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import subprocess,sys,json
BASE=Path('/data/rotterdam/gas-facilities-v6-resurvey')
JOBS=[('tank_storage','g1'),('compression_station','go2'),('compression_station','g1'),('vaporizer_supply','go2'),('vaporizer_supply','g1')]
def job(pair):
 case,robot=pair;root=BASE/case/robot;root.mkdir(parents=True,exist_ok=True)
 if (root/'complete.json').exists():return
 with (root/'batch.log').open('a') as f:subprocess.run([sys.executable,str(Path(__file__).with_name('run_resurvey_v6.py')),'--case',case,'--robot',robot],stdout=f,stderr=subprocess.STDOUT,check=True)
with ThreadPoolExecutor(max_workers=5) as pool:list(pool.map(job,JOBS))
(BASE/'remaining-workers-complete.json').write_text(json.dumps({'completed_jobs':JOBS}))
