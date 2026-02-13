import json
from unittest.mock import patch, MagicMock
from metrics import METRICS


def test_build_dashboard_widget_count(sample_domain_configs):
    """Dashboard has storage + METRICS + new percentage widgets."""
    with patch('dashboard.cloudwatch_client'):
        from dashboard import build_dashboard
        result = json.loads(build_dashboard(sample_domain_configs))

    # 2 storage + 32 METRICS + 6 new percentage widgets = 40
    expected_count = 2 + len(METRICS) + 6
    assert len(result['widgets']) == expected_count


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


def test_build_dashboard_metrics_after_storage(sample_domain_config):
    """Original 32 METRICS widgets follow storage widgets."""
    with patch('dashboard.cloudwatch_client'):
        from dashboard import build_dashboard
        result = json.loads(build_dashboard([sample_domain_config]))

    # Widgets 2-33 are the original METRICS
    for i, metric_config in enumerate(METRICS):
        widget = result['widgets'][2 + i]
        assert widget['properties']['title'] == metric_config['title']


def test_build_dashboard_new_percentage_widgets_at_end(sample_domain_config):
    """New 8 percentage widgets are at the end."""
    with patch('dashboard.cloudwatch_client'):
        from dashboard import build_dashboard
        result = json.loads(build_dashboard([sample_domain_config]))

    # Last 8 widgets are the new percentage widgets
    new_widget_start = 2 + len(METRICS)
    expected_titles = [
        'Thread Search Queue Usage %',
        'Thread Write Queue Usage %',
        'Total IOPS Used %',
        'Total Throughput Used %',
        'Total MicroBurst IOPS %',
        'Total MicroBurst Throughput %'
    ]

    for i, expected in enumerate(expected_titles):
        widget = result['widgets'][new_widget_start + i]
        assert widget['properties']['title'] == expected


def test_build_dashboard_four_column_grid(sample_domain_config):
    """All widgets in 4-column grid layout using 24-unit CloudWatch grid."""
    with patch('dashboard.cloudwatch_client'):
        from dashboard import build_dashboard
        result = json.loads(build_dashboard([sample_domain_config]))

    for i, widget in enumerate(result['widgets']):
        # Check x position cycles: 0, 6, 12, 18, 0, 6, 12, 18, ...
        # CloudWatch uses 24-unit grid, so 4 widgets = 6 units each
        expected_x = (i % 4) * 6
        assert widget['x'] == expected_x, f"Widget {i} x={widget['x']}, expected {expected_x}"
        assert widget['width'] == 6, f"Widget {i} width={widget['width']}, expected 6"


def test_build_dashboard_vertical_stacking(sample_domain_config):
    """Widgets are stacked vertically in groups of 4."""
    with patch('dashboard.cloudwatch_client'):
        from dashboard import build_dashboard
        result = json.loads(build_dashboard([sample_domain_config]))

    for i, widget in enumerate(result['widgets']):
        expected_y = (i // 4) * 6  # WIDGET_HEIGHT = 6, 4 per row
        assert widget['y'] == expected_y, f"Widget {i} y={widget['y']}, expected {expected_y}"


def test_build_dashboard_multiple_domains(sample_domain_configs):
    """Each widget shows all domains."""
    with patch('dashboard.cloudwatch_client'):
        from dashboard import build_dashboard
        result = json.loads(build_dashboard(sample_domain_configs))

    # Check original METRICS widgets have both domains
    for i in range(2, 2 + len(METRICS)):
        widget = result['widgets'][i]
        # Each domain appears in metrics list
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
