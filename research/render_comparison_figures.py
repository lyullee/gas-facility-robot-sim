from pathlib import Path
import json
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle

ROOT=Path('/data/rotterdam');BASE=ROOT/'gas-facilities-v3'


if __name__=='__main__':
    names=[('gas_pipeline','01 Aboveground gas pipeline'),('regulation_metering','02 Regulator / meter station'),('tank_storage','03 Storage tanks'),
           ('compression_station','04 Gas compression'),('vaporizer_supply','05 Vaporizer / gas supply'),('congested_plant','06 Congested plant: stress case')]
    fig,axes=plt.subplots(3,2,figsize=(14,13))
    for ax,(key,title) in zip(axes.flat,names):
        path=ROOT/'heavy-plant-preview.png' if key=='congested_plant' else BASE/key/'facility-preview.png'
        ax.imshow(plt.imread(path));ax.axis('off');ax.set_title(title,fontsize=14,loc='left')
    fig.subplots_adjust(left=.015,right=.985,top=.97,bottom=.015,wspace=.03,hspace=.08)
    fig.savefig(BASE/'facility-gallery.png',dpi=150);plt.close(fig)
    fig,axes=plt.subplots(2,2,figsize=(12,8))
    for row,(robot,floor,title) in enumerate([('go2','ground','Go2 / ground'),('g1','mid','G1 / mid floor')]):
        for variant,color in [('baseline','#a36e51'),('improved','#228f96')]:
            out=ROOT/('deployment-review-v2' if variant=='baseline' else 'deployment-review-v3')
            a=np.genfromtxt(out/f'{robot}-matched_{floor}-rep0.csv',delimiter=',',names=True)
            meta=json.loads((out/f'{robot}-matched_{floor}-rep0.json').read_text())
            for ax in axes[row]:ax.plot(a['x_m'],a['y_m'],label=variant+' / '+meta['status'],color=color,lw=1.8)
        axes[row,0].set(xlim=(-13,11),ylim=(-10,8),title=title+' full route',xlabel='x (m)',ylabel='y (m)')
        axes[row,1].set(xlim=(-12,-7) if robot=='go2' else (-10,-8),ylim=(-2,1.6) if robot=='go2' else (-.3,1.2),
                        title=title+' failure region',xlabel='x (m)',ylabel='y (m)')
        if robot=='go2':axes[row,1].add_patch(Rectangle((-11.28,-1.9),.96,.96,facecolor='#a7adb4',alpha=.45));axes[row,1].text(-11.25,-1.45,'0.24 m\nfoundation',fontsize=9)
        else:axes[row,1].add_patch(Rectangle((-9.2,0),.2,.4,facecolor='#a7adb4',alpha=.5));axes[row,1].text(-9.17,.06,'voxel\n916',fontsize=8)
        for ax in axes[row]:ax.set_aspect('equal');ax.grid(alpha=.2);ax.legend(fontsize=8)
    fig.suptitle('Global collision geometry retained; routes and tracking corrected')
    fig.tight_layout();fig.savefig(BASE/'congested-route-revision.png',dpi=160);plt.close(fig)
