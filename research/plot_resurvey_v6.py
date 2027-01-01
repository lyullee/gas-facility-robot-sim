"""Scientific plan-view traces from saved physical robot and sensor states."""
from pathlib import Path
import json,csv
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
BASE=Path('/data/rotterdam/gas-facilities-v6-resurvey');V5=BASE.with_name('gas-facilities-v5');OUT=BASE/'report-charts';OUT.mkdir(exist_ok=True)
for case in json.loads((V5/'datasets.json').read_text()):
 if not all((BASE/case/r/'01_flange_gasket-metec-se-seed17.json').exists() for r in ['go2','g1']):continue
 grid=np.load(V5/case/'run/occupancy-v3.npz');low=grid['low'];step=float(grid['step']);occ=grid['occupied'];mask=occ[:,:,max(0,int((.2-low[2])/step)):int((1.6-low[2])/step)].any(axis=2);extent=[low[0],low[0]+step*mask.shape[0],low[1],low[1]+step*mask.shape[1]]
 source=json.loads((V5/case/'run/selected-sources.json').read_text())[0];truth=np.array(source['true_surface_xyz_m']);fig,axes=plt.subplots(1,2,figsize=(10,5.1),layout='constrained')
 for ax,robot in zip(axes,['go2','g1']):
  root=BASE/case/robot;stem='01_flange_gasket-metec-se-seed17';r=json.loads((root/(stem+'.json')).read_text());a=r['adaptive'];prefix=np.load(root/'fixed-physical-prefix.npz');trace=np.array([[float(row[k]) for k in ['x_m','y_m']] for row in csv.DictReader((root/(stem+'.csv')).open())]) if (root/(stem+'.csv')).exists() else np.empty((0,2));alarm=a['sensors']['fused']['alarm_s']
  ax.imshow(mask.T,origin='lower',extent=extent,cmap='Greys',vmin=0,vmax=3,interpolation='nearest');fixed=prefix['bases'];ax.plot(fixed[:,0],fixed[:,1],color='#248c73',lw=1.8,label='Fixed patrol')
  if len(trace):
   path=np.vstack([prefix['bases'][:alarm+1,:2],trace]);ax.plot(path[:,0],path[:,1],color='#d07027',lw=1.8,label='Resurvey + approach');ax.plot(*trace[-1],marker='s',ms=6,color='#d07027',label='Final base')
  ax.plot(truth[0],truth[1],marker='*',ms=12,color='#b52336',ls='',label='True source (evaluation)')
  estimate=a['sensors']['fused']['estimated_xyz_m']
  if estimate:ax.plot(estimate[0],estimate[1],marker='x',ms=9,mew=2,color='#334ea1',label='Fused estimate')
  stations=[e for e in a.get('events',[]) if e['event']=='resurvey_station_reached']
  for e in stations:ax.scatter(*e['xy'],s=24,facecolors='white',edgecolors='#d07027',zorder=8);ax.annotate(str(e['index']),e['xy'],xytext=(5,5),textcoords='offset points',fontsize=12)
  name={'approach_station_confirmed':'confirmed','budget_complete':'budget end','no_alarm_budget_complete':'no alarm','body_collision':'collision'}.get(a['status'],a['status'])
  ax.set_title(f"{robot.upper()}: {name} ({a['sim_seconds']:.0f} s)",fontsize=14);ax.set_xlabel('x (m)',fontsize=13);ax.set_ylabel('y (m)',fontsize=13);ax.set_aspect('equal');ax.set_anchor('N');ax.tick_params(labelsize=12);ax.grid(alpha=.13);ax.legend(fontsize=10.5,loc='best',framealpha=.9)
 fig.suptitle(f'{case}: source 01, metec-se, seed 17',fontsize=15)
 fig.savefig(OUT/f'{case}_routes.png',dpi=200,bbox_inches='tight',pad_inches=.12);fig.savefig(OUT/f'{case}_routes.svg',bbox_inches='tight',pad_inches=.12);plt.close(fig)
print(json.dumps({'route_charts':len(list(OUT.glob('*.png')))}))
