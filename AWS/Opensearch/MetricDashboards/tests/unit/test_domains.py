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
            'ElasticsearchClusterConfig': {'Options': {'InstanceCount': 0}}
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
