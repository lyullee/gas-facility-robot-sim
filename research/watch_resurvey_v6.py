"""Collect canonical summaries and audit only after the full matrix exists."""
from pathlib import Path
import json,os,signal,subprocess,sys,time
BASE=Path('/data/rotterdam/gas-facilities-v6-resurvey');CODE=Path(__file__).parent
while True:
 files=list(BASE.glob('*/*/*-seed*.json'));counts={str(p.parent.relative_to(BASE)):0 for p in files}
 for p in files:counts[str(p.parent.relative_to(BASE))]+=1
 print(json.dumps({'time_utc':time.strftime('%Y-%m-%dT%H:%M:%SZ',time.gmtime()),'pairs':len(files),'counts':counts}),flush=True)
 if len(files)==780:break
 time.sleep(30)
for case in json.loads((BASE/'datasets.json').read_text()):
 for robot in ['go2','g1']:
  if not (BASE/case/robot/'complete.json').exists():subprocess.run([sys.executable,str(CODE/'run_resurvey_v6.py'),'--case',case,'--robot',robot],check=True)
os.kill(46,signal.SIGCONT)
for name in ['analyze_resurvey_v6.py','capture_resurvey_v6.py','plot_resurvey_v6.py','validate_resurvey_v6.py']:
 subprocess.run([sys.executable,str(CODE/name)],check=True)
(BASE/'finalization-ready.json').write_text(json.dumps({'paired_cases':780,'analysis_capture_and_provenance':'complete','report_layout_review':'pending'}))
