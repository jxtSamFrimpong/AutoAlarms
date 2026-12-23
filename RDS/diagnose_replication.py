#!/usr/bin/env python3
"""
Diagnostic script to check OldestReplicationSlotLag metric availability
across all PostgreSQL RDS instances in a region.
"""
import boto3
import json
from typing import Dict, List, Tuple
import sys

def get_postgres_instances(rds_client) -> List[Dict]:
    """Get all PostgreSQL RDS instances."""
    instances = []
    paginator = rds_client.get_paginator('describe_db_instances')

    for page in paginator.paginate():
        for db in page['DBInstances']:
            if 'postgres' in db['Engine'].lower():
                instances.append({
                    'identifier': db['DBInstanceIdentifier'],
                    'engine': db['Engine'],
                    'status': db['DBInstanceStatus'],
                    'instance_class': db['DBInstanceClass'],
                    'is_cluster_member': db.get('DBClusterIdentifier') is not None,
                    'cluster_id': db.get('DBClusterIdentifier'),
                    'multi_az': db['MultiAZ'],
                })

    return instances

def check_metric_exists(cloudwatch_client, db_identifier: str) -> bool:
    """Check if OldestReplicationSlotLag metric exists in CloudWatch."""
    try:
        response = cloudwatch_client.list_metrics(
            Namespace='AWS/RDS',
            MetricName='OldestReplicationSlotLag',
            Dimensions=[
                {
                    'Name': 'DBInstanceIdentifier',
                    'Value': db_identifier
                }
            ]
        )
        return len(response.get('Metrics', [])) > 0
    except Exception as e:
        print(f"  ⚠️  Error checking metric for {db_identifier}: {e}")
        return False

def get_postgres_parameters(rds_client, db_identifier: str) -> Dict:
    """Get PostgreSQL parameters related to replication."""
    try:
        response = rds_client.describe_db_instances(
            DBInstanceIdentifier=db_identifier
        )

        if not response['DBInstances']:
            return {}

        db = response['DBInstances'][0]
        param_groups = db.get('DBParameterGroups', [])

        if not param_groups:
            return {}

        param_group_name = param_groups[0]['DBParameterGroupName']

        # Get all parameters
        param_response = rds_client.describe_db_parameters(
            DBParameterGroupName=param_group_name
        )

        relevant_params = {}
        for param in param_response.get('Parameters', []):
            param_name = param.get('ParameterName')
            if param_name in [
                'wal_level',
                'max_wal_senders',
                'max_replication_slots',
                'logical_decoding_work_mem',
                'shared_preload_libraries'
            ]:
                relevant_params[param_name] = param.get('ParameterValue', 'N/A')

        return relevant_params

    except Exception as e:
        print(f"  ⚠️  Error getting parameters for {db_identifier}: {e}")
        return {}

def main():
    if len(sys.argv) > 1:
        region = sys.argv[1]
    else:
        region = 'eu-west-1'

    print(f"\n{'='*80}")
    print(f"PostgreSQL Logical Replication Diagnostic Report")
    print(f"Region: {region}")
    print(f"{'='*80}\n")

    # Initialize clients
    rds_client = boto3.client('rds', region_name=region)
    cloudwatch_client = boto3.client('cloudwatch', region_name=region)

    # Get all PostgreSQL instances
    print("📍 Fetching PostgreSQL instances...")
    instances = get_postgres_instances(rds_client)

    if not instances:
        print("❌ No PostgreSQL instances found in this region.")
        return

    print(f"✅ Found {len(instances)} PostgreSQL instance(s)\n")

    # Check each instance
    results = []
    for instance in instances:
        identifier = instance['identifier']
        print(f"Checking: {identifier}")
        print(f"  Engine: {instance['engine']}")
        print(f"  Status: {instance['status']}")
        print(f"  Instance Class: {instance['instance_class']}")
        print(f"  Multi-AZ: {instance['multi_az']}")

        if instance['is_cluster_member']:
            print(f"  Cluster Member: {instance['cluster_id']}")

        # Check if metric exists
        has_metric = check_metric_exists(cloudwatch_client, identifier)
        print(f"  OldestReplicationSlotLag Metric: {'✅ EXISTS' if has_metric else '❌ NOT FOUND'}")

        # Get replication parameters
        params = get_postgres_parameters(rds_client, identifier)
        if params:
            print(f"  Replication Parameters:")
            for param_name, param_value in params.items():
                print(f"    - {param_name}: {param_value}")
        else:
            print(f"  Replication Parameters: None configured")

        results.append({
            'identifier': identifier,
            'has_metric': has_metric,
            'parameters': params,
            'instance': instance
        })
        print()

    # Summary
    print(f"\n{'='*80}")
    print("SUMMARY")
    print(f"{'='*80}\n")

    with_metric = [r for r in results if r['has_metric']]
    without_metric = [r for r in results if not r['has_metric']]

    print(f"Instances WITH OldestReplicationSlotLag metric: {len(with_metric)}")
    for r in with_metric:
        print(f"  ✅ {r['identifier']}")

    print(f"\nInstances WITHOUT OldestReplicationSlotLag metric: {len(without_metric)}")
    for r in without_metric:
        print(f"  ❌ {r['identifier']}")
        # Check if replication is configured
        if r['parameters']:
            wal_level = r['parameters'].get('wal_level', 'N/A')
            max_slots = r['parameters'].get('max_replication_slots', 'N/A')
            print(f"     (wal_level={wal_level}, max_replication_slots={max_slots})")

    # Recommendations
    print(f"\n{'='*80}")
    print("RECOMMENDATIONS")
    print(f"{'='*80}\n")

    if without_metric:
        print("""
To enable OldestReplicationSlotLag monitoring on PostgreSQL instances:

1. ENABLE LOGICAL REPLICATION at the parameter group level:
   - Set 'wal_level' to 'logical' (required)
   - Set 'max_replication_slots' to > 0 (e.g., 5)
   - Optionally set 'max_wal_senders' to > 0 (for streaming replication)

2. STEPS TO CONFIGURE:
   a. Modify the DB Parameter Group:
      - aws rds modify-db-parameter-group \\
          --db-parameter-group-name <group-name> \\
          --parameters \\
            'ParameterName=wal_level,ParameterValue=logical,ApplyMethod=pending-reboot' \\
            'ParameterName=max_replication_slots,ParameterValue=5,ApplyMethod=pending-reboot'

   b. Reboot the DB instance:
      - aws rds reboot-db-instance \\
          --db-instance-identifier <instance-identifier>

   c. Create a replication slot (for testing, use test_decoding):
      - psql -h <endpoint> -U postgres -d postgres -c \\
          'SELECT pg_create_logical_replication_slot(\"test_slot\", \"test_decoding\");'

   d. Metric will appear in CloudWatch within a few minutes

3. VERIFY:
   - Check CloudWatch metrics for OldestReplicationSlotLag
   - Run: psql -h <endpoint> -U postgres -d postgres -c \\
      'SELECT slot_name, slot_type FROM pg_replication_slots;'
        """)
    else:
        print("✅ All PostgreSQL instances have OldestReplicationSlotLag metrics configured!")

if __name__ == '__main__':
    main()
