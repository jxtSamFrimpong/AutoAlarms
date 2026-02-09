"""Dashboard builder for OpenSearch metrics."""

import json
from botocore.exceptions import ClientError
from config import DASHBOARD_NAME, WIDGET_HEIGHT, GRID_WIDTH, cloudwatch_client, logger
from metrics import METRICS
from widgets import create_metric_widget, create_total_free_storage_widget, create_min_free_storage_widget

WIDGETS_PER_ROW = 2
WIDGET_WIDTH = GRID_WIDTH // WIDGETS_PER_ROW


def build_dashboard(domain_configs):
    """Build dashboard with one widget per metric, all domains in each widget."""
    widgets = []
    domain_names = [cfg["domain_name"] for cfg in domain_configs]
    y_position = 0

    # Storage widgets first (full width each)
    total_free_widget = create_total_free_storage_widget(domain_configs, 0, y_position)
    widgets.append(total_free_widget)
    y_position += WIDGET_HEIGHT

    min_free_widget = create_min_free_storage_widget(domain_configs, 0, y_position)
    widgets.append(min_free_widget)
    y_position += WIDGET_HEIGHT

    # All other metrics (2 per row)
    for idx, metric_config in enumerate(METRICS):
        col = idx % WIDGETS_PER_ROW
        x_position = col * WIDGET_WIDTH

        if col == 0 and idx > 0:
            y_position += WIDGET_HEIGHT

        # Override width for 2-column layout
        widget = create_metric_widget(metric_config, domain_names, x_position, y_position)
        widget["width"] = WIDGET_WIDTH
        widgets.append(widget)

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
