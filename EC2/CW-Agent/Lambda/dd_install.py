import boto3
import logging
import os

from ec2_metadata_collector import EC2MetadataCollector
from datadog_script_generator import DatadogScriptGenerator

# --- Centralized Logging Configuration ---
logger = logging.getLogger()
logger.setLevel(logging.INFO)


class InstallationScriptGenerator:
    """
    Clean, rearchitected Datadog installation script generator.
    Uses new metadata collection approach with fallback to basic legacy scripts.
    """

    def __init__(self, account_name):
        """
        Initialize the script generator with new rearchitected components.

        Args:
            account_name (str): AWS account name for tagging
        """
        self.account_name = account_name
        self.account_id = self._get_aws_account_id()
        self.region = os.environ.get('CURRENT_AWS_REGION', 'us-east-1')

        # New components for improved metadata collection
        self.datadog_script_generator = DatadogScriptGenerator()
        self.dd_config = {
            'api_key': os.environ.get('DD_API_KEY', ''),
            'site': os.environ.get('DD_SITE', 'datadoghq.com')
        }
        self.force_install = os.environ.get('FORCE_INSTALL', 'false').lower()

    def _get_aws_account_id(self):
        """
        Retrieves the AWS account ID using boto3's STS client.

        Returns:
            str: AWS account ID or 'unknown' if retrieval fails
        """
        try:
            sts_client = boto3.client('sts')
            response = sts_client.get_caller_identity()
            account_id = response['Account']
            logger.info(f"Retrieved AWS account ID: {account_id}")
            return account_id
        except Exception as e:
            logger.error(f"Error retrieving AWS account ID: {e}")
            return "unknown"

    def generate_datadog_script(self, instance_id, is_linux_platform, is_asg_instance, metadata=None):
        """
        Main method to generate Datadog installation script using new rearchitected approach.

        Args:
            instance_id (str): EC2 instance ID
            is_linux_platform (bool): Whether instance is Linux
            is_asg_instance (bool): Whether instance is part of ASG
            metadata (dict, optional): Pre-collected metadata from EC2MetadataCollector

        Returns:
            str: Generated installation script or None if generation fails
        """
        # Validate inputs
        if not is_linux_platform:
            logger.info(f"Instance {instance_id} is not a Linux platform. Skipping script generation.")
            return None

        if not self.dd_config['api_key']:
            logger.error(f"DD_API_KEY not configured. Cannot generate script for {instance_id}")
            return None

        logger.info(f"Generating Datadog script for instance {instance_id} (ASG: {is_asg_instance})")

        # Use new metadata collection approach if metadata is provided
        if metadata:
            try:
                logger.info(f"Using new metadata collection approach for instance {instance_id}")

                # Generate script based on instance type
                if is_asg_instance:
                    script = self.datadog_script_generator.generate_asg_script(metadata, self.dd_config, self.force_install)
                else:
                    script = self.datadog_script_generator.generate_standalone_script(metadata, self.dd_config, self.force_install)

                # Validate generated script
                if self.datadog_script_generator.validate_script(script):
                    logger.info(f"Successfully generated new script for instance {instance_id}")
                    return script
                else:
                    logger.warning(f"Generated script validation failed for {instance_id}, falling back to basic script")

            except Exception as e:
                logger.error(f"Failed to generate new script for {instance_id}: {e}, falling back to basic script")

        # Fallback to basic script without IMDS (emergency fallback only)
        logger.warning(f"Using basic fallback script for instance {instance_id}")
        return self._generate_basic_fallback_script()

    def _generate_basic_fallback_script(self):
        """
        Generate a basic Datadog installation script without metadata collection.
        This is a minimal fallback that only installs Datadog with basic configuration.

        Returns:
            str: Basic Datadog installation script
        """
        script = f'''#!/bin/bash
# Basic Datadog Agent Installation (Fallback)
# This script contains minimal functionality and should only be used as a last resort

set -e  # Exit on any error

echo "Starting basic Datadog agent installation..."

# Datadog configuration from environment
export DD_API_KEY="{self.dd_config['api_key']}"
export DD_SITE="{self.dd_config['site']}"

# Basic AWS metadata (from Lambda environment)
ACCOUNT_ID="{self.account_id}"
ACCOUNT_NAME="{self.account_name}"
REGION="{self.region}"

if [[ -z "$DD_API_KEY" ]]; then
    echo "Error: DD_API_KEY not provided."
    exit 1
fi

echo "Installing Datadog agent..."
bash -c "$(curl -L https://install.datadoghq.com/scripts/install_script_agent7.sh)" || {{
    echo "Error: Failed to install Datadog agent."
    exit 1
}}

# Ensure the configuration directory exists
if [ ! -d "/etc/datadog-agent" ]; then
    echo "Creating /etc/datadog-agent directory..."
    mkdir -p /etc/datadog-agent || {{
        echo "Error: Failed to create /etc/datadog-agent directory."
        exit 1
    }}
fi

# Get basic system information locally
os_name=$(grep -E '^NAME=' /etc/os-release | cut -d '=' -f2- | tr -d '"' | tr ' ' '-' 2>/dev/null || echo "unknown")
os_version=$(grep -E '^VERSION_ID=' /etc/os-release | cut -d '=' -f2- | tr -d '"' | tr ' ' '-' 2>/dev/null || echo "unknown")
kernel=$(uname -r 2>/dev/null | tr ' ' '-' || echo "unknown")

# Basic Datadog configuration (minimal metadata)
cat > /etc/datadog-agent/datadog.yaml << EOF
api_key: $DD_API_KEY
site: $DD_SITE
tags:
- aws_account:$ACCOUNT_ID
- aws_account_name:$ACCOUNT_NAME
- region:$REGION
- os_name:$os_name
- os_version:$os_version
- kernel:$kernel
- installation_method:basic_fallback
process_config:
  process_collection:
    enabled: true
EOF

# Restart Datadog agent
echo "Restarting Datadog agent..."
systemctl restart datadog-agent || {{
    echo "Error: Failed to restart Datadog agent."
    exit 1
}}

# Verify agent status
echo "Verifying Datadog agent status..."
sleep 5
if systemctl is-active --quiet datadog-agent; then
    echo "✅ Datadog agent installed and running successfully (basic configuration)."
else
    echo "⚠️  Warning: Datadog agent may not be running properly."
    systemctl status datadog-agent || true
fi

echo "Basic Datadog installation completed."
'''
        return script

    # Legacy method signatures for backward compatibility
    def asg_bash_script(self, is_linux_platform, instance_id, is_asg_instance, metadata=None):
        """
        Legacy method for ASG instances. Now delegates to new architecture.

        Args:
            is_linux_platform (bool): Whether instance is Linux
            instance_id (str): EC2 instance ID
            is_asg_instance (bool): Whether instance is part of ASG
            metadata (dict, optional): Pre-collected metadata

        Returns:
            str: Generated script or None
        """
        if not is_asg_instance:
            logger.warning(f"asg_bash_script called for non-ASG instance {instance_id}")
            return None

        return self.generate_datadog_script(instance_id, is_linux_platform, is_asg_instance, metadata)

    def stand_alone_bash_script(self, is_linux_platform, instance_id, is_asg_instance, metadata=None):
        """
        Legacy method for standalone instances. Now delegates to new architecture.

        Args:
            is_linux_platform (bool): Whether instance is Linux
            instance_id (str): EC2 instance ID
            is_asg_instance (bool): Whether instance is part of ASG
            metadata (dict, optional): Pre-collected metadata

        Returns:
            str: Generated script or None
        """
        if is_asg_instance:
            logger.warning(f"stand_alone_bash_script called for ASG instance {instance_id}")
            return None

        return self.generate_datadog_script(instance_id, is_linux_platform, is_asg_instance, metadata)