"""Memory percentage widget."""

from config import REGION, WIDGET_HEIGHT, METRIC_PERIOD


def create_memory_percentage_widget(instance_configs, x, y):
    """
    Create "Freeable Memory %" widget showing (FreeableMemory / allocated_memory) * 100.

    Uses CloudWatch Metric Math to calculate percentage for each instance.
    """
    metrics_list = []
    expression_parts = []

    for idx, config in enumerate(instance_configs):
        instance_id = config['instance_id']
        memory_gb = config['memory_gb']
        memory_bytes = memory_gb * 1024 * 1024 * 1024
        metric_id = f'm{idx}'
        expr_id = f'e{idx}'

        # Raw FreeableMemory metric (hidden)
        metrics_list.append([
            'AWS/RDS',
            'FreeableMemory',
            'DBInstanceIdentifier',
            instance_id,
            {'id': metric_id, 'visible': False, 'stat': 'Average', 'region': REGION}
        ])

        # Expression: Convert bytes to percentage of total memory
        expression_parts.append({
            'expression': f'({metric_id} / {memory_bytes}) * 100',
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
            'title': 'Freeable Memory %',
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
                    {'value': 10, 'label': 'Low (10%)', 'fill': 'below', 'color': '#ff9900'},
                    {'value': 5, 'label': 'Very Low (5%)', 'fill': 'below', 'color': '#d62728'},
                ]
            }
        }
    }
