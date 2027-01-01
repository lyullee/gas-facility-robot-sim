"""Run after installation; works outside a source checkout, with no gas engine."""
from gas_facility_robot_sim import load_trials, summarize_trials

records = load_trials()
result = summarize_trials(records)
print(result['paired_comparisons'])           # 780
print(result['majority_fused_detected'])       # {'fixed': 224, 'adaptive': 224}
print(result['procedure_confirmed'])          # 632
print(result['verified_3d_approaches'])        # 441
for robot in ('go2', 'g1'):
    subset = [r for r in records if r['facility'] == 'gas_pipeline' and r['robot'] == robot]
    row = summarize_trials(subset)['by_facility_robot'][0]
    print(robot, row['fixed_endpoint_error_m'], row['adaptive_endpoint_error_m'])
