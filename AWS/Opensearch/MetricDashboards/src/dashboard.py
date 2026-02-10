"""Dashboard builder for OpenSearch metrics."""

import json
from botocore.exceptions import ClientError
from config import DASHBOARD_NAME, WIDGET_HEIGHT, GRID_WIDTH, cloudwatch_client, logger
from metrics import METRICS
from widgets import (
    create_metric_widget,
    create_total_free_storage_widget,
    create_min_free_storage_widget,
    create_percentage_widget,
    create_iops_usage_percentage_widget,
    create_throughput_usage_percentage_widget,
    create_microburst_iops_percentage_widget,
    create_microburst_throughput_percentage_widget
)

WIDGETS_PER_ROW = 2
WIDGET_WIDTH = GRID_WIDTH // WIDGETS_PER_ROW


def build_dashboard(domain_configs):
    """
    Build production dashboard with percentage-based widgets.

    Includes:
    1. Total Free Storage % (1-minute period)
    2. Min Free Storage % (1-minute period)
    3. Thread Search Queue Usage %
    4. Thread Write Queue Usage %
    5. Total IOPS Used %
    6. Total Throughput Used %
    7. Total MicroBurst IOPS %
    8. Total MicroBurst Throughput %
    """
    widgets = []
    y_position = 0

    # Storage widgets with 1-minute period
    total_free_widget = create_total_free_storage_widget(domain_configs, 0, y_position)
    total_free_widget['properties']['period'] = 60
    widgets.append(total_free_widget)
    y_position += WIDGET_HEIGHT

    min_free_widget = create_min_free_storage_widget(domain_configs, 0, y_position)
    min_free_widget['properties']['period'] = 60
    widgets.append(min_free_widget)
    y_position += WIDGET_HEIGHT

    # Thread Queue Usage % widgets
    search_queue_widget = create_percentage_widget(
        title="Thread Search Queue Usage %",
        numerator_metric="ThreadpoolSearchQueue",
        denominator_metric="ThreadpoolSearchThreads",
        domain_configs=domain_configs,
        period=60,
        x=0,
        y=y_position
    )
    widgets.append(search_queue_widget)
    y_position += WIDGET_HEIGHT

    write_queue_widget = create_percentage_widget(
        title="Thread Write Queue Usage %",
        numerator_metric="ThreadpoolWriteQueue",
        denominator_metric="ThreadpoolWriteThreads",
        domain_configs=domain_configs,
        period=60,
        x=0,
        y=y_position
    )
    widgets.append(write_queue_widget)
    y_position += WIDGET_HEIGHT

    # IOPS Usage % widget (5-min period)
    iops_widget = create_iops_usage_percentage_widget(
        domain_configs=domain_configs,
        period=300,
        x=0,
        y=y_position
    )
    widgets.append(iops_widget)
    y_position += WIDGET_HEIGHT

    # Throughput Usage % widget (5-min period)
    throughput_widget = create_throughput_usage_percentage_widget(
        domain_configs=domain_configs,
        period=300,
        x=0,
        y=y_position
    )
    widgets.append(throughput_widget)
    y_position += WIDGET_HEIGHT

    # MicroBurst IOPS % widget (5-min period, can exceed 100%)
    microburst_iops_widget = create_microburst_iops_percentage_widget(
        domain_configs=domain_configs,
        period=300,
        x=0,
        y=y_position
    )
    widgets.append(microburst_iops_widget)
    y_position += WIDGET_HEIGHT

    # MicroBurst Throughput % widget (5-min period, can exceed 100%)
    microburst_throughput_widget = create_microburst_throughput_percentage_widget(
        domain_configs=domain_configs,
        period=300,
        x=0,
        y=y_position
    )
    widgets.append(microburst_throughput_widget)
    y_position += WIDGET_HEIGHT

    return json.dumps({"widgets": widgets})


def create_empty_dashboard():
    """Create placeholder dashboard when no domains exist."""
    dashboard = {
        "widgets": [
            {
                "type": "text",
                "x": 0,
                "y": 0,
                "width": 12,
                "height": 3,
                "properties": {
                    "markdown": "# No OpenSearch Domains Found\n\n"
                                "This dashboard will automatically populate when OpenSearch domains are created."
                }
            }
        ]
    }
    return json.dumps(dashboard)


def update_dashboard(dashboard_body):
    """Push dashboard to CloudWatch."""
    try:
        response = cloudwatch_client.put_dashboard(
            DashboardName=DASHBOARD_NAME,
            DashboardBody=dashboard_body
        )
        logger.info(f"Dashboard '{DASHBOARD_NAME}' updated successfully.")
        return response
    except ClientError as e:
        logger.error(f"Failed to update dashboard: {e}")
        raise
