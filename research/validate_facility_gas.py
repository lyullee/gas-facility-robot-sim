import ctypes as ct
import json
import numpy as np
from review_mobility import ROOT,OUT,LOW,STEP,prepare
from review_wind import ReviewGas,potential_wind
from review_gas import WINDS,traces


def main():
    _,occupied=prepare();basis=potential_wind(occupied);sources=json.loads((OUT/'selected-sources.json').read_text());records=[]
    for windname,wind in WINDS.items():
        field=basis['wx']*wind[0]+basis['wy']*wind[1]
        for source in sources:
            q=np.array(source['effective_release_xyz_m']);index=tuple(np.floor((q-LOW)/STEP).astype(int));gas=ReviewGas(q,30,occupied,field)
            try:
                gas.advance(600);near=float(gas.sample([q])[0]);gas.lib.review_filament_count.argtypes=[ct.c_void_p];gas.lib.review_filament_count.restype=ct.c_int
                records.append({'scenario':source['scenario'],'wind':windname,'free_source_cell':bool(not occupied[index]),'near_source_ppm':near,
                                'live_filaments':gas.lib.review_filament_count(gas.handle),'source_offset_m':source['source_offset_m']})
            finally:gas.close()
    (OUT/'forward-pipeline-checks.json').write_text(json.dumps(records,indent=2))
    assert len(records)==24 and all(r['free_source_cell'] and r['near_source_ppm']>0 and r['live_filaments']>0 for r in records)
    # Select the largest recorded laser signal to test integration in a strong
    # gradient, not to alter detector settings or choose easy leak cases.
    results=json.loads((OUT/'gas-results.json').read_text());worst=max((r for r in results if r['sensor']=='tdlas' and r['source_id'] and r['seed']==17),key=lambda r:r['max_reading'])
    source=next(s for s in sources if s['point_id']==worst['source_id']);points=json.loads((ROOT/'leak-candidates.json').read_text())['points']
    trace=next(t for t in traces(points,occupied) if t['robot']==worst['robot'] and t['level']==worst['floor'])
    raw=np.load(OUT/f"gas-{source['scenario']}-{worst['wind']}.npz");readings=raw[trace['id']+'_beam'];k=int(np.argmax(readings));elapsed=float(trace['beam_time'][k])
    wind=WINDS[worst['wind']];gas=ReviewGas(source['effective_release_xyz_m'],30,occupied,basis['wx']*wind[0]+basis['wy']*wind[1]);coarse=[];fine=[]
    try:
        gas.advance(round((60+elapsed)*10))
        for locations,weights in trace['beams']:
            coarse.append(float(weights@gas.sample(locations)));ds=float(weights[0])
            direction=(locations[-1]-locations[0])/(len(locations)-1) if len(locations)>1 else np.zeros(3)
            refined=np.stack([locations-direction/4,locations+direction/4],axis=1).reshape(-1,3)
            fine.append(float(np.full(len(refined),ds/2)@gas.sample(refined)))
    finally:gas.close()
    a=np.array(coarse);b=np.array(fine)
    check={'scenario':source['scenario'],'wind':worst['wind'],'snapshot_absolute_s':60+elapsed,'rays_compared':len(a),'coarse_step_m':min(.1,STEP/2),
           'fine_step_m':min(.1,STEP/2)/2,'max_absolute_ppm_m_difference':float(abs(a-b).max()),'classification_changes_at_5_ppm_m':int(np.sum((a>=5)!=(b>=5))),
           'scope':'Worst-signal selected case at one snapshot, quadrature sensitivity only. No geometry/wind grid independence or field validation.'}
    (OUT/'ray-integration-check.json').write_text(json.dumps(check,indent=2));print(json.dumps({'facility':ROOT.name,'positive_source_wind_checks':24,'quadrature':check}),flush=True)


if __name__=='__main__':main()
