"""
AWS recommended CloudWatch alarm thresholds for RDS resources.
Based on AWS best practices and Well-Architected Framework.
"""

# Base metrics applicable to all RDS instance types
BASE_INSTANCE_METRICS = {
    'CPUUtilization_High': {
        'threshold': 60,
        'comparison_operator': 'GreaterThanThreshold',
        'statistic': 'Average',
        'period': 300,
        'evaluation_periods': 2,
        'datapoints_to_alarm': 2,
        'treat_missing_data': 'notBreaching',
        'description': 'CPU utilization is high',
        'unit': 'Percent',
        'metric_name': 'CPUUtilization'  # Actual CloudWatch metric name
    },
    'CPUUtilization_VeryHigh': {
        'threshold': 80,
        'comparison_operator': 'GreaterThanThreshold',
        'statistic': 'Average',
        'period': 60,
        'evaluation_periods': 5,
        'datapoints_to_alarm': 5,
        'treat_missing_data': 'notBreaching',
        'description': 'CPU utilization is very high',
        'unit': 'Percent',
        'metric_name': 'CPUUtilization'  # Actual CloudWatch metric name
    },
    'DatabaseConnections': {
        'threshold': 80,  # Percentage of max_connections
        'comparison_operator': 'GreaterThanThreshold',
        'statistic': 'Average',
        'period': 300,
        'evaluation_periods': 2,
        'datapoints_to_alarm': 2,
        'treat_missing_data': 'notBreaching',
        'description': 'Database connections are high',
        'unit': 'Percent',
        'use_percentage_threshold': True  # Flag to indicate percentage-based threshold
    },
    'FreeableMemory_Low': {
        'threshold': 10,  # 10% free memory (low warning)
        'comparison_operator': 'LessThanThreshold',
        'statistic': 'Average',
        'period': 60,
        'evaluation_periods': 15,
        'datapoints_to_alarm': 13,
        'treat_missing_data': 'notBreaching',
        'description': 'Freeable memory is low',
        'unit': 'Percent',
        'metric_name': 'FreeableMemory',  # Actual CloudWatch metric name
        'use_percentage_threshold': True  # Flag to indicate percentage-based threshold
    },
    'FreeableMemory_VeryLow': {
        'threshold': 5,  # 5% free memory (critical warning)
        'comparison_operator': 'LessThanThreshold',
        'statistic': 'Average',
        'period': 60,
        'evaluation_periods': 15,
        'datapoints_to_alarm': 13,
        'treat_missing_data': 'notBreaching',
        'description': 'Freeable memory is very low',
        'unit': 'Percent',
        'metric_name': 'FreeableMemory',  # Actual CloudWatch metric name
        'use_percentage_threshold': True  # Flag to indicate percentage-based threshold
    },
    'FreeStorageSpace_CriticallyLow': {
        'threshold': 10,  # 10% of allocated storage — always created
        'comparison_operator': 'LessThanThreshold',
        'statistic': 'Average',
        'period': 300,
        'evaluation_periods': 2,
        'datapoints_to_alarm': 2,
        'treat_missing_data': 'notBreaching',
        'description': 'Free storage space is critically low',
        'unit': 'Percent',
        'metric_name': 'FreeStorageSpace',
        'label': 'CriticallyLow',
        'use_percentage_threshold': True
    },
    'FreeStorageSpace_VeryLow': {
        'threshold': 20,  # 20% of allocated storage — requires ENABLE_FREE_STORAGE_VERY_LOW_ALARM=true
        'comparison_operator': 'LessThanThreshold',
        'statistic': 'Average',
        'period': 300,
        'evaluation_periods': 2,
        'datapoints_to_alarm': 2,
        'treat_missing_data': 'notBreaching',
        'description': 'Free storage space is very low',
        'unit': 'Percent',
        'metric_name': 'FreeStorageSpace',
        'label': 'VeryLow',
        'use_percentage_threshold': True,
        'requires_feature_flag': 'ENABLE_FREE_STORAGE_VERY_LOW_ALARM'
    },
    'FreeStorageSpace_Low': {
        'threshold': 30,  # 30% of allocated storage — requires ENABLE_FREE_STORAGE_LOW_ALARM=true
        'comparison_operator': 'LessThanThreshold',
        'statistic': 'Average',
        'period': 300,
        'evaluation_periods': 2,
        'datapoints_to_alarm': 2,
        'treat_missing_data': 'notBreaching',
        'description': 'Free storage space is low',
        'unit': 'Percent',
        'metric_name': 'FreeStorageSpace',
        'label': 'Low',
        'use_percentage_threshold': True,
        'requires_feature_flag': 'ENABLE_FREE_STORAGE_LOW_ALARM'
    },
    'ReadLatency': {
        'threshold': 100,  # milliseconds
        'comparison_operator': 'GreaterThanThreshold',
        'statistic': 'Average',
        'period': 300,
        'evaluation_periods': 2,
        'datapoints_to_alarm': 2,
        'treat_missing_data': 'notBreaching',
        'description': 'Read latency is too high',
        'unit': 'Milliseconds'
    },
    'WriteLatency': {
        'threshold': 100,  # milliseconds
        'comparison_operator': 'GreaterThanThreshold',
        'statistic': 'Average',
        'period': 300,
        'evaluation_periods': 2,
        'datapoints_to_alarm': 2,
        'treat_missing_data': 'notBreaching',
        'description': 'Write latency is too high',
        'unit': 'Milliseconds'
    },
}

# Aurora-specific metrics
AURORA_CLUSTER_METRICS = {
    'AuroraReplicaLag': {
        'threshold': 1000,  # milliseconds
        'comparison_operator': 'GreaterThanThreshold',
        'statistic': 'Average',
        'period': 300,
        'evaluation_periods': 2,
        'datapoints_to_alarm': 2,
        'treat_missing_data': 'notBreaching',
        'description': 'Aurora replica lag is too high',
        'unit': 'Milliseconds'
    },
    'AuroraReplicaLagMaximum': {
        'threshold': 5000,  # milliseconds
        'comparison_operator': 'GreaterThanThreshold',
        'statistic': 'Maximum',
        'period': 300,
        'evaluation_periods': 1,
        'datapoints_to_alarm': 1,
        'treat_missing_data': 'notBreaching',
        'description': 'Aurora replica maximum lag is too high',
        'unit': 'Milliseconds'
    },
    'BufferCacheHitRatio': {
        'threshold': 90,  # percentage
        'comparison_operator': 'LessThanThreshold',
        'statistic': 'Average',
        'period': 300,
        'evaluation_periods': 3,
        'datapoints_to_alarm': 3,
        'treat_missing_data': 'notBreaching',
        'description': 'Buffer cache hit ratio is too low',
        'unit': 'Percent'
    },
}

# MySQL-specific metrics
MYSQL_METRICS = {
    'ReplicaLag': {
        'threshold': 300,  # seconds
        'comparison_operator': 'GreaterThanThreshold',
        'statistic': 'Average',
        'period': 300,
        'evaluation_periods': 2,
        'datapoints_to_alarm': 2,
        'treat_missing_data': 'notBreaching',
        'description': 'MySQL replica lag is too high',
        'unit': 'Seconds'
    },
    'BinLogDiskUsage': {
        'threshold': 80,  # percentage of total disk
        'comparison_operator': 'GreaterThanThreshold',
        'statistic': 'Average',
        'period': 300,
        'evaluation_periods': 2,
        'datapoints_to_alarm': 2,
        'treat_missing_data': 'notBreaching',
        'description': 'Binary log disk usage is too high',
        'unit': 'Percent'
    },
}

# PostgreSQL-specific metrics
POSTGRES_METRICS = {
    'ReplicaLag': {
        'threshold': 300,  # seconds
        'comparison_operator': 'GreaterThanThreshold',
        'statistic': 'Average',
        'period': 300,
        'evaluation_periods': 2,
        'datapoints_to_alarm': 2,
        'treat_missing_data': 'notBreaching',
        'description': 'PostgreSQL replica lag is too high',
        'unit': 'Seconds'
    },
    'MaximumUsedTransactionIDs': {
        'threshold': 1000000000,  # 1 billion (approaching 2 billion limit)
        'comparison_operator': 'GreaterThanThreshold',
        'statistic': 'Average',
        'period': 300,
        'evaluation_periods': 1,
        'datapoints_to_alarm': 1,
        'treat_missing_data': 'notBreaching',
        'description': 'Transaction ID wraparound risk',
        'unit': 'Count'
    },
    'OldestReplicationSlotLag': {
        'threshold': 10737418240,  # 10 GB in bytes — WAL accumulation risk
        'comparison_operator': 'GreaterThanThreshold',
        'statistic': 'Maximum',
        'period': 300,
        'evaluation_periods': 1,
        'datapoints_to_alarm': 1,
        'treat_missing_data': 'notBreaching',
        'description': 'Oldest replication slot lag is too high (WAL accumulation risk)',
        'unit': 'Bytes',
        'requires_logical_replication': True  # Skip if metric not available in CloudWatch
    },
}

# SQL Server-specific metrics
SQLSERVER_METRICS = {
    'ReadLatency': {
        'threshold': 20,  # milliseconds (higher threshold for SQL Server)
        'comparison_operator': 'GreaterThanThreshold',
        'statistic': 'Average',
        'period': 300,
        'evaluation_periods': 2,
        'datapoints_to_alarm': 2,
        'treat_missing_data': 'notBreaching',
        'description': 'Read latency is too high',
        'unit': 'Milliseconds'
    },
    'WriteLatency': {
        'threshold': 20,  # milliseconds (higher threshold for SQL Server)
        'comparison_operator': 'GreaterThanThreshold',
        'statistic': 'Average',
        'period': 300,
        'evaluation_periods': 2,
        'datapoints_to_alarm': 2,
        'treat_missing_data': 'notBreaching',
        'description': 'Write latency is too high',
        'unit': 'Milliseconds'
    },
}

# MariaDB uses same metrics as MySQL
MARIADB_METRICS = MYSQL_METRICS.copy()

# Oracle-specific metrics
ORACLE_METRICS = {
    'ReadLatency': {
        'threshold': 15,  # milliseconds
        'comparison_operator': 'GreaterThanThreshold',
        'statistic': 'Average',
        'period': 300,
        'evaluation_periods': 2,
        'datapoints_to_alarm': 2,
        'treat_missing_data': 'notBreaching',
        'description': 'Read latency is too high',
        'unit': 'Milliseconds'
    },
}

# DocDB instance-level metrics (AWS/DocDB namespace)
DOCDB_METRICS = {
    'ReplicaLag': {
        'threshold': 300,  # seconds
        'comparison_operator': 'GreaterThanThreshold',
        'statistic': 'Average',
        'period': 300,
        'evaluation_periods': 2,
        'datapoints_to_alarm': 2,
        'treat_missing_data': 'notBreaching',
        'description': 'DocDB replica lag is too high',
        'unit': 'Seconds'
    },
    'DiskQueueDepth': {
        'threshold': 64,
        'comparison_operator': 'GreaterThanThreshold',
        'statistic': 'Average',
        'period': 300,
        'evaluation_periods': 2,
        'datapoints_to_alarm': 2,
        'treat_missing_data': 'notBreaching',
        'description': 'DocDB disk queue depth is too high',
        'unit': 'Count'
    },
}

# DocDB cluster-level metrics (AWS/DocDB namespace, DBClusterIdentifier dimension)
DOCDB_CLUSTER_METRICS = {
    'CPUUtilization_High': {
        'threshold': 60,
        'comparison_operator': 'GreaterThanThreshold',
        'statistic': 'Average',
        'period': 300,
        'evaluation_periods': 2,
        'datapoints_to_alarm': 2,
        'treat_missing_data': 'notBreaching',
        'description': 'DocDB cluster CPU utilization is high',
        'unit': 'Percent',
        'metric_name': 'CPUUtilization'
    },
    'CPUUtilization_VeryHigh': {
        'threshold': 80,
        'comparison_operator': 'GreaterThanThreshold',
        'statistic': 'Average',
        'period': 60,
        'evaluation_periods': 5,
        'datapoints_to_alarm': 5,
        'treat_missing_data': 'notBreaching',
        'description': 'DocDB cluster CPU utilization is very high',
        'unit': 'Percent',
        'metric_name': 'CPUUtilization'
    },
    'DatabaseConnections': {
        'threshold': 80,  # Percentage of max_connections
        'comparison_operator': 'GreaterThanThreshold',
        'statistic': 'Average',
        'period': 300,
        'evaluation_periods': 2,
        'datapoints_to_alarm': 2,
        'treat_missing_data': 'notBreaching',
        'description': 'DocDB cluster database connections are high',
        'unit': 'Percent',
        'use_percentage_threshold': True
    },
    'FreeableMemory_Low': {
        'threshold': 10,
        'comparison_operator': 'LessThanThreshold',
        'statistic': 'Average',
        'period': 60,
        'evaluation_periods': 15,
        'datapoints_to_alarm': 13,
        'treat_missing_data': 'notBreaching',
        'description': 'DocDB cluster freeable memory is low',
        'unit': 'Percent',
        'metric_name': 'FreeableMemory',
        'use_percentage_threshold': True
    },
    'FreeableMemory_VeryLow': {
        'threshold': 5,
        'comparison_operator': 'LessThanThreshold',
        'statistic': 'Average',
        'period': 60,
        'evaluation_periods': 15,
        'datapoints_to_alarm': 13,
        'treat_missing_data': 'notBreaching',
        'description': 'DocDB cluster freeable memory is very low',
        'unit': 'Percent',
        'metric_name': 'FreeableMemory',
        'use_percentage_threshold': True
    },
    'FreeStorageSpace_CriticallyLow': {
        'threshold': 10,
        'comparison_operator': 'LessThanThreshold',
        'statistic': 'Average',
        'period': 300,
        'evaluation_periods': 2,
        'datapoints_to_alarm': 2,
        'treat_missing_data': 'notBreaching',
        'description': 'DocDB cluster free storage space is critically low',
        'unit': 'Percent',
        'metric_name': 'FreeStorageSpace',
        'label': 'CriticallyLow',
        'use_percentage_threshold': True
    },
    'FreeStorageSpace_VeryLow': {
        'threshold': 20,
        'comparison_operator': 'LessThanThreshold',
        'statistic': 'Average',
        'period': 300,
        'evaluation_periods': 2,
        'datapoints_to_alarm': 2,
        'treat_missing_data': 'notBreaching',
        'description': 'DocDB cluster free storage space is very low',
        'unit': 'Percent',
        'metric_name': 'FreeStorageSpace',
        'label': 'VeryLow',
        'use_percentage_threshold': True,
        'requires_feature_flag': 'ENABLE_FREE_STORAGE_VERY_LOW_ALARM'
    },
    'FreeStorageSpace_Low': {
        'threshold': 30,
        'comparison_operator': 'LessThanThreshold',
        'statistic': 'Average',
        'period': 300,
        'evaluation_periods': 2,
        'datapoints_to_alarm': 2,
        'treat_missing_data': 'notBreaching',
        'description': 'DocDB cluster free storage space is low',
        'unit': 'Percent',
        'metric_name': 'FreeStorageSpace',
        'label': 'Low',
        'use_percentage_threshold': True,
        'requires_feature_flag': 'ENABLE_FREE_STORAGE_LOW_ALARM'
    },
    'ReadLatency': {
        'threshold': 100,
        'comparison_operator': 'GreaterThanThreshold',
        'statistic': 'Average',
        'period': 300,
        'evaluation_periods': 2,
        'datapoints_to_alarm': 2,
        'treat_missing_data': 'notBreaching',
        'description': 'DocDB cluster read latency is too high',
        'unit': 'Milliseconds'
    },
    'WriteLatency': {
        'threshold': 100,
        'comparison_operator': 'GreaterThanThreshold',
        'statistic': 'Average',
        'period': 300,
        'evaluation_periods': 2,
        'datapoints_to_alarm': 2,
        'treat_missing_data': 'notBreaching',
        'description': 'DocDB cluster write latency is too high',
        'unit': 'Milliseconds'
    },
}


def get_namespace_for_engine(engine: str) -> str:
    """
    Get the correct CloudWatch namespace for an RDS engine type.

    DocDB metrics live under 'AWS/DocDB', all other engines under 'AWS/RDS'.

    Args:
        engine: RDS engine type

    Returns:
        CloudWatch namespace string
    """
    if engine.lower() == 'docdb':
        return 'AWS/DocDB'
    return 'AWS/RDS'


def get_metrics_for_engine(engine: str, is_cluster: bool = False) -> dict:
    """
    Get appropriate metrics configuration based on RDS engine type.

    Args:
        engine: RDS engine type (aurora, aurora-mysql, aurora-postgresql, mysql, postgres, etc.)
        is_cluster: Whether this is a cluster (True) or instance (False)

    Returns:
        Dictionary of metric configurations
    """
    engine_lower = engine.lower()

    # DocDB uses AWS/DocDB namespace with its own metric set
    if engine_lower == 'docdb':
        if is_cluster:
            return DOCDB_CLUSTER_METRICS.copy()
        return {**BASE_INSTANCE_METRICS, **DOCDB_METRICS}

    metrics = BASE_INSTANCE_METRICS.copy()

    # Add Aurora-specific metrics
    if 'aurora' in engine_lower:
        if is_cluster:
            metrics.update(AURORA_CLUSTER_METRICS)

        # Aurora MySQL or PostgreSQL specific
        if 'mysql' in engine_lower:
            metrics.update(MYSQL_METRICS)
        elif 'postgresql' in engine_lower:
            metrics.update(POSTGRES_METRICS)

    # Add engine-specific metrics for non-Aurora
    elif 'mysql' in engine_lower:
        metrics.update(MYSQL_METRICS)
    elif 'postgres' in engine_lower:
        metrics.update(POSTGRES_METRICS)
    elif 'mariadb' in engine_lower:
        metrics.update(MARIADB_METRICS)
    elif 'sqlserver' in engine_lower:
        metrics.update(SQLSERVER_METRICS)
    elif 'oracle' in engine_lower:
        metrics.update(ORACLE_METRICS)

    return metrics


def calculate_dynamic_threshold(metric_name: str, resource_info: dict, threshold_percentage: float = None) -> float:
    """
    Calculate dynamic threshold based on resource specifications.

    Args:
        metric_name: Name of the CloudWatch metric (actual metric name, e.g., 'FreeableMemory')
        resource_info: Dictionary containing resource details (memory, storage, connections, etc.)
        threshold_percentage: The percentage threshold to use (e.g., 10 for 10%)

    Returns:
        Calculated threshold value in the metric's native unit
    """
    if metric_name == 'FreeableMemory':
        # Calculate actual bytes value representing the percentage of total memory
        # FreeableMemory metric is in Bytes in CloudWatch
        total_memory_mb = resource_info.get('allocated_memory_mb', 0)
        if threshold_percentage is not None:
            # Calculate the threshold as percentage of total memory
            threshold_bytes = (total_memory_mb * 1024 * 1024) * (threshold_percentage / 100.0)
            return threshold_bytes
        return None

    elif metric_name == 'FreeStorageSpace':
        # Calculate actual bytes value representing the percentage of allocated storage
        # FreeStorageSpace metric is in Bytes in CloudWatch
        allocated_storage_gb = resource_info.get('allocated_storage_gb', 0)
        if threshold_percentage is not None:
            # Calculate the threshold as percentage of total storage
            threshold_bytes = (allocated_storage_gb * 1024 * 1024 * 1024) * (threshold_percentage / 100.0)
            return threshold_bytes
        return None

    elif metric_name == 'DatabaseConnections':
        # Calculate actual connection count representing the percentage of max_connections
        # DatabaseConnections metric is a count in CloudWatch
        max_connections = resource_info.get('max_connections', 100)
        if threshold_percentage is not None:
            # Calculate the threshold as percentage of max connections
            return max_connections * (threshold_percentage / 100.0)
        return None

    # Return None to use default threshold from config
    return None
