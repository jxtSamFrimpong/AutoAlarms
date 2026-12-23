# File: elasticache_alarm_system/alarm_manager.py

import os
import json
import logging
import boto3
from create_alarms import AlarmCreator
from delete_alarms import delete_alarms_for_cache, delete_alarms_for_replication_group
from refresh_alarms import refresh_all_alarms
from utils import logger

# Initialize AWS clients
lambda_client = boto3.client('lambda')
events_client = boto3.client('events')

def schedule_delayed_retry(replication_group_id, retry_count, context, delay_minutes=3):
    """
    Schedule a delayed retry for alarm creation using EventBridge
    """
    try:
        # Create a one-time EventBridge rule that triggers in X minutes
        rule_name = f"elasticache-retry-{replication_group_id}-{retry_count}"
        
        # Schedule expression for X minutes from now
        from datetime import datetime, timedelta, timezone
        
        # Calculate the schedule time (UTC)
        now_utc = datetime.now(timezone.utc)
        schedule_time = now_utc + timedelta(minutes=delay_minutes)
        
        # Create the one-time schedule expression
        schedule_expression = schedule_time.strftime("cron(%M %H %d %m ? %Y)")
        
        # Create the rule
        events_client.put_rule(
            Name=rule_name,
            ScheduleExpression=schedule_expression,
            State='ENABLED',
            Description=f'Retry alarm creation for {replication_group_id} (attempt {retry_count})'
        )
        
        # Create the target (invoke this Lambda with retry payload)
        retry_payload = {
            'detail-type': 'ElastiCache Alarm Retry',
            'source': 'elasticache.alarm.retry',
            'detail': {
                'eventName': 'RetryCreateReplicationGroup',
                'replicationGroupId': replication_group_id,
                'retryCount': retry_count,
                'originalEventName': 'CreateReplicationGroup'
            }
        }
        
        events_client.put_targets(
            Rule=rule_name,
            Targets=[{
                'Id': '1',
                'Arn': context.invoked_function_arn,
                'Input': json.dumps(retry_payload)
            }]
        )
        
        logger.info(f"Scheduled retry for {replication_group_id} in {delay_minutes} minutes (attempt {retry_count})")
        return True
        
    except Exception as e:
        logger.error(f"Failed to schedule retry for {replication_group_id}: {e}")
        return False

def cleanup_retry_rule(replication_group_id, retry_count):
    """Clean up the one-time EventBridge rule after use"""
    try:
        rule_name = f"elasticache-retry-{replication_group_id}-{retry_count}"
        
        # Remove targets first
        events_client.remove_targets(
            Rule=rule_name,
            Ids=['1']
        )
        
        # Delete the rule
        events_client.delete_rule(Name=rule_name)
        
        logger.info(f"Cleaned up retry rule: {rule_name}")
        
    except Exception as e:
        logger.warning(f"Failed to cleanup retry rule {rule_name}: {e}")

def handle_replication_group_creation(replication_group_id, retry_count, context, 
                                       account_name, alarm_actions, ok_actions, alarm_configs):
    """
    Handle replication group creation and alarm setup.
    This function is called both from initial creation events and retry events.
    """
    max_retries = 5  # Maximum number of retry attempts
    delay_minutes = 3  # Minutes to wait between retries
    
    try:
        elasticache_client = boto3.client('elasticache')
        logger.info(f"Processing replication group: {replication_group_id} (attempt {retry_count + 1})")
        
        # First get the replication group details
        logger.info(f"🔍 Calling describe_replication_groups for: {replication_group_id}")
        response = elasticache_client.describe_replication_groups(
            ReplicationGroupId=replication_group_id
        )
        logger.info(f"✅ ElastiCache describe_replication_groups response received")
        logger.info(f"🔍 Response keys: {list(response.keys())}")
        logger.info(f"🔍 Response type: {type(response)}")
        
        if not response.get('ReplicationGroups'):
            logger.error(f"❌ No replication group found: {replication_group_id}")
            logger.error(f"❌ Response content: {response}")
            return {'statusCode': 404, 'body': f'Replication group not found: {replication_group_id}'}
            
        repl_group = response['ReplicationGroups'][0]
        repl_group_status = repl_group.get('Status', 'unknown')
        logger.info(f"Replication group {replication_group_id} status: {repl_group_status}")
        
        # Check if it's a supported engine and not serverless
        engine = repl_group.get('Engine', '').lower()
        is_serverless = repl_group.get('ServerlessCacheEnabled', False)
        
        if engine not in ['redis', 'valkey'] or is_serverless:
            logger.info(f"Skipping alarm creation for unsupported replication group type: {replication_group_id} (Engine: {engine}, Serverless: {is_serverless})")
            return {'statusCode': 200, 'body': 'Unsupported replication group type - skipped'}
        
        # Get all member clusters in the replication group
        member_clusters = repl_group.get('MemberClusters', [])
        if not member_clusters:
            logger.warning(f"No member clusters found in replication group: {replication_group_id}")
            return {'statusCode': 200, 'body': 'No member clusters found'}
        
        creator = AlarmCreator(account_name, alarm_actions, ok_actions, alarm_configs)
        
        # Track clusters that are not ready yet
        clusters_not_ready = []
        clusters_processed = 0
        
        # Create alarms for each cache cluster in the replication group
        for cluster_id in member_clusters:
            try:
                logger.info(f"Getting details for cache cluster: {cluster_id}")
                logger.info(f"🔍 Calling describe_cache_clusters for: {cluster_id}")
                cluster_response = elasticache_client.describe_cache_clusters(
                    CacheClusterId=cluster_id,
                    ShowCacheNodeInfo=True
                )
                logger.info(f"✅ ElastiCache describe_cache_clusters response received for: {cluster_id}")
                
                if not cluster_response.get('CacheClusters'):
                    logger.warning(f"No cache clusters found in response for {cluster_id}")
                    clusters_not_ready.append(cluster_id)
                    continue
                    
                cluster_info = cluster_response['CacheClusters'][0]
                cluster_status = cluster_info.get('CacheClusterStatus', 'unknown')
                logger.info(f"Cluster {cluster_id} status: {cluster_status}")
                
                # Check if CacheNodes exists and is populated
                cache_nodes = cluster_info.get('CacheNodes', [])
                if not cache_nodes:
                    logger.info(f"Cluster {cluster_id} not ready yet (status: {cluster_status})")
                    clusters_not_ready.append(cluster_id)
                    continue
                
                node_ids = [node['CacheNodeId'] for node in cache_nodes]
                logger.info(f"Found node IDs for {cluster_id}: {node_ids}")
                creator.create_alarms_for_cache(cluster_id, node_ids)
                clusters_processed += 1
                
            except Exception as e:
                logger.error(f"Error creating alarms for cluster {cluster_id} in replication group {replication_group_id}: {e}")
                import traceback
                logger.error(f"Traceback: {traceback.format_exc()}")
                clusters_not_ready.append(cluster_id)
        
        # Determine next action based on results
        total_clusters = len(member_clusters)
        
        if clusters_processed == total_clusters:
            logger.info(f"✅ Successfully created alarms for all {total_clusters} clusters in {replication_group_id}")
            return {'statusCode': 200, 'body': f'All alarms created successfully for {replication_group_id}'}
        
        elif clusters_not_ready and retry_count < max_retries:
            logger.info(f"🔄 {len(clusters_not_ready)}/{total_clusters} clusters not ready. Scheduling retry {retry_count + 1}/{max_retries}")
            
            if schedule_delayed_retry(replication_group_id, retry_count + 1, context, delay_minutes):
                return {'statusCode': 202, 'body': f'Retry scheduled for {replication_group_id} (attempt {retry_count + 1})'}
            else:
                logger.error(f"Failed to schedule retry for {replication_group_id}")
                return {'statusCode': 500, 'body': 'Failed to schedule retry'}
        
        else:
            # Max retries reached or other issues
            if retry_count >= max_retries:
                logger.warning(f"⚠️ Max retries ({max_retries}) reached for {replication_group_id}. {len(clusters_not_ready)} clusters still not ready.")
                return {'statusCode': 200, 'body': f'Max retries reached - weekly refresh will handle remaining clusters'}
            else:
                logger.error(f"❌ Unexpected state for {replication_group_id}")
                return {'statusCode': 500, 'body': 'Unexpected state in alarm creation'}
                
    except Exception as e:
        logger.error(f"Error in replication group creation handler for {replication_group_id}: {e}")
        import traceback
        logger.error(f"Full traceback: {traceback.format_exc()}")
        return {'statusCode': 500, 'body': f'Error processing {replication_group_id}: {str(e)}'}

def lambda_handler(event, context):
    """
    The main entry point for the Lambda function.
    Dispatches to different alarm management functions based on the event source.
    """
    try:
        print("🚀 ELASTICACHE ALARM MANAGER - Lambda handler starting...")
        logger.info("=== 🔔 ELASTICACHE ALARM MANAGER - RECEIVED EVENT ===")
        print('eventing...')
        print(event)
        try:
            logger.info("Event content: %s", json.dumps(event, indent=2, default=str))
        except Exception as json_error:
            logger.error(f"Failed to serialize event to JSON: {json_error}")
            logger.info(f"Event keys: {list(event.keys()) if isinstance(event, dict) else 'Not a dict'}")
    except Exception as early_error:
        print(f"❌ ELASTICACHE ALARM MANAGER - Early error in lambda handler: {early_error}")
        import traceback
        print(f"❌ ELASTICACHE ALARM MANAGER - Early traceback: {traceback.format_exc()}")
        return {'statusCode': 500, 'body': f'Early error: {str(early_error)}'}

    # --- Load configuration from environment variables ---
    try:
        alarm_configs = json.loads(os.environ.get('ALARM_CONFIGS', '{}'))
        alarm_actions = os.environ.get('ALARM_ACTIONS', '').split(',') if os.environ.get('ALARM_ACTIONS') else []
        ok_actions = os.environ.get('OK_ACTIONS', '').split(',') if os.environ.get('OK_ACTIONS') else []
        account_name = os.environ.get('ACCOUNT_NAME', '')
        lambda_invoke_function_name = os.environ.get('LAMBDA_INVOKE_FUNCTION_NAME', context.function_name)
    except json.JSONDecodeError as e:
        logger.error(f"Error decoding JSON environment variable: {e}")
        return {'statusCode': 500, 'body': 'Configuration error.'}

    logger.info("✅ Environment variables loaded successfully, proceeding to event normalization...")

    # --- Determine event structure and normalize ---
    
    # Check if this is a raw CloudTrail event (direct from test) or EventBridge-wrapped
    if event.get('eventSource') == 'elasticache.amazonaws.com' and 'eventName' in event:
        # This is a raw CloudTrail event (for testing)
        logger.info("📋 Detected raw CloudTrail event format")
        detail = event  # The event itself is the detail
        event_source = event.get('eventSource')
        detail_type = 'AWS API Call via CloudTrail'
        source = 'aws.elasticache'
    elif event.get('detail-type') == 'AWS API Call via CloudTrail' and 'detail' in event:
        # This is an EventBridge-wrapped CloudTrail event (production)
        logger.info("📋 Detected EventBridge-wrapped event format") 
        detail = event['detail']
        event_source = detail.get('eventSource')
        detail_type = event.get('detail-type')
        source = event.get('source')
    else:
        # Unknown event format
        detail = event.get('detail', {})
        event_source = detail.get('eventSource')
        detail_type = event.get('detail-type')
        source = event.get('source')
    
    # --- Log normalized event details ---
    logger.info("Event source: %s", source)
    logger.info("Detail-type: %s", detail_type)
    logger.info("Event name: %s", detail.get('eventName'))
    logger.info("Event source (detail): %s", event_source)
    logger.info("Request parameters: %s", json.dumps(detail.get('requestParameters', {}), indent=2))
    logger.info("=== 🔔 END EVENT DETAILS ===")

    # --- Debug dispatch conditions ---
    try:
        logger.info(f"🔍 DISPATCH DEBUG:")
        logger.info(f"   detail_type == 'AWS API Call via CloudTrail': {detail_type == 'AWS API Call via CloudTrail'}")
        logger.info(f"   event_source == 'elasticache.amazonaws.com': {event_source == 'elasticache.amazonaws.com'}")
        logger.info(f"   Combined condition: {detail_type == 'AWS API Call via CloudTrail' and event_source == 'elasticache.amazonaws.com'}")
    except Exception as debug_error:
        logger.error(f"Error in debug logging: {debug_error}")

    # --- Dispatch based on EventBridge rule trigger ---
    logger.info("🚀 Starting event dispatch logic...")

    # 0. Handle retry events (triggered by our scheduled retry mechanism)
    if detail_type == 'ElastiCache Alarm Retry' and source == 'elasticache.alarm.retry':
        replication_group_id = detail['replicationGroupId']
        retry_count = detail.get('retryCount', 1)
        
        logger.info(f"=== PROCESSING RETRY EVENT (attempt {retry_count}) ===")
        logger.info(f"Replication Group: {replication_group_id}")
        
        # Clean up the retry rule since we're processing it now
        cleanup_retry_rule(replication_group_id, retry_count)
        
        # Process as if it's a CreateReplicationGroup event
        return handle_replication_group_creation(replication_group_id, retry_count, context, 
                                                  account_name, alarm_actions, ok_actions, alarm_configs)

    # 1. Creation Flow (triggered by AWS API Call via CloudTrail)
    if detail_type == 'AWS API Call via CloudTrail' and event_source == 'elasticache.amazonaws.com':
        event_name = detail['eventName']
        logger.info(f"🎯 MATCHED ELASTICACHE API CALL - Event name: {event_name}")
        
        # Handle deletion events first
        if event_name == 'DeleteCacheCluster':
            logger.info(f"🗑️ PROCESSING CACHE CLUSTER DELETION")
            cache_cluster_id = detail['requestParameters']['cacheClusterId']
            delete_alarms_for_cache(cache_cluster_id)
            return {'statusCode': 200, 'body': 'Deletion flow processed.'}
        elif event_name == 'DeleteReplicationGroup':
            replication_group_id = detail['requestParameters']['replicationGroupId']
            logger.info(f"=== PROCESSING REPLICATION GROUP DELETION: {replication_group_id} ===")
            
            # For replication group deletion, we need to handle all its cache clusters
            try:
                elasticache_client = boto3.client('elasticache')
                logger.info(f"🔍 Attempting to describe replication group: {replication_group_id}")
                
                # Get all cache clusters in the replication group before deletion
                response = elasticache_client.describe_replication_groups(
                    ReplicationGroupId=replication_group_id
                )
                logger.info(f"✅ Successfully described replication group: {replication_group_id}")
                
                if response['ReplicationGroups']:
                    member_clusters = response['ReplicationGroups'][0].get('MemberClusters', [])
                    logger.info(f"Found {len(member_clusters)} member clusters: {member_clusters}")
                    
                    for cluster_id in member_clusters:
                        logger.info(f"Deleting alarms for cluster: {cluster_id}")
                        delete_alarms_for_cache(cluster_id)
                        
                else:
                    logger.warning(f"No replication groups found in response for {replication_group_id}")
                    
            except Exception as e:
                logger.error(f"Error in deletion flow for replication group {replication_group_id}: {e}")
                import traceback
                logger.error(f"Full traceback: {traceback.format_exc()}")
                
                # If we can't get the member clusters from ElastiCache (likely because it's being deleted),
                # we'll try to find alarms by searching for the replication group ID in alarm names
                logger.info(f"Attempting fallback alarm deletion by replication group ID: {replication_group_id}")
                try:
                    delete_alarms_for_replication_group(replication_group_id)
                except Exception as fallback_error:
                    logger.error(f"Fallback deletion also failed: {fallback_error}")
                    
            return {'statusCode': 200, 'body': 'Deletion flow processed.'}
        
        # Handle creation events
        elif event_name == 'CreateCacheCluster':
            cache_cluster_id = detail['requestParameters']['cacheClusterId']
            try:
                elasticache_client = boto3.client('elasticache')
                logger.info(f"🔍 Calling describe_cache_clusters for individual cluster: {cache_cluster_id}")
                response = elasticache_client.describe_cache_clusters(
                    CacheClusterId=cache_cluster_id,
                    ShowCacheNodeInfo=True
                )
                logger.info(f"✅ ElastiCache describe_cache_clusters response received for individual cluster: {cache_cluster_id}")
                cluster_info = response['CacheClusters'][0]
                
                # Filter for non-serverless Redis/Valkey
                engine = cluster_info['Engine'].lower()
                is_serverless = cluster_info.get('ServerlessCacheEnabled', False)
                if engine in ['redis', 'valkey'] and not is_serverless:
                    node_ids = [node['CacheNodeId'] for node in cluster_info['CacheNodes']]
                    creator = AlarmCreator(account_name, alarm_actions, ok_actions, alarm_configs)
                    creator.create_alarms_for_cache(cache_cluster_id, node_ids)
                else:
                    logger.info(f"Skipping alarm creation for unsupported cache type: {cache_cluster_id} (Engine: {engine}, Serverless: {is_serverless})")

            except Exception as e:
                logger.error(f"Error in creation flow for {cache_cluster_id}: {e}")
                
            return {'statusCode': 200, 'body': 'Creation flow processed.'}
        
        elif event_name == 'CreateReplicationGroup':
            replication_group_id = detail['requestParameters']['replicationGroupId']
            return handle_replication_group_creation(replication_group_id, 0, context, 
                                                      account_name, alarm_actions, ok_actions, alarm_configs)
        
        else:
            logger.warning(f"Received an unsupported ElastiCache event: {event_name}")
            return {'statusCode': 200, 'body': 'Event not handled.'}


    # 2. Deletion Flow (also an AWS API Call via CloudTrail)
    # This is handled within the if-elif block above.
    
    # 3. Refresh Flow (triggered by a scheduled event)
    elif event.get('source') == 'aws.events' and event.get('detail-type') == 'Scheduled Event':
        refresh_all_alarms(lambda_invoke_function_name)
        return {'statusCode': 200, 'body': 'Refresh flow processed.'}

    # Handle unknown events
    logger.warning("Received an unhandled event type.")
    return {'statusCode': 200, 'body': 'Event not handled.'}
