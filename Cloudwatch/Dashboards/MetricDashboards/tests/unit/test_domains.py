from unittest.mock import patch, MagicMock
from botocore.exceptions import ClientError


def test_list_all_domains_sorted():
    mock_client = MagicMock()
    mock_client.list_domain_names.return_value = {
        'DomainNames': [
            {'DomainName': 'zebra'},
            {'DomainName': 'alpha'},
            {'DomainName': 'mid'}
        ]
    }

    with patch('domains.es_client', mock_client):
        from domains import list_all_domains
        result = list_all_domains()

    assert result == ['alpha', 'mid', 'zebra']


def test_list_all_domains_empty():
    mock_client = MagicMock()
    mock_client.list_domain_names.return_value = {'DomainNames': []}

    with patch('domains.es_client', mock_client):
        from domains import list_all_domains
        result = list_all_domains()

    assert result == []


def test_get_domain_configurations(describe_domain_config_response):
    mock_client = MagicMock()
    mock_client.describe_domain_config.return_value = describe_domain_config_response

    with patch('domains.es_client', mock_client):
        from domains import get_domain_configurations
        result = get_domain_configurations(['test-domain'])

    assert len(result) == 1
    assert result[0]['domain_name'] == 'test-domain'
    assert result[0]['volume_size_gb'] == 100
    assert result[0]['instance_count'] == 3
    assert result[0]['total_storage_mb'] == 100 * 3 * 1024


def test_get_domain_configurations_skips_invalid():
    mock_client = MagicMock()
    mock_client.describe_domain_config.return_value = {
        'DomainConfig': {
            'EBSOptions': {'Options': {'VolumeSize': 0}},
            'ClusterConfig': {'Options': {'InstanceCount': 0}}
        }
    }

    with patch('domains.es_client', mock_client):
        from domains import get_domain_configurations
        result = get_domain_configurations(['bad-domain'])

    assert result == []


def test_get_domain_configurations_skips_api_error():
    mock_client = MagicMock()
    mock_client.describe_domain_config.side_effect = ClientError(
        {'Error': {'Code': 'ResourceNotFoundException', 'Message': 'not found'}},
        'DescribeDomainConfig'
    )

    with patch('domains.es_client', mock_client):
        from domains import get_domain_configurations
        result = get_domain_configurations(['missing-domain'])

    assert result == []


def test_get_domain_configurations_gp2_iops_allocation():
    """Test GP2 IOPS allocation: 3 IOPS per GiB, min 100, max 16000."""
    mock_client = MagicMock()
    mock_client.describe_domain_config.return_value = {
        'DomainConfig': {
            'EBSOptions': {
                'Options': {'VolumeSize': 500, 'VolumeType': 'gp2'}
            },
            'ClusterConfig': {
                'Options': {'InstanceCount': 3, 'InstanceType': 'r6g.large.search'}
            }
        }
    }

    with patch('domains.es_client', mock_client):
        from domains import get_domain_configurations
        result = get_domain_configurations(['test-gp2-domain'])

    assert len(result) == 1
    config = result[0]
    assert config['volume_type'] == 'gp2'
    assert config['volume_size_gb'] == 500
    # GP2: 500 * 3 = 1500 IOPS
    assert config['allocated_iops'] == 1500
    # GP2: 500 GB > 334 GB, so 250 MiB/s
    assert config['allocated_throughput_mb'] == 250


def test_get_domain_configurations_gp2_minimum_iops():
    """Test GP2 minimum IOPS: 100 for small volumes."""
    mock_client = MagicMock()
    mock_client.describe_domain_config.return_value = {
        'DomainConfig': {
            'EBSOptions': {
                'Options': {'VolumeSize': 20, 'VolumeType': 'gp2'}
            },
            'ClusterConfig': {
                'Options': {'InstanceCount': 2, 'InstanceType': 'm6g.large.search'}
            }
        }
    }

    with patch('domains.es_client', mock_client):
        from domains import get_domain_configurations
        result = get_domain_configurations(['test-gp2-small'])

    config = result[0]
    # GP2: 20 * 3 = 60, but minimum is 100
    assert config['allocated_iops'] == 100
    # GP2: 20 GB <= 170 GB, so 128 MiB/s
    assert config['allocated_throughput_mb'] == 128


def test_get_domain_configurations_gp3_iops_allocation():
    """Test GP3 baseline 3000 IOPS, 125 MiB/s or provisioned values."""
    mock_client = MagicMock()
    mock_client.describe_domain_config.return_value = {
        'DomainConfig': {
            'EBSOptions': {
                'Options': {
                    'VolumeSize': 200,
                    'VolumeType': 'gp3',
                    'Iops': 5000,
                    'Throughput': 250
                }
            },
            'ClusterConfig': {
                'Options': {'InstanceCount': 3, 'InstanceType': 'r6g.large.search'}
            }
        }
    }

    with patch('domains.es_client', mock_client):
        from domains import get_domain_configurations
        result = get_domain_configurations(['test-gp3-domain'])

    config = result[0]
    assert config['volume_type'] == 'gp3'
    assert config['allocated_iops'] == 5000
    assert config['allocated_throughput_mb'] == 250


def test_get_domain_configurations_gp3_baseline():
    """Test GP3 baseline when no provisioned IOPS/throughput specified."""
    mock_client = MagicMock()
    mock_client.describe_domain_config.return_value = {
        'DomainConfig': {
            'EBSOptions': {
                'Options': {
                    'VolumeSize': 100,
                    'VolumeType': 'gp3'
                    # No Iops or Throughput specified
                }
            },
            'ClusterConfig': {
                'Options': {'InstanceCount': 2, 'InstanceType': 'm6g.large.search'}
            }
        }
    }

    with patch('domains.es_client', mock_client):
        from domains import get_domain_configurations
        result = get_domain_configurations(['test-gp3-baseline'])

    config = result[0]
    # GP3 baseline: 3000 IOPS, 125 MiB/s
    assert config['allocated_iops'] == 3000
    assert config['allocated_throughput_mb'] == 125


def test_get_domain_configurations_io1_iops_allocation():
    """Test IO1 provisioned IOPS, 50:1 ratio."""
    mock_client = MagicMock()
    mock_client.describe_domain_config.return_value = {
        'DomainConfig': {
            'EBSOptions': {
                'Options': {
                    'VolumeSize': 100,
                    'VolumeType': 'io1',
                    'Iops': 5000
                }
            },
            'ClusterConfig': {
                'Options': {'InstanceCount': 3, 'InstanceType': 'r6g.large.search'}
            }
        }
    }

    with patch('domains.es_client', mock_client):
        from domains import get_domain_configurations
        result = get_domain_configurations(['test-io1-domain'])

    config = result[0]
    assert config['volume_type'] == 'io1'
    # IO1: Max 50:1 ratio, so 100 * 50 = 5000 max
    assert config['allocated_iops'] == 5000
    # IO1: <= 32000 IOPS, throughput = (5000 / 2000) * 500 = 1250, capped at 500
    assert config['allocated_throughput_mb'] == 500


def test_get_domain_configurations_io2_iops_allocation():
    """Test IO2 provisioned IOPS, 1000:1 ratio."""
    mock_client = MagicMock()
    mock_client.describe_domain_config.return_value = {
        'DomainConfig': {
            'EBSOptions': {
                'Options': {
                    'VolumeSize': 300,
                    'VolumeType': 'io2',
                    'Iops': 100000
                }
            },
            'ClusterConfig': {
                'Options': {'InstanceCount': 3, 'InstanceType': 'r6g.large.search'}
            }
        }
    }

    with patch('domains.es_client', mock_client):
        from domains import get_domain_configurations
        result = get_domain_configurations(['test-io2-domain'])

    config = result[0]
    assert config['volume_type'] == 'io2'
    # IO2: 300 * 1000 = 300,000 max, so 100,000 is within limit
    assert config['allocated_iops'] == 100000
    # IO2: 100,000 * 0.256 = 25,600, capped at 4000
    assert config['allocated_throughput_mb'] == 4000
