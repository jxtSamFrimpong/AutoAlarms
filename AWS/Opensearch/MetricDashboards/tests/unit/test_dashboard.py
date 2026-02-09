import json
from unittest.mock import patch, MagicMock
from metrics import METRICS


def test_build_dashboard_widget_count(sample_domain_configs):
    with patch('dashboard.cloudwatch_client'):
        from dashboard import build_dashboard
        result = json.loads(build_dashboard(sample_domain_configs))

    # 2 storage widgets + all metric widgets
    expected_count = 2 + len(METRICS)
    assert len(result['widgets']) == expected_count


def test_build_dashboard_storage_widgets_first(sample_domain_config):
    with patch('dashboard.cloudwatch_client'):
        from dashboard import build_dashboard
        result = json.loads(build_dashboard([sample_domain_config]))

    # First two widgets are storage
    assert result['widgets'][0]['properties']['title'] == 'Total Free Storage %'
    assert result['widgets'][1]['properties']['title'] == 'Minimum Free Storage % (per node)'


def test_build_dashboard_multiple_domains(sample_domain_configs):
    with patch('dashboard.cloudwatch_client'):
        from dashboard import build_dashboard
        result = json.loads(build_dashboard(sample_domain_configs))

    # Each metric widget should have 2 domains
    for widget in result['widgets'][2:]:
        assert len(widget['properties']['metrics']) == 2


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


def test_widget_layout_two_per_row(sample_domain_config):
    with patch('dashboard.cloudwatch_client'):
        from dashboard import build_dashboard
        result = json.loads(build_dashboard([sample_domain_config]))

    # Skip 2 storage widgets (full width)
    metric_widgets = result['widgets'][2:]

    # Check first two metric widgets are side by side
    assert metric_widgets[0]['x'] == 0
    assert metric_widgets[1]['x'] == 6
    assert metric_widgets[0]['y'] == metric_widgets[1]['y']
