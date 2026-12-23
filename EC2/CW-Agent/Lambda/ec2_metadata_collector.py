import boto3
import logging
import os
from typing import Dict, Optional

# --- Centralized Logging Configuration ---
logger = logging.getLogger()
logger.setLevel(logging.INFO)


class EC2MetadataCollector:
    """
    Collects all AWS-sourced metadata using boto3 EC2/STS clients
    instead of relying on Instance Metadata Service (IMDS) calls.
    """

    def __init__(self, instance_id: str, region: str):
        """
        Initialize the metadata collector with instance ID and region.

        Args:
            instance_id (str): The EC2 instance ID
            region (str): AWS region name
        """
        self.instance_id = instance_id
        self.region = region
        self.ec2_client = boto3.client('ec2', region_name=region)
        self.sts_client = boto3.client('sts')
        self._instance_data = None  # Cache for instance data

    def _describe_instance(self) -> Dict:
        """
        Single API call to get instance details with caching.

        Returns:
            dict: Instance data from EC2 describe_instances call

        Raises:
            RuntimeError: If instance cannot be found or described
        """
        if self._instance_data is None:
            try:
                response = self.ec2_client.describe_instances(
                    InstanceIds=[self.instance_id]
                )

                if not response['Reservations']:
                    raise RuntimeError(f"No reservations found for instance {self.instance_id}")

                if not response['Reservations'][0]['Instances']:
                    raise RuntimeError(f"No instances found in reservation for {self.instance_id}")

                self._instance_data = response['Reservations'][0]['Instances'][0]
                logger.info(f"Successfully retrieved instance data for {self.instance_id}")

            except Exception as e:
                logger.error(f"Failed to describe instance {self.instance_id}: {e}")
                raise RuntimeError(f"Failed to describe instance {self.instance_id}: {e}")

        return self._instance_data

    def _get_account_id(self) -> str:
        """
        Get AWS account ID from STS.

        Returns:
            str: AWS account ID
        """
        try:
            response = self.sts_client.get_caller_identity()
            account_id = response['Account']
            logger.info(f"Retrieved account ID: {account_id}")
            return account_id
        except Exception as e:
            logger.error(f"Failed to get AWS account ID: {e}")
            return "unknown"

    def _get_account_name(self) -> str:
        """
        Get account name from environment variable.

        Returns:
            str: Account name from ACCOUNT_NAME environment variable
        """
        return os.getenv('ACCOUNT_NAME') or 'unknown'

    def _get_instance_name(self) -> str:
        """
        Extract instance name from Name tag with fallback to instance ID.

        Returns:
            str: Instance name (hyphenated) or instance ID if no Name tag
        """
        try:
            instance = self._describe_instance()
            for tag in instance.get('Tags', []):
                if tag['Key'] == 'Name':
                    # Convert spaces to hyphens and make lowercase
                    name = '-'.join(tag['Value'].split()).strip().lower()
                    logger.info(f"Instance name: {name}")
                    return name

            # Fallback to instance ID if no name tag
            logger.warning(f"No Name tag found for {self.instance_id}, using instance ID")
            return self.instance_id

        except Exception as e:
            logger.error(f"Failed to get instance name: {e}")
            return self.instance_id

    def _get_tag_value(self, tag_key: str) -> str:
        """
        Generic tag value extractor.

        Args:
            tag_key (str): The tag key to look for

        Returns:
            str: Tag value or 'null' if not found
        """
        try:
            instance = self._describe_instance()
            for tag in instance.get('Tags', []):
                if tag['Key'] == tag_key:
                    return tag['Value']

            logger.debug(f"Tag {tag_key} not found for instance {self.instance_id}")
            return 'null'

        except Exception as e:
            logger.error(f"Failed to get tag {tag_key}: {e}")
            return 'null'

    def _get_instance_type(self) -> str:
        """
        Get instance type from instance details.

        Returns:
            str: Instance type (e.g., 't3.micro')
        """
        try:
            instance = self._describe_instance()
            instance_type = instance.get('InstanceType', 'unknown')
            logger.info(f"Instance type: {instance_type}")
            return instance_type
        except Exception as e:
            logger.error(f"Failed to get instance type: {e}")
            return 'unknown'

    def _get_availability_zone(self) -> str:
        """
        Get availability zone from placement information.

        Returns:
            str: Availability zone
        """
        try:
            instance = self._describe_instance()
            placement = instance.get('Placement', {})
            az = placement.get('AvailabilityZone', 'unknown')
            logger.info(f"Availability zone: {az}")
            return az
        except Exception as e:
            logger.error(f"Failed to get availability zone: {e}")
            return 'unknown'

    def _get_iam_role(self) -> str:
        """
        Extract IAM role name from instance profile.

        Returns:
            str: IAM role name or 'none' if no instance profile
        """
        try:
            instance = self._describe_instance()
            iam_profile = instance.get('IamInstanceProfile', {})

            if iam_profile:
                arn = iam_profile.get('Arn', '')
                if '/' in arn:
                    role_name = arn.split('/')[-1]
                    logger.info(f"IAM role: {role_name}")
                    return role_name

            logger.info("No IAM instance profile found")
            return 'none'

        except Exception as e:
            logger.error(f"Failed to get IAM role: {e}")
            return 'none'

    def _get_ami_id(self) -> str:
        """
        Get AMI ID from instance details.

        Returns:
            str: AMI ID
        """
        try:
            instance = self._describe_instance()
            ami_id = instance.get('ImageId', 'unknown')
            logger.info(f"AMI ID: {ami_id}")
            return ami_id
        except Exception as e:
            logger.error(f"Failed to get AMI ID: {e}")
            return 'unknown'

    def _get_vpc_id(self) -> str:
        """
        Get VPC ID from instance details.

        Returns:
            str: VPC ID
        """
        try:
            instance = self._describe_instance()
            vpc_id = instance.get('VpcId', 'unknown')
            logger.info(f"VPC ID: {vpc_id}")
            return vpc_id
        except Exception as e:
            logger.error(f"Failed to get VPC ID: {e}")
            return 'unknown'

    def _get_subnet_id(self) -> str:
        """
        Get subnet ID from instance details.

        Returns:
            str: Subnet ID
        """
        try:
            instance = self._describe_instance()
            subnet_id = instance.get('SubnetId', 'unknown')
            logger.info(f"Subnet ID: {subnet_id}")
            return subnet_id
        except Exception as e:
            logger.error(f"Failed to get subnet ID: {e}")
            return 'unknown'

    def _get_security_groups(self) -> str:
        """
        Get security group names/IDs from instance details.

        Returns:
            str: Comma-separated security group names
        """
        try:
            instance = self._describe_instance()
            security_groups = instance.get('SecurityGroups', [])

            sg_names = []
            for sg in security_groups:
                name = sg.get('GroupName', sg.get('GroupId', 'unknown'))
                sg_names.append(name)

            sg_list = ','.join(sg_names) if sg_names else 'none'
            logger.info(f"Security groups: {sg_list}")
            return sg_list

        except Exception as e:
            logger.error(f"Failed to get security groups: {e}")
            return 'none'

    def _is_asg_instance(self) -> bool:
        """
        Determine if instance is part of an Auto Scaling Group.

        Returns:
            bool: True if instance is part of ASG
        """
        try:
            asg_tag = self._get_tag_value('aws:autoscaling:groupName')
            is_asg = asg_tag != 'null'
            logger.info(f"Instance is ASG member: {is_asg}")
            return is_asg
        except Exception as e:
            logger.error(f"Failed to check ASG membership: {e}")
            return False

    def collect_all_metadata(self) -> Dict[str, str]:
        """
        Collect all AWS-sourced metadata in a single method.

        Returns:
            dict: Complete metadata dictionary ready for script injection
        """
        logger.info(f"Starting metadata collection for instance {self.instance_id}")

        try:
            metadata = {
                'account_id': self._get_account_id(),
                'account_name': self._get_account_name(),
                'instance_id': self.instance_id,
                'instance_name': self._get_instance_name(),
                'instance_type': self._get_instance_type(),
                'availability_zone': self._get_availability_zone(),
                'region': self.region,
                'iam_role': self._get_iam_role(),
                'ami_id': self._get_ami_id(),
                'vpc_id': self._get_vpc_id(),
                'subnet_id': self._get_subnet_id(),
                'security_groups': self._get_security_groups(),
                'product_team': self._get_tag_value('ProductTeam'),
                'product_category': self._get_tag_value('ProductCategory'),
                'is_asg_instance': str(self._is_asg_instance()).lower()
            }

            logger.info(f"Successfully collected metadata for instance {self.instance_id}")
            logger.debug(f"Metadata: {metadata}")

            return metadata

        except Exception as e:
            logger.error(f"Failed to collect metadata for instance {self.instance_id}: {e}")
            raise RuntimeError(f"Metadata collection failed: {e}")