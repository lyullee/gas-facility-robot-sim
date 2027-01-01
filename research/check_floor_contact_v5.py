"""A diagnostic matched-path run: filled slab joints vs full-depth slots."""
import json
import os
from pathlib import Path
import shutil
import xml.etree.ElementTree as ET
import numpy as np
from scipy.spatial.transform import Rotation

BASE=Path('/data/rotterdam/gas-facilities-v5');SRC=BASE/'regulation_metering';ROOT=BASE/'floor-contact-diagnostic';OUT=ROOT/'run'

def fix(tree,support):
 world=tree.find('worldbody');removed=[]
 for e in list(world):
  if e.get('type')!='box':continue
  p=np.fromstring(e.get('pos'),sep=' ');half=np.fromstring(e.get('size'),sep=' ');q=np.fromstring(e.get('quat','1 0 0 0'),sep=' ');extent=abs(Rotation.from_quat([*q[1:],q[0]]).as_matrix())@half
  if abs((p+extent)[2])<1e-6 and abs((p-extent)[2]+.13)<1e-6:
   removed.append(e.get('name'));world.remove(e)
 e=ET.SubElement(world,'geom',name='CONTINUOUS_CONCRETE_SLAB',type='box',pos='0 0 -.065',size=f'{support[0]} {support[1]} .065',friction='1 .005 .0001',rgba='.55 .59 .58 1')
 return removed

if __name__=='__main__':
 ROOT.mkdir(exist_ok=True);OUT.mkdir(exist_ok=True)
 for name in ['heavy-plant-geometry.xml','simulation-grid.json','facility-definition.json','leak-candidates.json']:shutil.copy2(SRC/name,ROOT/name)
 for name in ['occupancy-v3.npz','collision-coverage.json','extra-hulls.json']:shutil.copy2(SRC/'run'/name,OUT/name)
 tree=ET.parse(SRC/'collision.xml');half=np.fromstring(ET.parse(ROOT/'heavy-plant-geometry.xml').find('worldbody')[0].get('size'),sep=' ');removed=fix(tree,half)
 tree.write(OUT/'full-authored-geometry.xml')
 os.environ.update(ROBOT_REVIEW_ROOT=str(ROOT),ROBOT_REVIEW_OUT=str(OUT))
 from review_mobility import prepare,trial
 task=json.loads((SRC/'run/g1-improved-ground-task.json').read_text());original,_=prepare();result=trial('g1',task,original,.25,label='same-path-filled-joints')
 (ROOT/'diagnostic.json').write_text(json.dumps({'changed_only':'Continuous filled-joint slab contact vs full-depth 8mm visual tile slots; all equipment, route, initial state and policy unchanged','removed_tile_geoms':len(removed),'result':result},indent=2))
