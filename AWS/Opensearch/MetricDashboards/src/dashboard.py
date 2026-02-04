import json
from botocore.exceptions import ClientError
from config import DASHBOARD_NAME, WIDGET_HEIGHT, WIDGETS_PER_ROW, cloudwatch_client, logger
from widgets import create_storage_percentage_widget, create_metric_widget

def build_dashboard(domain_configs):
    widgets = []
    y_position = 0

    for idx, config in enumerate(domain_configs):
        domain_name = config['domain_name']
        total_storage_mb = config['total_storage_mb']

        x_position = (idx % WIDGETS_PER_ROW) * 6
        if idx > 0 and idx % WIDGETS_PER_ROW == 0:
            y_position += WIDGET_HEIGHT

        storage_widget = create_storage_percentage_widget(
            domain_name, total_storage_mb, x_position, y_position
        )
        widgets.append(storage_widget)

        y_position += WIDGET_HEIGHT

        cpu_widget = create_metric_widget(
            f"CPU Utilization - {domain_name}", "CPUUtilization",
            domain_name, 0, y_position, 6, "Average", 100
        )
        widgets.append(cpu_widget)

        jvm_widget = create_metric_widget(
            f"JVM Memory Pressure - {domain_name}", "JVMMemoryPressure",
            domain_name, 6, y_position, 6, "Maximum", 100
        )
        widgets.append(jvm_widget)

        y_position += WIDGET_HEIGHT

        search_widget = create_metric_widget(
            f"Search Latency - {domain_name}", "SearchLatency",
            domain_name, 0, y_position, 6, "Average"
        )
        widgets.append(search_widget)

        indexing_widget = create_metric_widget(
            f"Indexing Latency - {domain_name}", "IndexingLatency",
            domain_name, 6, y_position, 6, "Average"
        )
        widgets.append(indexing_widget)

        y_position += WIDGET_HEIGHT

        cluster_widget = create_metric_widget(
            f"Cluster Status - {domain_name}", "ClusterStatus.green",
            domain_name, 0, y_position, 12, "Minimum", 1
        )
        widgets.append(cluster_widget)

        y_position += WIDGET_HEIGHT + 1

    dashboard = {"widgets": widgets}
    return json.dumps(dashboard)

def create_empty_dashboard():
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
    try:
        response = cloudwatch_client.put_dashboard(
            DashboardName=DASHBOARD_NAME,
            DashboardBody=dashboard_body
        )
        logger.info(f"Dashboard '{DASHBOARD_NAME}' updated successfully. Response: {json.dumps(response)}")
    except ClientError as e:
        logger.error(f"Failed to update dashboard: {e}")
        raise
