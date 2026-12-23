import unittest
from unittest.mock import Mock, patch
import re

# Import the class we're testing
import sys
import os
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from datadog_script_generator import DatadogScriptGenerator


class TestDatadogScriptGenerator(unittest.TestCase):
    """
    Unit tests for the DatadogScriptGenerator class.
    """

    def setUp(self):
        """Set up test fixtures."""
        self.generator = DatadogScriptGenerator()

        # Sample metadata for testing
        self.sample_metadata = {
            'account_id': '123456789012',
            'account_name': 'TestAccount',
            'instance_id': 'i-1234567890abcdef0',
            'instance_name': 'test-instance',
            'instance_type': 't3.micro',
            'availability_zone': 'us-east-1a',
            'region': 'us-east-1',
            'iam_role': 'MyRole',
            'ami_id': 'ami-12345678',
            'vpc_id': 'vpc-12345678',
            'subnet_id': 'subnet-12345678',
            'security_groups': 'default,web',
            'product_team': 'CloudOps',
            'product_category': 'Infrastructure',
            'is_asg_instance': 'true'
        }

        # Sample Datadog config
        self.sample_dd_config = {
            'api_key': 'test_api_key_12345',
            'site': 'datadoghq.com'
        }

    def test_init(self):
        """Test initialization of DatadogScriptGenerator."""
        generator = DatadogScriptGenerator()
        self.assertIsInstance(generator, DatadogScriptGenerator)

    def test_validate_metadata_success(self):
        """Test metadata validation with valid data."""
        # Should not raise any exception
        try:
            self.generator._validate_metadata(self.sample_metadata)
        except Exception as e:
            self.fail(f"validate_metadata raised an exception: {e}")

    def test_validate_metadata_missing_required(self):
        """Test metadata validation with missing required fields."""
        incomplete_metadata = self.sample_metadata.copy()
        del incomplete_metadata['account_id']
        del incomplete_metadata['instance_name']

        with self.assertRaises(ValueError) as context:
            self.generator._validate_metadata(incomplete_metadata)

        error_msg = str(context.exception)
        self.assertIn('account_id', error_msg)
        self.assertIn('instance_name', error_msg)

    def test_validate_dd_config_success(self):
        """Test Datadog config validation with valid data."""
        # Should not raise any exception
        try:
            self.generator._validate_dd_config(self.sample_dd_config)
        except Exception as e:
            self.fail(f"validate_dd_config raised an exception: {e}")

    def test_validate_dd_config_missing_required(self):
        """Test Datadog config validation with missing required fields."""
        incomplete_config = {'api_key': 'test_key'}  # Missing 'site'

        with self.assertRaises(ValueError) as context:
            self.generator._validate_dd_config(incomplete_config)

        self.assertIn('site', str(context.exception))

    def test_escape_shell_value(self):
        """Test shell value escaping for security."""
        test_cases = [
            ('normal_value', 'normal_value'),
            ('value with spaces', 'value with spaces'),
            ('value"with"quotes', 'value\\"with\\"quotes'),
            ('value$with$dollar', 'value\\$with\\$dollar'),
            ('value`with`backticks', 'value\\`with\\`backticks'),
            ('value\\with\\backslash', 'value\\\\with\\\\backslash'),
        ]

        for input_val, expected in test_cases:
            with self.subTest(input_val=input_val):
                result = self.generator._escape_shell_value(input_val)
                self.assertEqual(result, expected)

    def test_escape_shell_value_non_string(self):
        """Test shell value escaping with non-string input."""
        result = self.generator._escape_shell_value(123)
        self.assertEqual(result, '123')

        result = self.generator._escape_shell_value(True)
        self.assertEqual(result, 'True')

    def test_prepare_metadata(self):
        """Test metadata preparation and escaping."""
        dangerous_metadata = {
            'safe_value': 'normal',
            'dangerous_value': 'value"with$danger`ous\\chars'
        }

        result = self.generator._prepare_metadata(dangerous_metadata)

        self.assertEqual(result['safe_value'], 'normal')
        self.assertEqual(result['dangerous_value'], 'value\\"with\\$danger\\`ous\\\\chars')

    def test_prepare_metadata_replaces_spaces_with_dashes(self):
        """Spaces in metadata values must be replaced with dashes before YAML injection."""
        spaced_metadata = {
            'product_team': 'Cloud Operations',
            'product_category': 'Core Infrastructure',
            'account_name': 'My Account Name',
            'no_spaces': 'unchanged',
        }

        result = self.generator._prepare_metadata(spaced_metadata)

        self.assertEqual(result['product_team'], 'Cloud-Operations')
        self.assertEqual(result['product_category'], 'Core-Infrastructure')
        self.assertEqual(result['account_name'], 'My-Account-Name')
        self.assertEqual(result['no_spaces'], 'unchanged')

    def test_script_tag_values_with_spaces_become_dashes(self):
        """Lambda-injected tag values containing spaces must appear as dashes in the generated script."""
        metadata = self.sample_metadata.copy()
        metadata['product_team'] = 'Cloud Operations'
        metadata['product_category'] = 'Core Infrastructure'

        script = self.generator.generate_script(metadata, self.sample_dd_config)

        # Shell variable assignments must use dashes
        self.assertIn('PRODUCT_TEAM="Cloud-Operations"', script)
        self.assertIn('PRODUCT_CATEGORY="Core-Infrastructure"', script)
        # Original spaced versions must not appear
        self.assertNotIn('PRODUCT_TEAM="Cloud Operations"', script)
        self.assertNotIn('PRODUCT_CATEGORY="Core Infrastructure"', script)

    def test_bash_os_functions_pipe_through_tr_for_spaces(self):
        """The bash OS detection functions must translate spaces to dashes via tr."""
        script = self.generator.generate_script(self.sample_metadata, self.sample_dd_config)

        # Each local capture function must include the space-to-dash translation
        self.assertIn("tr -d '\"' | tr ' ' '-'", script)   # get_os_name and get_os_version
        self.assertIn("tr ' ' '-'", script)                 # at least one tr call present

    def test_generate_asg_script_success(self):
        """Test ASG script generation with valid inputs."""
        script = self.generator.generate_asg_script(
            self.sample_metadata,
            self.sample_dd_config
        )

        # Verify script structure
        self.assertTrue(script.startswith('#!/bin/bash'))
        self.assertIn('DD_API_KEY="test_api_key_12345"', script)
        self.assertIn('DD_SITE="datadoghq.com"', script)
        self.assertIn('INSTANCE_ID="i-1234567890abcdef0"', script)
        self.assertIn('INSTANCE_NAME="test-instance"', script)

        # Verify no IMDS calls
        self.assertNotIn('169.254.169.254', script)
        self.assertNotIn('metadata-token', script)

        # Verify ASG-specific configuration (no custom hostname)
        self.assertNotIn('hostname:', script)
        self.assertIn('ASG instances use automatic hostname detection', script)

    def test_generate_standalone_script_success(self):
        """Test standalone script generation with valid inputs."""
        standalone_metadata = self.sample_metadata.copy()
        standalone_metadata['is_asg_instance'] = 'false'

        script = self.generator.generate_standalone_script(
            standalone_metadata,
            self.sample_dd_config
        )

        # Verify script structure
        self.assertTrue(script.startswith('#!/bin/bash'))
        self.assertIn('DD_API_KEY="test_api_key_12345"', script)
        self.assertIn('DD_SITE="datadoghq.com"', script)

        # Verify standalone-specific configuration (custom hostname)
        self.assertIn('hostname: test-instance', script)
        self.assertIn('Standalone instances use custom hostname', script)

    def test_generate_script_asg_detection(self):
        """Test automatic ASG vs standalone detection in generate_script."""
        # Test ASG instance
        asg_script = self.generator.generate_script(
            self.sample_metadata,
            self.sample_dd_config
        )
        self.assertNotIn('hostname:', asg_script)

        # Test standalone instance
        standalone_metadata = self.sample_metadata.copy()
        standalone_metadata['is_asg_instance'] = 'false'

        standalone_script = self.generator.generate_script(
            standalone_metadata,
            self.sample_dd_config
        )
        self.assertIn('hostname: test-instance', standalone_script)

    def test_generate_script_invalid_metadata(self):
        """Test script generation with invalid metadata."""
        invalid_metadata = {'instance_id': 'i-123'}  # Missing required fields

        with self.assertRaises(ValueError):
            self.generator.generate_script(invalid_metadata, self.sample_dd_config)

    def test_generate_script_invalid_dd_config(self):
        """Test script generation with invalid Datadog config."""
        invalid_dd_config = {'api_key': 'test'}  # Missing 'site'

        with self.assertRaises(ValueError):
            self.generator.generate_script(self.sample_metadata, invalid_dd_config)

    def test_validate_script_valid(self):
        """Test script validation with valid script."""
        valid_script = self.generator.generate_script(
            self.sample_metadata,
            self.sample_dd_config
        )

        result = self.generator.validate_script(valid_script)
        self.assertTrue(result)

    def test_validate_script_missing_shebang(self):
        """Test script validation with missing shebang."""
        invalid_script = "echo 'No shebang'"

        result = self.generator.validate_script(invalid_script)
        self.assertFalse(result)

    def test_validate_script_missing_datadog_install(self):
        """Test script validation with missing Datadog installation."""
        invalid_script = """#!/bin/bash
echo "No Datadog installation"
"""

        result = self.generator.validate_script(invalid_script)
        self.assertFalse(result)

    def test_validate_script_contains_imds(self):
        """Test script validation detects IMDS calls."""
        imds_script = """#!/bin/bash
curl -H "X-aws-ec2-metadata-token: $TOKEN" http://169.254.169.254/latest/meta-data/instance-id
bash -c "$(curl -L https://install.datadoghq.com/scripts/install_script_agent7.sh)"
cat > /etc/datadog-agent/datadog.yaml << EOF
api_key: test
site: datadoghq.com
EOF
systemctl restart datadog-agent
"""

        result = self.generator.validate_script(imds_script)
        self.assertFalse(result)

    def test_validate_script_missing_required_sections(self):
        """Test script validation detects missing required sections."""
        test_cases = [
            ("#!/bin/bash\necho 'Missing datadog.yaml'", False),
            ("#!/bin/bash\necho 'Missing restart'\ncat > /etc/datadog-agent/datadog.yaml", False),
            ("#!/bin/bash\necho 'Missing DD_API_KEY'\nsystemctl restart datadog-agent", False),
        ]

        for script, expected in test_cases:
            with self.subTest(script=script[:50]):
                result = self.generator.validate_script(script)
                self.assertEqual(result, expected)

    def test_script_contains_all_metadata_fields(self):
        """Test that generated script contains all metadata fields."""
        script = self.generator.generate_script(
            self.sample_metadata,
            self.sample_dd_config
        )

        # Check that all metadata fields are present in the script
        for key, value in self.sample_metadata.items():
            if key == 'is_asg_instance':
                continue  # This is used for logic, not directly in script

            with self.subTest(field=key):
                # Look for the field assignment or in tags
                self.assertTrue(
                    f'{key.upper()}="{value}"' in script or
                    f'{key}:{value}' in script or
                    value in script,
                    f"Field {key} with value {value} not found in script"
                )

    def test_script_os_detection_functions(self):
        """Test that script contains local OS detection functions."""
        script = self.generator.generate_script(
            self.sample_metadata,
            self.sample_dd_config
        )

        # Verify local system information functions are present
        required_functions = [
            'get_os_name()',
            'get_os_version()',
            'get_kernel()',
            'grep -E \'^NAME=\' /etc/os-release',
            'uname -s',
            'uname -r'
        ]

        for func in required_functions:
            with self.subTest(function=func):
                self.assertIn(func, script)

    def test_script_error_handling(self):
        """Test that script contains proper error handling."""
        script = self.generator.generate_script(
            self.sample_metadata,
            self.sample_dd_config
        )

        # Verify error handling patterns
        error_patterns = [
            'set -e',  # Exit on error
            'exit 1',  # Error exit codes
            'Error:',  # Error messages
            '|| {',    # Error handling blocks
        ]

        for pattern in error_patterns:
            with self.subTest(pattern=pattern):
                self.assertIn(pattern, script)

    def test_script_datadog_configuration(self):
        """Test that script properly configures Datadog agent."""
        script = self.generator.generate_script(
            self.sample_metadata,
            self.sample_dd_config
        )

        # Verify Datadog configuration
        config_elements = [
            'api_key: $DD_API_KEY',
            'site: $DD_SITE',
            'tags:',
            'process_config:',
            'process_collection:',
            'enabled: true'
        ]

        for element in config_elements:
            with self.subTest(element=element):
                self.assertIn(element, script)


if __name__ == '__main__':
    unittest.main()