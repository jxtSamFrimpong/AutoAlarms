import unittest
from unittest.mock import Mock, patch, MagicMock
import boto3
import json
from moto import mock_ec2, mock_sts
import pytest

# Import the class we're testing
import sys
import os
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from ec2_metadata_collector import EC2MetadataCollector


class TestEC2MetadataCollector(unittest.TestCase):
    """
    Unit tests for the EC2MetadataCollector class.
    """

    def setUp(self):
        """Set up test fixtures."""
        self.instance_id = "i-1234567890abcdef0"
        self.region = "us-east-1"
        self.test_account_id = "123456789012"

        # Sample instance data for mocking
        self.sample_instance_data = {
            'InstanceId': self.instance_id,
            'InstanceType': 't3.micro',
            'State': {'Name': 'running'},
            'Placement': {'AvailabilityZone': 'us-east-1a'},
            'ImageId': 'ami-12345678',
            'VpcId': 'vpc-12345678',
            'SubnetId': 'subnet-12345678',
            'SecurityGroups': [
                {'GroupId': 'sg-12345678', 'GroupName': 'default'}
            ],
            'IamInstanceProfile': {
                'Arn': 'arn:aws:iam::123456789012:instance-profile/MyRole'
            },
            'Tags': [
                {'Key': 'Name', 'Value': 'Test Instance'},
                {'Key': 'ProductTeam', 'Value': 'platform'},
                {'Key': 'ProductCategory', 'Value': 'Infrastructure'},
                {'Key': 'aws:autoscaling:groupName', 'Value': 'test-asg'}
            ]
        }

    @mock_ec2
    @mock_sts
    def test_init(self):
        """Test initialization of EC2MetadataCollector."""
        collector = EC2MetadataCollector(self.instance_id, self.region)

        self.assertEqual(collector.instance_id, self.instance_id)
        self.assertEqual(collector.region, self.region)
        self.assertIsNotNone(collector.ec2_client)
        self.assertIsNotNone(collector.sts_client)
        self.assertIsNone(collector._instance_data)

    @patch('boto3.client')
    def test_describe_instance_success(self, mock_boto_client):
        """Test successful instance description."""
        # Mock EC2 client
        mock_ec2_client = Mock()
        mock_boto_client.return_value = mock_ec2_client

        mock_ec2_client.describe_instances.return_value = {
            'Reservations': [{
                'Instances': [self.sample_instance_data]
            }]
        }

        collector = EC2MetadataCollector(self.instance_id, self.region)
        result = collector._describe_instance()

        self.assertEqual(result, self.sample_instance_data)
        mock_ec2_client.describe_instances.assert_called_once_with(
            InstanceIds=[self.instance_id]
        )

    @patch('boto3.client')
    def test_describe_instance_caching(self, mock_boto_client):
        """Test that instance data is cached after first call."""
        # Mock EC2 client
        mock_ec2_client = Mock()
        mock_boto_client.return_value = mock_ec2_client

        mock_ec2_client.describe_instances.return_value = {
            'Reservations': [{
                'Instances': [self.sample_instance_data]
            }]
        }

        collector = EC2MetadataCollector(self.instance_id, self.region)

        # First call
        result1 = collector._describe_instance()
        # Second call
        result2 = collector._describe_instance()

        # Should be the same data
        self.assertEqual(result1, result2)
        # But EC2 API should only be called once due to caching
        mock_ec2_client.describe_instances.assert_called_once()

    @patch('boto3.client')
    def test_describe_instance_no_reservations(self, mock_boto_client):
        """Test handling of empty reservations."""
        mock_ec2_client = Mock()
        mock_boto_client.return_value = mock_ec2_client

        mock_ec2_client.describe_instances.return_value = {'Reservations': []}

        collector = EC2MetadataCollector(self.instance_id, self.region)

        with self.assertRaises(RuntimeError) as context:
            collector._describe_instance()

        self.assertIn("No reservations found", str(context.exception))

    @patch('boto3.client')
    def test_get_account_id_success(self, mock_boto_client):
        """Test successful account ID retrieval."""
        # Mock STS client
        mock_sts_client = Mock()
        mock_boto_client.return_value = mock_sts_client

        mock_sts_client.get_caller_identity.return_value = {
            'Account': self.test_account_id
        }

        collector = EC2MetadataCollector(self.instance_id, self.region)
        result = collector._get_account_id()

        self.assertEqual(result, self.test_account_id)
        mock_sts_client.get_caller_identity.assert_called_once()

    @patch('boto3.client')
    def test_get_account_id_error(self, mock_boto_client):
        """Test account ID retrieval error handling."""
        mock_sts_client = Mock()
        mock_boto_client.return_value = mock_sts_client

        mock_sts_client.get_caller_identity.side_effect = Exception("STS Error")

        collector = EC2MetadataCollector(self.instance_id, self.region)
        result = collector._get_account_id()

        self.assertEqual(result, "unknown")

    @patch.dict(os.environ, {'ACCOUNT_NAME': 'TestAccount'})
    def test_get_account_name(self):
        """Test account name retrieval from environment."""
        collector = EC2MetadataCollector(self.instance_id, self.region)
        result = collector._get_account_name()

        self.assertEqual(result, 'TestAccount')

    @patch.dict(os.environ, {}, clear=True)
    def test_get_account_name_default(self):
        """Test account name default value."""
        collector = EC2MetadataCollector(self.instance_id, self.region)
        result = collector._get_account_name()

        self.assertEqual(result, 'unknown')

    def test_get_instance_name_with_tag(self):
        """Test instance name extraction from Name tag."""
        collector = EC2MetadataCollector(self.instance_id, self.region)
        collector._instance_data = self.sample_instance_data

        result = collector._get_instance_name()

        self.assertEqual(result, 'test-instance')  # "Test Instance" -> "test-instance"

    def test_get_instance_name_no_tag(self):
        """Test instance name fallback when no Name tag."""
        instance_data_no_name = self.sample_instance_data.copy()
        instance_data_no_name['Tags'] = [
            {'Key': 'ProductTeam', 'Value': 'platform'}
        ]

        collector = EC2MetadataCollector(self.instance_id, self.region)
        collector._instance_data = instance_data_no_name

        result = collector._get_instance_name()

        self.assertEqual(result, self.instance_id)

    def test_get_tag_value_existing(self):
        """Test tag value extraction for existing tag."""
        collector = EC2MetadataCollector(self.instance_id, self.region)
        collector._instance_data = self.sample_instance_data

        result = collector._get_tag_value('ProductTeam')

        self.assertEqual(result, 'platform')

    def test_get_tag_value_missing(self):
        """Test tag value extraction for missing tag."""
        collector = EC2MetadataCollector(self.instance_id, self.region)
        collector._instance_data = self.sample_instance_data

        result = collector._get_tag_value('NonExistentTag')

        self.assertEqual(result, 'null')

    def test_get_instance_type(self):
        """Test instance type extraction."""
        collector = EC2MetadataCollector(self.instance_id, self.region)
        collector._instance_data = self.sample_instance_data

        result = collector._get_instance_type()

        self.assertEqual(result, 't3.micro')

    def test_get_availability_zone(self):
        """Test availability zone extraction."""
        collector = EC2MetadataCollector(self.instance_id, self.region)
        collector._instance_data = self.sample_instance_data

        result = collector._get_availability_zone()

        self.assertEqual(result, 'us-east-1a')

    def test_get_iam_role(self):
        """Test IAM role extraction from instance profile."""
        collector = EC2MetadataCollector(self.instance_id, self.region)
        collector._instance_data = self.sample_instance_data

        result = collector._get_iam_role()

        self.assertEqual(result, 'MyRole')

    def test_get_iam_role_no_profile(self):
        """Test IAM role extraction when no instance profile."""
        instance_data_no_iam = self.sample_instance_data.copy()
        del instance_data_no_iam['IamInstanceProfile']

        collector = EC2MetadataCollector(self.instance_id, self.region)
        collector._instance_data = instance_data_no_iam

        result = collector._get_iam_role()

        self.assertEqual(result, 'none')

    def test_get_ami_id(self):
        """Test AMI ID extraction."""
        collector = EC2MetadataCollector(self.instance_id, self.region)
        collector._instance_data = self.sample_instance_data

        result = collector._get_ami_id()

        self.assertEqual(result, 'ami-12345678')

    def test_get_vpc_id(self):
        """Test VPC ID extraction."""
        collector = EC2MetadataCollector(self.instance_id, self.region)
        collector._instance_data = self.sample_instance_data

        result = collector._get_vpc_id()

        self.assertEqual(result, 'vpc-12345678')

    def test_get_subnet_id(self):
        """Test subnet ID extraction."""
        collector = EC2MetadataCollector(self.instance_id, self.region)
        collector._instance_data = self.sample_instance_data

        result = collector._get_subnet_id()

        self.assertEqual(result, 'subnet-12345678')

    def test_get_security_groups(self):
        """Test security groups extraction."""
        collector = EC2MetadataCollector(self.instance_id, self.region)
        collector._instance_data = self.sample_instance_data

        result = collector._get_security_groups()

        self.assertEqual(result, 'default')

    def test_is_asg_instance_true(self):
        """Test ASG instance detection - positive case."""
        collector = EC2MetadataCollector(self.instance_id, self.region)
        collector._instance_data = self.sample_instance_data

        result = collector._is_asg_instance()

        self.assertTrue(result)

    def test_is_asg_instance_false(self):
        """Test ASG instance detection - negative case."""
        instance_data_no_asg = self.sample_instance_data.copy()
        instance_data_no_asg['Tags'] = [
            {'Key': 'Name', 'Value': 'Test Instance'},
            {'Key': 'ProductTeam', 'Value': 'platform'}
        ]

        collector = EC2MetadataCollector(self.instance_id, self.region)
        collector._instance_data = instance_data_no_asg

        result = collector._is_asg_instance()

        self.assertFalse(result)

    @patch.dict(os.environ, {'ACCOUNT_NAME': 'TestAccount'})
    @patch('boto3.client')
    def test_collect_all_metadata_success(self, mock_boto_client):
        """Test complete metadata collection."""
        # Mock both EC2 and STS clients
        mock_ec2_client = Mock()
        mock_sts_client = Mock()

        def get_client(service, **kwargs):
            if service == 'ec2':
                return mock_ec2_client
            elif service == 'sts':
                return mock_sts_client

        mock_boto_client.side_effect = get_client

        # Mock responses
        mock_ec2_client.describe_instances.return_value = {
            'Reservations': [{
                'Instances': [self.sample_instance_data]
            }]
        }

        mock_sts_client.get_caller_identity.return_value = {
            'Account': self.test_account_id
        }

        collector = EC2MetadataCollector(self.instance_id, self.region)
        result = collector.collect_all_metadata()

        # Verify all expected fields are present
        expected_fields = [
            'account_id', 'account_name', 'instance_id', 'instance_name',
            'instance_type', 'availability_zone', 'region', 'iam_role',
            'ami_id', 'vpc_id', 'subnet_id', 'security_groups',
            'product_team', 'product_category', 'is_asg_instance'
        ]

        for field in expected_fields:
            self.assertIn(field, result)

        # Verify some key values
        self.assertEqual(result['account_id'], self.test_account_id)
        self.assertEqual(result['account_name'], 'TestAccount')
        self.assertEqual(result['instance_id'], self.instance_id)
        self.assertEqual(result['instance_name'], 'test-instance')
        self.assertEqual(result['instance_type'], 't3.micro')
        self.assertEqual(result['is_asg_instance'], 'true')

    @patch('boto3.client')
    def test_collect_all_metadata_error(self, mock_boto_client):
        """Test metadata collection error handling."""
        mock_ec2_client = Mock()
        mock_boto_client.return_value = mock_ec2_client

        mock_ec2_client.describe_instances.side_effect = Exception("EC2 Error")

        collector = EC2MetadataCollector(self.instance_id, self.region)

        with self.assertRaises(RuntimeError) as context:
            collector.collect_all_metadata()

        self.assertIn("Metadata collection failed", str(context.exception))


if __name__ == '__main__':
    unittest.main()