"""Analyze supplied v6-format paired records without a simulator or file I/O."""
from collections import Counter, defaultdict
import math
import statistics

FACILITIES = ('gas_pipeline', 'regulation_metering', 'tank_storage', 'compression_station', 'vaporizer_supply')


def _mean(values):
    values = [x for x in values if x is not None and math.isfinite(x)]
    return statistics.mean(values) if values else None


def summarize_trials(records):
    """Return JSON-compatible counts/errors for v6 records; never invent missing estimates.

    This accepts a complete archive or a unique subset, preserves paired/noise
    semantics, and counts majority conditions only when all three seeds exist.
    Error distances are metres; paired records are not independent environments.
    """
    records = list(records)
    seen = set()
    for r in records:
        if r['facility'] not in FACILITIES or r['robot'] not in ('go2', 'g1'):
            raise ValueError('Unsupported v6 facility or robot')
        key = tuple(r[k] for k in ('facility', 'robot', 'scenario', 'wind', 'seed'))
        if key in seen:
            raise ValueError('Duplicate paired-trial key')
        seen.add(key)
        if r['seed'] not in (17, 43, 89):
            raise ValueError('Unsupported v6 noise seed')
        for mode in ('fixed', 'adaptive'):
            error = r[mode]['sensors']['fused']['location_error_m']
            if error is not None and (isinstance(error, bool) or not isinstance(error, (int, float)) or not math.isfinite(error) or error < 0):
                raise ValueError('Location errors must be finite nonnegative metres or None')
    positive = [r for r in records if r['source_id'] is not None]
    negative = [r for r in records if r['source_id'] is None]
    groups = defaultdict(list)
    for r in positive:
        groups[tuple(r[k] for k in ('facility', 'robot', 'scenario', 'wind'))].append(r)
    complete = [g for g in groups.values() if {r['seed'] for r in g} == {17, 43, 89}]
    common = [r for r in positive if all(r[m]['sensors']['fused']['location_error_m'] is not None for m in ('fixed', 'adaptive'))]
    by_robot = []
    for facility in FACILITIES:
        for robot in ('go2', 'g1'):
            subset = [r for r in common if r['facility'] == facility and r['robot'] == robot]
            if not any(r['facility'] == facility and r['robot'] == robot for r in records):
                continue
            by_robot.append({
                'facility': facility, 'robot': robot, 'common_detected_trials': len(subset),
                'fixed_endpoint_error_m': _mean(r['fixed']['sensors']['fused']['location_error_m'] for r in subset),
                'adaptive_endpoint_error_m': _mean(r['adaptive']['sensors']['fused']['location_error_m'] for r in subset),
                'fixed_at_adaptive_end_error_m': _mean(r['fixed']['fused_error_at_adaptive_end_m'] for r in subset),
            })
    return {
        'paired_comparisons': len(records), 'positive_pairs': len(positive), 'negative_pairs': len(negative),
        'majority_detection_conditions': len(complete), 'incomplete_noise_groups': len(groups) - len(complete),
        'majority_fused_detected': {m: sum(sum(r[m]['sensors']['fused']['detected'] for r in g) >= 2 for g in complete) for m in ('fixed', 'adaptive')},
        'paired_alarm_mismatches': sum(r['fixed']['sensors']['fused']['alarm_s'] != r['adaptive']['sensors']['fused']['alarm_s'] for r in records),
        'procedure_confirmed': sum(r['adaptive']['status'] == 'approach_station_confirmed' for r in positive),
        'verified_3d_approaches': sum(bool(r['adaptive']['verified_resurvey_and_source_approach_3d']) for r in positive),
        'false_alarms': {m: sum(r[m]['sensors']['fused']['detected'] for r in negative) for m in ('fixed', 'adaptive')},
        'positive_statuses': dict(Counter(r['adaptive']['status'] for r in positive)),
        'common_detected_trial_count': len(common),
        'trial_weighted_endpoint_means_m': {m: _mean(r[m]['sensors']['fused']['location_error_m'] for r in common) for m in ('fixed', 'adaptive')},
        'trial_weighted_fixed_at_adaptive_end_mean_m': _mean(r['fixed']['fused_error_at_adaptive_end_m'] for r in common),
        'by_facility_robot': by_robot,
    }
