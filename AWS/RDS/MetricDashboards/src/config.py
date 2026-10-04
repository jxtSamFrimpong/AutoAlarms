import logging
import os
import boto3

REGION = os.environ.get('AWS_REGION', 'eu-west-1')
DASHBOARD_NAME = os.environ.get('DASHBOARD_NAME', 'RDS-AutoDashboard')
ACCOUNT_ID = os.environ.get('ACCOUNT_ID', '482004427340')
LOG_LEVEL = os.environ.get('LOG_LEVEL', 'INFO')

GRID_WIDTH = 24  # CloudWatch dashboard grid system uses 24 units
WIDGET_HEIGHT = 6
METRIC_PERIOD = int(os.environ.get('METRIC_PERIOD', '300'))  # CloudWatch period in seconds
MAX_INSTANCES_PER_WIDGET = 33  # CloudWatch Metric Math expression limit

rds_client = boto3.client('rds', region_name=REGION)
cloudwatch_client = boto3.client('cloudwatch', region_name=REGION)

logger = logging.getLogger()
logger.setLevel(getattr(logging, LOG_LEVEL, logging.INFO))
