"""Generic metric widget builder."""

from config import REGION, WIDGET_HEIGHT, METRIC_PERIOD


def create_metric_widget(metric_config, instance_configs, x, y):
    """
    Create a widget showing one metric across all RDS instances.

    Args:
        metric_config: Dict with name, title, stat, y_max
        instance_configs: List of instance configs from instances.py
        x, y: Position on dashboard grid

    Returns:
        Widget JSON dict for CloudWatch dashboard
    """
    metrics_list = []

    for config in instance_configs:
        instance_id = config['instance_id']
        metrics_list.append([
            'AWS/RDS',
            metric_config['name'],
            'DBInstanceIdentifier',
            instance_id,
            {'stat': metric_config['stat'], 'region': REGION}
        ])

    widget = {
        'type': 'metric',
        'x': x,
        'y': y,
        'width': 0,  # Will be set by dashboard builder
        'height': WIDGET_HEIGHT,
        'properties': {
            'title': metric_config['title'],
            'region': REGION,
            'period': METRIC_PERIOD,
            'stat': metric_config['stat'],
            'view': 'timeSeries',
            'stacked': False,
            'legend': {'position': 'bottom'},
            'metrics': metrics_list,
        }
    }

    if metric_config.get('y_max') is not None:
        widget['properties']['yAxis'] = {
            'left': {'min': 0, 'max': metric_config['y_max']}
        }

    return widget
