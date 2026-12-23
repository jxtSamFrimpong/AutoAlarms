# Lessons from the Legacy Code

The original code (`dev/legacy`, neutral version on `dev/company-neutral`) covered EC2, RDS, ElastiCache,
MSK, OpenSearch, alarm-change notifications and an OpenSearch dashboard. Each service had its own
create, delete and refresh code. Its bugs are **requirements** for the new tests.

"Run" means confirmed by executing the code; "read" means found by reading it.

| # | Problem | Evidence | Prevented by |
| --- | --- | --- | --- |
| L1 | RDS latency alarms use milliseconds, but the metric is in seconds, so they never fire. `BinLogDiskUsage` uses percent instead of bytes | Payload run; units confirmed in AWS docs | Unit checks per metric |
| L2 | RDS orphan cleanup reads tags that `DescribeAlarms` never returns, so it does nothing | SDK model | Invariant 3 |
| L3 | RDS listing returns `[]` on error; with working cleanup, every alarm would look orphaned | Read | Invariant 4 |
| L4 | Aurora cluster memory threshold becomes 0, and the connection threshold is always 80 | Run | Tests with real resource shapes |
| L5 | RDS alarm creation catches errors before its retry decorator sees them | Read | Retry tests |
| L6 | ElastiCache deletion matches part of the name: deleting `prod` also hits `prod-2` | Read | Invariants 3 and 5 |
| L7 | ElastiCache retry rules have no permission to invoke the Lambda | Read | Queue-based rechecks |
| L8 | Two OpenSearch storage alarms share a name, so one overwrites the other | Run | Unique-identity test |
| L9 | EC2 error handler crashes on ordinary exceptions | Run | Error-path tests |
| L10 | EC2 refresh and the MSK creation trigger are commented out | Read | Invariant 1 |
| L11 | Notifications report only the first alarm of a batch deletion | Read | Batch test |
| L12 | Alarms are created with tags, but the policies lack `cloudwatch:TagResource` | Read | End-to-end test with least privilege |
| L13 | Aurora instances get a `FreeStorageSpace` alarm, a metric Aurora does not list | Read and AWS docs | Rule conditions per engine |
| L14 | The PostgreSQL connection formula is used for every engine, overestimating MySQL and MariaDB limits | Read and AWS docs | Engine test matrix |

Worth reusing: thresholds derived from instance size, metric math for CPU, storage and thread-pool
rejection rates, tag exclusion filters, and percentages in alarm names.
