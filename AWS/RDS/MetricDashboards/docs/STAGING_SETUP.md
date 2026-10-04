# RDS Staging Setup Guide

This guide provides steps to create test RDS instances in the staging environment for validating the RDS AutoAlarms dashboard.

---

## Overview

For Phase 3 validation, create 8-10 RDS instances across multiple engines and configurations:

| Instance             | Engine                  | Class     | Storage    | Multi-AZ | Read Replica              | Purpose               |
| -------------------- | ----------------------- | --------- | ---------- | -------- | ------------------------- | --------------------- |
| test-mysql-small     | MySQL 8.0               | t3.small  | 20 GB gp2  | No       | No                        | Baseline test         |
| test-mysql-medium    | MySQL 8.0               | t3.medium | 50 GB gp3  | Yes      | No                        | Multi-AZ testing      |
| test-mysql-replica   | MySQL 8.0               | t3.small  | 20 GB gp2  | No       | Yes (of test-mysql-small) | Replica testing       |
| test-postgres-small  | PostgreSQL 15           | t3.small  | 30 GB gp2  | No       | No                        | Different engine      |
| test-postgres-large  | PostgreSQL 15           | r6i.large | 100 GB gp3 | No       | No                        | Large instance        |
| test-mariadb-small   | MariaDB 10.6            | t3.small  | 20 GB gp2  | No       | No                        | Another MySQL variant |
| test-sqlserver-small | SQL Server 2022 Express | t3.small  | 20 GB gp2  | No       | No                        | Windows-based         |
| test-oracle-small    | Oracle Database 21c     | t3.medium | 50 GB gp2  | No       | No                        | Complex engine        |

**Total estimated monthly cost**: ~$200-300 (t3.small: $25/mo, t3.medium: $35/mo, r6i.large: $100/mo, plus storage/backup)

---

## Prerequisites

1. AWS CLI configured with staging account credentials
2. Default VPC in `eu-west-1` region (or specify custom VPC/subnet)
3. Security group allowing RDS connections (or create new)

---

## Database Credentials

Create a secure credentials file for testing:

```bash
cat > staging_db_credentials.sh << 'EOF'
export DB_MASTER_USER="admin"
export DB_MASTER_PASSWORD="StagingRDS123!Test456$"  # Change this!

# Store safely
chmod 600 staging_db_credentials.sh
source staging_db_credentials.sh
EOF
```

**Security Note**: Store password in AWS Secrets Manager after creation:

```bash
aws secretsmanager create-secret \
  --name rds/staging/master-password \
  --secret-string "StagingRDS123!Test456$" \
  --region eu-west-1
```

---

## Instance Creation

### Option A: AWS Console (Simple)

1. Open [AWS RDS Console](https://eu-west-1.console.aws.amazon.com/rds/)
2. Click "Create database"
3. For each instance above, fill in:
   - **Engine**: Select from dropdown
   - **Engine version**: Accept recommended
   - **DB instance class**: t3.small / t3.medium / r6i.large
   - **DB instance identifier**: Use names from table above
   - **Master username**: `admin`
   - **Master password**: Paste from credentials file
   - **Storage type**: gp2 or gp3
   - **Allocated storage**: As per table
   - **Multi-AZ**: Check for test-mysql-medium
   - **Backup retention**: 7 days
   - **Deletion protection**: Enabled
   - **Monitoring**: Enable Enhanced Monitoring (CloudWatch)

4. Click "Create database" and wait ~5-10 minutes per instance

### Option B: AWS CLI (Automated)

```bash
#!/bin/bash
set -e

source staging_db_credentials.sh

INSTANCES=(
  "test-mysql-small:mysql:8.0.35:t3.small:20:gp2:false"
  "test-mysql-medium:mysql:8.0.35:t3.medium:50:gp3:true"
  "test-postgres-small:postgres:15.4:t3.small:30:gp2:false"
  "test-postgres-large:postgres:15.4:r6i.large:100:gp3:false"
  "test-mariadb-small:mariadb:10.6.14:t3.small:20:gp2:false"
  "test-sqlserver-small:sqlserver-se:2022-21.07:t3.small:20:gp2:false"
  "test-oracle-small:oracle-ee:21.0.0.0:t3.medium:50:gp2:false"
)

for INSTANCE in "${INSTANCES[@]}"; do
  IFS=':' read -r ID ENGINE VERSION CLASS STORAGE STYPE MULTIAZ <<< "$INSTANCE"

  echo "Creating $ID ($ENGINE)..."

  aws rds create-db-instance \
    --db-instance-identifier "$ID" \
    --db-instance-class "db.$CLASS" \
    --engine "$ENGINE" \
    --engine-version "$VERSION" \
    --master-username "$DB_MASTER_USER" \
    --master-user-password "$DB_MASTER_PASSWORD" \
    --allocated-storage "$STORAGE" \
    --storage-type "$STYPE" \
    --multi-az $([ "$MULTIAZ" = "true" ] && echo "true" || echo "false") \
    --backup-retention-period 7 \
    --deletion-protection \
    --enable-cloud-watch-logs-exports \
    --enable-iam-database-authentication \
    --region eu-west-1 \
    --no-publicly-accessible \
    --tags Key=Environment,Value=staging Key=ManagedBy,Value=AutoAlarms

  echo "Waiting for $ID to be available..."
  aws rds wait db-instance-available \
    --db-instance-identifier "$ID" \
    --region eu-west-1

  echo "$ID created successfully"
done
```

Save as `create_staging_instances.sh` and run:

```bash
chmod +x create_staging_instances.sh
./create_staging_instances.sh
```

---

## Read Replica Creation

After primary instances are created, create read replicas:

```bash
aws rds create-db-instance-read-replica \
  --db-instance-identifier test-mysql-replica \
  --source-db-instance-identifier test-mysql-small \
  --db-instance-class db.t3.small \
  --region eu-west-1 \
  --deletion-protection
```

---

## Multi-AZ Testing

For MySQL medium instance:

```bash
aws rds modify-db-instance \
  --db-instance-identifier test-mysql-medium \
  --multi-az \
  --apply-immediately \
  --region eu-west-1
```

This will trigger a 5-10 minute failover test.

---

## Verification

### Verify All Instances Created

```bash
aws rds describe-db-instances \
  --region eu-west-1 \
  --query 'DBInstances[?starts_with(DBInstanceIdentifier, `test-`)].{Instance:DBInstanceIdentifier,Engine:Engine,Class:DBInstanceClass,Status:DBInstanceStatus}' \
  --output table
```

Expected output:

```
| Instance              | Engine           | Class        | Status     |
| test-mysql-small      | mysql            | db.t3.small  | available  |
| test-mysql-medium     | mysql            | db.t3.medium | available  |
| test-postgres-small   | postgres         | db.t3.small  | available  |
| ...                   | ...              | ...          | ...        |
```

### List Connection Counts

After Lambda deployment, verify connection limit calculations:

```bash
aws rds describe-db-instances \
  --region eu-west-1 \
  --query 'DBInstances[?starts_with(DBInstanceIdentifier, `test-`)].{
    Instance:DBInstanceIdentifier,
    Engine:Engine,
    Memory:DBInstanceClass,
    Connections:PendingModifiedValues.MasterUserPassword
  }' \
  --output table
```

Then check Lambda logs to see calculated connection limits:

```bash
aws logs tail /aws/lambda/rds-dashboard-updater --region eu-west-1 | grep -i connection
```

---

## Instance Cleanup

After validation, delete instances:

```bash
#!/bin/bash

INSTANCES=(
  "test-mysql-small"
  "test-mysql-medium"
  "test-mysql-replica"
  "test-postgres-small"
  "test-postgres-large"
  "test-mariadb-small"
  "test-sqlserver-small"
  "test-oracle-small"
)

for ID in "${INSTANCES[@]}"; do
  echo "Deleting $ID..."
  aws rds delete-db-instance \
    --db-instance-identifier "$ID" \
    --skip-final-snapshot \
    --region eu-west-1
done

echo "All deletion requests submitted. Check status:"
aws rds describe-db-instances --region eu-west-1 --query 'DBInstances[?starts_with(DBInstanceIdentifier, `test-`)].DBInstanceStatus' --output table
```

Save as `destroy_staging_instances.sh`:

```bash
chmod +x destroy_staging_instances.sh
./destroy_staging_instances.sh
```

---

## Cost Optimization

To minimize staging costs while keeping instances available:

1. **Stop instances when not in use** (available for 7 days):

   ```bash
   aws rds stop-db-instance --db-instance-identifier test-mysql-small --region eu-west-1
   ```

2. **Use smaller instance classes** for non-critical tests (t3.micro = $10/month)

3. **Reduce storage** (20 GB minimum for most engines)

4. **Disable automated backups** (for testing only):

   ```bash
   aws rds modify-db-instance \
     --db-instance-identifier test-mysql-small \
     --backup-retention-period 0 \
     --apply-immediately
   ```

5. **Use single-AZ** unless testing Multi-AZ failover

---

## Estimated Costs

```
t3.small (4 instances @ 3 hours/day):    ~$25/month
t3.medium (2 instances @ 3 hours/day):   ~$35/month
r6i.large (1 instance @ 3 hours/day):    ~$30/month
Storage (150 GB @ $0.10/GB):             ~$15/month
Backup storage (100 GB @ $0.095/GB):     ~$10/month
---
Total (if running 3 hours/day):          ~$115/month

Total (if running 24/7):                 ~$400/month
```

---

## Next Steps

1. Create instances using CLI script or console (5 minutes to configure, 20 minutes to create)
2. Verify all instances are `available` (check dashboard)
3. Proceed to Terraform deployment in `STAGING_DEPLOYMENT.md`
4. Run manual validation checklist in `STAGING_VALIDATION_RESULTS.md`
5. Perform performance benchmarking
6. Clean up instances and dashboard when validation complete
