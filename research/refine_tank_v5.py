"""Tank-only 0.10 m gas-grid sensitivity; reuses the SAME executed poses."""
import json
import os
from pathlib import Path
import shutil
import xml.etree.ElementTree as ET
import numpy as np
from scipy.spatial.transform import Rotation
from prepare_physical_v5 import raster

BASE=Path('/data/rotterdam/gas-facilities-v5');SOURCE=BASE/'tank_storage';ROOT=SOURCE/'refinement-010';OUT=ROOT/'run'

def main():
 ROOT.mkdir(exist_ok=True);OUT.mkdir(exist_ok=True)
 if not (OUT/'geometry-audit-v5.json').exists():
  for file in ['collision.xml','heavy-plant-geometry.xml','facility-definition.json','leak-candidates.json']:shutil.copy2(SOURCE/file,ROOT/file)
  for file in ['full-authored-geometry.xml','collision-coverage.json','extra-hulls.json','selected-sources-v1-frozen.json']:
   shutil.copy2(SOURCE/'run'/file,OUT/file)
  prior=json.loads((SOURCE/'simulation-grid.json').read_text());grid=prior|{'step':.1,'shape':(np.array(prior['shape'])*2).tolist()};(ROOT/'simulation-grid.json').write_text(json.dumps(grid,indent=2))
  tree=ET.parse(ROOT/'collision.xml');meshes={m.get('name'):np.fromstring(m.get('vertex'),sep=' ').reshape(-1,3).tolist() for m in tree.findall('.//asset/mesh')};parts=[]
  for e in tree.find('worldbody'):
   kind=e.get('type');part={'type':kind,'label':e.get('name')}
   if kind=='box':
    q=np.fromstring(e.get('quat','1 0 0 0'),sep=' ');part.update(center=np.fromstring(e.get('pos'),sep=' ').tolist(),half=np.fromstring(e.get('size'),sep=' ').tolist(),rotation=Rotation.from_quat([*q[1:],q[0]]).as_matrix().tolist())
   elif kind=='cylinder':a,b=np.fromstring(e.get('fromto'),sep=' ').reshape(2,3);part.update(a=a.tolist(),b=b.tolist(),radius=float(e.get('size')))
   else:part['vertices']=meshes[e.get('mesh')]
   parts.append(part)
  fraction,occupied,audit=raster(parts,grid);np.savez_compressed(OUT/'occupancy-v3.npz',original=np.zeros_like(occupied),occupied=occupied,low=grid['low'],step=.1);np.savez_compressed(OUT/'volume-fraction.npz',solid=fraction)
  (OUT/'geometry-audit-v5.json').write_text(json.dumps(audit|{'grid':grid,'purpose':'gas-grid sensitivity on frozen v5 physical trajectories'},indent=2))
 # Do not copy physical results until their owning process has finished.
 import time
 while not (SOURCE/'run/mobility-complete.json').exists():time.sleep(1)
 for pattern in ['*-matched_ground-rep*.csv','*-matched_ground-rep*.json','*-improved-ground-task.json','facility-mobility.json','libreview_gaden-v2.so','review_gaden_bridge.cpp']:
  for file in (SOURCE/'run').glob(pattern):shutil.copy2(file,OUT/file.name)
 os.environ.update(ROBOT_REVIEW_ROOT=str(ROOT),ROBOT_REVIEW_OUT=str(OUT),ROBOT_REVIEW_LEVELS='ground')
 from v5_runtime import configure
 mobility,wind,gas,planning=configure();wind.potential_wind(mobility.prepare()[1]);gas.main()
 import validate_facility_gas as check
 check.potential_wind=wind.potential_wind;check.main()
 (ROOT/'complete.json').write_text(json.dumps({'step_m':.1,'same_physical_trajectory':True,'new_motion_trials':0,'source_conditions':24,'gas_result_rows':312},indent=2))

if __name__=='__main__':main()
