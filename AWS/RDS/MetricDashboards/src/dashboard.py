"""Build and upload CloudWatch dashboard for RDS metrics."""

import json
from config import cloudwatch_client, logger, DASHBOARD_NAME, GRID_WIDTH, MAX_INSTANCES_PER_WIDGET, WIDGET_HEIGHT
from instances import list_all_db_instances, get_instance_configurations
from metrics import RDS_METRICS
from widgets import (
    create_metric_widget,
    create_storage_percentage_widget,
    create_memory_percentage_widget,
    create_connection_percentage_widget,
    create_transaction_log_widget,
)

WIDGETS_PER_ROW = 4  # Max widgets per row (2-4 as requested)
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


def build_dashboard(instance_configs):
    """
    Build complete RDS dashboard with all metrics and widgets.

    Dashboard uses flexible grid layout (2-4 widgets per row).
    """
    if not instance_configs:
        return create_empty_dashboard()

    # Validate instance count against CloudWatch Metric Math expression limit
    instance_count = len(instance_configs)
    if instance_count > MAX_INSTANCES_PER_WIDGET:
        logger.error(
            f"Dashboard creation failed: {instance_count} instances exceeds limit of {MAX_INSTANCES_PER_WIDGET}. "
            f"CloudWatch Metric Math supports maximum {MAX_INSTANCES_PER_WIDGET} expressions per widget. "
            f"This will be addressed in a future update with multi-widget pagination."
        )
        raise ValueError(
            f"Too many RDS instances ({instance_count}). Maximum supported: {MAX_INSTANCES_PER_WIDGET}"
        )
    elif instance_count > MAX_INSTANCES_PER_WIDGET - 5:
        logger.warning(
            f"Dashboard approaching expression limit: {instance_count}/{MAX_INSTANCES_PER_WIDGET} instances. "
            f"Adding more instances may cause dashboard creation to fail."
        )

    widgets = []
    y_position = 0
    widget_index = 0

    # Row 1: Percentage-based metrics (4 widgets)
    storage_widget = create_storage_percentage_widget(instance_configs, 0, 0)
    storage_widget['width'] = WIDGET_WIDTH
    y_position = _add_widget_to_grid(widgets, storage_widget, widget_index, y_position)
    widget_index += 1

    memory_widget = create_memory_percentage_widget(instance_configs, 0, 0)
    memory_widget['width'] = WIDGET_WIDTH
    y_position = _add_widget_to_grid(widgets, memory_widget, widget_index, y_position)
    widget_index += 1

    connection_widget = create_connection_percentage_widget(instance_configs, 0, 0)
    connection_widget['width'] = WIDGET_WIDTH
    y_position = _add_widget_to_grid(widgets, connection_widget, widget_index, y_position)
    widget_index += 1

    transaction_widget = create_transaction_log_widget(instance_configs, 0, 0)
    if transaction_widget:
        transaction_widget['width'] = WIDGET_WIDTH
        y_position = _add_widget_to_grid(widgets, transaction_widget, widget_index, y_position)
        widget_index += 1

    # Rows 2+: Core metrics
    for metric in RDS_METRICS:
        metric_widget = create_metric_widget(metric, instance_configs, 0, 0)
        metric_widget['width'] = WIDGET_WIDTH
        y_position = _add_widget_to_grid(widgets, metric_widget, widget_index, y_position)
        widget_index += 1

    dashboard_body = {
        'widgets': widgets
    }

    return json.dumps(dashboard_body)


def create_empty_dashboard():
    """Create empty placeholder dashboard when no instances found."""
    dashboard_body = {
        'widgets': [
            {
                'type': 'text',
                'x': 0,
                'y': 0,
                'width': GRID_WIDTH,
                'height': 6,
                'properties': {
                    'markdown': '# No RDS instances found\n\nAdd RDS instances to this region to see metrics here.',
                }
            }
        ]
    }
    return json.dumps(dashboard_body)


def update_dashboard(dashboard_body):
    """
    Upload dashboard to CloudWatch.

    Args:
        dashboard_body: JSON string of dashboard structure
    """
    try:
        cloudwatch_client.put_dashboard(
            DashboardName=DASHBOARD_NAME,
            DashboardBody=dashboard_body,
        )
        logger.info(f"Dashboard '{DASHBOARD_NAME}' updated successfully")
    except Exception as e:
        logger.error(f"Failed to update dashboard: {str(e)}", exc_info=True)
        raise
