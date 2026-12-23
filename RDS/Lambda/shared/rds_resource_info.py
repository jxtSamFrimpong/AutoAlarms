"""
RDS resource information fetcher.
Retrieves detailed information about RDS instances and clusters.
"""
import logging
from typing import Dict, Optional, List
from boto3_singleton import Boto3ClientSingleton
from throttling_manager import retry_with_backoff, ThrottlingManager

logger = logging.getLogger(__name__)


class RDSResourceInfo:
    """Fetches and caches RDS resource information."""

    def __init__(self, region_name: str = None):
        """
        Initialize RDS resource info fetcher.

        Args:
            region_name: AWS region name
        """
        self.rds_client = Boto3ClientSingleton.get_client('rds', region_name)
        self.ec2_client = Boto3ClientSingleton.get_client('ec2', region_name)
        self.cloudwatch_client = Boto3ClientSingleton.get_client('cloudwatch', region_name)
        self.throttle_manager = ThrottlingManager(min_delay=0.5, max_delay=2.0)

        # Cache for instance type memory lookups to avoid repeated API calls
        self._instance_memory_cache = {}

    @retry_with_backoff(max_retries=3, initial_delay=1, backoff_factor=2)
    def has_logical_replication_metric(self, db_instance_identifier: str) -> bool:
        """
        Check if OldestReplicationSlotLag metric is available in CloudWatch for this instance.
        This metric only exists when the instance has active logical replication slots.

        Args:
            db_instance_identifier: RDS instance identifier

        Returns:
            True if metric exists in CloudWatch (logical replication active), False otherwise
        """
        try:
            self.throttle_manager.wait()
            response = self.cloudwatch_client.list_metrics(
                Namespace='AWS/RDS',
                MetricName='OldestReplicationSlotLag',
                Dimensions=[
                    {
                        'Name': 'DBInstanceIdentifier',
                        'Value': db_instance_identifier
                    }
                ]
            )
            has_metric = len(response.get('Metrics', [])) > 0
            if not has_metric:
                logger.info(
                    f"OldestReplicationSlotLag metric not found in CloudWatch for "
                    f"{db_instance_identifier}: no active logical replication slots"
                )
            return has_metric

        except Exception as e:
            logger.warning(
                f"Could not check OldestReplicationSlotLag availability for "
                f"{db_instance_identifier}: {e}. Skipping alarm."
            )
            return False

    @retry_with_backoff(max_retries=5, initial_delay=1, backoff_factor=2)
    def get_db_instance_info(self, db_instance_identifier: str) -> Optional[Dict]:
        """
        Get detailed information about an RDS DB instance.

        Args:
            db_instance_identifier: RDS instance identifier

        Returns:
            Dictionary with instance details or None if not found
        """
        try:
            self.throttle_manager.wait()
            response = self.rds_client.describe_db_instances(
                DBInstanceIdentifier=db_instance_identifier
            )

            if not response.get('DBInstances'):
                logger.warning(f"No DB instance found: {db_instance_identifier}")
                return None

            db_instance = response['DBInstances'][0]

            # Extract relevant information
            info = {
                'identifier': db_instance['DBInstanceIdentifier'],
                'engine': db_instance['Engine'],
                'engine_version': db_instance['EngineVersion'],
                'instance_class': db_instance['DBInstanceClass'],
                'allocated_storage_gb': db_instance['AllocatedStorage'],
                'status': db_instance['DBInstanceStatus'],
                'multi_az': db_instance['MultiAZ'],
                'is_cluster_member': db_instance.get('DBClusterIdentifier') is not None,
                'cluster_identifier': db_instance.get('DBClusterIdentifier'),
                'availability_zone': db_instance.get('AvailabilityZone'),
                'endpoint': db_instance.get('Endpoint', {}).get('Address'),
                'port': db_instance.get('Endpoint', {}).get('Port'),
                'performance_insights_enabled': db_instance.get('PerformanceInsightsEnabled', False),
            }

            # Calculate memory based on instance class
            info['allocated_memory_mb'] = self._get_instance_memory(db_instance['DBInstanceClass'])

            # Get max_connections parameter
            info['max_connections'] = self._get_max_connections(db_instance_identifier)

            # Check for logical replication metric availability (PostgreSQL only)
            # Default to True for PostgreSQL to avoid false negatives during CloudWatch API throttling
            # The metric check is optional now since we no longer require it to create alarms
            engine = db_instance['Engine']
            if 'postgres' in engine.lower():
                # Try to check if metric exists, but default to True if check fails
                # This prevents alarms from being skipped due to API throttling or timeout
                try:
                    info['has_logical_replication'] = self.has_logical_replication_metric(
                        db_instance_identifier
                    )
                except Exception as e:
                    logger.warning(
                        f"Could not verify logical replication status for {db_instance_identifier}, "
                        f"assuming it's available: {e}"
                    )
                    info['has_logical_replication'] = True
            else:
                info['has_logical_replication'] = False

            logger.info(f"Retrieved info for DB instance: {db_instance_identifier}")
            return info

        except Exception as e:
            logger.error(f"Error getting DB instance info for {db_instance_identifier}: {e}")
            return None

    @retry_with_backoff(max_retries=5, initial_delay=1, backoff_factor=2)
    def get_db_cluster_info(self, db_cluster_identifier: str) -> Optional[Dict]:
        """
        Get detailed information about an RDS DB cluster (Aurora).

        Args:
            db_cluster_identifier: RDS cluster identifier

        Returns:
            Dictionary with cluster details or None if not found
        """
        try:
            self.throttle_manager.wait()
            response = self.rds_client.describe_db_clusters(
                DBClusterIdentifier=db_cluster_identifier
            )

            if not response.get('DBClusters'):
                logger.warning(f"No DB cluster found: {db_cluster_identifier}")
                return None

            db_cluster = response['DBClusters'][0]

            # Get cluster members
            members = db_cluster.get('DBClusterMembers', [])
            member_identifiers = [m['DBInstanceIdentifier'] for m in members]

            info = {
                'identifier': db_cluster['DBClusterIdentifier'],
                'engine': db_cluster['Engine'],
                'engine_version': db_cluster['EngineVersion'],
                'status': db_cluster['Status'],
                'multi_az': db_cluster['MultiAZ'],
                'allocated_storage_gb': db_cluster.get('AllocatedStorage', 0),
                'cluster_members': member_identifiers,
                'cluster_member_count': len(member_identifiers),
                'endpoint': db_cluster.get('Endpoint'),
                'reader_endpoint': db_cluster.get('ReaderEndpoint'),
                'port': db_cluster.get('Port'),
                'is_cluster': True,
                'performance_insights_enabled': db_cluster.get('PerformanceInsightsEnabled', False),
            }

            logger.info(f"Retrieved info for DB cluster: {db_cluster_identifier}")
            return info

        except Exception as e:
            logger.error(f"Error getting DB cluster info for {db_cluster_identifier}: {e}")
            return None

    @retry_with_backoff(max_retries=3, initial_delay=1, backoff_factor=2)
    def _get_max_connections(self, db_instance_identifier: str) -> int:
        """
        Get max_connections parameter for a DB instance.

        Args:
            db_instance_identifier: RDS instance identifier

        Returns:
            Maximum number of connections (default 100 if not found)
        """
        try:
            self.throttle_manager.wait()

            # Get the parameter group name
            response = self.rds_client.describe_db_instances(
                DBInstanceIdentifier=db_instance_identifier
            )

            if not response.get('DBInstances'):
                return 100

            db_instance = response['DBInstances'][0]
            param_groups = db_instance.get('DBParameterGroups', [])

            if not param_groups:
                return 100

            param_group_name = param_groups[0]['DBParameterGroupName']

            # Get max_connections from parameter group
            param_response = self.rds_client.describe_db_parameters(
                DBParameterGroupName=param_group_name,
                Source='user'
            )

            for param in param_response.get('Parameters', []):
                if param.get('ParameterName') == 'max_connections':
                    value = param.get('ParameterValue')
                    if value and value.isdigit():
                        return int(value)

            # If not found in user parameters, use formula-based calculation
            return self._calculate_max_connections(db_instance['DBInstanceClass'])

        except Exception as e:
            logger.warning(f"Could not get max_connections for {db_instance_identifier}: {e}")
            return 100

    @retry_with_backoff(max_retries=3, initial_delay=1, backoff_factor=2)
    def _get_instance_memory(self, instance_class: str) -> int:
        """
        Get memory in MB for an RDS instance class by querying EC2 instance types API.

        Args:
            instance_class: RDS instance class (e.g., db.t3.micro, db.m5.xlarge)

        Returns:
            Memory in MB
        """
        # Check cache first
        if instance_class in self._instance_memory_cache:
            logger.debug(f"Using cached memory for {instance_class}: {self._instance_memory_cache[instance_class]} MB")
            return self._instance_memory_cache[instance_class]

        try:
            # Convert RDS instance class to EC2 instance type
            # db.t3.medium -> t3.medium
            # db.m5.xlarge -> m5.xlarge
            if instance_class.startswith('db.'):
                ec2_instance_type = instance_class[3:]  # Remove 'db.' prefix
            else:
                ec2_instance_type = instance_class

            # Query EC2 for instance type specifications
            self.throttle_manager.wait()
            response = self.ec2_client.describe_instance_types(
                InstanceTypes=[ec2_instance_type]
            )

            if response.get('InstanceTypes'):
                instance_type_info = response['InstanceTypes'][0]
                memory_mib = instance_type_info['MemoryInfo']['SizeInMiB']

                # Cache the result
                self._instance_memory_cache[instance_class] = memory_mib

                logger.info(f"Retrieved memory for {instance_class} from EC2 API: {memory_mib} MB")
                return memory_mib
            else:
                logger.warning(f"No instance type info found for {ec2_instance_type}")
                return self._fallback_memory_estimate(instance_class)

        except Exception as e:
            logger.warning(f"Error querying EC2 API for {instance_class}: {e}. Using fallback estimate.")
            return self._fallback_memory_estimate(instance_class)

    def _fallback_memory_estimate(self, instance_class: str) -> int:
        """
        Fallback memory estimation based on instance class naming patterns.
        Used only when EC2 API is unavailable.

        Args:
            instance_class: RDS instance class

        Returns:
            Estimated memory in MB
        """
        try:
            # Extract size multiplier (e.g., "2xlarge" -> 2)
            if 'xlarge' in instance_class:
                parts = instance_class.split('.')[-1]  # Get the size part
                if parts == 'xlarge':
                    multiplier = 1
                else:
                    multiplier = int(parts.replace('xlarge', ''))

                # Base memory for different families (rough estimates)
                if any(f in instance_class for f in ['.t3.', '.t4g.']):
                    return 16384 * multiplier  # 16 GB base
                elif any(f in instance_class for f in ['.m5.', '.m6i.', '.m6g.', '.m7g.']):
                    return 16384 * multiplier  # 16 GB base
                elif any(f in instance_class for f in ['.r5.', '.r6i.', '.r6g.', '.r7g.']):
                    return 32768 * multiplier  # 32 GB base
                elif any(f in instance_class for f in ['.x2.', '.x2g.']):
                    return 65536 * multiplier  # 64 GB base

            # Handle small/medium/large
            elif 'medium' in instance_class:
                return 4096  # 4 GB
            elif 'small' in instance_class:
                return 2048  # 2 GB
            elif 'micro' in instance_class:
                return 1024  # 1 GB
            elif 'nano' in instance_class:
                return 512   # 512 MB

        except Exception as e:
            logger.warning(f"Could not parse instance class {instance_class}: {e}")

        # Default fallback
        logger.warning(f"Unknown instance class {instance_class}, using default 4096 MB")
        return 4096

    def _calculate_max_connections(self, instance_class: str) -> int:
        """
        Calculate max_connections based on instance memory.
        Formula: LEAST({DBInstanceClassMemory/9531392}, 5000)

        Args:
            instance_class: RDS instance class

        Returns:
            Estimated max_connections
        """
        memory_mb = self._get_instance_memory(instance_class)
        memory_bytes = memory_mb * 1024 * 1024

        # AWS formula
        max_conn = min(int(memory_bytes / 9531392), 5000)

        return max(max_conn, 100)  # At least 100 connections

    @retry_with_backoff(max_retries=5, initial_delay=1, backoff_factor=2)
    def list_all_db_instances(self) -> List[str]:
        """
        List all DB instance identifiers in the region.

        Returns:
            List of DB instance identifiers
        """
        try:
            instances = []
            paginator = self.rds_client.get_paginator('describe_db_instances')

            for page in paginator.paginate():
                for db_instance in page['DBInstances']:
                    instances.append(db_instance['DBInstanceIdentifier'])
                self.throttle_manager.wait()

            logger.info(f"Found {len(instances)} DB instances")
            return instances

        except Exception as e:
            logger.error(f"Error listing DB instances: {e}")
            return []

    @retry_with_backoff(max_retries=5, initial_delay=1, backoff_factor=2)
    def list_all_db_clusters(self) -> List[str]:
        """
        List all DB cluster identifiers in the region.

        Returns:
            List of DB cluster identifiers
        """
        try:
            clusters = []
            paginator = self.rds_client.get_paginator('describe_db_clusters')

            for page in paginator.paginate():
                for db_cluster in page['DBClusters']:
                    clusters.append(db_cluster['DBClusterIdentifier'])
                self.throttle_manager.wait()

            logger.info(f"Found {len(clusters)} DB clusters")
            return clusters

        except Exception as e:
            logger.error(f"Error listing DB clusters: {e}")
            return []
