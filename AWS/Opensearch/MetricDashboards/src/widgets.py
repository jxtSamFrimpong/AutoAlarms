from config import REGION, ACCOUNT_ID, GRID_WIDTH, WIDGET_HEIGHT

def create_storage_percentage_widget(domain_name, total_storage_mb, x, y):
    return {
        "type": "metric",
        "x": x,
        "y": y,
        "width": GRID_WIDTH,
        "height": WIDGET_HEIGHT,
        "properties": {
            "title": f"Storage Used % - {domain_name}",
            "region": REGION,
            "period": 300,
            "stat": "Average",
            "view": "timeSeries",
            "yAxis": {
                "left": {
                    "min": 0,
                    "max": 100
                }
            },
            "metrics": [
                [
                    {
                        "expression": f"100 - (m1 / {total_storage_mb} * 100)",
                        "label": "Storage Used %",
                        "id": "e1",
                        "color": "#1f77b4"
                    }
                ],
                [
                    "AWS/ES",
                    "FreeStorageSpace",
                    "DomainName",
                    domain_name,
                    "ClientId",
                    ACCOUNT_ID,
                    {
                        "id": "m1",
                        "visible": False,
                        "region": REGION
                    }
                ]
            ],
            "annotations": {
                "horizontal": [
                    {
                        "label": "75% Warning (25% free remaining)",
                        "value": 75,
                        "fill": "above",
                        "color": "#ff7f0e"
                    },
                    {
                        "label": "85% Critical (15% free remaining)",
                        "value": 85,
                        "fill": "above",
                        "color": "#d62728"
                    }
                ]
            }
        }
    }

def create_metric_widget(title, metric_name, domain_name, x, y, width, stat="Average", y_axis_max=None):
    widget = {
        "type": "metric",
        "x": x,
        "y": y,
        "width": width,
        "height": WIDGET_HEIGHT,
        "properties": {
            "title": title,
            "region": REGION,
            "period": 300,
            "stat": stat,
            "view": "timeSeries",
            "metrics": [
                [
                    "AWS/ES",
                    metric_name,
                    "DomainName",
                    domain_name,
                    "ClientId",
                    ACCOUNT_ID,
                    {
                        "region": REGION
                    }
                ]
            ]
        }
    }

    if y_axis_max is not None:
        widget["properties"]["yAxis"] = {
            "left": {
                "min": 0,
                "max": y_axis_max
            }
        }

    return widget
