import json
import logging
import os
import urllib.request
import time
import boto3
from ssm_runc import SsmCommandRunner
from monitoring_eligibility import MonitoringEligibilityChecker

# --- Centralized Logging Configuration ---
# Create a logger and set the logging level
logger = logging.getLogger()
logger.setLevel(logging.INFO)

# --- Constants ---
# SSM documents for installing and starting the CloudWatch agent
SSM_INSTALL_DOCUMENT_NAME = 'AWS-ConfigureAWSPackage'
SSM_START_DOCUMENT_NAME = 'AmazonCloudWatch-ManageAgent'

# --- Adaptive Card Payloads ---
def create_success_card(instance_id, platform):
    """Generates the core Adaptive Card content for a success message."""
    return {
        "$schema": "http://adaptivecards.io/schemas/adaptive-card.json",
        "type": "AdaptiveCard",
        "version": "1.2",
        "body": [
            {
                "type": "TextBlock",
                "size": "Medium",
                "weight": "Bolder",
                "text": "✅ CloudWatch Agent Setup Complete"
            },
            {
                "type": "TextBlock",
                "text": f"The CloudWatch agent has been successfully installed and started on instance **{instance_id}**.",
                "wrap": True
            },
            {
                "type": "FactSet",
                "facts": [
                    { "title": "Instance ID:", "value": instance_id },
                    { "title": "Platform:", "value": platform }
                ]
            }
        ]
    }

def create_error_card(instance_id, error_message):
    """Generates the core Adaptive Card content for an error message."""
    return {
        "$schema": "http://adaptivecards.io/schemas/adaptive-card.json",
        "type": "AdaptiveCard",
        "version": "1.2",
        "body": [
            {
                "type": "TextBlock",
                "size": "Medium",
                "weight": "Bolder",
                "text": "❌ CloudWatch Agent Setup Failed"
            },
            {
                "type": "TextBlock",
                "text": f"Failed to set up the CloudWatch agent on instance **{instance_id}**.",
                "wrap": True
            },
            {
                "type": "FactSet",
                "facts": [
                    { "title": "Instance ID:", "value": instance_id },
                    { "title": "Reason:", "value": error_message }
                ]
            }
        ]
    }


class TeamsNotifier:
    """Handles sending messages to Microsoft Teams via a webhook."""
    def __init__(self, webhook_url):
        self.webhook_url = webhook_url
        if not self.webhook_url:
            logger.info("Teams webhook URL is not configured; notifications are disabled.")

    def send_message(self, message):
        """Sends a JSON payload to the Teams webhook and logs the response."""
        if not self.webhook_url:
            return
        try:
            headers = {'Content-Type': 'application/json'}
            data = json.dumps(message).encode('utf-8')
            req = urllib.request.Request(self.webhook_url, data=data, headers=headers)
            with urllib.request.urlopen(req) as response:
                response_body = response.read().decode('utf-8')
                logger.info(f"Successfully sent message to Teams. Status: {response.status}, Response: {response_body}")
        except urllib.error.HTTPError as e:
            error_body = e.read().decode('utf-8')
            logger.error(f"Failed to send message to Teams. HTTP Error: {e.code}, Reason: {e.reason}, Response: {error_body}")
        except Exception as e:
            logger.error(f"An unexpected error occurred while sending to Teams: {e}")


class SSMCloudWatchAgentInstaller:
    """Encapsulates the logic for installing and configuring the CloudWatch agent via SSM."""
    def __init__(self, instance_id, teams_notifier):
        self.instance_id = instance_id
        self.teams_notifier = teams_notifier
        self.ec2_client = boto3.client('ec2')
        self.ssm_client = boto3.client('ssm')
        self.platform = None

    def run(self):
        """Main execution flow for the installer."""
        try:
            logger.info(f"Starting CloudWatch agent setup for instance: {self.instance_id}")

            # 1. Check if SSM agent is online
            if not self._is_ssm_online():
                error_msg = "SSM agent is not online or not ready."
                self.teams_notifier.send_message(create_error_card(self.instance_id, error_msg))
                logger.error(error_msg)
                return

            # 2. Get instance platform (Windows or Linux)
            self._get_instance_platform()
            if not self.platform:
                error_msg = "Could not determine instance platform."
                self.teams_notifier.send_message(create_error_card(self.instance_id, error_msg))
                logger.error(error_msg)
                return
            
            logger.info(f"Instance {self.instance_id} platform is {self.platform}")

            # 3. Install the CloudWatch agent
            self._install_cloudwatch_agent()
            
            # 4. Start the CloudWatch agent with the correct config
            self._start_cloudwatch_agent()
            
            # 5. Send success notification
            success_card = create_success_card(self.instance_id, self.platform)
            self.teams_notifier.send_message(success_card)
            logger.info(f"Successfully configured CloudWatch agent on instance: {self.instance_id}")

        except Exception as e:
            error_msg = f"An unexpected error occurred: {e}"
            self.teams_notifier.send_message(create_error_card(self.instance_id, error_msg))
            logger.error(error_msg, exc_info=True)


    def _is_ssm_online(self):
        """Checks if the SSM agent on the instance is online."""
        try:
            # We need to wait for the SSM agent to be ready, this may take a few seconds
            # after the instance enters the 'running' state.
            max_retries = 18
            for i in range(max_retries):
                response = self.ssm_client.describe_instance_information(
                    Filters=[{'Key': 'InstanceIds', 'Values': [self.instance_id]}]
                )
                
                info_list = response.get('InstanceInformationList', [])
                if info_list:
                    ssm_status = info_list[0].get('PingStatus')
                    logger.info(f"SSM agent status for {self.instance_id} is: {ssm_status}")
                    if ssm_status == 'Online':
                        return True
                
                logger.info(f"SSM agent not online yet. Retrying in 10 seconds... ({i+1}/{max_retries})")
                time.sleep(10)
            
            return False

        except Exception as e:
            logger.error(f"Error checking SSM status for {self.instance_id}: {e}", exc_info=True)
            return False

    def _get_instance_platform(self):
        """Determines if the instance is Windows or Linux."""
        try:
            response = self.ec2_client.describe_instances(
                InstanceIds=[self.instance_id]
            )
            reservations = response.get('Reservations', [])
            if not reservations or not reservations[0].get('Instances'):
                logger.warning(f"No instance found with ID {self.instance_id}.")
                self.platform = None
                return

            platform_name = reservations[0]['Instances'][0].get('PlatformDetails', 'Linux/UNIX')
            self.platform = 'Windows' if 'Windows' in platform_name else 'Linux'
            
        except Exception as e:
            logger.error(f"Error determining platform for {self.instance_id}: {e}", exc_info=True)
            self.platform = None

    def _install_cloudwatch_agent(self):
        """Installs the CloudWatch agent using SSM."""
        logger.info(f"Installing CloudWatch agent on {self.instance_id}...")
        try:
            # Note: AWS-ConfigureAWSPackage doesn't require a parameter store config.
            response = self.ssm_client.send_command(
                InstanceIds=[self.instance_id],
                DocumentName=SSM_INSTALL_DOCUMENT_NAME,
                Parameters={
                    'action': ['Install'],
                    'name': ['AmazonCloudWatchAgent']
                }
            )
            command_id = response['Command']['CommandId']
            logger.info(f"SSM install command sent. Command ID: {command_id}")
            self._wait_for_ssm_command(command_id)
        except Exception as e:
            raise RuntimeError(f"Failed to install CloudWatch agent: {e}")

    def _start_cloudwatch_agent(self):
        """Starts the CloudWatch agent using SSM with a specific config."""
        config_param_name = os.environ.get(f'{self.platform.upper()}_CW_CONFIG_PARAM_NAME')
        if not config_param_name:
            raise ValueError(f"Environment variable for {self.platform} config is not set.")

        logger.info(f"Starting CloudWatch agent on {self.instance_id} with config from {config_param_name}...")
        try:
            response = self.ssm_client.send_command(
                # InstanceIds=[self.instance_id],
                Targets=[{'Key': 'InstanceIds', 'Values': [self.instance_id]}],
                DocumentName=SSM_START_DOCUMENT_NAME,
                Parameters={
                    'action': ['configure'],     # Can be ignored for Parameter Store
                    'mode': ['ec2'],
                    'optionalConfigurationLocation': [config_param_name],
                    'optionalConfigurationSource': ['ssm'],
                    'optionalRestart': ['yes']
                }
            )
            command_id = response['Command']['CommandId']
            logger.info(f"SSM start command sent. Command ID: {command_id}")
            self._wait_for_ssm_command(command_id)
        except Exception as e:
            raise RuntimeError(f"Failed to start CloudWatch agent: {e}")

    def _wait_for_ssm_command(self, command_id):
        """Waits for an SSM command to complete."""
        waiter = self.ssm_client.get_waiter('command_executed')
        logger.info(f"Waiting for command {command_id} to complete...")
        try:
            waiter.wait(
                CommandId=command_id,
                InstanceId=self.instance_id,
                WaiterConfig={'Delay': 10, 'MaxAttempts': 30} # Wait up to 5 minutes
            )
            logger.info(f"SSM command {command_id} executed successfully.")
        except Exception as e:
            raise RuntimeError(f"SSM command {command_id} failed to execute successfully: {e}")

class CloudWatchAlarmCreator:
    """Handles the creation of standard CloudWatch alarms for an instance."""
    def __init__(self, instance_id, region, ec2_client, is_asg_instance=False):
        self.instance_id = instance_id
        self.region = region
        self.cloudwatch_client = boto3.client('cloudwatch', region_name=self.region)
        self.sts_client = boto3.client('sts')
        self.ec2_client = ec2_client
        self.is_asg_instance = is_asg_instance
        
    def _get_account_id(self):
        """Fetches the AWS account ID."""
        try:
            return os.getenv('ACCOUNT_NAME', '')
        except Exception as e:
            logger.error(f"Failed to get AWS account ID: {e}")
            return None

    def _get_instance_name(self):
        """Fetches the 'Name' tag of the instance, or defaults to the instance ID."""
        try:
            response = self.ec2_client.describe_instances(
                InstanceIds=[self.instance_id],
                Filters=[{'Name': 'instance-state-name', 'Values': ['running']}]
            )
            if response['Reservations']:
                instance = response['Reservations'][0]['Instances'][0]
                for tag in instance.get('Tags', []):
                    if tag['Key'] == 'Name':
                        return '-'.join(tag['Value'].split()).strip().lower()
            # Fallback to instance ID if no name tag is found
            return self.instance_id
        except Exception as e:
            logger.error(f"Failed to get instance name for {self.instance_id}: {e}")
            return self.instance_id
            
    def create_alarms(self):
        """Creates all standard alarms for the instance."""
        account_id = self._get_account_id()
        account_name_to_show = ''
        if account_id != '':
            account_name_to_show = f"{account_id}: "
        instance_name = self._get_instance_name()

        topic_arn = os.environ.get('ALARM_SNS_TOPIC_ARN')
        alarm_actions = [topic_arn] if topic_arn else []
        if not alarm_actions:
            logger.warning("ALARM_SNS_TOPIC_ARN environment variable is not set, alarms will be created without actions.")
            
        logger.info("Creating CPU, Memory, and Status Check alarms.")
        
        try:
            self.create_cpu_alarms(account_name_to_show, instance_name, alarm_actions)
            self.create_memory_alarm(account_name_to_show, instance_name, alarm_actions)
            self.create_status_check_alarms(account_name_to_show, instance_name, alarm_actions)
        except Exception as e:
            if e.response['Error']['Code'] == 'ThrottlingException':
                logger.error("ThrottlingException caught. Sending payload to dead letter queue.")
                
                # # Prepare the DLQ payload with all the original details
                # dlq_payload = {
                #     "original_payload": event,  # The original event that caused the error
                #     "target_function": context.function_name,
                #     "source_function": "EC2AlarmsRefresher" # The refresher function
                # }
                
                # # Publish to SNS
                # sns_client.publish(
                #     TopicArn=dead_letter_queue_topic_arn,
                #     Message=json.dumps(dlq_payload)
                # )
        
    def create_cpu_alarms(self, account_id, instance_name,  alarm_actions):
        """Creates CPU utilization alarms at 70% and 85%."""
        alarms_to_create = [
            {'threshold': 70, 'name_suffix': 'CPU > 70%'},
            {'threshold': 85, 'name_suffix': 'CPU > 85%'}
        ]

        for alarm in alarms_to_create:
            # Add instance ID suffix for ASG instances
            if self.is_asg_instance:
                alarm_name = f"{account_id}aws/ec2 {instance_name} {alarm['name_suffix']} ({self.instance_id})"
            else:
                alarm_name = f"{account_id}aws/ec2 {instance_name} {alarm['name_suffix']}"
            try:
                self.cloudwatch_client.put_metric_alarm(
                    AlarmName=alarm_name,
                    ComparisonOperator='GreaterThanThreshold',
                    EvaluationPeriods=1,
                    DatapointsToAlarm=1,
                    MetricName='CPUUtilization',
                    Namespace='AWS/EC2',
                    Period=300,  # 5 minutes
                    Statistic='Maximum',
                    Threshold=float(alarm['threshold']),
                    ActionsEnabled=True,
                    AlarmActions=alarm_actions,
                    Unit='Percent',
                    Dimensions=[
                        {'Name': 'InstanceId', 'Value': self.instance_id}
                    ]
                )
                logger.info(f"Successfully created alarm: {alarm_name}")
            except Exception as e:
                logger.error(f"Failed to create alarm {alarm_name}: {e}")

    def create_memory_alarm(self, account_id, instance_name,  alarm_actions):
        """Creates a memory utilization alarm at 80%."""
        # Add instance ID suffix for ASG instances
        if self.is_asg_instance:
            alarm_name = f"{account_id}aws/ec2 {instance_name} High-Memory-Utilization > 80% ({self.instance_id})"
        else:
            alarm_name = f"{account_id}aws/ec2 {instance_name} High-Memory-Utilization > 80%"
        try:
            self.cloudwatch_client.put_metric_alarm(
                AlarmName=alarm_name,
                ComparisonOperator='GreaterThanThreshold',
                EvaluationPeriods=1,
                MetricName='mem_used_percent',
                Namespace='CWAgent',
                Period=300, # 5 minutes
                Statistic='Average',
                Threshold=80.0,
                ActionsEnabled=True,
                AlarmActions=alarm_actions,
                OKActions=alarm_actions,
                Unit='Percent',
                Dimensions=[
                    {'Name': 'InstanceId', 'Value': self.instance_id}
                ]
            )
            logger.info(f"Successfully created alarm: {alarm_name}")
        except Exception as e:
            logger.error(f"Failed to create alarm {alarm_name}: {e}")

    def create_status_check_alarms(self, account_id, instance_name, alarm_actions):
        """Creates alarms for system and instance status checks."""
        alarms_to_create = [
            {'metric': 'StatusCheckFailed_System', 'name_suffix': 'StatusCheckFailed-System'},
            {'metric': 'StatusCheckFailed_Instance', 'name_suffix': 'StatusCheckFailed-Instance'}
        ]

        for alarm in alarms_to_create:
            # Add instance ID suffix for ASG instances
            if self.is_asg_instance:
                alarm_name = f"{account_id}aws/ec2 {instance_name} {alarm['name_suffix']} ({self.instance_id})"
            else:
                alarm_name = f"{account_id}aws/ec2 {instance_name} {alarm['name_suffix']}"
            try:
                self.cloudwatch_client.put_metric_alarm(
                    AlarmName=alarm_name,
                    ComparisonOperator='GreaterThanOrEqualToThreshold',
                    EvaluationPeriods=1,
                    DatapointsToAlarm=1,
                    MetricName=alarm['metric'],
                    Namespace='AWS/EC2',
                    Period=60, # 1 minute
                    Statistic='Maximum',
                    Threshold=1.0,
                    ActionsEnabled=True,
                    AlarmActions=alarm_actions,
                    Unit='Count',
                    Dimensions=[
                        {'Name': 'InstanceId', 'Value': self.instance_id}
                    ]
                )
                logger.info(f"Successfully created alarm: {alarm_name}")
            except Exception as e:
                logger.error(f"Failed to create alarm {alarm_name}: {e}")

# --- Helper Functions ---
def get_instance_tags(ec2_client, instance_id):
    """
    Retrieves the tags of a given EC2 instance.

    Args:
        ec2_client: boto3 EC2 client
        instance_id (str): The ID of the EC2 instance.

    Returns:
        list: A list of tags associated with the instance, or an empty list if not found.
    """
    try:
        response = ec2_client.describe_instances(InstanceIds=[instance_id])
        reservations = response.get('Reservations', [])

        if reservations and reservations[0].get('Instances'):
            return reservations[0]['Instances'][0].get('Tags', [])
        else:
            logger.warning(f"No instance found with ID {instance_id}")
            return []

    except Exception as e:
        logger.error(f"Error retrieving tags for instance {instance_id}: {e}", exc_info=True)
        return []


# --- Lambda Handler ---
def is_asg_instance(ec2_client, instance_id):
    """
    Determines if an instance is part of an Auto Scaling Group.
    Checks for the 'aws:autoscaling:groupName' tag.
    """
    try:
        response = ec2_client.describe_instances(InstanceIds=[instance_id])
        if response['Reservations']:
            instance = response['Reservations'][0]['Instances'][0]
            for tag in instance.get('Tags', []):
                if tag['Key'] == 'aws:autoscaling:groupName':
                    logger.info(f"Instance {instance_id} is part of ASG: {tag['Value']}")
                    return True
        logger.info(f"Instance {instance_id} is not part of an ASG")
        return False
    except Exception as e:
        logger.error(f"Error checking ASG membership for {instance_id}: {e}")
        return False

def lambda_handler(event, context):
    """Entry point for the Lambda function."""
    print(f"Received event: {json.dumps(event)}")
    try:
        # Get Teams webhook URL from Parameter Store
        ssm = boto3.client('ssm')
        sns_client = boto3.client('sns')
        ec2_client = boto3.client('ec2')
        # dead_letter_queue_topic_arn = os.environ.get('DEAD_LETTER_QUEUE_TOPIC_ARN')
        teams_webhook_url = os.environ.get('TEAMS_WEBHOOK_URL')

        teams_notifier = TeamsNotifier(teams_webhook_url)
        #logger.info(f"Teams notifier initialized successfully with webhook URL: {teams_webhook_url}")

        # Extract the instance ID from the EventBridge event
        instance_id = event['detail']['instance-id']
        region = os.environ.get('CURRENT_AWS_REGION')
        account_name=os.environ.get('ACCOUNT_NAME')
        logger.info(f"Processing event for instance ID: {instance_id}")

        # --- Determine monitoring configuration ---
        monitoring_checker = MonitoringEligibilityChecker()
        instance_tags = get_instance_tags(ec2_client, instance_id)
        config = monitoring_checker.check(instance_tags, instance_id)

        # --- CloudWatch Agent Installation (always) ---
        installer = SSMCloudWatchAgentInstaller(instance_id, teams_notifier)
        installer.run()

        # --- CloudWatch Alarms ---
        if config.create_alarms:
            is_asg = is_asg_instance(ec2_client, instance_id)
            alarm_creator = CloudWatchAlarmCreator(instance_id, region, ec2_client, is_asg_instance=is_asg)
            alarm_creator.create_alarms()
        else:
            logger.info(f"Skipping CloudWatch alarm creation for instance {instance_id}")

        # --- Datadog Agent Installation ---
        if config.install_datadog:
            dd_agent_installation = SsmCommandRunner()
            dd_agent_command_id = dd_agent_installation.execute_ssm_command(
                instance_id=instance_id
            )
            logger.info(f"SSM command for DD agent installation executed with ID: {dd_agent_command_id}")
        else:
            logger.info(f"Skipping Datadog agent installation for instance {instance_id}")
        
    except Exception as e:
        logger.error(f"Fatal error in lambda_handler: {e}", exc_info=True)
        # Attempt to notify Teams even on a fatal handler error
        if "response" in e and e.response['Error']['Code'] == 'ThrottlingException':
            logger.error("ThrottlingException caught. Sending payload to dead letter queue.")
            
            # # Prepare the DLQ payload with all the original details
            # dlq_payload = {
            #     "original_payload": event,  # The original event that caused the error
            #     "target_function": context.function_name,
            #     "source_function": "EC2AlarmsRefresher" # The refresher function
            # }
            
            # # Publish to SNS
            # sns_client.publish(
            #     TopicArn=dead_letter_queue_topic_arn,
            #     Message=json.dumps(dlq_payload)
            # )
        try:
            teams_notifier.send_message(create_error_card("unknown", f"A fatal Lambda error occurred: {e}"))
        except:
            logger.error("Failed to send fatal error message to Teams.")

    return {
        'statusCode': 200,
        'body': json.dumps('CloudWatch Agent Installation Process Complete')
    }
