"""Storage percentage widget."""

from config import REGION, WIDGET_HEIGHT, METRIC_PERIOD


def create_storage_percentage_widget(instance_configs, x, y):
    """
    Create "Free Storage %" widget showing (FreeStorageSpace / total_storage) * 100.

    Uses CloudWatch Metric Math to calculate percentage for each instance.
    """
    metrics_list = []
    expression_parts = []

    for idx, config in enumerate(instance_configs):
        instance_id = config['instance_id']
        total_storage_mb = config['total_storage_mb']
        metric_id = f'm{idx}'
        expr_id = f'e{idx}'

        # Raw FreeStorageSpace metric (hidden)
        metrics_list.append([
            'AWS/RDS',
            'FreeStorageSpace',
            'DBInstanceIdentifier',
            instance_id,
            {'id': metric_id, 'visible': False, 'stat': 'Average', 'region': REGION}
        ])

        # Expression: Convert bytes to percentage of total storage
        expression_parts.append({
            'expression': f'({metric_id} / ({total_storage_mb} * 1024 * 1024)) * 100',
            'label': instance_id,
            'id': expr_id,
        })

    # Combine expressions + hidden raw metrics
    final_metrics = [[exp] for exp in expression_parts] + metrics_list

    return {
        'type': 'metric',
        'x': x,
        'y': y,
        'width': 0,  # Will be set by dashboard builder
        'height': WIDGET_HEIGHT,
        'properties': {
            'title': 'Free Storage Space %',
            'region': REGION,
            'period': METRIC_PERIOD,
            'stat': 'Average',
            'view': 'timeSeries',
            'stacked': False,
            'legend': {'position': 'bottom'},
            'metrics': final_metrics,
            'yAxis': {'left': {'min': 0, 'max': 100}},
            'annotations': {
                'horizontal': [
                    {'value': 30, 'label': 'Low (30%)', 'fill': 'below', 'color': '#ff9900'},
                    {'value': 20, 'label': 'Very Low (20%)', 'fill': 'below', 'color': '#ff6600'},
                    {'value': 10, 'label': 'Critical (10%)', 'fill': 'below', 'color': '#d62728'},
                ]
            }
        }
    }
