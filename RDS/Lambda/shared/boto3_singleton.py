"""
Singleton pattern for boto3 clients to avoid redundant session creation.
Ensures efficient resource usage and connection pooling.
"""
import boto3
from typing import Dict, Any


class Boto3ClientSingleton:
    """Singleton class for managing boto3 clients."""

    _instances: Dict[str, Any] = {}

    @classmethod
    def get_client(cls, service_name: str, region_name: str = None):
        """
        Get or create a boto3 client for the specified service.

        Args:
            service_name: AWS service name (e.g., 'rds', 'cloudwatch')
            region_name: AWS region name (optional)

        Returns:
            boto3 client instance
        """
        key = f"{service_name}_{region_name or 'default'}"

        if key not in cls._instances:
            if region_name:
                cls._instances[key] = boto3.client(service_name, region_name=region_name)
            else:
                cls._instances[key] = boto3.client(service_name)

        return cls._instances[key]

    @classmethod
    def clear_cache(cls):
        """Clear all cached clients (useful for testing)."""
        cls._instances.clear()
