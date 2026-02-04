from botocore.exceptions import ClientError
from config import es_client, logger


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
            cluster_config = domain_config.get('ElasticsearchClusterConfig', {}).get('Options', {})

            volume_size_gb = ebs_options.get('VolumeSize', 0)
            instance_count = cluster_config.get('InstanceCount', 0)

            if volume_size_gb == 0 or instance_count == 0:
                logger.warning(
                    f"Domain {domain_name} has invalid storage config: "
                    f"VolumeSize={volume_size_gb}GB, InstanceCount={instance_count}. Skipping."
                )
                continue

            total_storage_mb = volume_size_gb * instance_count * 1024

            configs.append({
                'domain_name': domain_name,
                'volume_size_gb': volume_size_gb,
                'instance_count': instance_count,
                'total_storage_mb': total_storage_mb,
                'instance_type': cluster_config.get('InstanceType', 'unknown')
            })

            logger.info(
                f"Domain {domain_name}: {instance_count} x {volume_size_gb}GB = "
                f"{total_storage_mb}MB total storage"
            )

        except ClientError as e:
            logger.warning(f"Failed to describe domain {domain_name}: {e}. Skipping.")
            continue
        except Exception as e:
            logger.warning(f"Unexpected error processing domain {domain_name}: {e}. Skipping.")
            continue

    return configs
