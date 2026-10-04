from botocore.exceptions import ClientError
from config import rds_client, logger


# Instance class memory lookup (GiB)
INSTANCE_CLASS_MEMORY_GB = {
    # T3 family (burstable)
    't3.micro': 1,
    't3.small': 2,
    't3.medium': 4,
    't3.large': 8,
    't3.xlarge': 16,
    't3.2xlarge': 32,
    # T4g family (burstable, AWS Graviton)
    't4g.micro': 1,
    't4g.small': 2,
    't4g.medium': 4,
    't4g.large': 8,
    't4g.xlarge': 16,
    't4g.2xlarge': 32,
    # M5 family (general purpose)
    'm5.large': 8,
    'm5.xlarge': 16,
    'm5.2xlarge': 32,
    'm5.4xlarge': 64,
    # M6i family (general purpose)
    'm6i.large': 8,
    'm6i.xlarge': 16,
    'm6i.2xlarge': 32,
    'm6i.4xlarge': 64,
    # M7g family (general purpose)
    'm7g.large': 8,
    'm7g.xlarge': 16,
    'm7g.2xlarge': 32,
    'm7g.4xlarge': 64,
    # R5 family (memory optimized)
    'r5.large': 16,
    'r5.xlarge': 32,
    'r5.2xlarge': 64,
    'r5.4xlarge': 128,
    # R6i family (memory optimized)
    'r6i.large': 16,
    'r6i.xlarge': 32,
    'r6i.2xlarge': 64,
    'r6i.4xlarge': 128,
    # R7g family (memory optimized)
    'r7g.large': 16,
    'r7g.xlarge': 32,
    'r7g.2xlarge': 64,
    'r7g.4xlarge': 128,
    # X2iedn family (extreme memory)
    'x2iedn.xlarge': 128,
    'x2iedn.2xlarge': 256,
    'x2iedn.3xlarge': 384,
    'x2iedn.4xlarge': 512,
    'x2iedn.6xlarge': 768,
    'x2iedn.24xlarge': 3072,
}

# Instance class vCPU lookup
INSTANCE_CLASS_VCPU = {
    # T3 family
    't3.micro': 1, 't3.small': 1, 't3.medium': 2, 't3.large': 2,
    't3.xlarge': 4, 't3.2xlarge': 8,
    # T4g family
    't4g.micro': 1, 't4g.small': 1, 't4g.medium': 2, 't4g.large': 2,
    't4g.xlarge': 4, 't4g.2xlarge': 8,
    # M5 family
    'm5.large': 2, 'm5.xlarge': 4, 'm5.2xlarge': 8, 'm5.4xlarge': 16,
    # M6i family
    'm6i.large': 2, 'm6i.xlarge': 4, 'm6i.2xlarge': 8, 'm6i.4xlarge': 16,
    # M7g family
    'm7g.large': 2, 'm7g.xlarge': 4, 'm7g.2xlarge': 8, 'm7g.4xlarge': 16,
    # R5 family
    'r5.large': 2, 'r5.xlarge': 4, 'r5.2xlarge': 8, 'r5.4xlarge': 16,
    # R6i family
    'r6i.large': 2, 'r6i.xlarge': 4, 'r6i.2xlarge': 8, 'r6i.4xlarge': 16,
    # R7g family
    'r7g.large': 2, 'r7g.xlarge': 4, 'r7g.2xlarge': 8, 'r7g.4xlarge': 16,
    # X2iedn family
    'x2iedn.xlarge': 4, 'x2iedn.2xlarge': 8, 'x2iedn.3xlarge': 12,
    'x2iedn.4xlarge': 16, 'x2iedn.6xlarge': 24, 'x2iedn.24xlarge': 96,
}


def calculate_max_connections(engine, memory_gb, vcpu_count):
    """
    Calculate max connections for RDS instance based on engine.

    Args:
        engine: RDS engine type (postgres, mysql, mariadb, oracle, sqlserver)
        memory_gb: Instance class memory in GiB
        vcpu_count: Instance class vCPU count

    Returns:
        Max connections estimate as integer
    """
    memory_bytes = memory_gb * (1024 ** 3)

    if 'postgres' in engine.lower():
        # PostgreSQL: LEAST(memory / 9_531_392, 5000)
        return min(memory_bytes // 9_531_392, 5000)

    elif 'mysql' in engine.lower():
        # MySQL: LEAST(memory / 67_108_864, 16000)
        return min(memory_bytes // 67_108_864, 16000)

    elif 'mariadb' in engine.lower():
        # MariaDB: Same as MySQL
        return min(memory_bytes // 67_108_864, 16000)

    elif 'oracle' in engine.lower():
        # Oracle: LEAST(vCPU * 150, 4000) processes
        processes = min(vcpu_count * 150, 4000)
        return processes

    elif 'sqlserver' in engine.lower():
        # SQL Server: Memory-based estimate (16 MB per connection)
        # Reserve ~512 MB for OS and system
        reserved_mb = 512
        available_mb = (memory_bytes // (1024 ** 2)) - reserved_mb
        estimated_connections = max(0, available_mb // 16)
        return estimated_connections

    else:
        logger.warning(f"Unknown engine: {engine}. Returning 0.")
        return 0


def list_all_db_instances():
    """List all RDS DB instances in the region."""
    try:
        response = rds_client.describe_db_instances()
        instances = response.get('DBInstances', [])
        return sorted([inst['DBInstanceIdentifier'] for inst in instances])
    except ClientError as e:
        logger.error(f"Failed to list DB instances: {e}")
        raise


def get_instance_configurations(instance_identifiers):
    """Retrieve detailed configuration for each DB instance. Skips failures."""
    configs = []

    for instance_id in instance_identifiers:
        try:
            response = rds_client.describe_db_instances(DBInstanceIdentifier=instance_id)
            instance = response['DBInstances'][0]

            # Extract key configuration
            engine = instance.get('Engine', 'unknown')
            instance_class = instance.get('DBInstanceClass', 'unknown')
            allocated_storage_gb = instance.get('AllocatedStorage', 0)
            storage_type = instance.get('StorageType', 'gp2')
            provisioned_iops = instance.get('Iops')
            provisioned_throughput = instance.get('StorageThroughput')
            multi_az = instance.get('MultiAZ', False)
            is_read_replica = instance.get('ReadReplicaSourceDBInstanceIdentifier') is not None

            # Validate required fields
            if allocated_storage_gb == 0:
                logger.warning(
                    f"Instance {instance_id} has invalid storage config: "
                    f"AllocatedStorage={allocated_storage_gb}GB. Skipping."
                )
                continue

            # Get memory and vCPU from EC2 API
            # Strip 'db.' prefix from instance class if present
            instance_class_key = instance_class.replace('db.', '') if instance_class.startswith('db.') else instance_class
            memory_gb, vcpu_count = get_instance_specs(instance_class_key)

            if memory_gb == 0 or vcpu_count == 0:
                # Try legacy fallback
                memory_gb = _LEGACY_INSTANCE_CLASS_MEMORY_GB.get(instance_class_key, 0)
                vcpu_count = _LEGACY_INSTANCE_CLASS_VCPU.get(instance_class_key, 0)
                
                if memory_gb == 0:
                    logger.warning(
                        f"Instance {instance_id} uses unknown instance class: {instance_class}. "
                        f"EC2 API failed and not in legacy map. Skipping."
                    )
                    continue
                else:
                    logger.warning(
                        f"Instance {instance_id}: Using legacy specs for {instance_class}: "
                        f"{memory_gb}GB memory, {vcpu_count} vCPUs"
                    )

            # Calculate total storage in MB
            total_storage_mb = allocated_storage_gb * 1024

            # Calculate max connections based on engine
            max_connections = calculate_max_connections(engine, memory_gb, vcpu_count)

            configs.append({
                'instance_id': instance_id,
                'engine': engine,
                'instance_class': instance_class,
                'memory_gb': memory_gb,
                'vcpu_count': vcpu_count,
                'allocated_storage_gb': allocated_storage_gb,
                'total_storage_mb': total_storage_mb,
                'storage_type': storage_type,
                'provisioned_iops': provisioned_iops,
                'provisioned_throughput': provisioned_throughput,
                'max_connections': max_connections,
                'multi_az': multi_az,
                'is_read_replica': is_read_replica,
            })

            logger.info(
                f"Instance {instance_id}: {engine} {instance_class} "
                f"({allocated_storage_gb}GB storage, {memory_gb}GB memory, {max_connections} max connections)"
            )

        except ClientError as e:
            logger.warning(f"Failed to describe instance {instance_id}: {e}. Skipping.")
            continue
        except Exception as e:
            logger.warning(f"Unexpected error processing instance {instance_id}: {e}. Skipping.")
            continue

    return configs
