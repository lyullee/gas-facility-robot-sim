"""Public API behavior: independent data input, subset denominators, safe output."""
import copy
from pathlib import Path
import tempfile
import unittest
from gas_facility_robot_sim import facility_catalog, load_trials, summarize_trials, write_report


class PublicAPITests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.records = load_trials()

    def test_bundled_archive_agrees_with_condition_export(self):
        from test_archived_results import ArchivedResultTests
        ArchivedResultTests.setUpClass()
        expected = sum(r['fixed_detected'] == 'True' for r in ArchivedResultTests.rows if r['channel'] == 'fused')
        self.assertEqual(summarize_trials(self.records)['majority_fused_detected']['fixed'], expected)

    def test_incomplete_noise_group_does_not_become_majority_condition(self):
        result = summarize_trials(self.records[:1])
        self.assertEqual(result['paired_comparisons'], 1)
        self.assertEqual(result['majority_detection_conditions'], 0)
        self.assertEqual(result['incomplete_noise_groups'], 1)

    def test_duplicate_trial_is_rejected(self):
        with self.assertRaisesRegex(ValueError, 'Duplicate'):
            summarize_trials([self.records[0], self.records[0]])

    def test_missing_estimate_is_not_replaced_with_zero(self):
        row = copy.deepcopy(self.records[0])
        row['fixed']['sensors']['fused']['location_error_m'] = None
        result = summarize_trials([row])
        self.assertEqual(result['common_detected_trial_count'], 0)
        self.assertIsNone(result['trial_weighted_endpoint_means_m']['fixed'])

    def test_nonfinite_position_error_is_rejected(self):
        row = copy.deepcopy(self.records[0])
        row['fixed']['sensors']['fused']['location_error_m'] = float('nan')
        with self.assertRaisesRegex(ValueError, 'finite'):
            summarize_trials([row])

    def test_pipeline_subset_retains_worse_adaptive_errors(self):
        rows = summarize_trials(r for r in self.records if r['facility'] == 'gas_pipeline')['by_facility_robot']
        self.assertEqual(len(rows), 2)
        for row in rows:
            self.assertGreater(row['adaptive_endpoint_error_m'], row['fixed_endpoint_error_m'])

    def test_five_facilities_have_twelve_sources_and_real_scene_paths(self):
        catalog = facility_catalog()
        self.assertEqual(len(catalog), 5)
        for entry in catalog:
            self.assertEqual(len(entry['sources']), 12)
            self.assertTrue(Path(entry['scene_path']).is_file())

    def test_offline_report_is_self_contained_attributed_and_preserves_existing_files(self):
        with tempfile.TemporaryDirectory() as folder:
            target = Path(folder) / 'report.html'
            write_report(target)
            html = target.read_text(encoding='utf-8')
            self.assertEqual(html.count('data:image/png;base64,'), 15)
            self.assertIn('No new physics or training', html)
            self.assertIn('HangZhou YuShu', html)
            with self.assertRaises(FileExistsError):
                write_report(target)
