import sys
import os
import pytest
from unittest.mock import MagicMock, patch

# Add src directory to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '../../src'))


@pytest.fixture(autouse=True)
def mock_config(monkeypatch):
    """Mock the config module to avoid needing real AWS credentials."""
    mock_rds_client = MagicMock()
    mock_cloudwatch_client = MagicMock()
    mock_logger = MagicMock()

    # Patch the config module imports before instances.py is imported
    import config
    monkeypatch.setattr(config, 'rds_client', mock_rds_client)
    monkeypatch.setattr(config, 'cloudwatch_client', mock_cloudwatch_client)
    monkeypatch.setattr(config, 'logger', mock_logger)

    yield {
        'rds_client': mock_rds_client,
        'cloudwatch_client': mock_cloudwatch_client,
        'logger': mock_logger,
    }
