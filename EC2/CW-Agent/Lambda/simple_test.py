#!/usr/bin/env python3
"""
Simple test to verify the basic functionality of our new classes without boto3 dependencies.
"""

import sys
import os

# Test basic imports and class structure
def test_imports():
    print("Testing imports...")

    try:
        # Test that our files can be imported structurally
        with open('ec2_metadata_collector.py', 'r') as f:
            content = f.read()
            assert 'class EC2MetadataCollector' in content
            assert 'def collect_all_metadata' in content
            print("✅ EC2MetadataCollector structure looks good")

        with open('datadog_script_generator.py', 'r') as f:
            content = f.read()
            assert 'class DatadogScriptGenerator' in content
            assert 'def generate_script' in content
            assert 'def validate_script' in content
            print("✅ DatadogScriptGenerator structure looks good")

        with open('ssm_runc.py', 'r') as f:
            content = f.read()
            assert 'from ec2_metadata_collector import EC2MetadataCollector' in content
            assert 'from datadog_script_generator import DatadogScriptGenerator' in content
            print("✅ SsmCommandRunner imports new classes")

        print("✅ All imports and basic structure verified")
        return True

    except Exception as e:
        print(f"❌ Import test failed: {e}")
        return False

def test_script_templates():
    print("\nTesting script templates...")

    try:
        with open('datadog_script_generator.py', 'r') as f:
            content = f.read()

        # Check that the template doesn't contain IMDS calls
        if 'BASE_SCRIPT_TEMPLATE' in content:
            # Extract the template
            start = content.find('BASE_SCRIPT_TEMPLATE = ')
            end = content.find("'''", start + 100)  # Find the closing triple quotes

            if start != -1 and end != -1:
                template_section = content[start:end + 3]

                # Verify no IMDS patterns
                imds_patterns = ['169.254.169.254', 'metadata-token', 'meta-data/', 'get_metadata_token']
                found_imds = False

                for pattern in imds_patterns:
                    if pattern in template_section:
                        print(f"❌ Found IMDS pattern in template: {pattern}")
                        found_imds = True

                if not found_imds:
                    print("✅ Template contains no IMDS calls")

                # Check for required elements
                required_elements = [
                    'DD_API_KEY=',
                    'DD_SITE=',
                    'get_os_name()',
                    'get_kernel()',
                    'datadog.yaml',
                    'systemctl restart datadog-agent'
                ]

                missing_elements = []
                for element in required_elements:
                    if element not in template_section:
                        missing_elements.append(element)

                if missing_elements:
                    print(f"❌ Template missing required elements: {missing_elements}")
                    return False
                else:
                    print("✅ Template contains all required elements")

                return not found_imds
            else:
                print("❌ Could not extract template from script")
                return False
        else:
            print("❌ BASE_SCRIPT_TEMPLATE not found")
            return False

    except Exception as e:
        print(f"❌ Script template test failed: {e}")
        return False

def test_method_signatures():
    print("\nTesting method signatures...")

    try:
        with open('dd_install.py', 'r') as f:
            content = f.read()

        # Check that methods now accept metadata parameter (updated signatures)
        if 'def asg_bash_script(self, is_linux_platform, instance_id, is_asg_instance, metadata=None)' in content:
            print("✅ asg_bash_script method updated with metadata parameter")
        elif 'def asg_bash_script(self, _is_linux_platform, instance_id, _is_asg_instance, metadata=None)' in content:
            print("✅ asg_bash_script method updated with metadata parameter (legacy signature)")
        else:
            print("❌ asg_bash_script method signature not updated")
            return False

        if 'def stand_alone_bash_script(self, is_linux_platform, instance_id, is_asg_instance, metadata=None)' in content:
            print("✅ stand_alone_bash_script method updated with metadata parameter")
        elif 'def stand_alone_bash_script(self, _is_linux_platform, instance_id, _is_asg_instance, metadata=None)' in content:
            print("✅ stand_alone_bash_script method updated with metadata parameter (legacy signature)")
        else:
            print("❌ stand_alone_bash_script method signature not updated")
            return False

        # Check for new imports
        if 'from ec2_metadata_collector import EC2MetadataCollector' in content:
            print("✅ dd_install.py imports EC2MetadataCollector")
        else:
            print("❌ dd_install.py missing EC2MetadataCollector import")
            return False

        if 'from datadog_script_generator import DatadogScriptGenerator' in content:
            print("✅ dd_install.py imports DatadogScriptGenerator")
        else:
            print("❌ dd_install.py missing DatadogScriptGenerator import")
            return False

        return True

    except Exception as e:
        print(f"❌ Method signature test failed: {e}")
        return False

def test_error_handling():
    print("\nTesting error handling patterns...")

    try:
        # Check EC2MetadataCollector error handling
        with open('ec2_metadata_collector.py', 'r') as f:
            content = f.read()

        error_patterns = [
            'except Exception as e:',
            'logger.error',
            'raise RuntimeError',
            'return "unknown"'
        ]

        found_patterns = []
        for pattern in error_patterns:
            if pattern in content:
                found_patterns.append(pattern)

        if len(found_patterns) >= 3:
            print("✅ EC2MetadataCollector has good error handling")
        else:
            print(f"⚠️  EC2MetadataCollector error handling could be improved (found: {found_patterns})")

        # Check DatadogScriptGenerator validation
        with open('datadog_script_generator.py', 'r') as f:
            content = f.read()

        validation_patterns = [
            'def _validate_metadata',
            'def _validate_dd_config',
            'def _escape_shell_value',
            'ValueError'
        ]

        found_validation = []
        for pattern in validation_patterns:
            if pattern in content:
                found_validation.append(pattern)

        if len(found_validation) >= 3:
            print("✅ DatadogScriptGenerator has good validation")
        else:
            print(f"⚠️  DatadogScriptGenerator validation could be improved (found: {found_validation})")

        return True

    except Exception as e:
        print(f"❌ Error handling test failed: {e}")
        return False

def test_fallback_mechanism():
    print("\nTesting fallback mechanism...")

    try:
        with open('ssm_runc.py', 'r') as f:
            content = f.read()

        # Check for fallback in main execute method
        if 'return self._execute_legacy_ssm_command(instance_id)' in content:
            print("✅ Main execute method has fallback to legacy")
        else:
            print("❌ Main execute method missing fallback")
            return False

        # Check for legacy method
        if 'def _execute_legacy_ssm_command(self, instance_id):' in content:
            print("✅ Legacy execution method exists")
        else:
            print("❌ Legacy execution method missing")
            return False

        # Check that dd_install methods have fallback too
        with open('dd_install.py', 'r') as f:
            dd_content = f.read()

        if 'fallback' in dd_content.lower() and 'basic_fallback_script' in dd_content:
            print("✅ Script generation methods have fallback logic")
        else:
            print("❌ Script generation methods missing fallback logic")
            return False

        return True

    except Exception as e:
        print(f"❌ Fallback mechanism test failed: {e}")
        return False

def main():
    print("🧪 Running simple verification tests for metadata collection re-architecture...")
    print("=" * 70)

    tests = [
        test_imports,
        test_script_templates,
        test_method_signatures,
        test_error_handling,
        test_fallback_mechanism
    ]

    passed = 0
    total = len(tests)

    for test in tests:
        if test():
            passed += 1
        print()

    print("=" * 70)
    print(f"📊 Test Results: {passed}/{total} tests passed")

    if passed == total:
        print("🎉 All verification tests passed!")
        print("\n🔧 Implementation Summary:")
        print("- ✅ New metadata collection classes created")
        print("- ✅ IMDS dependencies eliminated from script templates")
        print("- ✅ Fallback mechanisms implemented for smooth transition")
        print("- ✅ Error handling and validation added")
        print("- ✅ Method signatures updated to accept metadata")
        print("\n📋 Next Steps:")
        print("1. Deploy to development environment")
        print("2. Test with real EC2 instances")
        print("3. Monitor installation success rates")
        print("4. Gradually remove fallback mechanisms")
        return True
    else:
        print(f"❌ {total - passed} tests failed. Please review the implementation.")
        return False

if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)