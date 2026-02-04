import sys
import os
import pytest
import boto3
import requests
from unittest.mock import MagicMock

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..', 'src'))

LOCALSTACK_URL = os.environ.get('LOCALSTACK_URL', 'http://localhost:4566')
REGION = 'eu-west-1'


def localstack_available():
    try:
        r = requests.get(f'{LOCALSTACK_URL}/_localstack/health', timeout=2)
        return r.status_code == 200
    except Exception:
        return False


pytestmark = pytest.mark.skipif(
    not localstack_available(),
    reason='LocalStack not running'
)


def make_localstack_client(service):
    return boto3.client(
        service, region_name=REGION, endpoint_url=LOCALSTACK_URL,
        aws_access_key_id='test', aws_secret_access_key='test',
    )


def make_mock_es_client(domain_configs):
    """Mock ES client since Community LocalStack lacks describe_domain_config."""
    mock = MagicMock()
    mock.list_domain_names.return_value = {
        'DomainNames': [{'DomainName': d['name']} for d in domain_configs]
    }

    def describe_config(DomainName):
        for d in domain_configs:
            if d['name'] == DomainName:
                return {
                    'DomainConfig': {
                        'EBSOptions': {'Options': {'VolumeSize': d['volume_gb']}},
                        'ElasticsearchClusterConfig': {
                            'Options': {
                                'InstanceCount': d['instance_count'],
                                'InstanceType': 't3.small.elasticsearch',
                            }
                        }
                    }
                }

    mock.describe_domain_config.side_effect = describe_config
    return mock


@pytest.fixture
def cw_client():
    return make_localstack_client('cloudwatch')


@pytest.fixture(autouse=True)
def patch_clients(monkeypatch):
    """Moto for ES, LocalStack for CloudWatch."""
    import config, domains, dashboard

    test_domains = [
        {'name': 'integration-test-domain', 'volume_gb': 10, 'instance_count': 1},
    ]
    mock_es = make_mock_es_client(test_domains)
    ls_cw = make_localstack_client('cloudwatch')

    monkeypatch.setattr(config, 'es_client', mock_es)
    monkeypatch.setattr(config, 'cloudwatch_client', ls_cw)
    monkeypatch.setattr(config, 'DASHBOARD_NAME', 'IntegrationTest-Dashboard')
    monkeypatch.setattr(config, 'ACCOUNT_ID', '000000000000')

    monkeypatch.setattr(domains, 'es_client', mock_es)
    monkeypatch.setattr(dashboard, 'cloudwatch_client', ls_cw)
    monkeypatch.setattr(dashboard, 'DASHBOARD_NAME', 'IntegrationTest-Dashboard')
