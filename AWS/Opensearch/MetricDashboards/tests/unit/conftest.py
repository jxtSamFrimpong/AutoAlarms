import sys
import os
import pytest

# Add src/ to path so imports work
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..', 'src'))


@pytest.fixture
def sample_domain_config():
    return {
        'domain_name': 'test-domain',
        'volume_size_gb': 100,
        'instance_count': 3,
        'total_storage_mb': 100 * 3 * 1024,  # 307200
        'instance_type': 'r6g.large.elasticsearch'
    }


@pytest.fixture
def sample_domain_configs(sample_domain_config):
    return [
        sample_domain_config,
        {
            'domain_name': 'second-domain',
            'volume_size_gb': 50,
            'instance_count': 2,
            'total_storage_mb': 50 * 2 * 1024,  # 102400
            'instance_type': 'm6g.large.elasticsearch'
        }
    ]


@pytest.fixture
def describe_domain_config_response():
    """Moto-style response for describe_domain_config."""
    return {
        'DomainConfig': {
            'EBSOptions': {
                'Options': {'VolumeSize': 100, 'VolumeType': 'gp3'}
            },
            'ElasticsearchClusterConfig': {
                'Options': {'InstanceCount': 3, 'InstanceType': 'r6g.large.elasticsearch'}
            }
        }
    }
