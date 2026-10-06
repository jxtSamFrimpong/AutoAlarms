import unittest
from unittest.mock import Mock, patch, MagicMock
import sys
import os

# Add parent directory to path for imports
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from ssm_runc import SsmCommandRunner


class TestSsmCommandRunner(unittest.TestCase):
    """
    Unit tests for the SsmCommandRunner class, specifically for EKS tag checking.
    """

    def setUp(self):
        """Set up test fixtures."""
        # Mock environment variables
        self.env_patcher = patch.dict(os.environ, {
            'ACCOUNT_NAME': 'TestAccount',
            'CURRENT_AWS_REGION': 'us-east-1',
            'DD_API_KEY': 'test-api-key',
            'DD_SITE': 'datadoghq.com'
        })
        self.env_patcher.start()

        # Create instance with mocked AWS clients
        with patch('boto3.client'):
            self.ssm_runner = SsmCommandRunner()

    def tearDown(self):
        """Clean up after tests."""
        self.env_patcher.stop()

    def test_is_azpool_eks_instance_with_eks_cluster_name_tag(self):
        """Test detection of AZPoolCluster via eks:eks-cluster-name tag."""
        instance_tags = [
            {'Key': 'Name', 'Value': 'test-instance'},
            {'Key': 'eks:eks-cluster-name', 'Value': 'AZPoolCluster'},
            {'Key': 'Environment', 'Value': 'production'}
        ]

        result = self.ssm_runner._is_azpool_eks_instance(instance_tags)
        self.assertTrue(result, "Should detect AZPoolCluster via eks:eks-cluster-name tag")

    def test_is_azpool_eks_instance_with_cluster_name_tag(self):
        """Test detection of AZPoolCluster via eks:cluster-name tag."""
        instance_tags = [
            {'Key': 'Name', 'Value': 'test-instance'},
            {'Key': 'eks:cluster-name', 'Value': 'AZPoolCluster'},
            {'Key': 'Environment', 'Value': 'production'}
        ]

        result = self.ssm_runner._is_azpool_eks_instance(instance_tags)
        self.assertTrue(result, "Should detect AZPoolCluster via eks:cluster-name tag")

    def test_is_azpool_eks_instance_with_different_cluster(self):
        """Test that other EKS clusters are not detected as AZPoolCluster."""
        instance_tags = [
            {'Key': 'Name', 'Value': 'test-instance'},
            {'Key': 'eks:cluster-name', 'Value': 'OtherCluster'},
            {'Key': 'Environment', 'Value': 'production'}
        ]

        result = self.ssm_runner._is_azpool_eks_instance(instance_tags)
        self.assertFalse(result, "Should not detect other EKS clusters as AZPoolCluster")

    def test_is_azpool_eks_instance_with_no_eks_tags(self):
        """Test that instances without EKS tags are not detected."""
        instance_tags = [
            {'Key': 'Name', 'Value': 'test-instance'},
            {'Key': 'Environment', 'Value': 'production'},
            {'Key': 'aws:autoscaling:groupName', 'Value': 'test-asg'}
        ]

        result = self.ssm_runner._is_azpool_eks_instance(instance_tags)
        self.assertFalse(result, "Should not detect non-EKS instances")

    def test_is_azpool_eks_instance_with_empty_tags(self):
        """Test handling of empty tag list."""
        instance_tags = []

        result = self.ssm_runner._is_azpool_eks_instance(instance_tags)
        self.assertFalse(result, "Should handle empty tag list gracefully")

    def test_is_azpool_eks_instance_with_multiple_eks_tags(self):
        """Test that having multiple EKS tags still correctly identifies AZPoolCluster."""
        instance_tags = [
            {'Key': 'Name', 'Value': 'test-instance'},
            {'Key': 'eks:cluster-name', 'Value': 'AZPoolCluster'},
            {'Key': 'eks:nodegroup-name', 'Value': 'test-nodegroup'},
            {'Key': 'Environment', 'Value': 'production'}
        ]

        result = self.ssm_runner._is_azpool_eks_instance(instance_tags)
        self.assertTrue(result, "Should detect AZPoolCluster even with multiple EKS tags")

    def test_is_azpool_eks_instance_case_sensitive(self):
        """Test that the cluster name comparison is case-sensitive."""
        instance_tags = [
            {'Key': 'Name', 'Value': 'test-instance'},
            {'Key': 'eks:cluster-name', 'Value': 'azpoolcluster'},  # lowercase
            {'Key': 'Environment', 'Value': 'production'}
        ]

        result = self.ssm_runner._is_azpool_eks_instance(instance_tags)
        self.assertFalse(result, "Should be case-sensitive when comparing cluster names")

    @patch.object(SsmCommandRunner, 'get_instance_platform')
    @patch.object(SsmCommandRunner, 'get_instance_tags')
    @patch('ssm_runc.EC2MetadataCollector')
    def test_execute_ssm_command_skips_azpool_eks_instance(self, mock_collector, mock_get_tags, mock_get_platform):
        """Test that execute_ssm_command skips Datadog installation for AZPoolCluster instances."""
        # Mock instance is Linux platform
        mock_get_platform.return_value = 'Linux/UNIX'

        # Mock instance has AZPoolCluster tag
        mock_get_tags.return_value = [
            {'Key': 'Name', 'Value': 'eks-node'},
            {'Key': 'eks:cluster-name', 'Value': 'AZPoolCluster'}
        ]

        # Mock metadata collection
        mock_collector_instance = MagicMock()
        mock_collector_instance.collect_all_metadata.return_value = {
            'instance_id': 'i-test123',
            'account_id': '123456789012',
            'region': 'us-east-1'
        }
        mock_collector.return_value = mock_collector_instance

        # Execute the command
        result = self.ssm_runner.execute_ssm_command('i-test123')

        # Should return None (skipped installation)
        self.assertIsNone(result, "Should skip Datadog installation for AZPoolCluster instances")

        # Verify SSM send_command was never called
        self.ssm_runner.ssm_client.send_command.assert_not_called()


if __name__ == '__main__':
    unittest.main()
