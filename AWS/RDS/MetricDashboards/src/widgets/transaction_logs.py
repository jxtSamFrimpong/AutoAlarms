"""Engine-aware transaction log and write activity widget."""

from config import REGION, WIDGET_HEIGHT, METRIC_PERIOD


def create_transaction_log_widget(instance_configs, x, y):
    """
    Create engine-aware transaction log widget.

    - MySQL/MariaDB: Uses BinLogDiskUsage metric
    - PostgreSQL: Uses WriteIOPS as proxy
    - SQL Server: Uses TransactionLogDiskUsage metric
    - Oracle: Uses WriteIOPS as proxy
    """
    metrics_list = []
    expression_parts = []

    for idx, config in enumerate(instance_configs):
        instance_id = config['instance_id']
        engine = config['engine'].lower()
        metric_id = f'm{idx}'
        expr_id = f'e{idx}'

        # Select metric based on engine
        if 'mysql' in engine or 'mariadb' in engine:
            # MySQL/MariaDB: BinLogDiskUsage
            # Assume max log disk of 100 GB
            metric_name = 'BinLogDiskUsage'
            denominator = 100 * 1024 * 1024 * 1024  # 100 GB in bytes
        elif 'sqlserver' in engine:
            # SQL Server: TransactionLogDiskUsage
            # Assume max log disk of 50 GB
            metric_name = 'TransactionLogDiskUsage'
            denominator = 50 * 1024 * 1024 * 1024  # 50 GB in bytes
        elif 'postgres' in engine or 'oracle' in engine:
            # PostgreSQL/Oracle: Use WriteIOPS as proxy
            # Estimate: 1000 IOPS ≈ 100% utilization
            metric_name = 'WriteIOPS'
            denominator = 1000
        else:
            # Unknown engine, skip
            continue

        # Raw metric (hidden)
        metrics_list.append([
            'AWS/RDS',
            metric_name,
            'DBInstanceIdentifier',
            instance_id,
            {'id': metric_id, 'visible': False, 'stat': 'Average', 'region': REGION}
        ])

        # Expression: Convert to percentage
        expression_parts.append({
            'expression': f'({metric_id} / {denominator}) * 100',
            'label': f'{instance_id} ({engine})',
            'id': expr_id,
        })

    if not expression_parts:
        # No valid instances, return empty widget
        return None

    # Combine expressions + hidden raw metrics
    final_metrics = [[exp] for exp in expression_parts] + metrics_list

    return {
        'type': 'metric',
        'x': x,
        'y': y,
        'width': 0,  # Will be set by dashboard builder
        'height': WIDGET_HEIGHT,
        'properties': {
            'title': 'Transaction Log / Write Activity %',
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
                    {'value': 90, 'label': 'Critical (90%)', 'fill': 'above', 'color': '#d62728'},
                ]
            }
        }
    }
