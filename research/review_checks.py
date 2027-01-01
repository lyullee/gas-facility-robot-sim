import ctypes as ct
import json
import numpy as np
from review_mobility import OUT,LOW,STEP,prepare
from review_wind import ReviewGas,potential_wind
from review_gas import WINDS,traces


def main():
    _,occupied=prepare();basis=potential_wind(occupied)
    sources=json.loads((OUT/"selected-sources.json").read_text());rows=[]
    # Independently verify the forward pipeline at every source for one wind.
    wind=np.array(WINDS["metec-se"]);field=basis["wx"]*wind[0]+basis["wy"]*wind[1]
    for windname,components in WINDS.items():
        wind=np.array(components);field=basis['wx']*wind[0]+basis['wy']*wind[1]
        for source in sources:
            q=np.array(source["effective_release_xyz_m"]);gas=ReviewGas(q,30.,occupied,field)
            try:
                gas.advance(600);near=float(gas.sample([q])[0])
                gas.lib.review_filament_count.argtypes=[ct.c_void_p];gas.lib.review_filament_count.restype=ct.c_int
                count=gas.lib.review_filament_count(gas.handle)
                index=tuple(np.floor((q-LOW)/STEP).astype(int));vel=field[index]
                row={"wind":windname,"scenario":source["scenario"],"free_source_cell":bool(not occupied[index]),"near_source_ppm_at_60s":near,
                     "live_filaments_at_60s":count,"local_wind_m_s":vel.tolist(),"source_offset_m":source["source_offset_m"]}
                rows.append(row)
            finally:gas.close()
    (OUT/"forward-pipeline-checks.json").write_text(json.dumps(rows,indent=2))
    wind=np.array(WINDS['metec-se']);field=basis['wx']*wind[0]+basis['wy']*wind[1]
    # Numerical line-integration sensitivity on a fixed GADEN snapshot.
    points=json.loads((OUT.parent/"leak-candidates.json").read_text())["points"]
    trace=next(t for t in traces(points,occupied) if t["id"]=="g1-ground")
    source=next(s for s in sources if s["scenario"]=="drain_ground")
    gas=ReviewGas(source["effective_release_xyz_m"],30.,occupied,field)
    try:
        gas.advance(1200);coarse=[];fine=[]
        for locations,weights in trace["beams"]:
            if not len(locations):continue
            coarse.append(float(weights@gas.sample(locations)))
            if len(locations)>1:
                direction=(locations[-1]-locations[0])/(len(locations)-1)
                refined=np.stack((locations-direction/4,locations+direction/4),axis=1).reshape(-1,3)
            else:refined=np.repeat(locations,2,axis=0)
            fine.append(float(np.full(len(refined),.05)@gas.sample(refined)))
        a=np.array(coarse);b=np.array(fine)
        report={"scenario":"drain_ground","snapshot_s":120,"rays_compared":len(a),"coarse_step_m":.1,"fine_step_m":.05,
                "max_absolute_ppm_m_difference":float(np.max(abs(a-b))),"max_coarse_ppm_m":float(a.max()),
                "classification_changes_at_5_ppm_m":int(np.sum((a>=5)!=(b>=5))),
                "scope":"Quadrature-only sensitivity; same 0.20 m geometry and wind, not mesh independence."}
        (OUT/"ray-integration-check.json").write_text(json.dumps(report,indent=2));print(json.dumps(report),flush=True)
    finally:gas.close()


if __name__=="__main__":main()
