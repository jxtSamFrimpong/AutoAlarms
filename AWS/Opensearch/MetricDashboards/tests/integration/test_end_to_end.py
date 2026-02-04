import json
import pytest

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


def test_dashboard_contains_storage_widget(cw_client):
    """Verify the persisted dashboard has a storage percentage widget."""
    from handler import lambda_handler
    lambda_handler({}, None)

    response = cw_client.get_dashboard(DashboardName='IntegrationTest-Dashboard')
    dashboard = json.loads(response['DashboardBody'])

    titles = [w['properties'].get('title', '') for w in dashboard['widgets']]
    assert any('Storage Used %' in t for t in titles)


def test_dashboard_has_six_widgets(cw_client):
    """One domain should produce exactly 6 widgets."""
    from handler import lambda_handler
    lambda_handler({}, None)

    response = cw_client.get_dashboard(DashboardName='IntegrationTest-Dashboard')
    dashboard = json.loads(response['DashboardBody'])

    assert len(dashboard['widgets']) == 6


def test_storage_math_uses_correct_total(cw_client):
    """Verify metric math expression uses 10GB * 1 node * 1024 = 10240 MB."""
    from handler import lambda_handler
    lambda_handler({}, None)

    response = cw_client.get_dashboard(DashboardName='IntegrationTest-Dashboard')
    dashboard = json.loads(response['DashboardBody'])

    storage_widget = dashboard['widgets'][0]
    expression = storage_widget['properties']['metrics'][0][0]['expression']
    assert '10240' in expression
