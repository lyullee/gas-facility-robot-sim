import csv
import json
import numpy as np
from review_mobility import OUT


def main():
    sources=json.loads((OUT/'selected-sources.json').read_text());fixed=json.loads((OUT/'gas-results.json').read_text())
    adaptive={robot:json.loads((OUT/f'closedloop-{robot}-summary.json').read_text()) for robot in ('go2','g1')};rows=[]
    for source in sources:
        for wind in ('metec-se','metec-nw'):
            for robot in ('go2','g1'):
                row={'source_id':source['point_id'],'scenario':source['scenario'],'wind':wind,'robot':robot}
                current=next(r for r in adaptive[robot] if r['source_id']==source['point_id'] and r['wind']==wind)
                for sensor in ('point','tdlas'):
                    vals=[r for r in fixed if r['source_id']==source['point_id'] and r['wind']==wind and r['robot']==robot and r['floor']=='ground' and r['sensor']==sensor]
                    hit=[r for r in vals if r['detected']];errors=[r['location_error_m'] for r in hit if r['location_error_m'] is not None]
                    row[f'{sensor}_fixed_detected_majority']=len(hit)>=2
                    row[f'{sensor}_fixed_error_m_detected_only']=float(np.median(errors)) if len(hit)>=2 and errors else None
                    row[f'{sensor}_adaptive_detected_seed17']=current['sensors'][sensor]['detected']
                    row[f'{sensor}_adaptive_error_m_detected_only']=current['sensors'][sensor]['location_error_m']
                row['adaptive_mobility_status']=current['status'];row['retests_reached']=current['retests_reached'];rows.append(row)
    with (OUT/'case-comparison.csv').open('w',newline='',encoding='utf-8-sig') as stream:
        writer=csv.DictWriter(stream,fieldnames=list(rows[0]));writer.writeheader();writer.writerows(rows)
    print(json.dumps({'case_table_rows':len(rows),'missed_error_representation':'empty, never zero'}))


if __name__=='__main__':main()
