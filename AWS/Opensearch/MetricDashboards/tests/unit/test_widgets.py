from widgets import (
    create_total_free_storage_widget,
    create_min_free_storage_widget,
    create_metric_widget,
    create_iops_usage_percentage_widget,
    create_throughput_usage_percentage_widget,
    create_microburst_iops_percentage_widget,
    create_microburst_throughput_percentage_widget
)
from config import GRID_WIDTH, WIDGET_HEIGHT


def test_total_free_storage_widget_structure(sample_domain_configs):
    widget = create_total_free_storage_widget(sample_domain_configs, 0, 0)

    assert widget['type'] == 'metric'
    assert widget['x'] == 0
    assert widget['y'] == 0
    assert widget['width'] == GRID_WIDTH  # Full width by default (24 units)
    assert widget['height'] == WIDGET_HEIGHT
    assert widget['properties']['title'] == 'Total Free Storage %'


def test_total_free_storage_uses_sum_stat(sample_domain_config):
    widget = create_total_free_storage_widget([sample_domain_config], 0, 0)

    # Find the raw metric (not expression)
    raw_metrics = [m for m in widget['properties']['metrics'] if isinstance(m, list) and len(m) > 1]
    assert raw_metrics[0][6]['stat'] == 'Sum'


def test_total_free_storage_expression(sample_domain_config):
    widget = create_total_free_storage_widget([sample_domain_config], 0, 0)
    expression = widget['properties']['metrics'][0][0]['expression']

    # Uses total_storage_mb = 100 * 3 * 1024 = 307200
    assert '307200' in expression
    assert expression == '(m0 / 307200) * 100'


def test_min_free_storage_widget_structure(sample_domain_configs):
    widget = create_min_free_storage_widget(sample_domain_configs, 0, 0)

    assert widget['properties']['title'] == 'Minimum Free Storage % (per node)'


def test_min_free_storage_uses_minimum_stat(sample_domain_config):
    widget = create_min_free_storage_widget([sample_domain_config], 0, 0)

    raw_metrics = [m for m in widget['properties']['metrics'] if isinstance(m, list) and len(m) > 1]
    assert raw_metrics[0][6]['stat'] == 'Minimum'


def test_min_free_storage_uses_per_node_capacity(sample_domain_config):
    widget = create_min_free_storage_widget([sample_domain_config], 0, 0)
    expression = widget['properties']['metrics'][0][0]['expression']

    # Uses per-node storage: 100GB * 1024 = 102400 MB (not total)
    assert '102400' in expression
    assert expression == '(m0 / 102400) * 100'


def test_storage_widget_thresholds(sample_domain_config):
    widget = create_total_free_storage_widget([sample_domain_config], 0, 0)
    annotations = widget['properties']['annotations']['horizontal']

    values = {a['value'] for a in annotations}
    assert 25 in values  # Warning at 25% free
    assert 15 in values  # Critical at 15% free

    # Verify fill direction is "below" (alert when dropping below threshold)
    for annotation in annotations:
        assert annotation['fill'] == 'below'


def test_storage_widget_y_axis(sample_domain_config):
    widget = create_total_free_storage_widget([sample_domain_config], 0, 0)
    y_axis = widget['properties']['yAxis']['left']

    assert y_axis['min'] == 0
    assert y_axis['max'] == 100


def test_metric_widget_basic():
    metric_config = {"name": "CPUUtilization", "title": "CPU Utilization", "stat": "Maximum"}
    domain_names = ["domain-1", "domain-2"]
    widget = create_metric_widget(metric_config, domain_names, 0, 0)

    assert widget['type'] == 'metric'
    assert widget['properties']['title'] == 'CPU Utilization'
    assert widget['properties']['stat'] == 'Maximum'
    assert len(widget['properties']['metrics']) == 2


def test_metric_widget_with_y_axis():
    metric_config = {"name": "CPUUtilization", "title": "CPU", "stat": "Max", "y_max": 100}
    widget = create_metric_widget(metric_config, ["domain-1"], 0, 0)

    assert widget['properties']['yAxis']['left']['max'] == 100
    assert widget['properties']['yAxis']['left']['min'] == 0


def test_metric_widget_no_y_axis():
    metric_config = {"name": "SearchRate", "title": "Search Rate", "stat": "Average"}
    widget = create_metric_widget(metric_config, ["domain-1"], 0, 0)

    assert 'yAxis' not in widget['properties']


# === IOPS Usage Percentage Widget Tests ===

def test_iops_usage_widget_structure(sample_domain_configs):
    widget = create_iops_usage_percentage_widget(sample_domain_configs, period=300)

    assert widget['type'] == 'metric'
    assert widget['properties']['title'] == 'Total IOPS Used %'
    assert widget['properties']['period'] == 300


def test_iops_usage_widget_y_axis(sample_domain_config):
    widget = create_iops_usage_percentage_widget([sample_domain_config], period=300)

    assert widget['properties']['yAxis']['left']['min'] == 0
    assert widget['properties']['yAxis']['left']['max'] == 100


def test_iops_usage_widget_uses_read_write_iops(sample_domain_config):
    widget = create_iops_usage_percentage_widget([sample_domain_config], period=300)

    metrics = widget['properties']['metrics']
    raw_metrics = [m for m in metrics if isinstance(m, list) and len(m) > 1]

    # Should have ReadIOPS and WriteIOPS metrics
    metric_names = [m[1] for m in raw_metrics]
    assert 'ReadIOPS' in metric_names
    assert 'WriteIOPS' in metric_names


def test_iops_usage_widget_expression(sample_domain_config):
    widget = create_iops_usage_percentage_widget([sample_domain_config], period=300)

    metrics = widget['properties']['metrics']
    expression_metrics = [m for m in metrics if isinstance(m, list) and len(m) == 1 and 'expression' in m[0]]

    assert len(expression_metrics) == 1
    expression = expression_metrics[0][0]['expression']

    # Should use allocated_iops (3000) in the calculation
    assert '3000' in expression
    # Formula: ((read + write) / allocated_iops) * 100
    assert '100' in expression


def test_iops_usage_widget_empty_domains():
    widget = create_iops_usage_percentage_widget([], period=300)

    assert widget['type'] == 'metric'
    assert widget['properties']['title'] == 'Total IOPS Used %'
    assert len(widget['properties']['metrics']) == 0


# === Throughput Usage Percentage Widget Tests ===

def test_throughput_usage_widget_structure(sample_domain_configs):
    widget = create_throughput_usage_percentage_widget(sample_domain_configs, period=300)

    assert widget['type'] == 'metric'
    assert widget['properties']['title'] == 'Total Throughput Used %'
    assert widget['properties']['period'] == 300


def test_throughput_usage_widget_y_axis(sample_domain_config):
    widget = create_throughput_usage_percentage_widget([sample_domain_config], period=300)

    assert widget['properties']['yAxis']['left']['min'] == 0
    assert widget['properties']['yAxis']['left']['max'] == 100


def test_throughput_usage_widget_uses_read_write_throughput(sample_domain_config):
    widget = create_throughput_usage_percentage_widget([sample_domain_config], period=300)

    metrics = widget['properties']['metrics']
    raw_metrics = [m for m in metrics if isinstance(m, list) and len(m) > 1]

    # Should have ReadThroughput and WriteThroughput metrics
    metric_names = [m[1] for m in raw_metrics]
    assert 'ReadThroughput' in metric_names
    assert 'WriteThroughput' in metric_names


def test_throughput_usage_widget_converts_mb_to_bytes(sample_domain_config):
    """Throughput metrics are in bytes/sec, allocated is in MiB/s."""
    widget = create_throughput_usage_percentage_widget([sample_domain_config], period=300)

    metrics = widget['properties']['metrics']
    expression_metrics = [m for m in metrics if isinstance(m, list) and len(m) == 1 and 'expression' in m[0]]

    expression = expression_metrics[0][0]['expression']

    # allocated_throughput_mb = 125, converted to bytes = 125 * 1024 * 1024 = 131072000
    assert '131072000' in expression


def test_throughput_usage_widget_empty_domains():
    widget = create_throughput_usage_percentage_widget([], period=300)

    assert widget['type'] == 'metric'
    assert widget['properties']['title'] == 'Total Throughput Used %'
    assert len(widget['properties']['metrics']) == 0


# === MicroBurst IOPS Percentage Widget Tests ===

def test_microburst_iops_widget_structure(sample_domain_configs):
    widget = create_microburst_iops_percentage_widget(sample_domain_configs, period=300)

    assert widget['type'] == 'metric'
    assert widget['properties']['title'] == 'Total MicroBurst IOPS %'
    assert widget['properties']['period'] == 300


def test_microburst_iops_widget_no_max_y_axis(sample_domain_config):
    """MicroBurst can exceed 100%, so no max y-axis."""
    widget = create_microburst_iops_percentage_widget([sample_domain_config], period=300)

    y_axis = widget['properties']['yAxis']['left']
    assert y_axis['min'] == 0
    assert 'max' not in y_axis  # No max - can exceed 100%


def test_microburst_iops_widget_uses_microburst_metrics(sample_domain_config):
    widget = create_microburst_iops_percentage_widget([sample_domain_config], period=300)

    metrics = widget['properties']['metrics']
    raw_metrics = [m for m in metrics if isinstance(m, list) and len(m) > 1]

    metric_names = [m[1] for m in raw_metrics]
    assert 'ReadIOPSMicroBursting' in metric_names
    assert 'WriteIOPSMicroBursting' in metric_names


def test_microburst_iops_widget_empty_domains():
    widget = create_microburst_iops_percentage_widget([], period=300)

    assert widget['type'] == 'metric'
    assert widget['properties']['title'] == 'Total MicroBurst IOPS %'
    assert len(widget['properties']['metrics']) == 0


# === MicroBurst Throughput Percentage Widget Tests ===

def test_microburst_throughput_widget_structure(sample_domain_configs):
    widget = create_microburst_throughput_percentage_widget(sample_domain_configs, period=300)

    assert widget['type'] == 'metric'
    assert widget['properties']['title'] == 'Total MicroBurst Throughput %'
    assert widget['properties']['period'] == 300


def test_microburst_throughput_widget_no_max_y_axis(sample_domain_config):
    """MicroBurst can exceed 100%, so no max y-axis."""
    widget = create_microburst_throughput_percentage_widget([sample_domain_config], period=300)

    y_axis = widget['properties']['yAxis']['left']
    assert y_axis['min'] == 0
    assert 'max' not in y_axis  # No max - can exceed 100%


def test_microburst_throughput_widget_uses_microburst_metrics(sample_domain_config):
    widget = create_microburst_throughput_percentage_widget([sample_domain_config], period=300)

    metrics = widget['properties']['metrics']
    raw_metrics = [m for m in metrics if isinstance(m, list) and len(m) > 1]

    metric_names = [m[1] for m in raw_metrics]
    assert 'ReadThroughputMicroBursting' in metric_names
    assert 'WriteThroughputMicroBursting' in metric_names


def test_microburst_throughput_widget_empty_domains():
    widget = create_microburst_throughput_percentage_widget([], period=300)

    assert widget['type'] == 'metric'
    assert widget['properties']['title'] == 'Total MicroBurst Throughput %'
    assert len(widget['properties']['metrics']) == 0
