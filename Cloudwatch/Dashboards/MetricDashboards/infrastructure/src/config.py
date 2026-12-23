import logging
import os
import boto3

REGION = os.environ.get('AWS_REGION', 'eu-west-1')
DASHBOARD_NAME = os.environ.get('DASHBOARD_NAME', 'OpenSearch-AutoDashboard')
ACCOUNT_ID = os.environ.get('ACCOUNT_ID', '111111111111')
LOG_LEVEL = os.environ.get('LOG_LEVEL', 'INFO')

GRID_WIDTH = 24  # CloudWatch dashboard grid system uses 24 units
WIDGET_HEIGHT = 6

es_client = boto3.client('opensearch', region_name=REGION)
cloudwatch_client = boto3.client('cloudwatch', region_name=REGION)

logger = logging.getLogger()
logger.setLevel(getattr(logging, LOG_LEVEL, logging.INFO))
