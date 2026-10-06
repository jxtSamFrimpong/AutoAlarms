import json
import logging
import boto3
import os

from dd_install import InstallationScriptGenerator
from ec2_metadata_collector import EC2MetadataCollector
from datadog_script_generator import DatadogScriptGenerator

# --- Centralized Logging Configuration ---
logger = logging.getLogger()
logger.setLevel(logging.INFO)

class SsmCommandRunner:
    """
    A class to run SSM commands based on instance platform and ASG membership.
    """
    def __init__(self):
        """
        Initializes the SSM client for the given region and new metadata collection components.
        """
        self.account_name = os.environ.get('ACCOUNT_NAME')
        self.region_name = os.environ.get('CURRENT_AWS_REGION')
        self.ssm_client = boto3.client('ssm', region_name=self.region_name)
        self.ec2_client = boto3.client('ec2', region_name=self.region_name)

        # Legacy script generator (for backward compatibility during transition)
        self.script_generator = InstallationScriptGenerator(self.account_name)

        # New components for improved metadata collection
        self.datadog_script_generator = DatadogScriptGenerator()

        # Datadog configuration from environment
        self.dd_config = {
            'api_key': os.environ.get('DD_API_KEY'),
            'site': os.environ.get('DD_SITE')
        }

        # Force install flag from environment
        self.force_install = os.environ.get('FORCE_INSTALL', 'false').lower()

    def _is_linux_platform(self, platform_details):
        """
        Checks if the instance is running on a Linux platform.
        """
        logger.info(f"Checking if platform details indicate a Linux instance")
        print("Platform details:",   platform_details)
        if platform_details is None:
            return False
        return 'linux' in platform_details.lower() or  'unix' in platform_details.lower()

    def _is_asg_instance(self, instance_tags):
        """
        Determines if an instance is part of an Auto Scaling Group (ASG).
        It does this by checking for the 'aws:autoscaling:groupName' tag key.
        """
        for tag in instance_tags:
            if tag['Key'] == 'aws:autoscaling:groupName':
                return True
        return False

    def get_instance_platform(self, instance_id):
        """
        Retrieves the platform details (Linux or Windows) of a given EC2 instance.

        Args:
            instance_id (str): The ID of the EC2 instance.

        Returns:
            str: "Windows" if the instance is a Windows instance, "Linux" otherwise,
                or None if the instance is not found.
        """
        
        try:
            response = self.ec2_client.describe_instances(InstanceIds=[instance_id])
            print("Describe instances response:", response)
            reservations = response['Reservations']

            if reservations:
                instance = reservations[0]['Instances'][0]
                if 'PlatformDetails' in instance:
                    return instance['PlatformDetails']
                return None
            else:
                return None  # Instance not found

        except Exception as e:
            print(f"Error retrieving instance platform for {instance_id}: {e}")
            return None

    def get_instance_tags(self, instance_id):
        """
        Retrieves the tags of a given EC2 instance.

        Args:
            instance_id (str): The ID of the EC2 instance.

        Returns:
            list: A list of tags associated with the instance, or an empty list if not found.
        """
        try:
            response = self.ec2_client.describe_instances(InstanceIds=[instance_id])
            reservations = response['Reservations']

            if reservations:
                return reservations[0]['Instances'][0].get('Tags', [])
            else:
                return []  # Instance not found

        except Exception as e:
            logger.error(f"Error retrieving tags for instance {instance_id}: {e}", exc_info=True)
            return []

    def execute_ssm_command(self, instance_id):
        """
        Executes the appropriate SSM command to install the Datadog agent.
        Uses new metadata collection approach to eliminate IMDS dependencies.
        """
        logger.info(f"Starting Datadog agent installation for instance {instance_id}")

        try:
            # Step 1: Collect all metadata using new boto3-based approach
            metadata_collector = EC2MetadataCollector(instance_id, self.region_name)
            metadata = metadata_collector.collect_all_metadata()

            logger.info(f"Successfully collected metadata for instance {instance_id}")
            logger.debug(f"Metadata collected: {metadata}")

            # Step 2: Check if instance is Linux platform
            instance_platform = self.get_instance_platform(instance_id)
            is_linux_platform = self._is_linux_platform(instance_platform)

            if not is_linux_platform:
                logger.info(f"Instance {instance_id} is not a Linux platform. Skipping Datadog installation.")
                logger.info(f"Instance {instance_id} platform details: {instance_platform}")
                return None

            # Datadog exclusion filtering is applied upstream in lambda_function.py
            # before this method is called.

            # Step 3: Generate installation script with pre-populated metadata
            logger.info(f"Generating Datadog installation script for instance {instance_id} (force_install={self.force_install})")
            installation_script = self.datadog_script_generator.generate_script(
                metadata=metadata,
                dd_config=self.dd_config,
                force_install=self.force_install
            )

            # Step 4: Validate generated script
            if not self.datadog_script_generator.validate_script(installation_script):
                raise RuntimeError("Generated script failed validation")

            # Step 5: Execute script via SSM
            logger.info(f"Executing Datadog installation script on instance {instance_id}")

            document_name = "AWS-RunShellScript"
            parameters = {
                "commands": [installation_script]
            }

            response = self.ssm_client.send_command(
                InstanceIds=[instance_id],
                DocumentName=document_name,
                Parameters=parameters
            )

            command_id = response['Command']['CommandId']
            logger.info(f"SSM command sent successfully to instance {instance_id}. Command ID: {command_id}")

            # Log success metrics
            is_asg = metadata.get('is_asg_instance', 'false') == 'true'
            logger.info(f"Datadog installation initiated for {instance_id} - ASG: {is_asg}, Platform: {instance_platform}")

            return command_id

        except Exception as e:
            logger.error(f"Failed to execute SSM command for instance {instance_id}: {e}", exc_info=True)

            # Fallback to legacy method if new approach fails (during transition period)
            logger.warning(f"Attempting fallback to legacy installation method for instance {instance_id}")
            return self._execute_legacy_ssm_command(instance_id)

    def _execute_legacy_ssm_command(self, instance_id):
        """
        Legacy SSM command execution for fallback during transition period.
        This method uses the old IMDS-based approach.
        """
        logger.warning(f"Using legacy installation method for instance {instance_id}")

        try:
            # Legacy platform and ASG detection
            instance_platform = self.get_instance_platform(instance_id)
            instance_tags = self.get_instance_tags(instance_id)

            is_linux_platform = self._is_linux_platform(instance_platform)
            if not is_linux_platform:
                logger.info(f"Instance {instance_id} is not a Linux platform. Skipping SSM command.")
                return None

            # Datadog exclusion filtering is applied upstream in lambda_function.py
            # before this method is called.

            is_asg_instance = self._is_asg_instance(instance_tags)
            document_name = "AWS-RunShellScript"

            if is_asg_instance:
                logger.info(f"Instance {instance_id} is part of an ASG. Using legacy ASG script.")
                script = self.script_generator.asg_bash_script(is_linux_platform, instance_id, is_asg_instance)
                if script is None:
                    logger.error(f"Failed to generate ASG script for {instance_id}")
                    return None
                parameters = {
                    "commands": [script]
                }
            else:
                logger.info(f"Instance {instance_id} is standalone. Using legacy standalone script.")
                script = self.script_generator.stand_alone_bash_script(is_linux_platform, instance_id, is_asg_instance)
                if script is None:
                    logger.error(f"Failed to generate standalone script for {instance_id}")
                    return None
                parameters = {
                    "commands": [script]
                }

            response = self.ssm_client.send_command(
                InstanceIds=[instance_id],
                DocumentName=document_name,
                Parameters=parameters
            )

            command_id = response['Command']['CommandId']
            logger.info(f"Legacy SSM command sent successfully to instance {instance_id}. Command ID: {command_id}")
            return command_id

        except Exception as e:
            logger.error(f"Legacy SSM command also failed for instance {instance_id}: {e}", exc_info=True)
            return None

        