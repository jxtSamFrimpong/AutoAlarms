import importlib
import os


def test_defaults(monkeypatch):
    monkeypatch.delenv('AWS_REGION', raising=False)
    monkeypatch.delenv('DASHBOARD_NAME', raising=False)
    monkeypatch.delenv('ACCOUNT_ID', raising=False)
    monkeypatch.delenv('LOG_LEVEL', raising=False)

    import config
    importlib.reload(config)

    assert config.REGION == 'eu-west-1'
    assert config.DASHBOARD_NAME == 'OpenSearch-AutoDashboard'
    assert config.ACCOUNT_ID == '482004427340'
    assert config.LOG_LEVEL == 'INFO'


def test_custom_env_vars(monkeypatch):
    monkeypatch.setenv('AWS_REGION', 'us-east-1')
    monkeypatch.setenv('DASHBOARD_NAME', 'CustomDash')
    monkeypatch.setenv('ACCOUNT_ID', '111111111111')
    monkeypatch.setenv('LOG_LEVEL', 'DEBUG')

    import config
    importlib.reload(config)

    assert config.REGION == 'us-east-1'
    assert config.DASHBOARD_NAME == 'CustomDash'
    assert config.ACCOUNT_ID == '111111111111'
    assert config.LOG_LEVEL == 'DEBUG'


def test_grid_constants():
    import config
    assert config.GRID_WIDTH == 12
    assert config.WIDGET_HEIGHT == 6
    assert config.WIDGETS_PER_ROW == 2
