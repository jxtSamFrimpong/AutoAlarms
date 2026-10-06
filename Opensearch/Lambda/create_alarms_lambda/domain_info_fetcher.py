import logging
import boto3

logger = logging.getLogger(__name__)

class DomainInfoFetcher:
    """
    A utility class to fetch detailed information about an OpenSearch domain
    for use in dynamic alarm configurations.
    """
    def __init__(self):
        """
        Initializes the OpenSearch client.
        """
        self.os_client = boto3.client('opensearch')

    def get_domain_storage_info(self, domain_name):
        """
        Fetches the storage size per node and the number of nodes for a domain.

        Args:
            domain_name (str): The name of the OpenSearch domain.

        Returns:
            dict: A dictionary containing 'storage_per_node_gb' and 'total_nodes'.
                  Returns an empty dict if the domain is not found or an error occurs.
        """
        try:
            response = self.os_client.describe_domain(DomainName=domain_name)
            domain_status = response.get('DomainStatus')
            
            if not domain_status:
                logger.error("Could not get domain status for domain: %s", domain_name)
                return {}

            ebs_options = domain_status.get('EBSOptions', {})
            # The API returns 'VolumeSize' in GB
            storage_per_node_gb = ebs_options.get('VolumeSize')
            
            instance_count = 0
            instance_type = ""
            cluster_config = domain_status.get('ClusterConfig', {})
            # Get total number of data nodes
            instance_count = cluster_config.get('InstanceCount')

            if storage_per_node_gb is None or instance_count is None:
                logger.warning(
                    "Missing storage or instance count info for domain %s. "
                    "EBS options: %s, Cluster config: %s", 
                    domain_name, ebs_options, cluster_config
                )
                return {}

            return {
                'storage_per_node_gb': storage_per_node_gb,
                'total_nodes': instance_count,
            }

        except self.os_client.exceptions.ResourceNotFoundException:
            logger.warning("OpenSearch domain '%s' not found.", domain_name)
            return {}
        except Exception as e:
            logger.error("Failed to describe domain %s: %s", domain_name, e)
            return {}
