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

WIDGETS_PER_ROW = 4
WIDGET_WIDTH = GRID_WIDTH // WIDGETS_PER_ROW


def _add_widget_to_grid(widgets, widget, widget_index, y_position):
    """Add widget to grid layout, return updated y_position."""
    col = widget_index % WIDGETS_PER_ROW
    x_position = col * WIDGET_WIDTH
    widget["x"] = x_position
    widget["y"] = y_position
    widget["width"] = WIDGET_WIDTH
    widgets.append(widget)

    # Move to next row after last column
    if col == WIDGETS_PER_ROW - 1:
        return y_position + WIDGET_HEIGHT
    return y_position


def build_dashboard(domain_configs):
    """
    Build dashboard with all metrics in 4-column grid layout.

    Layout (Option B):
    1. Original metrics first:
       - Total Free Storage %, Min Free Storage % (1-min period)
       - All 32 METRICS from metrics.py
    2. New percentage widgets at bottom:
       - Thread Search/Write Queue Usage %
       - Total IOPS/Throughput Used %
       - MicroBurst IOPS/Throughput %
    """
    widgets = []
    domain_names = [cfg["domain_name"] for cfg in domain_configs]
    y_position = 0
    widget_index = 0

    # === SECTION 1: Original Storage Widgets (4-column grid) ===
    total_free_widget = create_total_free_storage_widget(domain_configs, 0, 0)
    total_free_widget['properties']['period'] = 60
    y_position = _add_widget_to_grid(widgets, total_free_widget, widget_index, y_position)
    widget_index += 1

    min_free_widget = create_min_free_storage_widget(domain_configs, 0, 0)
    min_free_widget['properties']['period'] = 60
    y_position = _add_widget_to_grid(widgets, min_free_widget, widget_index, y_position)
    widget_index += 1

    # === SECTION 2: Original 32 METRICS (4-column grid) ===
    for metric_config in METRICS:
        widget = create_metric_widget(metric_config, domain_names, 0, 0)
        y_position = _add_widget_to_grid(widgets, widget, widget_index, y_position)
        widget_index += 1

    # === SECTION 3: New Percentage Widgets (4-column grid) ===
    # Thread Queue Usage % widgets (1-min period)
    search_queue_widget = create_percentage_widget(
        title="Thread Search Queue Usage %",
        numerator_metric="ThreadpoolSearchQueue",
        denominator_metric="ThreadpoolSearchThreads",
        domain_configs=domain_configs,
        period=60,
        x=0, y=0
    )
    y_position = _add_widget_to_grid(widgets, search_queue_widget, widget_index, y_position)
    widget_index += 1

    write_queue_widget = create_percentage_widget(
        title="Thread Write Queue Usage %",
        numerator_metric="ThreadpoolWriteQueue",
        denominator_metric="ThreadpoolWriteThreads",
        domain_configs=domain_configs,
        period=60,
        x=0, y=0
    )
    y_position = _add_widget_to_grid(widgets, write_queue_widget, widget_index, y_position)
    widget_index += 1

    # IOPS/Throughput Usage % widgets (5-min period)
    iops_widget = create_iops_usage_percentage_widget(
        domain_configs=domain_configs,
        period=300,
        x=0, y=0
    )
    y_position = _add_widget_to_grid(widgets, iops_widget, widget_index, y_position)
    widget_index += 1

    throughput_widget = create_throughput_usage_percentage_widget(
        domain_configs=domain_configs,
        period=300,
        x=0, y=0
    )
    y_position = _add_widget_to_grid(widgets, throughput_widget, widget_index, y_position)
    widget_index += 1

    # MicroBurst % widgets (5-min period, can exceed 100%)
    microburst_iops_widget = create_microburst_iops_percentage_widget(
        domain_configs=domain_configs,
        period=300,
        x=0, y=0
    )
    y_position = _add_widget_to_grid(widgets, microburst_iops_widget, widget_index, y_position)
    widget_index += 1

    microburst_throughput_widget = create_microburst_throughput_percentage_widget(
        domain_configs=domain_configs,
        period=300,
        x=0, y=0
    )
    y_position = _add_widget_to_grid(widgets, microburst_throughput_widget, widget_index, y_position)
    widget_index += 1

    return json.dumps({"widgets": widgets})


def create_empty_dashboard():
    """Create placeholder dashboard when no domains exist."""
    dashboard = {
        "widgets": [
            {
                "type": "text",
                "x": 0,
                "y": 0,
                "width": GRID_WIDTH,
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
