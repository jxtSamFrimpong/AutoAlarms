import json
from unittest.mock import patch, MagicMock


def test_build_dashboard_widget_count(sample_domain_configs):
    with patch('dashboard.cloudwatch_client'):
        from dashboard import build_dashboard
        result = json.loads(build_dashboard(sample_domain_configs))

    # 6 widgets per domain (storage, cpu, jvm, search, indexing, cluster)
    assert len(result['widgets']) == 12


def test_build_dashboard_single_domain(sample_domain_config):
    with patch('dashboard.cloudwatch_client'):
        from dashboard import build_dashboard
        result = json.loads(build_dashboard([sample_domain_config]))

    assert len(result['widgets']) == 6
    assert result['widgets'][0]['properties']['title'] == 'Storage Used % - test-domain'


def test_create_empty_dashboard():
    from dashboard import create_empty_dashboard
    result = json.loads(create_empty_dashboard())

    assert len(result['widgets']) == 1
    assert result['widgets'][0]['type'] == 'text'
    assert 'No OpenSearch Domains Found' in result['widgets'][0]['properties']['markdown']


def test_update_dashboard_calls_put():
    mock_cw = MagicMock()
    mock_cw.put_dashboard.return_value = {}

    with patch('dashboard.cloudwatch_client', mock_cw):
        from dashboard import update_dashboard
        update_dashboard('{"widgets": []}')

    mock_cw.put_dashboard.assert_called_once()
    call_args = mock_cw.put_dashboard.call_args
    assert call_args.kwargs['DashboardBody'] == '{"widgets": []}'
