"""Check scientific aggregation against a separately exported condition table."""
from collections import Counter
import csv
import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
from summarize_results import summarize


class ArchivedResultTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.summary = summarize()
        with (ROOT / 'data/results/condition-comparison.csv').open(encoding='utf-8-sig', newline='') as f:
            cls.rows = list(csv.DictReader(f))

    def test_majority_detection_against_independent_condition_export(self):
        fused = [r for r in self.rows if r['channel'] == 'fused']
        self.assertEqual(len(fused), 240)
        for mode in ('fixed', 'adaptive'):
            self.assertEqual(sum(r[mode + '_detected'] == 'True' for r in fused), self.summary['majority_fused_detected'][mode])

    def test_pipeline_deterioration_is_not_hidden(self):
        rows = [r for r in self.summary['by_facility_robot'] if r['facility'] == 'gas_pipeline']
        self.assertEqual(len(rows), 2)
        for row in rows:
            self.assertGreater(row['adaptive_endpoint_error_m'], row['fixed_endpoint_error_m'])
            self.assertGreater(row['adaptive_endpoint_error_m'], row['fixed_at_adaptive_end_error_m'])

    def test_episode_index_is_two_methods_per_pair_not_independent_worlds(self):
        with (ROOT / 'data/results/learning-episode-index.csv').open(encoding='utf-8-sig', newline='') as f:
            episodes = list(csv.DictReader(f))
        keys = [(r['facility'], r['robot'], r['scenario'], r['wind'], r['noise_seed']) for r in episodes]
        self.assertEqual(set(Counter(keys).values()), {2})
        self.assertEqual(len(set(keys)), 780)
        self.assertEqual({r['policy_training_ready'] for r in episodes}, {'False'})

    def test_summary_counts_against_saved_analysis(self):
        saved = json.loads((ROOT / 'data/results/comparison-summary.json').read_text())
        self.assertEqual(self.summary['procedure_confirmed'], saved['confirmed_approaches'])
        self.assertEqual(self.summary['verified_3d_approaches'], saved['verified_3d_approaches'])
        self.assertEqual(self.summary['positive_statuses'], saved['adaptive_status_counts'])


if __name__ == '__main__':
    unittest.main()
