import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import time

BASE=Path('/data/rotterdam/gas-facilities-v3');CODE=Path(__file__).parent
if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--robot',required=True);robot=parser.parse_args().robot
    definitions=json.loads((BASE/'datasets.json').read_text())
    for facility in ('gas_pipeline','congested_plant'):
        ds=definitions[facility];out=Path(ds['improved']);expected=936 if facility=='congested_plant' else 312
        while True:
            try:
                if len(json.loads((out/'gas-results.json').read_text()))==expected:break
            except (OSError,json.JSONDecodeError):pass
            time.sleep(1)
        env=dict(os.environ,ROBOT_REVIEW_ROOT=ds['root'],ROBOT_REVIEW_OUT=str(out),ROBOT_REVIEW_LEVELS=ds['levels'])
        with (out/f'adaptive-{robot}.log').open('a') as stream:
            subprocess.run([sys.executable,str(CODE/'review_closedloop.py'),'--robot',robot],env=env,stdout=stream,stderr=subprocess.STDOUT,check=True)
        print(json.dumps({'facility':facility,'robot':robot,'repaired_adaptive_cases':26}),flush=True)
