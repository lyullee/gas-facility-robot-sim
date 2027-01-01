"""Run the frozen baseline/revised methods; no facility-specific tuning."""
import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time
import zipfile

CODE=Path(__file__).parent;BASE=Path('/data/rotterdam/gas-facilities-v3')
FACILITIES=['gas_pipeline','regulation_metering','tank_storage','compression_station','vaporizer_supply']


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--variant',required=True,choices=['baseline','improved']);args=parser.parse_args();variant=args.variant
    for name in FACILITIES:
        root=BASE/name;out=root/variant;out.mkdir(exist_ok=True);env=dict(os.environ,ROBOT_REVIEW_ROOT=str(root),ROBOT_REVIEW_OUT=str(out),ROBOT_REVIEW_LEVELS='ground')
        progress={'facility':name,'variant':variant,'stage':'mobility','started_unix':time.time()}
        if (out/'gas-results.json').exists() and len(json.loads((out/'gas-results.json').read_text()))==312:
            print(json.dumps({'facility':name,'variant':variant,'stage':'complete','cached':True}),flush=True);continue
        (BASE/f'batch-{variant}-progress.json').write_text(json.dumps(progress,indent=2))
        with (out/'batch.log').open('a') as log:
            if not (out/'facility-mobility.json').exists() or len(json.loads((out/'facility-mobility.json').read_text()))<6:
                subprocess.run([sys.executable,str(CODE/'run_facility.py'),'--variant',variant],env=env,stdout=log,stderr=subprocess.STDOUT,check=True)
            progress['stage']='wind';(BASE/f'batch-{variant}-progress.json').write_text(json.dumps(progress,indent=2))
            if variant=='improved':
                # Identical geometry: reuse baseline wind only after completion.
                while True:
                    try:
                        with zipfile.ZipFile(root/'baseline/wind-fields-fine.npz') as archive:
                            if archive.testzip() is not None:raise ValueError('Wind archive incomplete')
                        if (root/'baseline/wind-validation.json').exists():break
                    except (FileNotFoundError,zipfile.BadZipFile,ValueError,EOFError):pass
                    time.sleep(1)
                for file in ('wind-validation.json','wind-fields-fine.npz'):
                    temporary=out/(file+'.copying');shutil.copy2(root/'baseline'/file,temporary);temporary.replace(out/file)
            else:subprocess.run([sys.executable,str(CODE/'review_wind.py')],env=env,stdout=log,stderr=subprocess.STDOUT,check=True)
            progress['stage']='sensors';(BASE/f'batch-{variant}-progress.json').write_text(json.dumps(progress,indent=2))
            subprocess.run([sys.executable,str(CODE/'review_gas.py')],env=env,stdout=log,stderr=subprocess.STDOUT,check=True)
        progress['stage']='complete';progress['finished_unix']=time.time();(BASE/f'batch-{variant}-progress.json').write_text(json.dumps(progress,indent=2))
        print(json.dumps(progress),flush=True)


if __name__=='__main__':main()
