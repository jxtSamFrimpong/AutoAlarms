"""
Metric definitions for OpenSearch dashboard.
Each metric defines: name, display title, statistic, and optional y-axis max.
"""

METRICS = [
    # Cluster Health
    {"name": "ClusterStatus.green", "title": "Cluster Status Green", "stat": "Average", "y_max": 1},
    {"name": "ClusterStatus.yellow", "title": "Cluster Status Yellow", "stat": "Average", "y_max": 1},
    {"name": "ClusterStatus.red", "title": "Cluster Status Red", "stat": "Average", "y_max": 1},
    {"name": "Nodes", "title": "Nodes", "stat": "Average"},

    # CPU & Memory
    {"name": "CPUUtilization", "title": "CPU Utilization", "stat": "Maximum", "y_max": 100},
    {"name": "JVMMemoryPressure", "title": "JVM Memory Pressure", "stat": "Maximum", "y_max": 100},
    {"name": "MasterCPUUtilization", "title": "Master CPU Utilization", "stat": "Maximum", "y_max": 100},
    {"name": "MasterJVMMemoryPressure", "title": "Master JVM Memory Pressure", "stat": "Maximum", "y_max": 100},

    # HTTP Status Codes
    {"name": "5xx", "title": "5xx Errors", "stat": "Sum"},
    {"name": "4xx", "title": "4xx Errors", "stat": "Sum"},
    {"name": "2xx", "title": "2xx Success", "stat": "Sum"},

    # Search & Indexing Performance
    {"name": "SearchRate", "title": "Search Rate", "stat": "Average"},
    {"name": "IndexingRate", "title": "Indexing Rate", "stat": "Average"},
    {"name": "SearchLatency", "title": "Search Latency", "stat": "Average"},
    {"name": "IndexingLatency", "title": "Indexing Latency", "stat": "Average"},

    # Thread Pools
    {"name": "ThreadpoolWriteQueue", "title": "Threadpool Write Queue", "stat": "Average"},
    {"name": "ThreadpoolSearchQueue", "title": "Threadpool Search Queue", "stat": "Average"},
    {"name": "ThreadpoolWriteRejected", "title": "Threadpool Write Rejected", "stat": "Sum"},
    {"name": "ThreadpoolSearchRejected", "title": "Threadpool Search Rejected", "stat": "Sum"},

    # Requests & Documents
    {"name": "ElasticsearchRequests", "title": "Elasticsearch Requests", "stat": "Sum"},
    {"name": "SearchableDocuments", "title": "Searchable Documents", "stat": "Average"},
    {"name": "DeletedDocuments", "title": "Deleted Documents", "stat": "Sum"},

    # IOPS & Throughput
    {"name": "ReadIOPS", "title": "Read IOPS", "stat": "Average"},
    {"name": "WriteIOPS", "title": "Write IOPS", "stat": "Average"},
    {"name": "ReadThroughput", "title": "Read Throughput", "stat": "Average"},
    {"name": "WriteThroughput", "title": "Write Throughput", "stat": "Average"},

    # Throttling
    {"name": "ThroughputThrottle", "title": "Throughput Throttle", "stat": "Maximum"},
    {"name": "IopsThrottle", "title": "IOPS Throttle", "stat": "Maximum"},

    # Micro Bursting
    {"name": "ReadThroughputMicroBursting", "title": "Read Throughput Micro Bursting", "stat": "Average"},
    {"name": "WriteThroughputMicroBursting", "title": "Write Throughput Micro Bursting", "stat": "Average"},
    {"name": "ReadIOPSMicroBursting", "title": "Read IOPS Micro Bursting", "stat": "Average"},
    {"name": "WriteIOPSMicroBursting", "title": "Write IOPS Micro Bursting", "stat": "Average"},
]
