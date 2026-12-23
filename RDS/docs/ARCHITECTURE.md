# RDS Auto-Alarms Architecture

## High-Level Architecture

```
┌─────────────────────────────────────────────────────────────────────────┐
│                           AWS Cloud Environment                          │
├─────────────────────────────────────────────────────────────────────────┤
│                                                                           │
│  ┌──────────────┐         ┌──────────────────────────────────┐          │
│  │              │         │       CloudTrail Events          │          │
│  │  RDS Service │────────▶│  - CreateDBInstance              │          │
│  │              │         │  - CreateDBCluster               │          │
│  │  - Instances │         │  - DeleteDBInstance              │          │
│  │  - Clusters  │         │  - DeleteDBCluster               │          │
│  └──────────────┘         └──────────────┬───────────────────┘          │
│                                          │                                │
│                                          ▼                                │
│                           ┌──────────────────────────┐                   │
│                           │   EventBridge Rules      │                   │
│                           │  - Instance Create Rule  │                   │
│                           │  - Instance Delete Rule  │                   │
│                           │  - Cluster Create Rule   │                   │
│                           │  - Cluster Delete Rule   │                   │
│                           │  - Refresh Schedule Rule │                   │
│                           └──────┬───────┬───────┬───┘                   │
│                                  │       │       │                        │
│                    ┌─────────────┘       │       └─────────────┐         │
│                    ▼                     ▼                     ▼         │
│         ┌──────────────────┐  ┌──────────────────┐  ┌──────────────────┐│
│         │  Creation Lambda │  │ Deletion Lambda  │  │  Refresh Lambda  ││
│         │                  │  │                  │  │                  ││
│         │ ┌──────────────┐ │  │ ┌──────────────┐ │  │ ┌──────────────┐││
│         │ │   Handler    │ │  │ │   Handler    │ │  │ │   Handler    │││
│         │ └──────┬───────┘ │  │ └──────┬───────┘ │  │ └──────┬───────┘││
│         │        │         │  │        │         │  │        │        ││
│         │        ▼         │  │        ▼         │  │        ▼        ││
│         │ ┌──────────────┐ │  │ ┌──────────────┐ │  │ ┌──────────────┐││
│         │ │ Shared Utils │ │  │ │ Shared Utils │ │  │ │ Shared Utils │││
│         │ │              │ │  │ │              │ │  │ │              │││
│         │ │ - Singleton  │ │  │ │ - Singleton  │ │  │ │ - Singleton  │││
│         │ │ - Throttling │ │  │ │ - Throttling │ │  │ │ - Throttling │││
│         │ │ - Logging    │ │  │ │ - Logging    │ │  │ │ - Logging    │││
│         │ │ - Builder    │ │  │ │ - Logger     │ │  │ │ - Invoker    │││
│         │ └──────┬───────┘ │  │ └──────┬───────┘ │  │ └──────┬───────┘││
│         └────────┼─────────┘  └────────┼─────────┘  └────────┼────────┘│
│                  │                     │                     │          │
│                  ▼                     ▼                     │          │
│         ┌─────────────────┐  ┌─────────────────┐           │          │
│         │   RDS API       │  │  CloudWatch API │◀──────────┘          │
│         │ - Describe      │  │ - PutMetricAlarm│                       │
│         │ - List          │  │ - DeleteAlarms  │                       │
│         │ - Parameters    │  │ - DescribeAlarms│                       │
│         └─────────────────┘  └─────────────────┘                       │
│                                       │                                  │
│                                       ▼                                  │
│                          ┌─────────────────────────┐                    │
│                          │   CloudWatch Alarms     │                    │
│                          │                         │                    │
│                          │  Format:                │                    │
│                          │  [Account]: aws/rds     │                    │
│                          │  [Resource] [Metric]    │                    │
│                          │  [Operator] [Threshold] │                    │
│                          └─────────┬───────────────┘                    │
│                                    │                                     │
│                                    ▼                                     │
│                          ┌─────────────────────────┐                    │
│                          │    SNS Topics           │                    │
│                          │  - Alarm Actions        │                    │
│                          │  - OK Actions           │                    │
│                          └─────────────────────────┘                    │
│                                                                           │
│  ┌────────────────────────────────────────────────────────────────┐    │
│  │                      Supporting Services                        │    │
│  │                                                                  │    │
│  │  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐         │    │
│  │  │ CloudWatch   │  │   X-Ray      │  │     KMS      │         │    │
│  │  │ Logs         │  │   Tracing    │  │   Encryption │         │    │
│  │  └──────────────┘  └──────────────┘  └──────────────┘         │    │
│  └────────────────────────────────────────────────────────────────┘    │
│                                                                           │
└─────────────────────────────────────────────────────────────────────────┘
```

## Component Details

### 1. Event Sources

#### RDS Service
- **Instances**: MySQL, PostgreSQL, MariaDB, Oracle, SQL Server
- **Clusters**: Aurora MySQL, Aurora PostgreSQL
- **Events**: Create, Delete, Modify operations

#### CloudTrail
- **Captures**: All RDS API calls
- **Delivers to**: EventBridge
- **Latency**: ~1-2 seconds

### 2. EventBridge Rules

#### Instance Create Rule
```json
{
  "source": ["aws.rds"],
  "detail-type": ["AWS API Call via CloudTrail"],
  "detail": {
    "eventName": ["CreateDBInstance"]
  }
}
```

#### Instance Delete Rule
```json
{
  "source": ["aws.rds"],
  "detail-type": ["AWS API Call via CloudTrail"],
  "detail": {
    "eventName": ["DeleteDBInstance"]
  }
}
```

#### Cluster Create Rule
```json
{
  "source": ["aws.rds"],
  "detail-type": ["AWS API Call via CloudTrail"],
  "detail": {
    "eventName": ["CreateDBCluster"]
  }
}
```

#### Cluster Delete Rule
```json
{
  "source": ["aws.rds"],
  "detail-type": ["AWS API Call via CloudTrail"],
  "detail": {
    "eventName": ["DeleteDBCluster"]
  }
}
```

#### Refresh Schedule Rule
```
cron(0 12 ? * SUN *)  # Every Sunday at noon UTC
# OR
cron(*/2 * * * ? *)   # Every 2 minutes (testing)
```

### 3. Lambda Functions

#### Creation Lambda Flow
```
1. Receive EventBridge event
2. Parse resource identifier and type
3. Fetch resource details from RDS API
4. Select appropriate metrics based on engine
5. Calculate dynamic thresholds
6. Build alarm configurations
7. Create alarms via CloudWatch API
8. Log results
```

#### Deletion Lambda Flow
```
1. Receive EventBridge event
2. Parse resource identifier and type
3. Query CloudWatch for matching alarms
4. Delete alarms in batches (100 per call)
5. Log results
```

#### Refresh Lambda Flow
```
1. Receive scheduled event
2. List all RDS instances and clusters
3. For each resource:
   - Invoke creation Lambda
   - Update alarms with current specs
4. Log summary results
```

### 4. Shared Utilities

#### Boto3 Singleton
```python
class Boto3ClientSingleton:
    _instances = {}

    @classmethod
    def get_client(cls, service_name, region_name):
        key = f"{service_name}_{region_name}"
        if key not in cls._instances:
            cls._instances[key] = boto3.client(service_name, region_name)
        return cls._instances[key]
```

#### Throttling Manager
```python
@retry_with_backoff(max_retries=5, initial_delay=1, backoff_factor=2)
def api_call():
    # Automatically retries with exponential backoff
    pass
```

#### Alarm Builder
```python
alarm_name = f"{account}: aws/rds {resource} {metric} {operator} {threshold}"
```

## Data Flow Diagrams

### Creation Flow
```
RDS Console/API
    │
    │ CreateDBInstance
    ▼
CloudTrail
    │
    │ Event
    ▼
EventBridge Rule
    │
    │ Trigger
    ▼
Creation Lambda
    │
    ├─▶ RDS API (get instance details)
    │   └─▶ Instance specs (memory, storage, connections)
    │
    ├─▶ Select metrics based on engine
    │   └─▶ MySQL: Base + ReplicaLag + BinLog
    │   └─▶ Aurora: Base + Aurora + Engine-specific
    │
    ├─▶ Calculate dynamic thresholds
    │   └─▶ Memory: 10% of total
    │   └─▶ Storage: 10% of allocated
    │   └─▶ Connections: 80% of max
    │
    └─▶ CloudWatch API (create alarms)
        └─▶ 6-10 alarms created
```

### Deletion Flow
```
RDS Console/API
    │
    │ DeleteDBInstance
    ▼
CloudTrail
    │
    │ Event
    ▼
EventBridge Rule
    │
    │ Trigger
    ▼
Deletion Lambda
    │
    ├─▶ CloudWatch API (describe alarms)
    │   └─▶ Filter by DBInstanceIdentifier dimension
    │   └─▶ Find all matching alarms
    │
    └─▶ CloudWatch API (delete alarms)
        └─▶ Batch delete (up to 100 per call)
        └─▶ All alarms removed
```

### Refresh Flow
```
EventBridge Schedule
    │
    │ Weekly trigger (Sunday noon)
    ▼
Refresh Lambda
    │
    ├─▶ RDS API (list all instances)
    │   └─▶ [instance-1, instance-2, ...]
    │
    ├─▶ RDS API (list all clusters)
    │   └─▶ [cluster-1, cluster-2, ...]
    │
    └─▶ For each resource:
        │
        └─▶ Lambda API (invoke creation Lambda)
            └─▶ Creation Lambda processes as normal
                └─▶ Updates existing alarms
                └─▶ Creates missing alarms
```

## Security Architecture

### IAM Permissions Model
```
Lambda Execution Role
    │
    ├─▶ CloudWatch Logs (CreateLogStream, PutLogEvents)
    ├─▶ CloudWatch Alarms (PutMetricAlarm, DeleteAlarms, DescribeAlarms)
    ├─▶ RDS (DescribeDBInstances, DescribeDBClusters, DescribeDBParameters)
    ├─▶ Lambda (InvokeFunction - for refresh)
    └─▶ X-Ray (PutTraceSegments, PutTelemetryRecords)
```

### Encryption
```
KMS Key
    │
    ├─▶ Lambda Environment Variables
    ├─▶ CloudWatch Log Groups
    └─▶ Lambda Deployment Packages
```

## Scalability Considerations

### Horizontal Scaling
- **Lambda Concurrency**: Auto-scales up to account limits
- **EventBridge**: Handles unlimited events
- **CloudWatch API**: Throttles at ~100 alarms/second

### Throttling Management
- **Retry Logic**: Exponential backoff (1s, 2s, 4s, 8s, 16s)
- **Rate Limiting**: 0.5-2 second delays between calls
- **Batch Operations**: Delete up to 100 alarms per call

### Performance Optimization
- **Connection Pooling**: Singleton boto3 clients
- **Parallel Processing**: Refresh can be parallelized with Step Functions
- **Caching**: Consider caching RDS instance specs

## Monitoring Architecture

### Observability Stack
```
Lambda Functions
    │
    ├─▶ CloudWatch Logs
    │   └─▶ JSON structured logs
    │   └─▶ 7-day retention
    │   └─▶ CloudWatch Logs Insights queries
    │
    ├─▶ X-Ray Traces
    │   └─▶ Distributed tracing
    │   └─▶ Service map
    │   └─▶ Performance analysis
    │
    └─▶ CloudWatch Metrics
        └─▶ Invocations, Errors, Duration, Throttles
        └─▶ Custom metrics (optional)
```

### Health Checks
1. **Lambda Error Rate**: Should be < 5%
2. **Lambda Duration**: Should be < 80% of timeout
3. **EventBridge Rule State**: Should be ENABLED
4. **Alarm Count**: Should match RDS resource count

## Disaster Recovery

### Backup Strategy
- **Terraform State**: Stored in S3 with versioning
- **Lambda Code**: Version controlled in Git
- **Configuration**: Infrastructure as Code

### Recovery Procedures
1. **Lambda Failure**: Auto-retries by EventBridge
2. **Mass Deletion**: Refresh Lambda recreates all alarms
3. **Configuration Drift**: Terraform plan/apply
4. **Complete Loss**: Redeploy from Terraform

## Cost Architecture

### Cost Breakdown
- **Lambda Invocations**: $0.20 per 1M requests
- **Lambda Compute**: $0.0000166667 per GB-second
- **CloudWatch Alarms**: $0.10 per alarm/month
- **CloudWatch Logs**: $0.50 per GB ingested
- **X-Ray Traces**: $5.00 per 1M traces

### Cost Optimization
- Right-sized memory allocation (128-256 MB)
- 7-day log retention
- Batch operations where possible
- Singleton clients for connection pooling

### Example Monthly Cost (50 RDS instances)
```
- 50 instances × 7 alarms = 350 alarms × $0.10 = $35.00
- Lambda invocations: ~1,000 × $0.20/1M = $0.00
- Lambda compute: ~500 GB-seconds × $0.0000166667 = $0.01
- CloudWatch Logs: ~1 GB × $0.50 = $0.50
- X-Ray: ~1,000 traces × $5/1M = $0.01

Total: ~$35.52/month
```

## Testing Architecture

### LocalStack Environment
```
Docker Compose
    │
    └─▶ LocalStack Container
        │
        ├─▶ Lambda Service (Python runtime)
        ├─▶ CloudWatch Service (alarms, logs)
        ├─▶ RDS Service (mock instances/clusters)
        ├─▶ EventBridge Service (rules, targets)
        ├─▶ IAM Service (roles, policies)
        └─▶ STS Service (assume role)
```

### Test Coverage
```
Integration Tests
    │
    ├─▶ Instance Creation Flow
    │   └─▶ Create instance → Verify alarms
    │
    ├─▶ Instance Deletion Flow
    │   └─▶ Delete instance → Verify cleanup
    │
    ├─▶ Cluster Creation Flow
    │   └─▶ Create cluster → Verify cluster + member alarms
    │
    ├─▶ Cluster Deletion Flow
    │   └─▶ Delete cluster → Verify all alarms removed
    │
    └─▶ Refresh Flow
        └─▶ Trigger refresh → Verify sync
```
