import json
from pathlib import Path
import xml.etree.ElementTree as ET
import numpy as np
from repair_gas_grid import raster,BASE

if __name__=='__main__':
    path=BASE/'finite-cylinder-test.xml';root=ET.Element('mujoco');world=ET.SubElement(root,'worldbody')
    ET.SubElement(world,'geom',type='cylinder',fromto='0 0 0 0 0 4',size='1.8')
    ET.SubElement(world,'geom',type='cylinder',fromto='0 0 0 4 0 0',size='1.8')
    ET.ElementTree(root).write(path);low=np.array([-3.,-3.,-3.]);step=.1
    grid=raster(path,np.zeros((90,90,90),bool),low,step)
    def value(p):return bool(grid[tuple(np.floor((np.array(p)-low)/step).astype(int))])
    checks={'vertical_cap_far_point_free':not value([.05,.05,4.45]),'horizontal_cap_far_point_free':not value([4.45,.05,.05]),
            'vertical_interior_occupied':value([.05,.05,3.95]),'horizontal_interior_occupied':value([3.95,.05,.05]),
            'cell_radius_padding_retained':value([.05,.05,4.05])}
    assert all(checks.values());(BASE/'finite-cylinder-functional-check.json').write_text(json.dumps(checks,indent=2));print(checks)
