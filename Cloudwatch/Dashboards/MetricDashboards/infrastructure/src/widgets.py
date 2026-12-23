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


def create_percentage_widget(title, numerator_metric, denominator_metric, domain_configs, period=60, x=0, y=0):
    """
    Create a generic percentage widget: (numerator / denominator) * 100.

    Uses CloudWatch Metric Math to calculate percentage for each domain.
    Handles division by zero gracefully using IF() function.

    Args:
        title: Widget title
        numerator_metric: CloudWatch metric name for numerator
        denominator_metric: CloudWatch metric name for denominator
        domain_configs: List of domain configuration dicts with 'domain_name' key
        period: Metric period in seconds (default 60)
        x: Widget x position
        y: Widget y position

    Returns:
        Widget dictionary structure
    """
    if not domain_configs:
        # Return empty widget for empty domain list
        return {
            "type": "metric",
            "x": x,
            "y": y,
            "width": GRID_WIDTH,
            "height": WIDGET_HEIGHT,
            "properties": {
                "title": title,
                "region": REGION,
                "period": period,
                "stat": "Average",
                "view": "timeSeries",
                "stacked": False,
                "legend": {"position": "bottom"},
                "yAxis": {"left": {"min": 0, "max": 100}},
                "metrics": []
            }
        }

    metrics_list = []
    expression_parts = []

    for idx, config in enumerate(domain_configs):
        domain_name = config["domain_name"]
        numerator_id = f"n{idx}"
        denominator_id = f"d{idx}"
        expr_id = f"e{idx}"

        # Numerator metric (hidden)
        metrics_list.append([
            "AWS/ES",
            numerator_metric,
            "DomainName",
            domain_name,
            "ClientId",
            ACCOUNT_ID,
            {"id": numerator_id, "visible": False, "region": REGION, "stat": "Average"}
        ])

        # Denominator metric (hidden)
        metrics_list.append([
            "AWS/ES",
            denominator_metric,
            "DomainName",
            domain_name,
            "ClientId",
            ACCOUNT_ID,
            {"id": denominator_id, "visible": False, "region": REGION, "stat": "Average"}
        ])

        # Expression for percentage with zero-division handling
        # IF(denominator == 0, 0, (numerator / denominator) * 100)
        expression_parts.append({
            "expression": f"IF({denominator_id} == 0, 0, ({numerator_id} / {denominator_id}) * 100)",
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
            "title": title,
            "region": REGION,
            "period": period,
            "stat": "Average",
            "view": "timeSeries",
            "stacked": False,
            "legend": {"position": "bottom"},
            "yAxis": {"left": {"min": 0, "max": 100}},
            "metrics": final_metrics
        }
    }


def create_iops_usage_percentage_widget(domain_configs, period=60, x=0, y=0):
    """
    Create IOPS usage percentage widget.
    Percentage = ((ReadIOPS + WriteIOPS) / allocated_iops) * 100
    """
    if not domain_configs:
        return {
            "type": "metric",
            "x": x,
            "y": y,
            "width": GRID_WIDTH,
            "height": WIDGET_HEIGHT,
            "properties": {
                "title": "Total IOPS Used %",
                "region": REGION,
                "period": period,
                "metrics": []
            }
        }

    metrics_list = []
    expression_parts = []

    for idx, config in enumerate(domain_configs):
        domain_name = config["domain_name"]
        allocated_iops = config.get("allocated_iops", 1)  # Avoid division by zero
        read_id = f"r{idx}"
        write_id = f"w{idx}"
        expr_id = f"e{idx}"

        # Read IOPS (hidden)
        metrics_list.append([
            "AWS/ES",
            "ReadIOPS",
            "DomainName",
            domain_name,
            "ClientId",
            ACCOUNT_ID,
            {"id": read_id, "visible": False, "region": REGION, "stat": "Average"}
        ])

        # Write IOPS (hidden)
        metrics_list.append([
            "AWS/ES",
            "WriteIOPS",
            "DomainName",
            domain_name,
            "ClientId",
            ACCOUNT_ID,
            {"id": write_id, "visible": False, "region": REGION, "stat": "Average"}
        ])

        # Expression for percentage: ((read + write) / allocated) * 100
        expression_parts.append({
            "expression": f"(({read_id} + {write_id}) / {allocated_iops}) * 100",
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
            "title": "Total IOPS Used %",
            "region": REGION,
            "period": period,
            "stat": "Average",
            "view": "timeSeries",
            "stacked": False,
            "legend": {"position": "bottom"},
            "yAxis": {"left": {"min": 0, "max": 100}},
            "metrics": final_metrics
        }
    }


def create_throughput_usage_percentage_widget(domain_configs, period=60, x=0, y=0):
    """
    Create throughput usage percentage widget.
    Percentage = ((ReadThroughput + WriteThroughput) / allocated_throughput_mb) * 100
    Note: CloudWatch throughput metrics are in bytes/sec, allocated is in MiB/s
    """
    if not domain_configs:
        return {
            "type": "metric",
            "x": x,
            "y": y,
            "width": GRID_WIDTH,
            "height": WIDGET_HEIGHT,
            "properties": {
                "title": "Total Throughput Used %",
                "region": REGION,
                "period": period,
                "metrics": []
            }
        }

    metrics_list = []
    expression_parts = []

    for idx, config in enumerate(domain_configs):
        domain_name = config["domain_name"]
        allocated_throughput_mb = config.get("allocated_throughput_mb", 1)
        # Convert MiB/s to bytes/s for comparison: MiB/s * 1024 * 1024
        allocated_throughput_bytes = allocated_throughput_mb * 1024 * 1024

        read_id = f"r{idx}"
        write_id = f"w{idx}"
        expr_id = f"e{idx}"

        # Read Throughput in bytes/sec (hidden)
        metrics_list.append([
            "AWS/ES",
            "ReadThroughput",
            "DomainName",
            domain_name,
            "ClientId",
            ACCOUNT_ID,
            {"id": read_id, "visible": False, "region": REGION, "stat": "Average"}
        ])

        # Write Throughput in bytes/sec (hidden)
        metrics_list.append([
            "AWS/ES",
            "WriteThroughput",
            "DomainName",
            domain_name,
            "ClientId",
            ACCOUNT_ID,
            {"id": write_id, "visible": False, "region": REGION, "stat": "Average"}
        ])

        # Expression for percentage
        expression_parts.append({
            "expression": f"(({read_id} + {write_id}) / {allocated_throughput_bytes}) * 100",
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
            "title": "Total Throughput Used %",
            "region": REGION,
            "period": period,
            "stat": "Average",
            "view": "timeSeries",
            "stacked": False,
            "legend": {"position": "bottom"},
            "yAxis": {"left": {"min": 0, "max": 100}},
            "metrics": final_metrics
        }
    }


def create_microburst_iops_percentage_widget(domain_configs, period=300, x=0, y=0):
    """
    Create MicroBurst IOPS percentage widget.
    Percentage = ((ReadIOPSMicroBursting + WriteIOPSMicroBursting) / allocated_iops) * 100
    Note: Can exceed 100% during burst periods.
    """
    if not domain_configs:
        return {
            "type": "metric",
            "x": x,
            "y": y,
            "width": GRID_WIDTH,
            "height": WIDGET_HEIGHT,
            "properties": {
                "title": "Total MicroBurst IOPS %",
                "region": REGION,
                "period": period,
                "metrics": []
            }
        }

    metrics_list = []
    expression_parts = []

    for idx, config in enumerate(domain_configs):
        domain_name = config["domain_name"]
        allocated_iops = config.get("allocated_iops", 1)
        read_id = f"r{idx}"
        write_id = f"w{idx}"
        expr_id = f"e{idx}"

        # Read IOPS MicroBursting (hidden)
        metrics_list.append([
            "AWS/ES",
            "ReadIOPSMicroBursting",
            "DomainName",
            domain_name,
            "ClientId",
            ACCOUNT_ID,
            {"id": read_id, "visible": False, "region": REGION, "stat": "Average"}
        ])

        # Write IOPS MicroBursting (hidden)
        metrics_list.append([
            "AWS/ES",
            "WriteIOPSMicroBursting",
            "DomainName",
            domain_name,
            "ClientId",
            ACCOUNT_ID,
            {"id": write_id, "visible": False, "region": REGION, "stat": "Average"}
        ])

        # Expression for percentage
        expression_parts.append({
            "expression": f"(({read_id} + {write_id}) / {allocated_iops}) * 100",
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
            "title": "Total MicroBurst IOPS %",
            "region": REGION,
            "period": period,
            "stat": "Average",
            "view": "timeSeries",
            "stacked": False,
            "legend": {"position": "bottom"},
            "yAxis": {"left": {"min": 0}},
            "metrics": final_metrics
        }
    }


def create_microburst_throughput_percentage_widget(domain_configs, period=300, x=0, y=0):
    """
    Create MicroBurst Throughput percentage widget.
    Percentage = ((ReadThroughputMicroBursting + WriteThroughputMicroBursting) / allocated) * 100
    Note: Can exceed 100% during burst periods.
    """
    if not domain_configs:
        return {
            "type": "metric",
            "x": x,
            "y": y,
            "width": GRID_WIDTH,
            "height": WIDGET_HEIGHT,
            "properties": {
                "title": "Total MicroBurst Throughput %",
                "region": REGION,
                "period": period,
                "metrics": []
            }
        }

    metrics_list = []
    expression_parts = []

    for idx, config in enumerate(domain_configs):
        domain_name = config["domain_name"]
        allocated_throughput_mb = config.get("allocated_throughput_mb", 1)
        allocated_throughput_bytes = allocated_throughput_mb * 1024 * 1024

        read_id = f"r{idx}"
        write_id = f"w{idx}"
        expr_id = f"e{idx}"

        # Read Throughput MicroBursting (hidden)
        metrics_list.append([
            "AWS/ES",
            "ReadThroughputMicroBursting",
            "DomainName",
            domain_name,
            "ClientId",
            ACCOUNT_ID,
            {"id": read_id, "visible": False, "region": REGION, "stat": "Average"}
        ])

        # Write Throughput MicroBursting (hidden)
        metrics_list.append([
            "AWS/ES",
            "WriteThroughputMicroBursting",
            "DomainName",
            domain_name,
            "ClientId",
            ACCOUNT_ID,
            {"id": write_id, "visible": False, "region": REGION, "stat": "Average"}
        ])

        # Expression for percentage
        expression_parts.append({
            "expression": f"(({read_id} + {write_id}) / {allocated_throughput_bytes}) * 100",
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
            "title": "Total MicroBurst Throughput %",
            "region": REGION,
            "period": period,
            "stat": "Average",
            "view": "timeSeries",
            "stacked": False,
            "legend": {"position": "bottom"},
            "yAxis": {"left": {"min": 0}},
            "metrics": final_metrics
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
