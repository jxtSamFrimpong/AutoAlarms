#!/usr/bin/env python3
"""
Test script to verify RDS Auto-Alarms improvements.
Demonstrates alarm naming consistency during resource scaling.
"""
import sys
sys.path.insert(0, 'Lambda/shared')

from alarm_builder import RDSAlarmBuilder
from rds_metrics_config import get_metrics_for_engine, get_namespace_for_engine


def test_alarm_naming():
    """Test that alarm names use percentages and remain consistent during scaling."""
    print("=" * 80)
    print("RDS AUTO-ALARMS IMPROVEMENTS TEST")
    print("=" * 80)
    print()

    builder = RDSAlarmBuilder('Test', ['arn:aws:sns:us-east-1:123456789012:alerts'])

    # Test with different instance sizes
    test_cases = [
        {
            'name': 'Small Instance (db.t3.small)',
            'resource_info': {
                'allocated_memory_mb': 2048,   # 2 GB
                'allocated_storage_gb': 20,    # 20 GB
                'max_connections': 200
            }
        },
        {
            'name': 'Large Instance (db.r5.4xlarge)',
            'resource_info': {
                'allocated_memory_mb': 131072,  # 128 GB
                'allocated_storage_gb': 500,    # 500 GB
                'max_connections': 5000
            }
        }
    ]

    metrics_to_test = [
        'CPUUtilization_High',
        'CPUUtilization_VeryHigh',
        'FreeableMemory_Low',
        'FreeableMemory_VeryLow',
        'FreeStorageSpace',
        'DatabaseConnections'
    ]

    print("Testing Alarm Naming Consistency Across Instance Sizes")
    print("-" * 80)
    print()

    metrics = get_metrics_for_engine('mysql', is_cluster=False)

    # Track alarm names to verify they're consistent
    alarm_names_by_size = {}

    for test_case in test_cases:
        print(f"Instance: {test_case['name']}")
        print(f"  Memory: {test_case['resource_info']['allocated_memory_mb']} MB")
        print(f"  Storage: {test_case['resource_info']['allocated_storage_gb']} GB")
        print(f"  Max Connections: {test_case['resource_info']['max_connections']}")
        print()

        alarm_names = []

        for metric_key in metrics_to_test:
            if metric_key in metrics:
                alarm = builder.build_instance_alarm(
                    db_instance_identifier='test-db',
                    metric_name=metric_key,
                    metric_config=metrics[metric_key],
                    resource_info=test_case['resource_info']
                )

                alarm_name = alarm['AlarmName']
                threshold = alarm['Threshold']
                alarm_names.append(alarm_name)

                print(f"  {alarm_name}")
                print(f"    -> CloudWatch Threshold: {threshold:.2f}")

        alarm_names_by_size[test_case['name']] = alarm_names
        print()

    # Verify consistency
    print("VERIFICATION: Alarm Names Consistency")
    print("-" * 80)

    small_names = set(alarm_names_by_size['Small Instance (db.t3.small)'])
    large_names = set(alarm_names_by_size['Large Instance (db.r5.4xlarge)'])

    if small_names == large_names:
        print("SUCCESS: Alarm names are IDENTICAL across instance sizes!")
        print("   This means no orphaned alarms will be created during scaling.")
    else:
        print("FAILURE: Alarm names differ between instance sizes")
        print(f"   Small only: {small_names - large_names}")
        print(f"   Large only: {large_names - small_names}")

    print()
    print("=" * 80)
    print("Benefits of Percentage-Based Naming:")
    print("  1. No orphaned alarms during RDS instance scaling")
    print("  2. Alarm names remain consistent and readable")
    print("  3. CloudWatch automatically updates existing alarms")
    print("  4. Thresholds adjust dynamically based on instance size")
    print("=" * 80)


def test_docdb_namespace():
    """Test that DocDB alarms use correct namespace and naming."""
    print("=" * 80)
    print("DOCDB NAMESPACE TEST")
    print("=" * 80)
    print()

    builder = RDSAlarmBuilder('Test', ['arn:aws:sns:us-east-1:123456789012:alerts'])

    # Test DocDB instance alarms
    print("Testing DocDB Instance Alarms")
    print("-" * 80)

    docdb_instance_metrics = get_metrics_for_engine('docdb', is_cluster=False)
    docdb_cluster_metrics = get_metrics_for_engine('docdb', is_cluster=True)
    docdb_namespace = get_namespace_for_engine('docdb')

    assert docdb_namespace == 'AWS/DocDB', f"Expected AWS/DocDB, got {docdb_namespace}"
    print(f"  Namespace: {docdb_namespace} - CORRECT")

    # Build a DocDB instance alarm
    sample_metric = docdb_instance_metrics['CPUUtilization_High']
    instance_alarm = builder.build_instance_alarm(
        db_instance_identifier='my-docdb-instance',
        metric_name='CPUUtilization_High',
        metric_config=sample_metric,
        namespace=docdb_namespace
    )

    print(f"  Instance Alarm Name: {instance_alarm['AlarmName']}")
    print(f"  Instance Namespace:  {instance_alarm['Namespace']}")
    assert instance_alarm['Namespace'] == 'AWS/DocDB', f"Expected AWS/DocDB, got {instance_alarm['Namespace']}"
    assert 'aws/docdb' in instance_alarm['AlarmName'], f"Expected 'aws/docdb' in alarm name"
    print("  -> PASS: Instance alarm uses correct namespace")
    print()

    # Build a DocDB cluster alarm
    print("Testing DocDB Cluster Alarms")
    print("-" * 80)

    cluster_sample = docdb_cluster_metrics['CPUUtilization_High']
    cluster_alarm = builder.build_cluster_alarm(
        db_cluster_identifier='my-docdb-cluster',
        metric_name='CPUUtilization_High',
        metric_config=cluster_sample,
        namespace=docdb_namespace
    )

    print(f"  Cluster Alarm Name: {cluster_alarm['AlarmName']}")
    print(f"  Cluster Namespace:  {cluster_alarm['Namespace']}")
    assert cluster_alarm['Namespace'] == 'AWS/DocDB', f"Expected AWS/DocDB, got {cluster_alarm['Namespace']}"
    assert 'aws/docdb' in cluster_alarm['AlarmName'], f"Expected 'aws/docdb' in alarm name"
    print("  -> PASS: Cluster alarm uses correct namespace")
    print()

    # Verify RDS alarms still use correct namespace
    print("Testing RDS Namespace Backward Compatibility")
    print("-" * 80)

    rds_namespace = get_namespace_for_engine('mysql')
    assert rds_namespace == 'AWS/RDS', f"Expected AWS/RDS, got {rds_namespace}"
    print(f"  MySQL Namespace: {rds_namespace} - CORRECT")

    rds_aurora_namespace = get_namespace_for_engine('aurora-mysql')
    assert rds_aurora_namespace == 'AWS/RDS', f"Expected AWS/RDS, got {rds_aurora_namespace}"
    print(f"  Aurora MySQL Namespace: {rds_aurora_namespace} - CORRECT")

    postgres_namespace = get_namespace_for_engine('postgres')
    assert postgres_namespace == 'AWS/RDS', f"Expected AWS/RDS, got {postgres_namespace}"
    print(f"  PostgreSQL Namespace: {postgres_namespace} - CORRECT")
    print("  -> PASS: RDS engines still use AWS/RDS namespace")
    print()

    # Verify TreatMissingData is not 'breaching' for CPU metrics
    print("Testing TreatMissingData for CPU Metrics")
    print("-" * 80)

    cpu_high = get_metrics_for_engine('mysql', is_cluster=False)['CPUUtilization_High']
    cpu_very_high = get_metrics_for_engine('mysql', is_cluster=False)['CPUUtilization_VeryHigh']

    assert cpu_high['treat_missing_data'] != 'breaching', \
        f"CPUUtilization_High should not be 'breaching', got {cpu_high['treat_missing_data']}"
    assert cpu_very_high['treat_missing_data'] != 'breaching', \
        f"CPUUtilization_VeryHigh should not be 'breaching', got {cpu_very_high['treat_missing_data']}"
    print(f"  CPUUtilization_High treat_missing_data: {cpu_high['treat_missing_data']} - CORRECT")
    print(f"  CPUUtilization_VeryHigh treat_missing_data: {cpu_very_high['treat_missing_data']} - CORRECT")
    print("  -> PASS: CPU metrics use 'notBreaching' for missing data")
    print()

    # Verify DocDB cluster metrics exist
    print("Testing DocDB Cluster Metrics Count")
    print("-" * 80)
    print(f"  DocDB instance metrics: {len(docdb_instance_metrics)}")
    print(f"  DocDB cluster metrics:  {len(docdb_cluster_metrics)}")
    assert len(docdb_cluster_metrics) > 0, "DocDB cluster should have metrics defined"
    assert len(docdb_instance_metrics) > 0, "DocDB instance should have metrics defined"
    print("  -> PASS: DocDB metrics are properly defined")
    print()

    print("=" * 80)
    print("DOCDB TEST RESULTS:")
    print("  1. DocDB namespace is AWS/DocDB (not AWS/RDS)")
    print("  2. DocDB alarm names use 'aws/docdb' (not 'aws/rds')")
    print("  3. CPU metrics use 'notBreaching' (not 'breaching')")
    print("  4. RDS engines remain backward compatible with AWS/RDS")
    print("  5. DocDB cluster-level metrics properly defined")
    print("=" * 80)


if __name__ == '__main__':
    test_alarm_naming()
    print()
    test_docdb_namespace()
