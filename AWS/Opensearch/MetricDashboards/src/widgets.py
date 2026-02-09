"""Widget builders for CloudWatch dashboard."""

from config import REGION, ACCOUNT_ID, WIDGET_HEIGHT, GRID_WIDTH


def create_metric_widget(metric_config, domain_names, x, y):
    """Create a widget showing one metric across all domains."""
    metrics_list = []

    for domain_name in domain_names:
        metrics_list.append([
            "AWS/ES",
            metric_config["name"],
            "DomainName",
            domain_name,
            "ClientId",
            ACCOUNT_ID,
            {"region": REGION}
        ])

    widget = {
        "type": "metric",
        "x": x,
        "y": y,
        "width": GRID_WIDTH,
        "height": WIDGET_HEIGHT,
        "properties": {
            "title": metric_config["title"],
            "region": REGION,
            "period": 300,
            "stat": metric_config["stat"],
            "view": "timeSeries",
            "stacked": False,
            "legend": {"position": "bottom"},
            "metrics": metrics_list
        }
    }

    if "y_max" in metric_config:
        widget["properties"]["yAxis"] = {
            "left": {"min": 0, "max": metric_config["y_max"]}
        }

    return widget


def create_total_free_storage_widget(domain_configs, x, y):
    """Total Free Storage % = Sum(FreeStorageSpace) / total_capacity * 100."""
    metrics_list = []
    expression_parts = []

    for idx, config in enumerate(domain_configs):
        domain_name = config["domain_name"]
        total_storage_mb = config["total_storage_mb"]
        metric_id = f"m{idx}"
        expr_id = f"e{idx}"

        # Raw metric with Sum stat (hidden)
        metrics_list.append([
            "AWS/ES",
            "FreeStorageSpace",
            "DomainName",
            domain_name,
            "ClientId",
            ACCOUNT_ID,
            {"id": metric_id, "visible": False, "region": REGION, "stat": "Sum"}
        ])

        # Expression for free percentage
        expression_parts.append({
            "expression": f"({metric_id} / {total_storage_mb}) * 100",
            "label": domain_name,
            "id": expr_id
        })

    final_metrics = [[exp] for exp in expression_parts] + metrics_list

    return {
        "type": "metric",
        "x": x,
        "y": y,
        "width": GRID_WIDTH,
        "height": WIDGET_HEIGHT,
        "properties": {
            "title": "Total Free Storage %",
            "region": REGION,
            "period": 300,
            "stat": "Average",
            "view": "timeSeries",
            "stacked": False,
            "legend": {"position": "bottom"},
            "yAxis": {"left": {"min": 0, "max": 100}},
            "metrics": final_metrics,
            "annotations": {
                "horizontal": [
                    {
                        "label": "25% Warning",
                        "value": 25,
                        "fill": "below",
                        "color": "#ff7f0e"
                    },
                    {
                        "label": "15% Critical",
                        "value": 15,
                        "fill": "below",
                        "color": "#d62728"
                    }
                ]
            }
        }
    }


def create_min_free_storage_widget(domain_configs, x, y):
    """Minimum Free Storage % = Min(FreeStorageSpace) / per_node_capacity * 100."""
    metrics_list = []
    expression_parts = []

    for idx, config in enumerate(domain_configs):
        domain_name = config["domain_name"]
        # Per-node storage, not total
        storage_per_node_mb = config["volume_size_gb"] * 1024
        metric_id = f"m{idx}"
        expr_id = f"e{idx}"

        # Raw metric with Minimum stat (hidden)
        metrics_list.append([
            "AWS/ES",
            "FreeStorageSpace",
            "DomainName",
            domain_name,
            "ClientId",
            ACCOUNT_ID,
            {"id": metric_id, "visible": False, "region": REGION, "stat": "Minimum"}
        ])

        # Expression for free percentage (per node)
        expression_parts.append({
            "expression": f"({metric_id} / {storage_per_node_mb}) * 100",
            "label": domain_name,
            "id": expr_id
        })

    final_metrics = [[exp] for exp in expression_parts] + metrics_list

    return {
        "type": "metric",
        "x": x,
        "y": y,
        "width": GRID_WIDTH,
        "height": WIDGET_HEIGHT,
        "properties": {
            "title": "Minimum Free Storage % (per node)",
            "region": REGION,
            "period": 300,
            "stat": "Average",
            "view": "timeSeries",
            "stacked": False,
            "legend": {"position": "bottom"},
            "yAxis": {"left": {"min": 0, "max": 100}},
            "metrics": final_metrics,
            "annotations": {
                "horizontal": [
                    {
                        "label": "25% Warning",
                        "value": 25,
                        "fill": "below",
                        "color": "#ff7f0e"
                    },
                    {
                        "label": "15% Critical",
                        "value": 15,
                        "fill": "below",
                        "color": "#d62728"
                    }
                ]
            }
        }
    }
