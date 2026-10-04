"""Database connections percentage widget."""

from config import REGION, WIDGET_HEIGHT, METRIC_PERIOD


def create_connection_percentage_widget(instance_configs, x, y):
    """
    Create "Database Connections %" widget showing (DatabaseConnections / max_connections) * 100.

    Uses CloudWatch Metric Math. Max connections is calculated per instance and embedded in expression.
    """
    metrics_list = []
    expression_parts = []

    for idx, config in enumerate(instance_configs):
        instance_id = config['instance_id']
        max_connections = config['max_connections']
        metric_id = f'm{idx}'
        expr_id = f'e{idx}'

        # Raw DatabaseConnections metric (hidden)
        metrics_list.append([
            'AWS/RDS',
            'DatabaseConnections',
            'DBInstanceIdentifier',
            instance_id,
            {'id': metric_id, 'visible': False, 'stat': 'Average', 'region': REGION}
        ])

        # Expression: Convert to percentage of max connections
        expression_parts.append({
            'expression': f'({metric_id} / {max_connections}) * 100',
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
            'title': 'Database Connection Usage %',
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
                    {'value': 75, 'label': 'Warning (75%)', 'fill': 'above', 'color': '#ff9900'},
                    {'value': 85, 'label': 'Critical (85%)', 'fill': 'above', 'color': '#d62728'},
                ]
            }
        }
    }
