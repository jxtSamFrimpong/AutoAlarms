import json
from unittest.mock import patch


def test_handler_happy_path(sample_domain_configs):
    with patch('handler.list_all_domains', return_value=['a', 'b']), \
         patch('handler.get_domain_configurations', return_value=sample_domain_configs), \
         patch('handler.build_dashboard', return_value='{"widgets":[]}'), \
         patch('handler.update_dashboard') as mock_update:

        from handler import lambda_handler
        result = lambda_handler({}, None)

    assert result['statusCode'] == 200
    body = json.loads(result['body'])
    assert body['domain_count'] == 2
    mock_update.assert_called_once_with('{"widgets":[]}')


def test_handler_no_domains():
    with patch('handler.list_all_domains', return_value=[]), \
         patch('handler.create_empty_dashboard', return_value='{"widgets":[]}'), \
         patch('handler.update_dashboard') as mock_update:

        from handler import lambda_handler
        result = lambda_handler({}, None)

    assert result['statusCode'] == 200
    body = json.loads(result['body'])
    assert body['domain_count'] == 0
    mock_update.assert_called_once()


def test_handler_error_returns_500():
    with patch('handler.list_all_domains', side_effect=Exception('boom')):
        from handler import lambda_handler
        result = lambda_handler({}, None)

    assert result['statusCode'] == 500
    body = json.loads(result['body'])
    assert 'boom' in body['error']
