from botocore.exceptions import ClientError
from config import es_client, logger


def calculate_ebs_allocation(volume_type, volume_size_gb, provisioned_iops=None, provisioned_throughput=None):
    """
    Calculate allocated IOPS and throughput based on EBS volume configuration.

    Args:
        volume_type: EBS volume type (gp2, gp3, io1, io2)
        volume_size_gb: Volume size in GiB
        provisioned_iops: Provisioned IOPS (for gp3, io1, io2)
        provisioned_throughput: Provisioned throughput in MiB/s (for gp3)

    Returns:
        Tuple of (allocated_iops, allocated_throughput_mb)
    """
    if volume_type == 'gp2':
        # GP2: 3 IOPS per GiB, min 100, max 16000
        if volume_size_gb <= 33.33:
            iops = 100
        elif volume_size_gb >= 5334:
            iops = 16000
        else:
            iops = int(3 * volume_size_gb)

        # GP2 throughput: 128-250 MiB/s based on volume size
        if volume_size_gb <= 170:
            throughput = 128
        elif volume_size_gb >= 334:
            throughput = 250
        else:
            throughput = min(250, int((volume_size_gb / 170) * 128))

        return iops, throughput

    elif volume_type == 'gp3':
        # GP3: Baseline 3000 IOPS, 125 MiB/s; independent provisioning
        iops = provisioned_iops if provisioned_iops else 3000
        iops = min(iops, 80000)  # Max 80,000 IOPS

        throughput = provisioned_throughput if provisioned_throughput else 125
        # GP3 throughput constraint: 0.25 MiB/s per IOPS, max 2000 MiB/s
        throughput = min(throughput, int(iops * 0.25), 2000)

        return iops, throughput

    elif volume_type == 'io1':
        # IO1: Provisioned IOPS with 50:1 ratio, max 64,000
        max_iops_for_size = min(50 * volume_size_gb, 64000)
        iops = min(provisioned_iops if provisioned_iops else 100, max_iops_for_size)

        # IO1 throughput calculation
        if iops <= 32000:
            # Lower IOPS: max 500 MiB/s
            throughput = min(500, int((iops / 2000) * 500))
        else:
            # Higher IOPS (32,000-64,000): 16 KiB per IOPS
            throughput = min(1000, int((16 * iops) / 1024))

        return iops, throughput

    elif volume_type in ['io2', 'io2_block_express']:
        # IO2: Provisioned IOPS with 1000:1 ratio, max 256,000
        max_iops_for_size = min(1000 * volume_size_gb, 256000)
        default_iops = min(1000 * volume_size_gb, 256000)
        iops = min(provisioned_iops if provisioned_iops else default_iops, max_iops_for_size)

        # IO2 throughput: 0.256 MiB/s per IOPS, max 4000 MiB/s
        throughput = min(int(iops * 0.256), 4000)

        return iops, throughput

    else:
        # Unknown volume type, return conservative defaults
        logger.warning(f"Unknown volume type: {volume_type}. Using default values.")
        return 0, 0


def list_all_domains():
    """List all OpenSearch domain names in the region."""
    try:
        response = es_client.list_domain_names()
        domain_names = [domain['DomainName'] for domain in response.get('DomainNames', [])]
        return sorted(domain_names)
    except ClientError as e:
        logger.error(f"Failed to list domain names: {e}")
        raise


def get_domain_configurations(domain_names):
    """Retrieve detailed configuration for each domain. Skips failures."""
    configs = []

    for domain_name in domain_names:
        try:
            response = es_client.describe_domain_config(DomainName=domain_name)
            domain_config = response['DomainConfig']

            ebs_options = domain_config.get('EBSOptions', {}).get('Options', {})
            cluster_config = domain_config.get('ClusterConfig', {}).get('Options', {})

            volume_size_gb = ebs_options.get('VolumeSize', 0)
            volume_type = ebs_options.get('VolumeType', 'gp2')
            provisioned_iops = ebs_options.get('Iops')
            provisioned_throughput = ebs_options.get('Throughput')
            instance_count = cluster_config.get('InstanceCount', 0)

            if volume_size_gb == 0 or instance_count == 0:
                logger.warning(
                    f"Domain {domain_name} has invalid storage config: "
                    f"VolumeSize={volume_size_gb}GB, InstanceCount={instance_count}. Skipping."
                )
                continue

            total_storage_mb = volume_size_gb * instance_count * 1024

            # Calculate EBS IOPS and throughput allocation
            allocated_iops, allocated_throughput_mb = calculate_ebs_allocation(
                volume_type, volume_size_gb, provisioned_iops, provisioned_throughput
            )

            configs.append({
                'domain_name': domain_name,
                'volume_size_gb': volume_size_gb,
                'volume_type': volume_type,
                'instance_count': instance_count,
                'total_storage_mb': total_storage_mb,
                'instance_type': cluster_config.get('InstanceType', 'unknown'),
                'allocated_iops': allocated_iops,
                'allocated_throughput_mb': allocated_throughput_mb,
                'provisioned_iops': provisioned_iops,
                'provisioned_throughput': provisioned_throughput
            })

            logger.info(
                f"Domain {domain_name}: {instance_count} x {volume_size_gb}GB ({volume_type}) = "
                f"{total_storage_mb}MB total storage, {allocated_iops} IOPS, {allocated_throughput_mb} MiB/s"
            )

        except ClientError as e:
            logger.warning(f"Failed to describe domain {domain_name}: {e}. Skipping.")
            continue
        except Exception as e:
            logger.warning(f"Unexpected error processing domain {domain_name}: {e}. Skipping.")
            continue

    return configs
