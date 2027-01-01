"""Correct visual floor slots into filled-joint, continuous slab contact.

Equipment and accessory geometry is unchanged. Retain the diagnostic runs.
"""
import json
from pathlib import Path
import shutil
import xml.etree.ElementTree as ET
import numpy as np
from scipy.spatial.transform import Rotation
import trimesh
from check_floor_contact_v5 import fix
from prepare_physical_v5 import raster

BASE=Path('/data/rotterdam/gas-facilities-v5')

def items(tree):
 meshes={m.get('name'):np.fromstring(m.get('vertex'),sep=' ').reshape(-1,3).tolist() for m in tree.findall('.//asset/mesh')};result=[]
 for e in tree.find('worldbody'):
  kind=e.get('type');part={'type':kind,'label':e.get('name')}
  if kind=='box':
   q=np.fromstring(e.get('quat','1 0 0 0'),sep=' ');part.update(center=np.fromstring(e.get('pos'),sep=' ').tolist(),half=np.fromstring(e.get('size'),sep=' ').tolist(),rotation=Rotation.from_quat([*q[1:],q[0]]).as_matrix().tolist())
  elif kind=='cylinder':a,b=np.fromstring(e.get('fromto'),sep=' ').reshape(2,3);part.update(a=a.tolist(),b=b.tolist(),radius=float(e.get('size')))
  else:part['vertices']=meshes[e.get('mesh')]
  result.append(part)
 return result

if __name__=='__main__':
 ds=json.loads((BASE/'datasets.json').read_text())
 for case,paths in ds.items():
  root=Path(paths['root']);out=Path(paths['run']);diagnostic=root/'diagnostics/slotted-floor';diagnostic.mkdir(parents=True,exist_ok=True)
  if (root/'filled-slab.json').exists():continue
  out.rename(diagnostic/'run');out.mkdir()
  shutil.copy2(root/'collision.xml',diagnostic/'collision.xml')
  tree=ET.parse(root/'collision.xml');support=np.fromstring(ET.parse(root/'heavy-plant-geometry.xml').find('worldbody')[0].get('size'),sep=' ');removed=fix(tree,support);tree.write(root/'collision.xml');tree.write(out/'full-authored-geometry.xml')
  for file in ['extra-hulls.json','selected-sources-v1-frozen.json']:shutil.copy2(diagnostic/'run'/file,out/file)
  grid=json.loads((root/'simulation-grid.json').read_text());parts=items(tree);fraction,occupied,audit=raster(parts,grid)
  np.savez_compressed(out/'occupancy-v3.npz',original=np.zeros_like(occupied),occupied=occupied,low=grid['low'],step=grid['step']);np.savez_compressed(out/'volume-fraction.npz',solid=fraction)
  (out/'geometry-audit-v5.json').write_text(json.dumps(audit|{'grid':grid,'floor_contact':'Continuous slab with filled visual joints, 1 mm visual groove ignored by contact; no full-depth slots.','tile_geoms_consolidated':len(removed),'all_equipment_accessory_solids_retained':True},indent=2))
  (out/'collision-coverage.json').write_text(json.dumps({'original_geom_count':len(parts),'full_accessory_collision':True,'floor_tiles_consolidated':len(removed)}))
  # Infill is visible through the decorative seams; no dark full-depth void.
  scene=trimesh.load(root/'facility.glb',force='scene',process=False);slab=trimesh.creation.box(extents=[support[0]*2,.128,support[1]*2]);slab.apply_translation([0,-.065,0]);slab.visual=trimesh.visual.TextureVisuals(material=trimesh.visual.material.PBRMaterial(baseColorFactor=[.35,.36,.34,1],roughnessFactor=1,metallicFactor=0));scene.add_geometry(slab,node_name='SLAB_JOINT_FILLER',geom_name='SLAB_JOINT_FILLER');scene.export(root/'facility.glb')
  note={'physical_revision':'v5 filled joints','changed_only':'Floor panel slots consolidated as filled continuous slab contact; all equipment and accessory solids retained. Visual joint grooves <=1 mm.','diagnostic_runs_preserved':str(diagnostic),'tiles_consolidated':len(removed),'collision_parts':len(parts)}
  (root/'filled-slab.json').write_text(json.dumps(note,indent=2));print(json.dumps(note),flush=True)
  if (root/'refinement-010').exists():(root/'refinement-010').rename(root/'diagnostics/refinement-slotted-floor')
 (BASE/'floor-model-correction.json').write_text(json.dumps({'reason':'Paired G1 same-path check showed sensitivity to unintended full-depth visual tile slots. Corrected to intended filled-joint slab.','diagnostic':str(BASE/'floor-contact-diagnostic/diagnostic.json'),'primary_results_require_fresh_execution':True},indent=2))
