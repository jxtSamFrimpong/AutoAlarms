# File: elasticache_alarm_system/delete_alarms.py

import boto3
from utils import logger, Notifier

# Initialize AWS clients
cloudwatch_client = boto3.client('cloudwatch')
elasticache_client = boto3.client('elasticache')
notifier = Notifier()

def delete_alarms_for_cache(cache_cluster_id):
    """
    Finds and deletes all CloudWatch alarms associated with a given ElastiCache cluster.
    A notification is sent before deletion.
    """
    logger.info(f"Starting alarm deletion for cluster: {cache_cluster_id}")
    
    # For deletion, we don't need to get node IDs from ElastiCache since the cluster 
    # might already be deleted. We'll find alarms by searching for the cache cluster ID
    # in alarm dimensions directly.

    alarms_to_delete = []

    # Iterate through all CloudWatch alarms to find ones for this cache cluster
    paginator = cloudwatch_client.get_paginator('describe_alarms')
    # Use cache_cluster_id as the prefix to narrow down the search
    for page in paginator.paginate():
        for alarm in page['MetricAlarms']:
            # Check if the alarm is for the deleted cluster by looking at dimensions
            is_elasticache = any(
                dim['Name'] == 'CacheClusterId' and dim['Value'] == cache_cluster_id 
                for dim in alarm.get('Dimensions', [])
            )
            # Also check alarm names that contain the cache cluster ID
            name_contains_cluster = cache_cluster_id in alarm['AlarmName']
            
            if is_elasticache or name_contains_cluster:
                alarms_to_delete.append(alarm['AlarmName'])

    if not alarms_to_delete:
        logger.info(f"No alarms found to delete for cluster {cache_cluster_id}.")
        return

    # Send a notification before deleting
    message = f"CloudWatch alarms for ElastiCache cluster '{cache_cluster_id}' are about to be deleted. The alarms are: {', '.join(alarms_to_delete)}"
    notifier.send_msteams_message(message)

    # Delete the alarms in batches
    try:
        cloudwatch_client.delete_alarms(AlarmNames=alarms_to_delete)
        logger.info(f"Successfully deleted {len(alarms_to_delete)} alarms for cluster {cache_cluster_id}.")
    except Exception as e:
        logger.error(f"Failed to delete alarms for cluster {cache_cluster_id}: {e}")


def delete_alarms_for_replication_group(replication_group_id):
    """
    Fallback function to find and delete all CloudWatch alarms associated with a replication group
    when we can't query ElastiCache API (e.g., during deletion).
    This searches for alarms by looking for the replication group ID in alarm names and dimensions.
    """
    logger.info(f"Starting fallback alarm deletion for replication group: {replication_group_id}")
    
    alarms_to_delete = []

    # Iterate through all CloudWatch alarms to find ones for this replication group
    paginator = cloudwatch_client.get_paginator('describe_alarms')
    for page in paginator.paginate():
        for alarm in page['MetricAlarms']:
            # Check if the alarm contains the replication group ID in its name
            # ElastiCache alarms typically contain the cluster ID in the name
            name_contains_replication_group = replication_group_id in alarm['AlarmName']
            
            # Check if any cache cluster dimension starts with the replication group ID
            # Replication group clusters are typically named like: replication-group-id-001, replication-group-id-002
            has_related_cluster = any(
                dim['Name'] == 'CacheClusterId' and dim['Value'].startswith(replication_group_id + '-')
                for dim in alarm.get('Dimensions', [])
            )
            
            # Check if this is an ElastiCache alarm (has AWS/ElastiCache namespace)
            is_elasticache_alarm = alarm.get('Namespace') == 'AWS/ElastiCache'
            
            if is_elasticache_alarm and (name_contains_replication_group or has_related_cluster):
                alarms_to_delete.append(alarm['AlarmName'])
                logger.info(f"Found alarm to delete: {alarm['AlarmName']}")

    if not alarms_to_delete:
        logger.info(f"No alarms found to delete for replication group {replication_group_id}.")
        return

    # Send a notification before deleting
    message = f"CloudWatch alarms for ElastiCache replication group '{replication_group_id}' are about to be deleted. The alarms are: {', '.join(alarms_to_delete)}"
    notifier.send_msteams_message(message)

    # Delete the alarms in batches
    try:
        cloudwatch_client.delete_alarms(AlarmNames=alarms_to_delete)
        logger.info(f"Successfully deleted {len(alarms_to_delete)} alarms for replication group {replication_group_id}.")
    except Exception as e:
        logger.error(f"Failed to delete alarms for replication group {replication_group_id}: {e}")

