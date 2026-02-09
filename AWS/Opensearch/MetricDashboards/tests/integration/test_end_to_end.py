import json
import pytest
from metrics import METRICS

pytestmark = pytest.mark.integration


def test_handler_creates_dashboard(cw_client):
    """Full flow: mock domain exists -> handler runs -> dashboard written to LocalStack."""
    from handler import lambda_handler

    result = lambda_handler({}, None)

    assert result['statusCode'] == 200
    body = json.loads(result['body'])
    assert body['domain_count'] == 1
    assert body['message'] == 'Dashboard updated successfully'


def test_dashboard_readable_from_cloudwatch(cw_client):
    """Verify dashboard was actually persisted in LocalStack CloudWatch."""
    from handler import lambda_handler
    lambda_handler({}, None)

    response = cw_client.get_dashboard(DashboardName='IntegrationTest-Dashboard')
    assert 'DashboardBody' in response

    dashboard = json.loads(response['DashboardBody'])
    assert 'widgets' in dashboard


def test_dashboard_contains_storage_widgets(cw_client):
    """Verify the persisted dashboard has both free storage percentage widgets."""
    from handler import lambda_handler
    lambda_handler({}, None)

    response = cw_client.get_dashboard(DashboardName='IntegrationTest-Dashboard')
    dashboard = json.loads(response['DashboardBody'])

    titles = [w['properties'].get('title', '') for w in dashboard['widgets']]
    assert 'Total Free Storage %' in titles
    assert 'Minimum Free Storage % (per node)' in titles


def test_dashboard_has_correct_widget_count(cw_client):
    """One domain should produce 2 storage + all metric widgets."""
    from handler import lambda_handler
    lambda_handler({}, None)

    response = cw_client.get_dashboard(DashboardName='IntegrationTest-Dashboard')
    dashboard = json.loads(response['DashboardBody'])

    expected_count = 2 + len(METRICS)  # 2 storage + all metrics
    assert len(dashboard['widgets']) == expected_count


def test_total_free_storage_math(cw_client):
    """Verify metric math uses total: 10GB * 1 node * 1024 = 10240 MB."""
    from handler import lambda_handler
    lambda_handler({}, None)

    response = cw_client.get_dashboard(DashboardName='IntegrationTest-Dashboard')
    dashboard = json.loads(response['DashboardBody'])

    total_widget = dashboard['widgets'][0]
    expression = total_widget['properties']['metrics'][0][0]['expression']
    assert '10240' in expression


def test_min_free_storage_math(cw_client):
    """Verify metric math uses per-node: 10GB * 1024 = 10240 MB."""
    from handler import lambda_handler
    lambda_handler({}, None)

    response = cw_client.get_dashboard(DashboardName='IntegrationTest-Dashboard')
    dashboard = json.loads(response['DashboardBody'])

    min_widget = dashboard['widgets'][1]
    expression = min_widget['properties']['metrics'][0][0]['expression']
    assert '10240' in expression
