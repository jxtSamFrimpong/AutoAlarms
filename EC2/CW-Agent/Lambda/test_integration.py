#!/usr/bin/env python3
"""
Integration test script for the new metadata collection and Datadog installation workflow.
This script tests the complete flow without actually executing SSM commands.
"""

import os
import sys
import json
import logging
from unittest.mock import Mock, patch

# Add the Lambda directory to the path
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

# Import our classes
from ec2_metadata_collector import EC2MetadataCollector
from datadog_script_generator import DatadogScriptGenerator
from ssm_runc import SsmCommandRunner

# Set up logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)


def create_mock_instance_data():
    """Create mock instance data for testing."""
    return {
        'InstanceId': 'i-1234567890abcdef0',
        'InstanceType': 't3.micro',
        'State': {'Name': 'running'},
        'Placement': {'AvailabilityZone': 'us-east-1a'},
        'ImageId': 'ami-12345678',
        'VpcId': 'vpc-12345678',
        'SubnetId': 'subnet-12345678',
        'PlatformDetails': 'Linux/UNIX',
        'SecurityGroups': [
            {'GroupId': 'sg-12345678', 'GroupName': 'default'},
            {'GroupId': 'sg-87654321', 'GroupName': 'web'}
        ],
        'IamInstanceProfile': {
            'Arn': 'arn:aws:iam::123456789012:instance-profile/EC2-DatadogRole'
        },
        'Tags': [
            {'Key': 'Name', 'Value': 'Test Instance'},
            {'Key': 'ProductTeam', 'Value': 'CloudOps'},
            {'Key': 'ProductCategory', 'Value': 'Infrastructure'},
            {'Key': 'Environment', 'Value': 'Test'}
        ]
    }


def create_mock_asg_instance_data():
    """Create mock ASG instance data for testing."""
    data = create_mock_instance_data()
    data['Tags'].append({'Key': 'aws:autoscaling:groupName', 'Value': 'test-asg'})
    return data


def test_metadata_collection():
    """Test the EC2MetadataCollector class."""
    logger.info("=== Testing EC2 Metadata Collection ===")

    instance_id = "i-1234567890abcdef0"
    region = "us-east-1"

    with patch('boto3.client') as mock_boto_client:
        # Mock EC2 client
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
                'Instances': [create_mock_instance_data()]
            }]
        }

        mock_sts_client.get_caller_identity.return_value = {
            'Account': '123456789012'
        }

        # Test metadata collection
        with patch.dict(os.environ, {'ACCOUNT_NAME': 'TestAccount'}):
            collector = EC2MetadataCollector(instance_id, region)
            metadata = collector.collect_all_metadata()

            logger.info(f"Collected metadata: {json.dumps(metadata, indent=2)}")

            # Verify expected fields
            expected_fields = [
                'account_id', 'account_name', 'instance_id', 'instance_name',
                'instance_type', 'availability_zone', 'region', 'iam_role',
                'ami_id', 'vpc_id', 'subnet_id', 'security_groups',
                'product_team', 'product_category', 'is_asg_instance'
            ]

            for field in expected_fields:
                assert field in metadata, f"Missing field: {field}"

            assert metadata['instance_name'] == 'test-instance'
            assert metadata['is_asg_instance'] == 'false'
            assert metadata['account_id'] == '123456789012'

            logger.info("✅ Metadata collection test passed")
            return metadata


def test_script_generation(metadata):
    """Test the DatadogScriptGenerator class."""
    logger.info("=== Testing Datadog Script Generation ===")

    generator = DatadogScriptGenerator()

    # Test configuration
    dd_config = {
        'api_key': 'test_api_key_12345',
        'site': 'datadoghq.com'
    }

    # Test standalone script generation
    logger.info("Testing standalone script generation...")
    standalone_script = generator.generate_standalone_script(metadata, dd_config)

    # Verify script content
    assert standalone_script.startswith('#!/bin/bash')
    assert 'DD_API_KEY="test_api_key_12345"' in standalone_script
    assert 'INSTANCE_NAME="test-instance"' in standalone_script
    assert 'hostname: test-instance' in standalone_script
    assert '169.254.169.254' not in standalone_script  # No IMDS calls

    # Validate script
    assert generator.validate_script(standalone_script), "Standalone script validation failed"

    logger.info("✅ Standalone script generation test passed")

    # Test ASG script generation
    logger.info("Testing ASG script generation...")
    asg_metadata = metadata.copy()
    asg_metadata['is_asg_instance'] = 'true'

    asg_script = generator.generate_asg_script(asg_metadata, dd_config)

    # Verify ASG script content
    assert asg_script.startswith('#!/bin/bash')
    assert 'DD_API_KEY="test_api_key_12345"' in asg_script
    assert 'INSTANCE_NAME="test-instance"' in asg_script
    assert 'hostname:' not in asg_script  # ASG instances don't set custom hostname
    assert '169.254.169.254' not in asg_script  # No IMDS calls

    # Validate script
    assert generator.validate_script(asg_script), "ASG script validation failed"

    logger.info("✅ ASG script generation test passed")
    return standalone_script, asg_script


def test_ssm_command_runner():
    """Test the SsmCommandRunner integration."""
    logger.info("=== Testing SSM Command Runner Integration ===")

    with patch('boto3.client') as mock_boto_client:
        # Mock all clients
        mock_ssm_client = Mock()
        mock_ec2_client = Mock()

        def get_client(service, **kwargs):
            if service == 'ssm':
                return mock_ssm_client
            elif service == 'ec2':
                return mock_ec2_client

        mock_boto_client.side_effect = get_client

        # Mock SSM response
        mock_ssm_client.send_command.return_value = {
            'Command': {'CommandId': 'cmd-12345678'}
        }

        # Mock EC2 responses for platform detection
        mock_ec2_client.describe_instances.side_effect = [
            # First call for platform detection
            {
                'Reservations': [{
                    'Instances': [create_mock_instance_data()]
                }]
            },
            # Second call for metadata collection
            {
                'Reservations': [{
                    'Instances': [create_mock_instance_data()]
                }]
            }
        ]

        # Set up environment
        with patch.dict(os.environ, {
            'ACCOUNT_NAME': 'TestAccount',
            'CURRENT_AWS_REGION': 'us-east-1',
            'DD_API_KEY': 'test_api_key',
            'DD_SITE': 'datadoghq.com'
        }):
            # Mock STS for metadata collection
            with patch('boto3.client') as inner_mock:
                def inner_get_client(service, **kwargs):
                    if service == 'ssm':
                        return mock_ssm_client
                    elif service == 'ec2':
                        return mock_ec2_client
                    elif service == 'sts':
                        mock_sts = Mock()
                        mock_sts.get_caller_identity.return_value = {'Account': '123456789012'}
                        return mock_sts

                inner_mock.side_effect = inner_get_client

                runner = SsmCommandRunner()
                command_id = runner.execute_ssm_command('i-1234567890abcdef0')

                assert command_id == 'cmd-12345678', f"Expected command ID, got: {command_id}"

                # Verify SSM command was called
                mock_ssm_client.send_command.assert_called_once()
                call_args = mock_ssm_client.send_command.call_args

                # Verify command parameters
                assert call_args[1]['DocumentName'] == 'AWS-RunShellScript'
                assert 'commands' in call_args[1]['Parameters']
                assert len(call_args[1]['Parameters']['commands']) == 1

                # Verify the script doesn't contain IMDS calls
                script = call_args[1]['Parameters']['commands'][0]
                assert '169.254.169.254' not in script, "Script still contains IMDS calls"

                logger.info("✅ SSM Command Runner integration test passed")


def test_error_handling():
    """Test error handling scenarios."""
    logger.info("=== Testing Error Handling ===")

    # Test with invalid metadata
    generator = DatadogScriptGenerator()
    dd_config = {'api_key': 'test', 'site': 'datadoghq.com'}

    try:
        generator.generate_script({}, dd_config)
        assert False, "Should have raised ValueError for missing metadata"
    except ValueError:
        logger.info("✅ Invalid metadata error handling test passed")

    # Test with invalid DD config
    valid_metadata = {
        'account_id': '123', 'account_name': 'test', 'instance_id': 'i-123',
        'instance_name': 'test', 'instance_type': 't3.micro',
        'availability_zone': 'us-east-1a', 'region': 'us-east-1',
        'iam_role': 'test', 'is_asg_instance': 'false'
    }

    try:
        generator.generate_script(valid_metadata, {'api_key': 'test'})  # Missing site
        assert False, "Should have raised ValueError for missing DD config"
    except ValueError:
        logger.info("✅ Invalid DD config error handling test passed")


def main():
    """Run all integration tests."""
    logger.info("Starting integration tests for metadata collection and Datadog installation...")

    try:
        # Test 1: Metadata Collection
        metadata = test_metadata_collection()

        # Test 2: Script Generation
        standalone_script, asg_script = test_script_generation(metadata)

        # Test 3: SSM Command Runner Integration
        test_ssm_command_runner()

        # Test 4: Error Handling
        test_error_handling()

        logger.info("🎉 All integration tests passed successfully!")

        # Print sample scripts for review
        logger.info("\n=== Sample Generated Script (First 20 lines) ===")
        script_lines = standalone_script.split('\n')[:20]
        for i, line in enumerate(script_lines, 1):
            print(f"{i:2d}: {line}")

        return True

    except Exception as e:
        logger.error(f"❌ Integration test failed: {e}")
        import traceback
        traceback.print_exc()
        return False


if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)