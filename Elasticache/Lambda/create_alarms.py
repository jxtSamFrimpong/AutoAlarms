# File: elasticache_alarm_system/create_alarms.py

import boto3
from utils import logger
import json
import os
import time
from botocore.exceptions import ClientError

# Initialize AWS clients
cloudwatch_client = boto3.client('cloudwatch')
elasticache_client = boto3.client('elasticache')

class AlarmCreator:
    """
    Handles the creation and updating of CloudWatch alarms for ElastiCache clusters.
    """
    def __init__(self, account_name, alarm_actions, ok_actions, alarm_configs):
        self.account_name = account_name
        self.alarm_actions = alarm_actions
        self.ok_actions = ok_actions
        self.alarm_configs = alarm_configs
        self.api_call_delay = 0.2  # 200ms delay between CloudWatch API calls
        self.max_retries = 3
        self.retry_backoff_base = 1.0  # Base delay for exponential backoff

    def _get_alarm_name(self, cache_cluster_id, metric_name, threshold=None):
        """Constructs a standardized alarm name with an optional account prefix."""
        prefix = f"{self.account_name}: " if self.account_name else ""
        threshold_str = f" >= {threshold}" if threshold is not None else ""
        return f"{prefix}aws/redis {cache_cluster_id} {metric_name}{threshold_str}"
    
    def _extract_metric_name(self, metric_key):
        """
        Extracts the actual CloudWatch metric name from the metric key.
        Handles cases like "EngineCPUUtilization >= 60" -> "EngineCPUUtilization"
        """
        if " >=" in metric_key:
            return metric_key.split(" >=")[0].strip()
        elif " <=" in metric_key:
            return metric_key.split(" <=")[0].strip()
        elif " >" in metric_key:
            return metric_key.split(" >")[0].strip()
        elif " <" in metric_key:
            return metric_key.split(" <")[0].strip()
        else:
            return metric_key
    
    def _put_metric_alarm_with_retry(self, **payload):
        """
        Put metric alarm with retry logic and rate limiting to handle throttling
        """
        for attempt in range(self.max_retries):
            try:
                # Add rate limiting delay before each API call
                if attempt > 0 or hasattr(self, '_last_api_call_time'):
                    time.sleep(self.api_call_delay)
                
                # Track last API call time for rate limiting
                self._last_api_call_time = time.time()
                
                # Make the API call
                response = cloudwatch_client.put_metric_alarm(**payload)
                
                # Success - return immediately
                return response
                
            except ClientError as e:
                error_code = e.response.get('Error', {}).get('Code', '')
                
                if error_code == 'Throttling':
                    # Exponential backoff for throttling errors
                    backoff_delay = self.retry_backoff_base * (2 ** attempt)
                    logger.warning(f"CloudWatch throttling detected for alarm '{payload.get('AlarmName', 'unknown')}', retrying in {backoff_delay}s (attempt {attempt + 1}/{self.max_retries})")
                    
                    if attempt < self.max_retries - 1:  # Don't sleep on last attempt
                        time.sleep(backoff_delay)
                        continue
                    else:
                        # Final attempt failed
                        logger.error(f"CloudWatch throttling: Max retries exceeded for alarm '{payload.get('AlarmName', 'unknown')}'")
                        raise
                else:
                    # Non-throttling error - don't retry
                    logger.error(f"CloudWatch API error for alarm '{payload.get('AlarmName', 'unknown')}': {error_code} - {str(e)}")
                    raise
            except Exception as e:
                # Unexpected error - don't retry
                logger.error(f"Unexpected error creating alarm '{payload.get('AlarmName', 'unknown')}': {str(e)}")
                raise
        
        # Should never reach here
        raise Exception(f"Failed to create alarm '{payload.get('AlarmName', 'unknown')}' after {self.max_retries} attempts")

    def create_alarms_for_cache(self, cache_cluster_id, node_ids):
        """
        Creates or updates all configured CloudWatch alarms for a given cache cluster.
        """
        logger.info(f"Starting alarm creation for cluster: {cache_cluster_id}")
        
        total_alarms = len(node_ids) * len(self.alarm_configs.items())
        created_count = 0
        
        for node_id in node_ids:
            for metric_key, config in self.alarm_configs.items():
                try:
                    payload = self._get_alarm_payload(cache_cluster_id, node_id, metric_key, config)
                    
                    if payload:
                        # Use rate-limited API call instead of direct call
                        self._put_metric_alarm_with_retry(**payload)
                        created_count += 1
                        logger.info(f"✅ Successfully created/updated alarm: {payload['AlarmName']} ({created_count}/{total_alarms})")
                        
                except Exception as e:
                    logger.error(f"❌ Error creating/updating alarm for node {node_id} and metric {metric_key}: {e}")
        
        logger.info(f"🎯 Alarm creation completed for {cache_cluster_id}: {created_count}/{total_alarms} alarms processed")

    def _get_alarm_payload(self, cache_cluster_id, node_id, metric_key, config):
        """
        Builds the complete payload for a CloudWatch alarm based on the metric key.
        This mirrors the logic from the provided main.tf file.
        """
        # Extract actual CloudWatch metric name from metric key
        # Handle cases like "EngineCPUUtilization >= 60" -> "EngineCPUUtilization"
        actual_metric_name = self._extract_metric_name(metric_key)
        
        # Only add threshold to name if the metric_key doesn't already contain it
        threshold_for_name = None if any(op in metric_key for op in [' >=', ' <=', ' >', ' <']) else config.get('threshold')
        
        payload = {
            'AlarmName': self._get_alarm_name(cache_cluster_id, metric_key, threshold_for_name),
            'AlarmDescription': f"{metric_key} on {cache_cluster_id} redis cluster node {node_id}",
            'ComparisonOperator': 'GreaterThanOrEqualToThreshold',
            'EvaluationPeriods': config.get('evaluation_periods', 1),
            'DatapointsToAlarm': config.get('datapoints_to_alarm', 1),
            'AlarmActions': self.alarm_actions,
            'OKActions': self.ok_actions,
            'TreatMissingData': config.get('treat_missing_data', 'missing'),
            'Tags': [{'Key': 'ManagedBy', 'Value': 'ElastiCacheAlarmManager'}]
        }

        # Special case for FreeableSwapMems which uses metric math
        if metric_key == 'FreeableSwapMems':
            payload.update({
                'AlarmName': self._get_alarm_name(cache_cluster_id, "FreeableMemory < SwapUsage"),
                'AlarmDescription': f"{cache_cluster_id} redis cluster node {node_id} is under memory pressure",
                'ComparisonOperator': 'GreaterThanOrEqualToThreshold',
                'Threshold': 1.0,  # The expression returns 1 when the condition is met
                'Metrics': [
                    {
                        'Id': 'e1',
                        'Expression': 'IF(m1 < m2, 1, 0)',
                        'Label': 'NodeMemoryPressure',
                        'ReturnData': True
                    },
                    {
                        'Id': 'm2',
                        'MetricStat': {
                            'Metric': {
                                'Namespace': 'AWS/ElastiCache',
                                'MetricName': 'SwapUsage',
                                'Dimensions': [
                                    {'Name': 'CacheClusterId', 'Value': cache_cluster_id},
                                    {'Name': 'CacheNodeId', 'Value': node_id}
                                ]
                            },
                            'Period': config.get('period', 300),
                            'Stat': 'Average'
                        },
                        'ReturnData': False
                    },
                    {
                        'Id': 'm1',
                        'MetricStat': {
                            'Metric': {
                                'Namespace': 'AWS/ElastiCache',
                                'MetricName': 'FreeableMemory',
                                'Dimensions': [
                                    {'Name': 'CacheClusterId', 'Value': cache_cluster_id},
                                    {'Name': 'CacheNodeId', 'Value': node_id}
                                ]
                            },
                            'Period': config.get('period', 300),
                            'Stat': 'Average'
                        },
                        'ReturnData': False
                    }
                ]
            })
            # Note: For metric math alarms, we need the Threshold for comparison with the expression result
        else:
            payload.update({
                'MetricName': actual_metric_name,
                'Namespace': 'AWS/ElastiCache',
                'Period': config.get('period', 300),
                'Statistic': config.get('statistic', 'Average'),
                'Dimensions': [
                    {'Name': 'CacheClusterId', 'Value': cache_cluster_id},
                    {'Name': 'CacheNodeId', 'Value': node_id}
                ]
            })
            
            # Special case for ReplicationLag to convert from ms to seconds
            if actual_metric_name == 'ReplicationLag':
                payload['Threshold'] = config['threshold'] / 1000.0
            else:
                payload['Threshold'] = config['threshold']
        
        return payload
