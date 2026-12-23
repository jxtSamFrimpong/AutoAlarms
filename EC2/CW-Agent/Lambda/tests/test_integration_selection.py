"""
Integration tests for monitoring selection criteria using moto.

These tests create mock EC2 instances with specific tags via the real boto3 API
(intercepted by moto) and verify that MonitoringEligibilityChecker makes the correct
decisions about Datadog and CloudWatch alarm setup.

Requirements:
    pip install moto[ec2]   # or:  pip install -r requirements-dev.txt

Run:
    python -m pytest tests/test_integration_selection.py -v
"""

import json
import os
import sys
import unittest

import boto3
from moto import mock_aws

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from monitoring_eligibility import MonitoringEligibilityChecker

REGION = 'eu-west-1'
AMI_ID = 'ami-12345678'


@mock_aws
class TestSelectionCriteriaIntegration(unittest.TestCase):
    """
    Each test:
      1. Creates one or more mock EC2 instances with specific tags.
      2. Runs MonitoringEligibilityChecker.check_for_instance() using the mocked EC2 client.
      3. Asserts that the returned InstanceMonitoringConfig matches expectations.

    This exercises the full tag-fetch → decision path, not just tag-matching logic in isolation.
    """

    def setUp(self):
        self.ec2 = boto3.client('ec2', region_name=REGION)
        for var in ('DATADOG_EXCLUSION_TAGS', 'ALARM_EXCLUSION_TAGS'):
            os.environ.pop(var, None)

    def tearDown(self):
        for var in ('DATADOG_EXCLUSION_TAGS', 'ALARM_EXCLUSION_TAGS'):
            os.environ.pop(var, None)

    def _create_instance(self, tags: list) -> str:
        kwargs = dict(ImageId=AMI_ID, MinCount=1, MaxCount=1)
        if tags:
            kwargs['TagSpecifications'] = [{'ResourceType': 'instance', 'Tags': tags}]
        return self.ec2.run_instances(**kwargs)['Instances'][0]['InstanceId']

    def _check(self, instance_id: str):
        return MonitoringEligibilityChecker().check_for_instance(instance_id, ec2_client=self.ec2)

    # ------------------------------------------------------------------ #
    # CloudWatch agent is always installed                                 #
    # ------------------------------------------------------------------ #

    def test_cloudwatch_agent_always_true_even_when_both_excluded(self):
        os.environ['DATADOG_EXCLUSION_TAGS'] = json.dumps({'Environment': ['dev']})
        os.environ['ALARM_EXCLUSION_TAGS'] = json.dumps({'Environment': ['dev']})
        iid = self._create_instance([{'Key': 'Environment', 'Value': 'dev'}])
        config = self._check(iid)
        self.assertTrue(config.install_cloudwatch)

    # ------------------------------------------------------------------ #
    # Datadog exclusion                                                    #
    # ------------------------------------------------------------------ #

    def test_datadog_excluded_for_eks_node_via_wildcard(self):
        """Any instance with an eks:cluster-name tag should skip Datadog."""
        os.environ['DATADOG_EXCLUSION_TAGS'] = json.dumps({'eks:cluster-name': ['*']})
        iid = self._create_instance([
            {'Key': 'Name', 'Value': 'eks-worker'},
            {'Key': 'eks:cluster-name', 'Value': 'prod-cluster'},
        ])
        config = self._check(iid)
        self.assertFalse(config.install_datadog)
        self.assertTrue(config.create_alarms)    # alarm filter untouched
        self.assertTrue(config.install_cloudwatch)

    def test_datadog_included_for_non_eks_instance(self):
        os.environ['DATADOG_EXCLUSION_TAGS'] = json.dumps({'eks:cluster-name': ['*']})
        iid = self._create_instance([
            {'Key': 'Name', 'Value': 'api-server'},
            {'Key': 'Environment', 'Value': 'prod'},
        ])
        self.assertTrue(self._check(iid).install_datadog)

    def test_datadog_excluded_for_dev_environment(self):
        os.environ['DATADOG_EXCLUSION_TAGS'] = json.dumps({'Environment': ['dev', 'test']})
        iid = self._create_instance([{'Key': 'Environment', 'Value': 'dev'}])
        self.assertFalse(self._check(iid).install_datadog)

    def test_datadog_included_for_prod_environment(self):
        os.environ['DATADOG_EXCLUSION_TAGS'] = json.dumps({'Environment': ['dev', 'test']})
        iid = self._create_instance([{'Key': 'Environment', 'Value': 'prod'}])
        self.assertTrue(self._check(iid).install_datadog)

    def test_datadog_case_insensitive_match(self):
        """Tag value 'DEV' should match filter value 'dev'."""
        os.environ['DATADOG_EXCLUSION_TAGS'] = json.dumps({'Environment': ['dev']})
        iid = self._create_instance([{'Key': 'Environment', 'Value': 'DEV'}])
        self.assertFalse(self._check(iid).install_datadog)

    # ------------------------------------------------------------------ #
    # Alarm exclusion                                                      #
    # ------------------------------------------------------------------ #

    def test_alarms_excluded_for_asg_instance_via_wildcard(self):
        """ASG instances (any group name) should skip alarm creation."""
        os.environ['ALARM_EXCLUSION_TAGS'] = json.dumps({'aws:autoscaling:groupName': ['*']})
        iid = self._create_instance([
            {'Key': 'Name', 'Value': 'asg-node'},
            {'Key': 'aws:autoscaling:groupName', 'Value': 'prod-web-asg'},
        ])
        config = self._check(iid)
        self.assertFalse(config.create_alarms)
        self.assertTrue(config.install_datadog)  # DD filter untouched
        self.assertTrue(config.install_cloudwatch)

    def test_alarms_included_for_standalone_instance(self):
        os.environ['ALARM_EXCLUSION_TAGS'] = json.dumps({'aws:autoscaling:groupName': ['*']})
        iid = self._create_instance([
            {'Key': 'Name', 'Value': 'standalone-server'},
            {'Key': 'Environment', 'Value': 'prod'},
        ])
        self.assertTrue(self._check(iid).create_alarms)

    def test_alarms_excluded_for_specific_eks_cluster(self):
        os.environ['ALARM_EXCLUSION_TAGS'] = json.dumps({'eks:cluster-name': ['example-cluster']})
        iid = self._create_instance([{'Key': 'eks:cluster-name', 'Value': 'example-cluster'}])
        self.assertFalse(self._check(iid).create_alarms)

    def test_alarms_included_for_different_eks_cluster(self):
        os.environ['ALARM_EXCLUSION_TAGS'] = json.dumps({'eks:cluster-name': ['example-cluster']})
        iid = self._create_instance([{'Key': 'eks:cluster-name', 'Value': 'ProductionCluster'}])
        self.assertTrue(self._check(iid).create_alarms)

    # ------------------------------------------------------------------ #
    # Independence of the two filters                                      #
    # ------------------------------------------------------------------ #

    def test_both_excluded_when_both_tags_present(self):
        os.environ['DATADOG_EXCLUSION_TAGS'] = json.dumps({'SkipDD': ['true']})
        os.environ['ALARM_EXCLUSION_TAGS'] = json.dumps({'SkipAlarms': ['true']})
        iid = self._create_instance([
            {'Key': 'SkipDD', 'Value': 'true'},
            {'Key': 'SkipAlarms', 'Value': 'true'},
        ])
        config = self._check(iid)
        self.assertFalse(config.install_datadog)
        self.assertFalse(config.create_alarms)
        self.assertTrue(config.install_cloudwatch)

    def test_only_datadog_excluded(self):
        os.environ['DATADOG_EXCLUSION_TAGS'] = json.dumps({'SkipDD': ['true']})
        os.environ['ALARM_EXCLUSION_TAGS'] = json.dumps({'SkipAlarms': ['true']})
        iid = self._create_instance([{'Key': 'SkipDD', 'Value': 'true'}])
        config = self._check(iid)
        self.assertFalse(config.install_datadog)
        self.assertTrue(config.create_alarms)

    def test_only_alarms_excluded(self):
        os.environ['DATADOG_EXCLUSION_TAGS'] = json.dumps({'SkipDD': ['true']})
        os.environ['ALARM_EXCLUSION_TAGS'] = json.dumps({'SkipAlarms': ['true']})
        iid = self._create_instance([{'Key': 'SkipAlarms', 'Value': 'true'}])
        config = self._check(iid)
        self.assertTrue(config.install_datadog)
        self.assertFalse(config.create_alarms)

    # ------------------------------------------------------------------ #
    # Edge cases                                                           #
    # ------------------------------------------------------------------ #

    def test_no_filters_gives_full_monitoring(self):
        iid = self._create_instance([{'Key': 'Environment', 'Value': 'prod'}])
        config = self._check(iid)
        self.assertTrue(config.install_cloudwatch)
        self.assertTrue(config.install_datadog)
        self.assertTrue(config.create_alarms)

    def test_instance_with_no_tags_gets_full_monitoring(self):
        iid = self._create_instance([])
        config = self._check(iid)
        self.assertTrue(config.install_cloudwatch)
        self.assertTrue(config.install_datadog)
        self.assertTrue(config.create_alarms)

    def test_wildcard_does_not_match_absent_tag_key(self):
        """Wildcard only fires when the tag KEY exists on the instance."""
        os.environ['DATADOG_EXCLUSION_TAGS'] = json.dumps({'eks:cluster-name': ['*']})
        iid = self._create_instance([{'Key': 'Name', 'Value': 'regular-server'}])
        self.assertTrue(self._check(iid).install_datadog)

    def test_multiple_exclusion_keys_any_match_is_sufficient(self):
        os.environ['DATADOG_EXCLUSION_TAGS'] = json.dumps({
            'eks:cluster-name': ['*'],
            'Environment': ['dev', 'test'],
        })
        # Matches on Environment only
        iid = self._create_instance([{'Key': 'Environment', 'Value': 'test'}])
        self.assertFalse(self._check(iid).install_datadog)

    def test_real_world_scenario_eks_no_dd_no_alarms(self):
        """
        EKS nodes: skip Datadog (noisy), skip alarms (managed by k8s tooling).
        CW agent still runs for baseline metrics.
        """
        os.environ['DATADOG_EXCLUSION_TAGS'] = json.dumps({'eks:cluster-name': ['*']})
        os.environ['ALARM_EXCLUSION_TAGS'] = json.dumps({'eks:cluster-name': ['*']})
        iid = self._create_instance([
            {'Key': 'eks:cluster-name', 'Value': 'prod-cluster'},
            {'Key': 'eks:nodegroup-name', 'Value': 'workers'},
        ])
        config = self._check(iid)
        self.assertTrue(config.install_cloudwatch)
        self.assertFalse(config.install_datadog)
        self.assertFalse(config.create_alarms)

    def test_real_world_scenario_asg_dd_yes_alarms_no(self):
        """
        ASG instances: keep Datadog for APM, skip per-instance CW alarms (too many).
        """
        os.environ['ALARM_EXCLUSION_TAGS'] = json.dumps({'aws:autoscaling:groupName': ['*']})
        iid = self._create_instance([
            {'Key': 'Name', 'Value': 'web-asg-node'},
            {'Key': 'aws:autoscaling:groupName', 'Value': 'web-prod-asg'},
            {'Key': 'Environment', 'Value': 'prod'},
        ])
        config = self._check(iid)
        self.assertTrue(config.install_cloudwatch)
        self.assertTrue(config.install_datadog)
        self.assertFalse(config.create_alarms)


if __name__ == '__main__':
    unittest.main()
