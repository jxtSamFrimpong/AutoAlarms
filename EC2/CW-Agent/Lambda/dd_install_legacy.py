import boto3
import logging
import os

from ec2_metadata_collector import EC2MetadataCollector
from datadog_script_generator import DatadogScriptGenerator

# --- Centralized Logging Configuration ---
# Create a logger and set the logging level
logger = logging.getLogger()
logger.setLevel(logging.INFO)


stand_alone_bash_script = """#!/bin/bash
# Install the CloudWatch agent on a standalone EC2 instance 
"""

class InstallationScriptGenerator:
    def __init__(self, account_name):
        self.account_name = account_name
        self.account_id = self.get_aws_account_id()
        self.region = os.environ.get('CURRENT_AWS_REGION', 'us-east-1')

        # New components for improved metadata collection
        self.datadog_script_generator = DatadogScriptGenerator()
        self.dd_config = {
            'api_key': os.environ.get('DD_API_KEY', 'your_api_key_here'),
            'site': os.environ.get('DD_SITE', 'datadoghq.com')
        }

    
    def get_aws_account_id(self):
        """
        Retrieves the AWS account ID using boto3's STS client.
        """
        try:
            sts_client = boto3.client('sts')
            response = sts_client.get_caller_identity()
            account_id = response['Account']
            return account_id
        except Exception as e:
            print(f"Error retrieving AWS account ID: {e}")
            return None

    def asg_bash_script(self, _is_linux_platform, instance_id, _is_asg_instance, metadata=None):
        """
        Generates Datadog installation script for ASG instances using new metadata collection.
        Falls back to legacy IMDS-based script if metadata is not provided.
        """
        # Step 1: Check if the instance is Linux. If not, log and exit.
        if not _is_linux_platform:
            logger.info(f"Instance {instance_id} is not a Linux platform. Skipping script generation.")
            return None
        if not _is_asg_instance:
            logger.info(f"Instance {instance_id} is not part of an ASG. Should use standalone script.")
            return None

        logger.info(f"Generating ASG Datadog script for instance {instance_id}")

        # Use new metadata collection approach if metadata is provided
        if metadata:
            try:
                logger.info(f"Using new metadata collection approach for ASG instance {instance_id}")
                script = self.datadog_script_generator.generate_asg_script(metadata, self.dd_config)

                if self.datadog_script_generator.validate_script(script):
                    return script
                else:
                    logger.warning(f"Generated script validation failed for {instance_id}, falling back to legacy")

            except Exception as e:
                logger.error(f"Failed to generate new script for {instance_id}: {e}, falling back to legacy")

        # Fallback to legacy IMDS-based script
        logger.warning(f"Using legacy IMDS-based script for ASG instance {instance_id}")
        scripts = f'''#!/bin/bash
        # Define Datadog variables (LEGACY - uses IMDS)
        export DD_API_KEY="{os.environ.get('DD_API_KEY', 'your_api_key_here')}"
        export DD_SITE="{os.environ.get('DD_SITE', 'datadoghq.com')}"
        ACCOUNT_ID={self.account_id}
        ACCOUNT_NAME={self.account_name}
        ''' + '''

# Usage message
usage() {
echo "Usage: $0 <ACCOUNT_ID>"
echo "Example: $0 123456789012"
exit 1
}

# Check if ACCOUNT_ID is provided
if [[ -z "$ACCOUNT_ID" ]]; then
echo "Error: ACCOUNT_ID not provided."
usage
fi

if [[ -z "$ACCOUNT_NAME" ]]; then
echo "Error: ACCOUNT_NAME not provided."
usage
fi

# Validate ACCOUNT_ID format (12-digit number)
#if ! [[ "$ACCOUNT_ID" =~ ^[0-9]{\{12}$ ]]; then
#echo "Error: Invalid AWS ACCOUNT_ID format: '$ACCOUNT_ID'"
#usage
#fi

echo "ACCOUNT_ID is valid: $ACCOUNT_ID"

echo "About to start installing Datadog Agent"

# Function to fetch the IMDSv2 token
get_metadata_token() {
curl -s -X PUT "http://169.254.169.254/latest/api/token" \\
    -H "X-aws-ec2-metadata-token-ttl-seconds: 21600" || {
    echo "Error: Failed to fetch metadata token."
    exit 1
}
}

# Function to fetch the Name tag
get_instance_name_tag() {
local token=$1
curl -s -H "X-aws-ec2-metadata-token: $token" \\
    "http://169.254.169.254/latest/meta-data/tags/instance/Name" || {
    echo "Error: Failed to fetch instance Name tag."
    exit 1
}
}

get_instance_product_team() {
local token=$1
local url="http://169.254.169.254/latest/meta-data/tags/instance/ProductTeam"
local value

value=$(curl -s -f -H "X-aws-ec2-metadata-token: $token" "$url" 2>/dev/null) || return 0

if [[ "$value" =~ ^[a-zA-Z0-9_-]+$ ]]; then
    echo "$value"
else
    echo "null"
fi
}

get_instance_product_category() {
local token=$1
local url="http://169.254.169.254/latest/meta-data/tags/instance/ProductCategory"
local value

value=$(curl -s -f -H "X-aws-ec2-metadata-token: $token" "$url" 2>/dev/null) || return 0

if [[ "$value" =~ ^[a-zA-Z0-9_-]+$ ]]; then
    echo "$value"
else
    echo "null"
fi
}

get_instance_type() {
local token=$1
curl -s -H "X-aws-ec2-metadata-token: $token" \\
    "http://169.254.169.254/latest/meta-data/instance-type" || {
    echo "Error: Failed to fetch instance Type."
    exit 1
}
}

get_availability_zone() {
local token=$1
curl -s -H "X-aws-ec2-metadata-token: $token" \\
    "http://169.254.169.254/latest/meta-data/placement/availability-zone" || {
    echo "Error: Failed to fetch instance AZ."
    exit 1
}
}

get_region() {
local token=$1
local az

az=$(curl -sf -H "X-aws-ec2-metadata-token: $token" \\
    "http://169.254.169.254/latest/meta-data/placement/availability-zone") || {
    echo "Error: Failed to fetch instance region." >&2
    return 1
}

echo "${az::-1}"
}

get_security_credentials() {
local token=$1
curl -s -H "X-aws-ec2-metadata-token: $token" \\
    "http://169.254.169.254/latest/meta-data/iam/security-credentials" || {
    echo "Error: Failed to fetch instance IAM Role"
    exit 1
}
}

get_ami() {
local token=$1
curl -s -H "X-aws-ec2-metadata-token: $token" \\
    "http://169.254.169.254/latest/meta-data/ami-id" || {
    echo "Error: Failed to fetch instance AMI"
    exit 1
}
}

get_os_name() {
name=$(grep -E '^NAME=' /etc/os-release | cut -d '=' -f2- | tr -d '"')
echo "$name"
}

get_os_version() {
version_id=$(grep -E '^VERSION_ID=' /etc/os-release | cut -d '=' -f2- | tr -d '"')
echo "$version_id"
}

get_kernel() {
kernel_name=$(uname -s)
kernel_release=$(uname -r)
echo "$kernel_name.$kernel_release"
}

# Function to hyphenate spaces in a string
hyphenate_name() {
echo "$1" | sed 's/ /-/g'
}

# Main script execution
TOKEN=$(get_metadata_token)

if [ -z "$TOKEN" ]; then
echo "Error: Failed to retrieve metadata token. Ensure IMDSv2 is enabled and accessible."
exit 1
fi

INSTANCE_NAME=$(get_instance_name_tag "$TOKEN")

if [ -z "$INSTANCE_NAME" ]; then
echo "Error: Instance Name tag is not set. Exiting."
exit 1
fi

# Hyphenate the Name tag and export as HOSTNAME
export HOSTNAME=$(hyphenate_name "$INSTANCE_NAME")

echo "Using hostname: $HOSTNAME"

# Install the Datadog agent
bash -c "$(curl -L https://install.datadoghq.com/scripts/install_script_agent7.sh)" || {
echo "Error: Failed to install Datadog agent."
exit 1
}

# Ensure the directory exists
if [ ! -d "/etc/datadog-agent" ]; then
echo "Creating /etc/datadog-agent directory..."
mkdir -p /etc/datadog-agent || {
    echo "Error: Failed to create /etc/datadog-agent directory."
    exit 1
}
fi

instance_type=$(get_instance_type "$TOKEN")
availability_zone=$(get_availability_zone "$TOKEN")
region=$(get_region "$TOKEN")
iam_profile=$(get_security_credentials "$TOKEN")
ami=$(get_ami "$TOKEN")
kernel=$(get_kernel)
product_team=$(get_instance_product_team "$TOKEN")
product_category=$(get_instance_product_category "$TOKEN")
os_name=$(get_os_name)
os_version=$(get_os_version)

# Update Datadog configuration
cat > /etc/datadog-agent/datadog.yaml << EOF
api_key: $DD_API_KEY
site: $DD_SITE
tags:
- name:$HOSTNAME
- availability-zone:$availability_zone
- aws_account:$ACCOUNT_ID
- aws_account_name:$ACCOUNT_NAME
- cloud_provider:aws
- iam_profile:$iam_profile
- instance-type:$instance_type
- kernel:$kernel
- region:$region
- product_team:$product_team
- product_category:$product_category
- os_name:$os_name
- os_version:$os_version
process_config:
process_collection:
    enabled: true
EOF

# Restart the Datadog agent to apply changes
systemctl restart datadog-agent || {
echo "Error: Failed to restart Datadog agent."
exit 1
}

echo "Datadog agent installed and configured successfully."
        '''
        return scripts

    def stand_alone_bash_script(self, _is_linux_platform, instance_id, _is_asg_instance, metadata=None):
        """
        Generates Datadog installation script for standalone instances using new metadata collection.
        Falls back to legacy IMDS-based script if metadata is not provided.
        """
        # Step 1: Check if the instance is Linux. If not, log and exit.
        if not _is_linux_platform:
            logger.info(f"Instance {instance_id} is not a Linux platform. Skipping script generation.")
            return None
        if _is_asg_instance:
            logger.info(f"Instance {instance_id} is part of an ASG. Should use ASG script.")
            return None

        logger.info(f"Generating standalone Datadog script for instance {instance_id}")

        # Use new metadata collection approach if metadata is provided
        if metadata:
            try:
                logger.info(f"Using new metadata collection approach for standalone instance {instance_id}")
                script = self.datadog_script_generator.generate_standalone_script(metadata, self.dd_config)

                if self.datadog_script_generator.validate_script(script):
                    return script
                else:
                    logger.warning(f"Generated script validation failed for {instance_id}, falling back to legacy")

            except Exception as e:
                logger.error(f"Failed to generate new script for {instance_id}: {e}, falling back to legacy")

        # Fallback to legacy IMDS-based script
        logger.warning(f"Using legacy IMDS-based script for standalone instance {instance_id}")
        scripts = f'''#!/bin/bash
        # Define Datadog variables (LEGACY - uses IMDS)
        export DD_API_KEY="{os.environ.get('DD_API_KEY', 'your_api_key_here')}"
        export DD_SITE="{os.environ.get('DD_SITE', 'datadoghq.com')}"
        ACCOUNT_ID={self.account_id}
        ACCOUNT_NAME={self.account_name}
        ''' + '''

# Usage message
usage() {
echo "Usage: $0 <ACCOUNT_ID>"
echo "Example: $0 123456789012"
exit 1
}

# Check if ACCOUNT_ID is provided
if [[ -z "$ACCOUNT_ID" ]]; then
echo "Error: ACCOUNT_ID not provided."
usage
fi

if [[ -z "$ACCOUNT_NAME" ]]; then
echo "Error: ACCOUNT_NAME not provided."
usage
fi

# Validate ACCOUNT_ID format (12-digit number)
#if ! [[ "$ACCOUNT_ID" =~ ^[0-9]{\{12}$ ]]; then
#echo "Error: Invalid AWS ACCOUNT_ID format: '$ACCOUNT_ID'"
#usage
#fi

echo "ACCOUNT_ID is valid: $ACCOUNT_ID"

echo "About to start installing Datadog Agent"

# Function to fetch the IMDSv2 token
get_metadata_token() {
curl -s -X PUT "http://169.254.169.254/latest/api/token" \\
    -H "X-aws-ec2-metadata-token-ttl-seconds: 21600" || {
    echo "Error: Failed to fetch metadata token."
    exit 1
}
}

# Function to fetch the Name tag
get_instance_name_tag() {
local token=$1
curl -s -H "X-aws-ec2-metadata-token: $token" \\
    "http://169.254.169.254/latest/meta-data/tags/instance/Name" || {
    echo "Error: Failed to fetch instance Name tag."
    exit 1
}
}

get_instance_product_team() {
local token=$1
local url="http://169.254.169.254/latest/meta-data/tags/instance/ProductTeam"
local value

value=$(curl -s -f -H "X-aws-ec2-metadata-token: $token" "$url" 2>/dev/null) || return 0

if [[ "$value" =~ ^[a-zA-Z0-9_-]+$ ]]; then
    echo "$value"
else
    echo "null"
fi
}

get_instance_product_category() {
local token=$1
local url="http://169.254.169.254/latest/meta-data/tags/instance/ProductCategory"
local value

value=$(curl -s -f -H "X-aws-ec2-metadata-token: $token" "$url" 2>/dev/null) || return 0

if [[ "$value" =~ ^[a-zA-Z0-9_-]+$ ]]; then
    echo "$value"
else
    echo "null"
fi
}

get_instance_type() {
local token=$1
curl -s -H "X-aws-ec2-metadata-token: $token" \\
    "http://169.254.169.254/latest/meta-data/instance-type" || {
    echo "Error: Failed to fetch instance Type."
    exit 1
}
}

get_availability_zone() {
local token=$1
curl -s -H "X-aws-ec2-metadata-token: $token" \\
    "http://169.254.169.254/latest/meta-data/placement/availability-zone" || {
    echo "Error: Failed to fetch instance AZ."
    exit 1
}
}

get_region() {
local token=$1
local az

az=$(curl -sf -H "X-aws-ec2-metadata-token: $token" \\
    "http://169.254.169.254/latest/meta-data/placement/availability-zone") || {
    echo "Error: Failed to fetch instance region." >&2
    return 1
}

echo "${az::-1}"
}

get_security_credentials() {
local token=$1
curl -s -H "X-aws-ec2-metadata-token: $token" \\
    "http://169.254.169.254/latest/meta-data/iam/security-credentials" || {
    echo "Error: Failed to fetch instance IAM Role"
    exit 1
}
}

get_ami() {
local token=$1
curl -s -H "X-aws-ec2-metadata-token: $token" \\
    "http://169.254.169.254/latest/meta-data/ami-id" || {
    echo "Error: Failed to fetch instance AMI"
    exit 1
}
}

get_os_name() {
name=$(grep -E '^NAME=' /etc/os-release | cut -d '=' -f2- | tr -d '"')
echo "$name"
}

get_os_version() {
version_id=$(grep -E '^VERSION_ID=' /etc/os-release | cut -d '=' -f2- | tr -d '"')
echo "$version_id"
}

get_kernel() {
kernel_name=$(uname -s)
kernel_release=$(uname -r)
echo "$kernel_name.$kernel_release"
}

# Function to hyphenate spaces in a string
hyphenate_name() {
echo "$1" | sed 's/ /-/g'
}

# Main script execution
TOKEN=$(get_metadata_token)

if [ -z "$TOKEN" ]; then
echo "Error: Failed to retrieve metadata token. Ensure IMDSv2 is enabled and accessible."
exit 1
fi

INSTANCE_NAME=$(get_instance_name_tag "$TOKEN")

if [ -z "$INSTANCE_NAME" ]; then
echo "Error: Instance Name tag is not set. Exiting."
exit 1
fi

# Hyphenate the Name tag and export as HOSTNAME
export HOSTNAME=$(hyphenate_name "$INSTANCE_NAME")

echo "Using hostname: $HOSTNAME"

# Install the Datadog agent
bash -c "$(curl -L https://install.datadoghq.com/scripts/install_script_agent7.sh)" || {
echo "Error: Failed to install Datadog agent."
exit 1
}

# Ensure the directory exists
if [ ! -d "/etc/datadog-agent" ]; then
echo "Creating /etc/datadog-agent directory..."
mkdir -p /etc/datadog-agent || {
    echo "Error: Failed to create /etc/datadog-agent directory."
    exit 1
}
fi

instance_type=$(get_instance_type "$TOKEN")
availability_zone=$(get_availability_zone "$TOKEN")
region=$(get_region "$TOKEN")
iam_profile=$(get_security_credentials "$TOKEN")
ami=$(get_ami "$TOKEN")
kernel=$(get_kernel)
product_team=$(get_instance_product_team "$TOKEN")
product_category=$(get_instance_product_category "$TOKEN")
os_name=$(get_os_name)
os_version=$(get_os_version)

# Update Datadog configuration
cat > /etc/datadog-agent/datadog.yaml << EOF
api_key: $DD_API_KEY
site: $DD_SITE
hostname: $HOSTNAME
tags:
- name:$HOSTNAME
- availability-zone:$availability_zone
- aws_account:$ACCOUNT_ID
- aws_account_name:$ACCOUNT_NAME
- cloud_provider:aws
- iam_profile:$iam_profile
- instance-type:$instance_type
- kernel:$kernel
- region:$region
- product_team:$product_team
- product_category:$product_category
- os_name:$os_name
- os_version:$os_version
process_config:
process_collection:
  enabled: true
EOF

# Restart the Datadog agent to apply changes
systemctl restart datadog-agent || {
echo "Error: Failed to restart Datadog agent."
exit 1
}

echo "Datadog agent installed and configured successfully."
'''
        return scripts
        