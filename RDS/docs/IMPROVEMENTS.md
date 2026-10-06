# RDS Auto-Alarms Improvements

## Overview

This document outlines the improvements made to the RDS Auto-Alarms system to address alarm naming inconsistencies during resource scaling operations.

## Problems Addressed

### 1. Orphaned Alarms During Scaling

**Problem**: When RDS instances were scaled up or down, alarm names contained actual values (e.g., "FreeableMemory <= 2048MB"). When the instance scaled, a new alarm would be created with a different threshold value (e.g., "FreeableMemory <= 8192MB"), leaving the old alarm orphaned.

**Solution**: Alarm names now use percentages instead of actual values, ensuring the alarm name remains constant across scaling operations.

### 2. Incorrect Percentage Calculation for FreeStorageSpace

**Problem**: FreeStorageSpace metric configuration claimed to use percentages but was calculating bytes incorrectly, leading to confusion and potential alarm mismatches.

**Solution**: Fixed the calculation to properly convert percentage thresholds to bytes for CloudWatch while displaying percentages in alarm names.

### 3. Single-Tier CPU and Memory Alarms

**Problem**: Only one alarm threshold existed for CPU (80%) and Memory (10%), limiting alerting granularity.

**Solution**: Implemented two-tier alarming:
- **High** threshold (60% CPU, 20% free memory) - Warning level
- **Very High** threshold (80% CPU, 10% free memory) - Critical level

### 4. Difficulty Identifying Auto-Generated vs Manual Alarms

**Problem**: No easy way to differentiate between pre-existing manual alarms and alarms created by the Auto-Alarms system.

**Solution**: All alarms are now automatically tagged with:
- `MaintainedBy: AutoAlarms` - Easy identification
- `AutoAlarmsVersion: 1.1.0` - Version tracking

## Changes Summary

### Metrics Configuration Changes

#### Before
```python
'CPUUtilization': {
    'threshold': 80,
    'unit': 'Percent'
}
'FreeableMemory': {
    'threshold': 256,  # MB
    'unit': 'Megabytes'
}
'FreeStorageSpace': {
    'threshold': 10,  # Claimed %, but calculated as bytes
    'unit': 'Percent'  # Misleading
}
'DatabaseConnections': {
    'threshold': 80,  # Percentage of max
    'unit': 'Count'  # Misleading
}
```

#### After
```python
'CPUUtilization_High': {
    'threshold': 60,
    'unit': 'Percent',
    'metric_name': 'CPUUtilization'
}
'CPUUtilization_VeryHigh': {
    'threshold': 80,
    'unit': 'Percent',
    'metric_name': 'CPUUtilization'
}
'FreeableMemory_High': {
    'threshold': 20,  # 20% free
    'unit': 'Percent',
    'metric_name': 'FreeableMemory',
    'use_percentage_threshold': True
}
'FreeableMemory_VeryHigh': {
    'threshold': 10,  # 10% free
    'unit': 'Percent',
    'metric_name': 'FreeableMemory',
    'use_percentage_threshold': True
}
'FreeStorageSpace': {
    'threshold': 10,  # 10% of allocated storage
    'unit': 'Percent',
    'use_percentage_threshold': True
}
'DatabaseConnections': {
    'threshold': 80,  # 80% of max_connections
    'unit': 'Percent',
    'use_percentage_threshold': True
}
```

### Alarm Naming Examples

#### Before Scaling (db.t3.medium - 4GB RAM, 50GB storage, 500 max connections)
```
Prod: aws/rds production-db CPUUtilization >= 80%
Prod: aws/rds production-db FreeableMemory <= 419.43MB
Prod: aws/rds production-db FreeStorageSpace <= 5.00GB
Prod: aws/rds production-db DatabaseConnections >= 400
```

#### After Scaling (db.m5.2xlarge - 32GB RAM, 200GB storage, 2000 max connections)

**Old Behavior** (would create NEW alarms):
```
Prod: aws/rds production-db CPUUtilization >= 80%      ← Same
Prod: aws/rds production-db FreeableMemory <= 3355.44MB ← NEW ALARM
Prod: aws/rds production-db FreeStorageSpace <= 20.00GB ← NEW ALARM
Prod: aws/rds production-db DatabaseConnections >= 1600 ← NEW ALARM
```

**New Behavior** (updates EXISTING alarms):
```
Prod: aws/rds production-db CPUUtilization High >= 60%       ← UPDATED
Prod: aws/rds production-db CPUUtilization VeryHigh >= 80%   ← UPDATED
Prod: aws/rds production-db FreeableMemory High <= 20%       ← UPDATED
Prod: aws/rds production-db FreeableMemory VeryHigh <= 10%   ← UPDATED
Prod: aws/rds production-db FreeStorageSpace <= 10%          ← UPDATED
Prod: aws/rds production-db DatabaseConnections >= 80%       ← UPDATED
```

## Technical Implementation

### 1. Percentage-Based Threshold Calculation

The `calculate_dynamic_threshold()` function now accepts a percentage parameter and converts it to the metric's native unit:

```python
def calculate_dynamic_threshold(metric_name: str, resource_info: dict, threshold_percentage: float = None) -> float:
    if metric_name == 'FreeableMemory':
        total_memory_mb = resource_info.get('allocated_memory_mb', 0)
        if threshold_percentage is not None:
            # Calculate threshold as percentage of total memory
            threshold_bytes = (total_memory_mb * 1024 * 1024) * (threshold_percentage / 100.0)
            return max(256 * 1024 * 1024, threshold_bytes)
```

### 2. Alarm Name Building

The `build_alarm_name()` function now supports displaying percentages in names while using actual values for CloudWatch:

```python
def build_alarm_name(..., threshold_percentage: float = None, use_percentage_in_name: bool = False):
    if use_percentage_in_name and threshold_percentage is not None:
        threshold_str = f"{threshold_percentage:.0f}%"  # Display percentage
    elif unit == 'Percent':
        threshold_str = f"{threshold:.0f}%"
    # ... rest of logic
```

### 3. Multi-Tier Alarm Support

Metrics can now have multiple severity levels using the `metric_name` field:

```python
'CPUUtilization_High': {
    'threshold': 60,
    'metric_name': 'CPUUtilization',  # Actual CloudWatch metric
    # ...
}
```

The alarm builder extracts the actual metric name and formats the display name:

```python
actual_metric_name = metric_config.get('metric_name', metric_name)
display_metric_name = metric_name.replace('_', ' ')  # CPUUtilization_High → CPUUtilization High
```

## Benefits

### 1. No Orphaned Alarms
When resources scale, alarm names remain consistent, allowing CloudWatch to update existing alarms instead of creating duplicates.

### 2. Better Alerting Granularity
Two-tier alarms provide:
- **Early Warning** (60% CPU, 20% free memory) - Time to investigate
- **Critical Alert** (80% CPU, 10% free memory) - Immediate action required

### 3. Clearer Alarm Names
Alarm names now clearly indicate percentage-based thresholds:
- `FreeableMemory VeryHigh <= 10%` - Clear that this is 10% of total memory
- `DatabaseConnections >= 80%` - Clear that this is 80% of max connections

### 4. Automatic Scaling Adjustment
Thresholds automatically adjust when instances scale:
- db.t3.medium (4GB): FreeableMemory <= 10% = 419MB threshold
- db.m5.2xlarge (32GB): FreeableMemory <= 10% = 3.4GB threshold
- **Same alarm name, different threshold**

### 5. Easy Alarm Management
Tags enable efficient alarm operations:
- Filter alarms by `MaintainedBy=AutoAlarms` tag
- Identify which version created each alarm
- Separate auto-generated from manual alarms
- Bulk operations on Auto-Alarms managed alarms only

## Migration Notes

### Existing Deployments

When upgrading to this version:

1. **New alarms will be created** with the new naming convention
2. **Old alarms should be manually deleted** after confirming new alarms are working
3. The refresh Lambda will create alarms with the new format

### Gradual Migration Script

```bash
# List all old-format alarms
aws cloudwatch describe-alarms --alarm-name-prefix "aws/rds" \
  --query 'MetricAlarms[?contains(AlarmName, `MB`) || contains(AlarmName, `GB`)].AlarmName'

# After confirming new alarms exist, delete old ones
aws cloudwatch delete-alarms --alarm-names <old-alarm-name>
```

## Testing

Run the test to verify alarm naming:

```bash
cd /home/jxtsamfrimpong/Dev/hubtel/IaC/Templates/AutoAlarms/RDS
python3 -c "
import sys
sys.path.insert(0, 'Lambda/shared')
from alarm_builder import RDSAlarmBuilder
from rds_metrics_config import get_metrics_for_engine

builder = RDSAlarmBuilder('Test', ['arn:aws:sns:us-east-1:123:test'])
metrics = get_metrics_for_engine('mysql', is_cluster=False)

resource_info = {
    'allocated_memory_mb': 16384,
    'allocated_storage_gb': 100,
    'max_connections': 1000
}

for metric_name, metric_config in metrics.items():
    alarm = builder.build_instance_alarm('test-db', metric_name, metric_config, resource_info)
    print(alarm['AlarmName'])
"
```

Expected output:
```
Test: aws/rds test-db CPUUtilization High >= 60%
Test: aws/rds test-db CPUUtilization VeryHigh >= 80%
Test: aws/rds test-db DatabaseConnections >= 80%
Test: aws/rds test-db FreeableMemory High <= 20%
Test: aws/rds test-db FreeableMemory VeryHigh <= 10%
Test: aws/rds test-db FreeStorageSpace <= 10%
Test: aws/rds test-db ReadLatency >= 10ms
Test: aws/rds test-db WriteLatency >= 10ms
Test: aws/rds test-db ReplicaLag >= 300s
Test: aws/rds test-db BinLogDiskUsage >= 80%
```

## Alarm Tagging

All alarms created by Auto-Alarms are automatically tagged:

```python
default_tags = [
    {
        'Key': 'MaintainedBy',
        'Value': 'AutoAlarms'
    },
    {
        'Key': 'AutoAlarmsVersion',
        'Value': '1.1.0'
    }
]
```

### Filter Alarms by Tag

```bash
# List all Auto-Alarms managed alarms
aws cloudwatch describe-alarms \
  --query 'MetricAlarms[?Tags[?Key==`MaintainedBy` && Value==`AutoAlarms`]].AlarmName'

# Count alarms by version
aws cloudwatch describe-alarms \
  --query 'MetricAlarms[?Tags[?Key==`AutoAlarmsVersion` && Value==`1.1.0`]] | length(@)'

# Find manual (non-Auto-Alarms) alarms
aws cloudwatch describe-alarms \
  --query 'MetricAlarms[?!Tags || !contains(Tags[*].Value, `AutoAlarms`)].AlarmName'
```

## Version

**Version**: 1.1.0
**Date**: 2025-01-08
**Author**: Cloud Operations Team
