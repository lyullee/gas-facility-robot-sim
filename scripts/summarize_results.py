"""Recalculate archived v6 aggregates without importing a simulator."""
from collections import Counter, defaultdict
import csv
import json
from pathlib import Path
import statistics

ROOT = Path(__file__).resolve().parents[1]
FACILITIES = ('gas_pipeline', 'regulation_metering', 'tank_storage', 'compression_station', 'vaporizer_supply')


def mean_finite(values):
    import math
    values = [x for x in values if x is not None and math.isfinite(x)]
    return statistics.mean(values) if values else None


def summarize(root=ROOT):
    records = json.loads((root / 'data/results/paired-results-enriched.json').read_text(encoding='utf-8-sig'))
    positive = [r for r in records if r['source_id'] is not None]
    negative = [r for r in records if r['source_id'] is None]
    groups = defaultdict(list)
    for r in positive:
        groups[(r['facility'], r['robot'], r['scenario'], r['wind'])].append(r)
    majority = {}
    for mode in ('fixed', 'adaptive'):
        majority[mode] = sum(sum(r[mode]['sensors']['fused']['detected'] for r in g) >= 2 for g in groups.values())
    # Only pairs with finite estimates in both methods enter matched error means.
    common = [r for r in positive if all(r[m]['sensors']['fused']['location_error_m'] is not None for m in ('fixed', 'adaptive'))]
    by_robot = []
    for facility in FACILITIES:
        for robot in ('go2', 'g1'):
            subset = [r for r in common if r['facility'] == facility and r['robot'] == robot]
            by_robot.append({
                'facility': facility, 'robot': robot, 'common_detected_trials': len(subset),
                'fixed_endpoint_error_m': mean_finite(r['fixed']['sensors']['fused']['location_error_m'] for r in subset),
                'adaptive_endpoint_error_m': mean_finite(r['adaptive']['sensors']['fused']['location_error_m'] for r in subset),
                'fixed_at_adaptive_end_error_m': mean_finite(r['fixed']['fused_error_at_adaptive_end_m'] for r in subset),
            })
    with (root / 'data/results/learning-episode-index.csv').open(encoding='utf-8-sig', newline='') as f:
        episode_rows = sum(1 for _ in csv.DictReader(f))
    return {
        'paired_comparisons': len(records), 'positive_pairs': len(positive), 'negative_pairs': len(negative),
        'majority_detection_conditions': len(groups), 'majority_fused_detected': majority,
        'paired_alarm_mismatches': sum(r['fixed']['sensors']['fused']['alarm_s'] != r['adaptive']['sensors']['fused']['alarm_s'] for r in records),
        'procedure_confirmed': sum(r['adaptive']['status'] == 'approach_station_confirmed' for r in positive),
        'verified_3d_approaches': sum(bool(r['adaptive']['verified_resurvey_and_source_approach_3d']) for r in positive),
        'false_alarms': {m: sum(r[m]['sensors']['fused']['detected'] for r in negative) for m in ('fixed', 'adaptive')},
        'positive_statuses': dict(Counter(r['adaptive']['status'] for r in positive)),
        'common_detected_trial_count': len(common),
        'trial_weighted_endpoint_means_m': {m: mean_finite(r[m]['sensors']['fused']['location_error_m'] for r in common) for m in ('fixed', 'adaptive')},
        'trial_weighted_fixed_at_adaptive_end_mean_m': mean_finite(r['fixed']['fused_error_at_adaptive_end_m'] for r in common),
        'by_facility_robot': by_robot,
        'episode_index_rows': episode_rows,
    }


if __name__ == '__main__':
    print(json.dumps(summarize(), ensure_ascii=False, indent=2))
