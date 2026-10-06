# Phase 0 Validation Research

This document contains research findings for Dashboard Improvements Phase 0 validation tasks.

## Task 1: Threadpool Metrics Validation

### Summary
AWS CloudWatch provides `ThreadpoolSearchThreads` and `ThreadpoolWriteThreads` metrics for OpenSearch domains. These metrics are **CONFIRMED TO EXIST** in the `AWS/ES` namespace.

### Exact Metric Names
- **Search Thread Pool**: `ThreadpoolSearchThreads`
- **Write Thread Pool**: `ThreadpoolWriteThreads`

### Metric Details

#### ThreadpoolSearchThreads
- **Description**: Size of the search thread pool
- **Relevant Statistics**: Maximum, Average, Sum
- **Units**: Count (number of threads)
- **CloudWatch Namespace**: `AWS/ES`
- **Dimensions**: `DomainName`, `ClientId`

#### ThreadpoolWriteThreads
- **Description**: Size of the write thread pool (OpenSearch/Elasticsearch 6.3+)
- **Relevant Statistics**: Maximum, Average, Sum
- **Units**: Count (number of threads)
- **CloudWatch Namespace**: `AWS/ES`
- **Dimensions**: `DomainName`, `ClientId`

### Related Metrics Available
For comprehensive threadpool monitoring, these additional metrics are available:

**Search Thread Pool:**
- `ThreadpoolSearchQueue` - Number of queued tasks (max size: 1,000)
- `ThreadpoolSearchRejected` - Number of rejected tasks

**Write Thread Pool:**
- `ThreadpoolWriteQueue` - Number of queued tasks
- `ThreadpoolWriteRejected` - Number of rejected tasks

### Important Notes
1. Thread pool sizes are **static values** configured by AWS based on instance type
2. These metrics are less volatile than queue/rejection metrics
3. **Rejections and queue metrics reset** during node drops, bounces, replacements, and blue/green deployments
4. For OpenSearch versions before 6.3, the `bulk` or `index` thread pools were used instead of `write`

### Example boto3 Query
```python
import boto3

cloudwatch = boto3.client('cloudwatch', region_name='us-east-1')

# Query ThreadpoolSearchThreads for a domain
response = cloudwatch.get_metric_statistics(
    Namespace='AWS/ES',
    MetricName='ThreadpoolSearchThreads',
    Dimensions=[
        {'Name': 'DomainName', 'Value': 'my-opensearch-domain'},
        {'Name': 'ClientId', 'Value': '123456789012'}
    ],
    StartTime=datetime.now() - timedelta(hours=1),
    EndTime=datetime.now(),
    Period=60,
    Statistics=['Maximum', 'Average']
)
```

### Validation Status
**VALIDATED** - Both metrics exist and are available in CloudWatch for all OpenSearch domains.

### References
- [Monitoring OpenSearch cluster metrics with Amazon CloudWatch](https://docs.aws.amazon.com/opensearch-service/latest/developerguide/managedomains-cloudwatchmetrics.html)
- [Use CloudWatch alarm to monitor OpenSearch Service](https://repost.aws/knowledge-center/opensearch-cloudwatch-alarms)

---

## Task 2: EBS Volume IOPS and Throughput Allocation Rules

### Decision Table: Allocated IOPS and Throughput

Given: `volume_type`, `volume_size_gb`, `provisioned_iops`, `provisioned_throughput`

Calculate: `allocated_iops`, `allocated_throughput`

#### GP2 (General Purpose SSD - Previous Generation)

**IOPS Allocation:**
```python
if volume_size_gb <= 33.33:
    baseline_iops = 100  # Minimum
elif volume_size_gb >= 5334:
    baseline_iops = 16000  # Maximum
else:
    baseline_iops = 3 * volume_size_gb  # 3 IOPS per GiB

allocated_iops = baseline_iops
```

**Throughput Allocation:**
```python
if volume_size_gb <= 170:
    allocated_throughput_mb = 128
elif volume_size_gb < 334:
    allocated_throughput_mb = min(250, (volume_size_gb / 170) * 128)  # Can burst
else:
    allocated_throughput_mb = 250
```

**Burst Behavior:**
- Volumes < 1 TiB with baseline < 3,000 IOPS can burst to 3,000 IOPS
- Initial credit balance: 5.4 million I/O credits
- Accrual rate: 3 I/O credits per GiB per second
- Burst duration formula: `(credit_balance) / (3000 - baseline_iops)` seconds

**Constraints:**
- Min IOPS: 100
- Max IOPS: 16,000
- Max Throughput: 250 MiB/s
- Volume size: 1 GiB to 16 TiB

#### GP3 (General Purpose SSD - Current Generation)

**IOPS Allocation:**
```python
# GP3 allows independent provisioning
baseline_iops = 3000  # Free baseline
max_additional_iops = min(500 * volume_size_gb, 77000)  # 500 IOPS per GiB max

if provisioned_iops is None:
    allocated_iops = baseline_iops
else:
    allocated_iops = min(provisioned_iops, baseline_iops + max_additional_iops, 80000)
```

**Throughput Allocation:**
```python
baseline_throughput_mb = 125  # Free baseline
max_throughput_from_iops = allocated_iops * 0.25  # 0.25 MiB/s per IOPS

if provisioned_throughput is None:
    allocated_throughput_mb = baseline_throughput_mb
else:
    allocated_throughput_mb = min(
        provisioned_throughput,
        max_throughput_from_iops,
        2000  # Maximum
    )
```

**Key Differences from GP2:**
- IOPS and throughput are **independently configurable**
- No burst credits - can sustain full performance indefinitely
- 500 IOPS per GiB provisioning ratio
- Minimum 160 GiB volume for max 80,000 IOPS

**Constraints:**
- Baseline: 3,000 IOPS, 125 MiB/s (free)
- Max IOPS: 80,000
- Max Throughput: 2,000 MiB/s
- Volume size: 1 GiB to 64 TiB
- Throughput-to-IOPS ratio: 0.25 MiB/s per IOPS

#### IO1 (Provisioned IOPS SSD)

**IOPS Allocation:**
```python
max_iops_for_size = min(50 * volume_size_gb, 64000)  # 50:1 ratio

if provisioned_iops is None:
    allocated_iops = 100  # Minimum
else:
    allocated_iops = min(
        provisioned_iops,
        max_iops_for_size,
        64000  # Nitro instances
        # Non-Nitro instances limited to 32,000
    )
```

**Throughput Allocation:**
```python
if allocated_iops <= 32000:
    # Lower IOPS: max 256 KiB I/O size, 500 MiB/s max
    allocated_throughput_mb = min(500, allocated_iops / 2000 * 500)
else:
    # Higher IOPS (32,000-64,000): 16 KiB per IOPS
    allocated_throughput_mb = min(1000, (16 * allocated_iops) / 1024)
```

**Constraints:**
- Min IOPS: 100
- Max IOPS: 64,000 (Nitro), 32,000 (Non-Nitro)
- Max Throughput: 1,000 MiB/s (at 64,000 IOPS)
- IOPS-to-GiB ratio: 50:1 maximum
- Volume size: 4 GiB to 16 TiB
- Minimum 1,280 GiB for max IOPS (50 × 1,280 = 64,000)

#### IO2 / IO2 Block Express (Provisioned IOPS SSD)

**IOPS Allocation:**
```python
max_iops_for_size = min(1000 * volume_size_gb, 256000)  # 1000:1 ratio

if provisioned_iops is None:
    allocated_iops = 1000 * volume_size_gb  # Default: 1000 per GiB
else:
    allocated_iops = min(
        provisioned_iops,
        max_iops_for_size,
        256000  # Nitro instances
        # Non-Nitro instances limited to 32,000 despite 64k provisioning
    )
```

**Throughput Allocation:**
```python
# Throughput scales at 0.256 MiB/s per provisioned IOPS
allocated_throughput_mb = min(
    allocated_iops * 0.256,
    4000  # Maximum
)
# Maximum throughput achieved at 16,000 IOPS or higher
```

**Constraints:**
- Max IOPS: 256,000 (Nitro instances)
- Max IOPS: 32,000 (Non-Nitro instances)
- Max Throughput: 4,000 MiB/s
- IOPS-to-GiB ratio: 1,000:1 maximum
- Volume size: 4 GiB to 64 TiB
- Minimum 256 GiB for max IOPS (1,000 × 256 = 256,000)
- Durability: 99.999% (vs 99.8-99.9% for io1)
- Latency: <500 microseconds average

**Note:** As of April 30, 2025, all io2 volumes are automatically io2 Block Express.

### OpenSearch-Specific Notes

For OpenSearch domains, EBS configuration is retrieved via:
```python
response = es_client.describe_domain_config(DomainName=domain_name)
ebs_options = response['DomainConfig']['EBSOptions']['Options']

volume_type = ebs_options.get('VolumeType')  # 'gp2', 'gp3', 'io1', 'io2'
volume_size_gb = ebs_options.get('VolumeSize')
provisioned_iops = ebs_options.get('Iops')  # None for gp2, required for io1/io2
provisioned_throughput = ebs_options.get('Throughput')  # GP3 only
```

### Implementation Pseudocode

```python
def calculate_allocated_iops_throughput(volume_type, volume_size_gb, provisioned_iops=None, provisioned_throughput=None):
    """
    Calculate allocated IOPS and throughput based on EBS volume configuration.

    Returns: (allocated_iops, allocated_throughput_mb)
    """
    if volume_type == 'gp2':
        # GP2: IOPS scale with size (3 IOPS per GiB)
        if volume_size_gb <= 33.33:
            iops = 100
        elif volume_size_gb >= 5334:
            iops = 16000
        else:
            iops = int(3 * volume_size_gb)

        if volume_size_gb <= 170:
            throughput = 128
        elif volume_size_gb >= 334:
            throughput = 250
        else:
            throughput = min(250, int((volume_size_gb / 170) * 128))

        return iops, throughput

    elif volume_type == 'gp3':
        # GP3: Independent provisioning with baseline
        iops = provisioned_iops if provisioned_iops else 3000
        iops = min(iops, 80000)

        throughput = provisioned_throughput if provisioned_throughput else 125
        throughput = min(throughput, iops * 0.25, 2000)

        return iops, throughput

    elif volume_type == 'io1':
        # IO1: Provisioned with 50:1 ratio
        max_iops = min(50 * volume_size_gb, 64000)
        iops = min(provisioned_iops if provisioned_iops else 100, max_iops)

        if iops <= 32000:
            throughput = min(500, (iops / 2000) * 500)
        else:
            throughput = min(1000, (16 * iops) / 1024)

        return iops, int(throughput)

    elif volume_type in ['io2', 'io2_block_express']:
        # IO2: Provisioned with 1000:1 ratio
        max_iops = min(1000 * volume_size_gb, 256000)
        iops = min(provisioned_iops if provisioned_iops else 1000 * volume_size_gb, max_iops)

        throughput = min(iops * 0.256, 4000)

        return iops, int(throughput)

    else:
        raise ValueError(f"Unknown volume type: {volume_type}")
```

### Example Calculations

#### Example 1: GP2 Volume
- Volume size: 500 GiB
- Allocated IOPS: 500 × 3 = 1,500 IOPS
- Allocated Throughput: 250 MiB/s
- Can burst to: 3,000 IOPS (has burst credits)

#### Example 2: GP3 Volume
- Volume size: 200 GiB
- Provisioned IOPS: 5,000
- Provisioned Throughput: 250 MiB/s
- Allocated IOPS: 5,000 (within 200 × 500 = 100,000 limit)
- Allocated Throughput: 250 MiB/s (within 5,000 × 0.25 = 1,250 limit)

#### Example 3: IO1 Volume
- Volume size: 100 GiB
- Provisioned IOPS: 5,000
- Max IOPS for size: 100 × 50 = 5,000
- Allocated IOPS: 5,000
- Allocated Throughput: (5,000 / 2,000) × 500 = 1,250 → 500 MiB/s (capped)

#### Example 4: IO2 Block Express Volume
- Volume size: 300 GiB
- Provisioned IOPS: 100,000
- Max IOPS for size: 300 × 1,000 = 300,000
- Allocated IOPS: 100,000
- Allocated Throughput: 100,000 × 0.256 = 25,600 → 4,000 MiB/s (capped)

### Validation Status
**VALIDATED** - All volume type allocation rules documented with formulas and examples.

### References
- [Amazon EBS volume types](https://docs.aws.amazon.com/ebs/latest/userguide/ebs-volume-types.html)
- [Amazon EBS General Purpose SSD volumes](https://docs.aws.amazon.com/ebs/latest/userguide/general-purpose.html)
- [Amazon EBS Provisioned IOPS SSD volumes](https://docs.aws.amazon.com/ebs/latest/userguide/provisioned-iops.html)
- [GP3 vs io1/io2 Performance Comparison](https://cloudfix.com/blog/aws-gp3-vs-io1-io2/)
