import argparse
from collections import defaultdict,Counter
import csv
import hashlib
import json
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

ROOT=Path('/data/rotterdam');BASE=ROOT/'gas-facilities-v3'
LABELS={'gas_pipeline':'Aboveground pipeline','regulation_metering':'Regulator / meter','tank_storage':'Storage tanks','compression_station':'Compression','vaporizer_supply':'Vaporizer / supply','congested_plant':'Congested plant'}


def reduce(rows):
    grouped=defaultdict(list)
    for r in rows:grouped[(r['scenario'],r['wind'])].append(r)
    values={}
    for key,vals in grouped.items():
        hit=[r for r in vals if r['detected']];errors=[r['location_error_m'] for r in hit if r['location_error_m'] is not None]
        values[key]={'detected':len(hit)>=2,'error_m':float(np.median(errors)) if len(hit)>=2 and errors else None,
                     'correct_component':sum(r['correct_component'] for r in hit)>=2,'noise_hits':len(hit)}
    return values


def stats(values):
    errors=[v['error_m'] for v in values.values() if v['detected'] and v['error_m'] is not None]
    return {'conditions':len(values),'detected':sum(v['detected'] for v in values.values()),'localized_conditions':len(errors),
            'mean_error_detected_m':float(np.mean(errors)) if errors else None,'median_error_detected_m':float(np.median(errors)) if errors else None,
            'within_1m_all_conditions':sum(e<=1 for e in errors),'correct_component':sum(v['correct_component'] for v in values.values())}


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--partial',action='store_true');args=parser.parse_args()
    facilities=list(LABELS);summaries=[];mobility=[];details=[];deltas=[];pending=[];evidence={};raw_count=0
    definitions=json.loads((BASE/'datasets.json').read_text())
    for facility in facilities:
        datasets={};data={}
        for variant in ('baseline','improved'):
            out=Path(definitions[facility][variant])
            if not (out/'gas-results.json').exists():pending.append(facility+'/'+variant);continue
            rows=json.loads((out/'gas-results.json').read_text())
            expected=936 if facility=='congested_plant' else 312
            if len(rows)!=expected:pending.append(facility+'/'+variant);continue
            datasets[variant]=out;data[variant]=rows;raw_count+=len(rows)
        if len(data)<2:continue
        evidence[facility]={v:str(p) for v,p in datasets.items()}
        floors=('ground','mid','upper') if facility=='congested_plant' else ('ground',)
        for floor in floors:
            for robot in ('go2','g1'):
                for variant,out in datasets.items():
                    runs=[json.loads((out/f'{robot}-matched_{floor}-rep{k}.json').read_text()) for k in range(3)]
                    mobility.append({'facility':facility,'floor':floor,'robot':robot,'variant':variant,'completed':sum(r['status']=='completed' for r in runs),'trials':3,
                                     'statuses':dict(Counter(r['status'] for r in runs)),'median_duration_s':float(np.median([r['simulated_seconds'] for r in runs])),
                                     'median_travel_m':float(np.median([r['travel_m'] for r in runs]))})
                for sensor in ('point','tdlas'):
                    reduced={}
                    for variant,rows in data.items():
                        wanted=[r for r in rows if r['robot']==robot and r['floor']==floor and r['sensor']==sensor and r['source_id']]
                        values=reduce(wanted);assert len(values)==24;reduced[variant]=values
                        noleak=[r for r in rows if r['robot']==robot and r['floor']==floor and r['sensor']==sensor and not r['source_id']]
                        record={'facility':facility,'floor':floor,'robot':robot,'sensor':sensor,'variant':variant,**stats(values),
                                'false_alarms':sum(r['detected'] for r in noleak),'no_leak_noise_rows':len(noleak),
                                'observed_seconds':wanted[0]['observed_seconds'],'mobility_status':wanted[0]['mobility_status']}
                        summaries.append(record)
                        for (scenario,wind),value in values.items():details.append({'facility':facility,'floor':floor,'robot':robot,'sensor':sensor,'variant':variant,'scenario':scenario,'wind':wind,**value})
                    a,b=[stats(reduced[v]) for v in ('baseline','improved')]
                    common=[key for key in reduced['baseline'] if reduced['baseline'][key]['detected'] and reduced['improved'][key]['detected'] and reduced['baseline'][key]['error_m'] is not None and reduced['improved'][key]['error_m'] is not None]
                    deltas.append({'facility':facility,'floor':floor,'robot':robot,'sensor':sensor,'detected_change':b['detected']-a['detected'],
                                   'within_1m_change':b['within_1m_all_conditions']-a['within_1m_all_conditions'],'both_detected_conditions':len(common),
                                   'mean_error_baseline_on_common_m':float(np.mean([reduced['baseline'][k]['error_m'] for k in common])) if common else None,
                                   'mean_error_improved_on_common_m':float(np.mean([reduced['improved'][k]['error_m'] for k in common])) if common else None})
    if pending and not args.partial:raise RuntimeError('Incomplete: '+str(pending))
    result={'scope':'Gas pipelines and diverse gas facilities; congested plant is one stress case.','facilities':facilities,'completed_facilities':list(evidence),
            'pending':pending,'sensor_summary':summaries,'mobility_summary':mobility,'deltas':deltas,'evidence_paths':evidence,'raw_sensor_rows_analyzed':raw_count,
            'limitations':['Synthetic facilities and potential-flow/GADEN transport, not field-calibrated performance.',
                           'Different facility source coordinates/catalogues and 0.10/0.20m grids; do not pool into a single real-world detection rate.',
                           'Three sensor-noise seeds share one forward field per source/wind. Conditional errors exclude missed cases.']}
    (BASE/('partial-summary.json' if pending else 'comparison-summary.json')).write_text(json.dumps(result,indent=2))
    if pending:print(json.dumps({'complete':list(evidence),'pending':pending}));return
    for name,rows in [('sensor-summary.csv',summaries),('mobility-summary.csv',mobility),('case-comparison.csv',details),('improvement-deltas.csv',deltas)]:
        with (BASE/name).open('w',newline='',encoding='utf-8-sig') as stream:
            writer=csv.DictWriter(stream,fieldnames=list(rows[0]));writer.writeheader();writer.writerows(rows)
    # Ground detection by separate fixture; no pooled performance score.
    fig,axes=plt.subplots(2,3,figsize=(16,8),sharey=True)
    for ax,facility in zip(axes.flat,facilities):
        x=np.arange(4);labels=[];vals=[[],[]]
        for robot in ('go2','g1'):
            for sensor in ('point','tdlas'):
                labels.append(robot.upper()+'\n'+sensor)
                for j,variant in enumerate(('baseline','improved')):
                    vals[j].append(next(v['detected'] for v in summaries if v['facility']==facility and v['floor']=='ground' and v['robot']==robot and v['sensor']==sensor and v['variant']==variant))
        ax.bar(x-.18,vals[0],.35,label='Baseline',color='#7c8b9b');ax.bar(x+.18,vals[1],.35,label='Revised',color='#278b86')
        ax.set_xticks(x,labels);ax.set_title(LABELS[facility]);ax.set_ylim(0,24);ax.grid(axis='y',alpha=.2);ax.set_ylabel('Detected / 24');ax.legend(fontsize=8)
    fig.suptitle('Facility-specific fixed-route sensing comparison; do not interpret as product rankings')
    fig.tight_layout();fig.savefig(BASE/'facility-detection-comparison.png',dpi=160);plt.close(fig)
    print(json.dumps({'completed_facilities':len(evidence),'sensor_summary_rows':len(summaries),'raw_rows':raw_count,
                      'pipeline':[x for x in summaries if x['facility']=='gas_pipeline']}),flush=True)


if __name__=='__main__':main()
