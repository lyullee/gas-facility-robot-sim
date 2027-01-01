import csv
import json
from collections import Counter
from pathlib import Path
import numpy as np

ROOT=Path('/data/rotterdam');BASE=ROOT/'gas-facilities-v3'


def stats(rows):
    hit=[r for r in rows if r['detected']];err=[r['location_error_m'] for r in hit if r['location_error_m'] is not None]
    return {'conditions':len(rows),'detected':len(hit),'mean_error_detected_m':float(np.mean(err)) if err else None,
            'within_1m_all_conditions':sum(e<=1 for e in err),'correct_component':sum(r['correct_component'] for r in hit)}


if __name__=='__main__':
    records=[];outcomes=[];prefix=[]
    definitions=json.loads((BASE/'datasets.json').read_text())
    for facility in ('gas_pipeline','congested_plant'):
        new=Path(definitions[facility]['improved']);old=Path(definitions[facility]['baseline'])
        for robot in ('go2','g1'):
            for variant,path in [('baseline',old),('improved',new)]:
                fixed=json.loads((path/'gas-results.json').read_text())
                for sensor in ('point','tdlas'):
                    rows=[r for r in fixed if r['robot']==robot and r['floor']=='ground' and r['sensor']==sensor and r['source_id'] and r['seed']==17]
                    records.append({'facility':facility,'robot':robot,'sensor':sensor,'method':variant+'_fixed',**stats(rows)})
            for method,path in [('improved_adaptive',new)]:
                group=json.loads((path/f'closedloop-{robot}-summary.json').read_text());assert len(group)==26
                active=[r for r in group if r['source_id']]
                outcomes.append({'facility':facility,'robot':robot,'method':method,'alarm_conditions':sum(bool(r['events']) for r in active),
                                 'three_retests_completed':sum(r['retests_reached']==3 for r in active),'statuses':dict(Counter(r['status'] for r in active)),
                                 'false_alarm_channels':sum(s['detected'] for r in group if not r['source_id'] for s in r['sensors'].values()),
                                 'reused_G1_ground_control':False})
                for sensor in ('point','tdlas'):
                    records.append({'facility':facility,'robot':robot,'sensor':sensor,'method':method,**stats([r['sensors'][sensor] for r in active])})
            d=np.load(new/f'closedloop-prefix-{robot}.npz');a=np.genfromtxt(new/f'{robot}-matched_ground-rep0.csv',delimiter=',',names=True)
            t=d['states'][:,0];xyz=d['states'][:,1:4];ref=np.column_stack([np.interp(t,a['t_s'],a[k]) for k in ('x_m','y_m','base_z_m')])
            error=float(np.linalg.norm(xyz-ref,axis=1).max());assert error<.01
            meta=json.loads((new/f'{robot}-matched_ground-rep0.json').read_text());assert abs(float(d['final_time'])-meta['simulated_seconds'])<.025
            prefix.append({'facility':facility,'robot':robot,'max_position_error_m':error,'duration_s':float(d['final_time'])})
    result={'records':records,'outcomes':outcomes,'prefix_consistency':prefix,'noise_seed':17,
            'configuration':'Both sensors jointly trigger motion. Fixed baseline and fixed revised are also reported. No single-sensor navigation policy comparison.',
            'new_closedloop_conditions':104,'reused_unchanged_G1_ground_conditions':0}
    (BASE/'adaptive-summary.json').write_text(json.dumps(result,indent=2))
    with (BASE/'adaptive-comparison.csv').open('w',newline='',encoding='utf-8-sig') as stream:
        writer=csv.DictWriter(stream,fieldnames=list(records[0]));writer.writeheader();writer.writerows(records)
    print(json.dumps({'records':len(records),'prefixes':prefix,'pipeline':[r for r in records if r['facility']=='gas_pipeline']}),flush=True)
