"""RDS CloudWatch metric definitions for dashboard."""

# List of core RDS metrics to include in dashboard
# Each metric includes: name, title, statistic, and optional y-axis max

RDS_METRICS = [
    # Storage and Memory (percentage-based, handled specially in widgets)
    # These are not included here; they're built as custom percentage metrics

    # Database Activity
    {
        'name': 'DatabaseConnections',
        'title': 'Database Connections',
        'stat': 'Average',
        'y_max': None,  # Auto-scale; can be up to max_connections per instance
    },

    # Performance Metrics
    {
        'name': 'CPUUtilization',
        'title': 'CPU Utilization',
        'stat': 'Average',
        'y_max': 100,
    },
    {
        'name': 'WriteIOPS',
        'title': 'Write IOPS',
        'stat': 'Average',
        'y_max': None,
    },
    {
        'name': 'ReadIOPS',
        'title': 'Read IOPS',
        'stat': 'Average',
        'y_max': None,
    },
    {
        'name': 'WriteThroughput',
        'title': 'Write Throughput (bytes/sec)',
        'stat': 'Average',
        'y_max': None,
    },
    {
        'name': 'ReadThroughput',
        'title': 'Read Throughput (bytes/sec)',
        'stat': 'Average',
        'y_max': None,
    },

    # Storage Queue and Latency
    {
        'name': 'DiskQueueDepth',
        'title': 'Disk Queue Depth',
        'stat': 'Average',
        'y_max': None,
    },
    {
        'name': 'ReadLatency',
        'title': 'Read Latency (ms)',
        'stat': 'Average',
        'y_max': None,
    },
    {
        'name': 'WriteLatency',
        'title': 'Write Latency (ms)',
        'stat': 'Average',
        'y_max': None,
    },

    # Swap (memory pressure indicator)
    {
        'name': 'SwapUsage',
        'title': 'Swap Usage (bytes)',
        'stat': 'Maximum',
        'y_max': None,
    },

    # Burst balance (for gp2 volumes)
    {
        'name': 'BurstBalance',
        'title': 'Burst Balance (%)',
        'stat': 'Average',
        'y_max': 100,
    },

    # Network throughput
    {
        'name': 'NetworkReceiveThroughput',
        'title': 'Network Receive Throughput (bytes/sec)',
        'stat': 'Average',
        'y_max': None,
    },
    {
        'name': 'NetworkTransmitThroughput',
        'title': 'Network Transmit Throughput (bytes/sec)',
        'stat': 'Average',
        'y_max': None,
    },
]

# Engine-specific metrics
ENGINE_SPECIFIC_METRICS = {
    'mysql': [
        {
            'name': 'BinLogDiskUsage',
            'title': 'Binary Log Disk Usage (bytes)',
            'stat': 'Average',
            'y_max': None,
            'fallback': 'WriteIOPS',  # Use WriteIOPS if BinLogDiskUsage unavailable
        },
        {
            'name': 'ReplicaLag',
            'title': 'Replica Lag (seconds)',
            'stat': 'Average',
            'y_max': None,
        },
    ],
    'mariadb': [
        {
            'name': 'BinLogDiskUsage',
            'title': 'Binary Log Disk Usage (bytes)',
            'stat': 'Average',
            'y_max': None,
            'fallback': 'WriteIOPS',
        },
        {
            'name': 'ReplicaLag',
            'title': 'Replica Lag (seconds)',
            'stat': 'Average',
            'y_max': None,
        },
    ],
    'postgres': [
        {
            'name': 'TransactionLogsGeneration',
            'title': 'Transaction Logs Generation (estimated)',
            'stat': 'Average',
            'y_max': None,
            'note': 'Estimated from WriteIOPS; no native metric available',
        },
    ],
    'oracle': [
        {
            'name': 'ArchiveLogGenerationRate',
            'title': 'Archive Log Generation Rate (MB/min)',
            'stat': 'Average',
            'y_max': None,
            'fallback': 'WriteIOPS',  # Estimate from WriteIOPS if native unavailable
        },
    ],
    'sqlserver': [
        {
            'name': 'TransactionLogDiskUsage',
            'title': 'Transaction Log Disk Usage (bytes)',
            'stat': 'Average',
            'y_max': None,
        },
        {
            'name': 'ActiveTransactions',
            'title': 'Active Transactions',
            'stat': 'Average',
            'y_max': None,
        },
    ],
}
