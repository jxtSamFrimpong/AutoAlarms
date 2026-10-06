# File: elasticache_alarm_system/refresh_alarms.py

import boto3
from utils import logger
import json
import os
from create_alarms import AlarmCreator

# Initialize AWS clients
elasticache_client = boto3.client('elasticache')
lambda_client = boto3.client('lambda')

def refresh_all_alarms(lambda_invoke_function_name):
    """
    Fetches all non-serverless Redis/Valkey caches and invokes the creation lambda
    for each one to refresh their alarms. Uses batching to prevent overwhelming the system.
    """
    logger.info("Starting alarm refresh flow.")
    
    # Get all non-serverless Redis/Valkey clusters
    paginator = elasticache_client.get_paginator('describe_cache_clusters')
    clusters = []
    for page in paginator.paginate(ShowCacheNodeInfo=True):
        for cluster in page['CacheClusters']:
            engine = cluster['Engine'].lower()
            if engine in ['redis', 'valkey'] and not cluster.get('ServerlessCacheEnabled', False):
                clusters.append(cluster)
    
    if not clusters:
        logger.info("No non-serverless Redis/Valkey clusters found to refresh.")
        return

    # Process clusters in batches to prevent overwhelming the system
    batch_size = 5  # Process 5 clusters at a time
    batch_delay = 2.0  # 2 second delay between batches
    
    total_clusters = len(clusters)
    logger.info(f"🔄 Processing {total_clusters} clusters in batches of {batch_size}")
    
    for i in range(0, total_clusters, batch_size):
        batch = clusters[i:i + batch_size]
        batch_num = (i // batch_size) + 1
        total_batches = (total_clusters + batch_size - 1) // batch_size
        
        logger.info(f"📦 Processing batch {batch_num}/{total_batches}: {len(batch)} clusters")
        
        for cluster in batch:
            cache_cluster_id = cluster['CacheClusterId']
            logger.info(f"  🔄 Refreshing alarms for cluster: {cache_cluster_id}")
            
            # Invoke the main lambda function with a creation event payload
            payload = {
                'detail-type': 'AWS API Call via CloudTrail',
                'detail': {
                    'eventSource': 'elasticache.amazonaws.com',
                    'eventName': 'CreateCacheCluster',
                    'requestParameters': {
                        'cacheClusterId': cache_cluster_id
                    }
                }
            }
            
            try:
                lambda_client.invoke(
                    FunctionName=lambda_invoke_function_name,
                    InvocationType='Event', # Asynchronous invocation
                    Payload=json.dumps(payload)
                )
                logger.info(f"  ✅ Invoked creation function for {cache_cluster_id}")
            except Exception as e:
                logger.error(f"  ❌ Failed to invoke creation function for {cache_cluster_id}: {e}")
        
        # Add delay between batches (except for the last batch)
        if i + batch_size < total_clusters:
            logger.info(f"⏱️ Waiting {batch_delay}s before next batch...")
            import time
            time.sleep(batch_delay)
    
    logger.info(f"🎯 Alarm refresh flow completed: {total_clusters} clusters processed")
