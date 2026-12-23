"""
Unit tests for MonitoringEligibilityChecker.

Covers:
  - Datadog exclusion via DATADOG_EXCLUSION_TAGS
  - Alarm exclusion via ALARM_EXCLUSION_TAGS
  - CloudWatch agent always installed
  - Wildcard matching
  - Case-insensitive value matching
  - Independent exclusion filters
  - Edge cases (empty tags, bad JSON, missing keys)
"""

import json
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from monitoring_eligibility import InstanceMonitoringConfig, MonitoringEligibilityChecker


class TestInstanceMonitoringConfig(unittest.TestCase):

    def test_cloudwatch_always_true(self):
        config = InstanceMonitoringConfig(install_datadog=False, create_alarms=False)
        self.assertTrue(config.install_cloudwatch)

    def test_full_monitoring(self):
        config = InstanceMonitoringConfig(install_datadog=True, create_alarms=True)
        self.assertTrue(config.install_cloudwatch)
        self.assertTrue(config.install_datadog)
        self.assertTrue(config.create_alarms)

    def test_datadog_only_excluded(self):
        config = InstanceMonitoringConfig(install_datadog=False, create_alarms=True)
        self.assertTrue(config.install_cloudwatch)
        self.assertFalse(config.install_datadog)
        self.assertTrue(config.create_alarms)

    def test_alarms_only_excluded(self):
        config = InstanceMonitoringConfig(install_datadog=True, create_alarms=False)
        self.assertTrue(config.install_cloudwatch)
        self.assertTrue(config.install_datadog)
        self.assertFalse(config.create_alarms)

    def test_both_excluded(self):
        config = InstanceMonitoringConfig(install_datadog=False, create_alarms=False)
        self.assertTrue(config.install_cloudwatch)
        self.assertFalse(config.install_datadog)
        self.assertFalse(config.create_alarms)


class TestMonitoringEligibilityChecker(unittest.TestCase):

    ENV_VARS = ('DATADOG_EXCLUSION_TAGS', 'ALARM_EXCLUSION_TAGS')

    def setUp(self):
        for var in self.ENV_VARS:
            os.environ.pop(var, None)

    def tearDown(self):
        for var in self.ENV_VARS:
            os.environ.pop(var, None)

    # --- Defaults ---

    def test_no_filters_all_monitoring_enabled(self):
        checker = MonitoringEligibilityChecker()
        config = checker.check([{'Key': 'Name', 'Value': 'any-instance'}], 'i-001')
        self.assertTrue(config.install_cloudwatch)
        self.assertTrue(config.install_datadog)
        self.assertTrue(config.create_alarms)

    def test_empty_tag_list_full_monitoring(self):
        checker = MonitoringEligibilityChecker()
        config = checker.check([], 'i-001')
        self.assertTrue(config.install_cloudwatch)
        self.assertTrue(config.install_datadog)
        self.assertTrue(config.create_alarms)

    # --- Datadog exclusion ---

    def test_datadog_excluded_on_matching_tag_value(self):
        os.environ['DATADOG_EXCLUSION_TAGS'] = json.dumps({'Environment': ['dev', 'test']})
        checker = MonitoringEligibilityChecker()
        config = checker.check([{'Key': 'Environment', 'Value': 'dev'}], 'i-001')
        self.assertFalse(config.install_datadog)
        self.assertTrue(config.create_alarms)
        self.assertTrue(config.install_cloudwatch)

    def test_datadog_not_excluded_on_non_matching_value(self):
        os.environ['DATADOG_EXCLUSION_TAGS'] = json.dumps({'Environment': ['dev', 'test']})
        checker = MonitoringEligibilityChecker()
        config = checker.check([{'Key': 'Environment', 'Value': 'prod'}], 'i-001')
        self.assertTrue(config.install_datadog)

    def test_datadog_not_excluded_when_tag_key_absent(self):
        os.environ['DATADOG_EXCLUSION_TAGS'] = json.dumps({'Environment': ['dev']})
        checker = MonitoringEligibilityChecker()
        config = checker.check([{'Key': 'Name', 'Value': 'some-instance'}], 'i-001')
        self.assertTrue(config.install_datadog)

    # --- Alarm exclusion ---

    def test_alarms_excluded_on_matching_tag_value(self):
        os.environ['ALARM_EXCLUSION_TAGS'] = json.dumps({'Environment': ['dev', 'test']})
        checker = MonitoringEligibilityChecker()
        config = checker.check([{'Key': 'Environment', 'Value': 'test'}], 'i-001')
        self.assertFalse(config.create_alarms)
        self.assertTrue(config.install_datadog)
        self.assertTrue(config.install_cloudwatch)

    def test_alarms_not_excluded_on_non_matching_value(self):
        os.environ['ALARM_EXCLUSION_TAGS'] = json.dumps({'Environment': ['dev']})
        checker = MonitoringEligibilityChecker()
        config = checker.check([{'Key': 'Environment', 'Value': 'prod'}], 'i-001')
        self.assertTrue(config.create_alarms)

    # --- Wildcard matching ---

    def test_wildcard_excludes_datadog_for_any_tag_value(self):
        os.environ['DATADOG_EXCLUSION_TAGS'] = json.dumps({'eks:cluster-name': ['*']})
        checker = MonitoringEligibilityChecker()
        config = checker.check([{'Key': 'eks:cluster-name', 'Value': 'any-cluster-name'}], 'i-001')
        self.assertFalse(config.install_datadog)

    def test_wildcard_excludes_alarms_for_any_asg_name(self):
        os.environ['ALARM_EXCLUSION_TAGS'] = json.dumps({'aws:autoscaling:groupName': ['*']})
        checker = MonitoringEligibilityChecker()
        config = checker.check([{'Key': 'aws:autoscaling:groupName', 'Value': 'prod-web-asg'}], 'i-001')
        self.assertFalse(config.create_alarms)

    def test_wildcard_does_not_match_missing_tag_key(self):
        os.environ['DATADOG_EXCLUSION_TAGS'] = json.dumps({'eks:cluster-name': ['*']})
        checker = MonitoringEligibilityChecker()
        config = checker.check([{'Key': 'Name', 'Value': 'standalone-server'}], 'i-001')
        self.assertTrue(config.install_datadog)

    def test_only_exact_asterisk_is_wildcard(self):
        # Patterns like "prod*" are not glob patterns — only exactly ["*"] is a wildcard
        os.environ['DATADOG_EXCLUSION_TAGS'] = json.dumps({'Environment': ['prod*']})
        checker = MonitoringEligibilityChecker()
        config = checker.check([{'Key': 'Environment', 'Value': 'production'}], 'i-001')
        self.assertTrue(config.install_datadog)

    # --- Case insensitivity ---

    def test_tag_value_matching_is_case_insensitive(self):
        os.environ['DATADOG_EXCLUSION_TAGS'] = json.dumps({'Environment': ['dev']})
        checker = MonitoringEligibilityChecker()
        config = checker.check([{'Key': 'Environment', 'Value': 'DEV'}], 'i-001')
        self.assertFalse(config.install_datadog)

    def test_mixed_case_tag_value(self):
        os.environ['ALARM_EXCLUSION_TAGS'] = json.dumps({'Environment': ['test']})
        checker = MonitoringEligibilityChecker()
        config = checker.check([{'Key': 'Environment', 'Value': 'Test'}], 'i-001')
        self.assertFalse(config.create_alarms)

    # --- Independence of the two filters ---

    def test_datadog_and_alarm_exclusions_are_independent(self):
        os.environ['DATADOG_EXCLUSION_TAGS'] = json.dumps({'SkipDD': ['true']})
        os.environ['ALARM_EXCLUSION_TAGS'] = json.dumps({'SkipAlarms': ['true']})
        checker = MonitoringEligibilityChecker()

        # Both tags present → both excluded
        both = [{'Key': 'SkipDD', 'Value': 'true'}, {'Key': 'SkipAlarms', 'Value': 'true'}]
        config = checker.check(both, 'i-001')
        self.assertFalse(config.install_datadog)
        self.assertFalse(config.create_alarms)

        # Only DD tag → only DD excluded
        dd_only = [{'Key': 'SkipDD', 'Value': 'true'}]
        config = checker.check(dd_only, 'i-002')
        self.assertFalse(config.install_datadog)
        self.assertTrue(config.create_alarms)

        # Only alarm tag → only alarms excluded
        alarm_only = [{'Key': 'SkipAlarms', 'Value': 'true'}]
        config = checker.check(alarm_only, 'i-003')
        self.assertTrue(config.install_datadog)
        self.assertFalse(config.create_alarms)

    def test_same_tag_can_exclude_both_independently(self):
        os.environ['DATADOG_EXCLUSION_TAGS'] = json.dumps({'Environment': ['dev']})
        os.environ['ALARM_EXCLUSION_TAGS'] = json.dumps({'Environment': ['dev']})
        checker = MonitoringEligibilityChecker()
        config = checker.check([{'Key': 'Environment', 'Value': 'dev'}], 'i-001')
        self.assertFalse(config.install_datadog)
        self.assertFalse(config.create_alarms)
        self.assertTrue(config.install_cloudwatch)

    # --- Multiple filter keys (OR logic) ---

    def test_any_matching_key_triggers_exclusion(self):
        os.environ['DATADOG_EXCLUSION_TAGS'] = json.dumps({
            'eks:cluster-name': ['*'],
            'Environment': ['dev', 'test'],
        })
        checker = MonitoringEligibilityChecker()
        # Matches on Environment even though eks tag is absent
        config = checker.check([{'Key': 'Environment', 'Value': 'test'}], 'i-001')
        self.assertFalse(config.install_datadog)

    # --- Error handling ---

    def test_invalid_json_falls_back_to_empty_filter(self):
        os.environ['DATADOG_EXCLUSION_TAGS'] = 'not valid json {'
        checker = MonitoringEligibilityChecker()
        self.assertEqual(checker.datadog_exclusion_tags, {})
        config = checker.check([{'Key': 'Environment', 'Value': 'dev'}], 'i-001')
        self.assertTrue(config.install_datadog)

    def test_non_list_values_are_skipped(self):
        os.environ['DATADOG_EXCLUSION_TAGS'] = json.dumps({'Environment': 'dev'})  # string, not list
        checker = MonitoringEligibilityChecker()
        self.assertEqual(checker.datadog_exclusion_tags, {})

    def test_empty_json_object_is_no_filter(self):
        os.environ['DATADOG_EXCLUSION_TAGS'] = '{}'
        checker = MonitoringEligibilityChecker()
        config = checker.check([{'Key': 'Environment', 'Value': 'dev'}], 'i-001')
        self.assertTrue(config.install_datadog)


if __name__ == '__main__':
    unittest.main()
