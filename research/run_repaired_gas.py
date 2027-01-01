import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time
import zipfile

BASE=Path('/data/rotterdam/gas-facilities-v3');CODE=Path(__file__).parent
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--variant',required=True);args=p.parse_args();variant=args.variant
    for name,ds in json.loads((BASE/'datasets.json').read_text()).items():
        root=Path(ds['root']);out=Path(ds[variant]);env=dict(os.environ,ROBOT_REVIEW_ROOT=str(root),ROBOT_REVIEW_OUT=str(out),ROBOT_REVIEW_LEVELS=ds['levels'])
        state={'facility':name,'variant':variant,'stage':'wind','gas_geometry_revision':'r2 finite cylinders'}
        (BASE/f'repaired-{variant}-progress.json').write_text(json.dumps(state,indent=2))
        with (out/'batch.log').open('a') as log:
            if variant=='baseline':subprocess.run([sys.executable,str(CODE/'review_wind.py')],env=env,stdout=log,stderr=subprocess.STDOUT,check=True)
            else:
                before=Path(ds['baseline'])
                while True:
                    try:
                        with zipfile.ZipFile(before/'wind-fields-fine.npz') as z:
                            if z.testzip() is not None:raise ValueError()
                        if (before/'wind-validation.json').exists():break
                    except (OSError,zipfile.BadZipFile,ValueError):pass
                    time.sleep(1)
                for file in ('wind-fields-fine.npz','wind-validation.json'):
                    tmp=out/(file+'.copying');shutil.copy2(before/file,tmp);tmp.replace(out/file)
            state['stage']='sensors';(BASE/f'repaired-{variant}-progress.json').write_text(json.dumps(state,indent=2))
            subprocess.run([sys.executable,str(CODE/'review_gas.py')],env=env,stdout=log,stderr=subprocess.STDOUT,check=True)
            if variant=='improved':
                subprocess.run([sys.executable,str(CODE/'validate_facility_gas.py')],env=env,stdout=log,stderr=subprocess.STDOUT,check=True)
        state['stage']='complete';(BASE/f'repaired-{variant}-progress.json').write_text(json.dumps(state,indent=2));print(json.dumps(state),flush=True)
