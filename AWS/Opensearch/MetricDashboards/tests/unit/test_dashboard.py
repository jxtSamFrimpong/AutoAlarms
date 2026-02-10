import json
from unittest.mock import patch, MagicMock


def test_build_dashboard_widget_count(sample_domain_configs):
    """Dashboard has exactly 8 percentage-based widgets."""
    with patch('dashboard.cloudwatch_client'):
        from dashboard import build_dashboard
        result = json.loads(build_dashboard(sample_domain_configs))

    assert len(result['widgets']) == 8


def test_build_dashboard_widget_titles(sample_domain_config):
    """Verify all 8 widget titles in order."""
    with patch('dashboard.cloudwatch_client'):
        from dashboard import build_dashboard
        result = json.loads(build_dashboard([sample_domain_config]))

    expected_titles = [
        'Total Free Storage %',
        'Minimum Free Storage % (per node)',
        'Thread Search Queue Usage %',
        'Thread Write Queue Usage %',
        'Total IOPS Used %',
        'Total Throughput Used %',
        'Total MicroBurst IOPS %',
        'Total MicroBurst Throughput %'
    ]

    for i, expected in enumerate(expected_titles):
        assert result['widgets'][i]['properties']['title'] == expected


def test_build_dashboard_storage_widgets_first(sample_domain_config):
    """Storage widgets are first two."""
    with patch('dashboard.cloudwatch_client'):
        from dashboard import build_dashboard
        result = json.loads(build_dashboard([sample_domain_config]))

    assert result['widgets'][0]['properties']['title'] == 'Total Free Storage %'
    assert result['widgets'][1]['properties']['title'] == 'Minimum Free Storage % (per node)'


def test_build_dashboard_storage_period(sample_domain_config):
    """Storage widgets use 1-minute period."""
    with patch('dashboard.cloudwatch_client'):
        from dashboard import build_dashboard
        result = json.loads(build_dashboard([sample_domain_config]))

    # First two storage widgets
    assert result['widgets'][0]['properties']['period'] == 60
    assert result['widgets'][1]['properties']['period'] == 60


def test_build_dashboard_iops_throughput_period(sample_domain_config):
    """IOPS and throughput widgets use 5-minute period."""
    with patch('dashboard.cloudwatch_client'):
        from dashboard import build_dashboard
        result = json.loads(build_dashboard([sample_domain_config]))

    # Widgets 4-7 (IOPS and Throughput)
    assert result['widgets'][4]['properties']['period'] == 300  # Total IOPS Used %
    assert result['widgets'][5]['properties']['period'] == 300  # Total Throughput Used %
    assert result['widgets'][6]['properties']['period'] == 300  # MicroBurst IOPS %
    assert result['widgets'][7]['properties']['period'] == 300  # MicroBurst Throughput %


def test_build_dashboard_single_column_layout(sample_domain_config):
    """All widgets in single column at x=0."""
    with patch('dashboard.cloudwatch_client'):
        from dashboard import build_dashboard
        result = json.loads(build_dashboard([sample_domain_config]))

    for widget in result['widgets']:
        assert widget['x'] == 0
        assert widget['width'] == 12  # Full width


def test_build_dashboard_vertical_stacking(sample_domain_config):
    """Widgets are stacked vertically with correct y positions."""
    with patch('dashboard.cloudwatch_client'):
        from dashboard import build_dashboard
        result = json.loads(build_dashboard([sample_domain_config]))

    for i, widget in enumerate(result['widgets']):
        expected_y = i * 6  # WIDGET_HEIGHT = 6
        assert widget['y'] == expected_y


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
