# -*- coding: utf-8 -*-

import importlib.util
import json
from pathlib import Path
import unittest
from unittest.mock import MagicMock, patch
from urllib.error import HTTPError, URLError


MODULE_PATH = Path(__file__).resolve().parents[1] / 'odoo_bale' / 'utils' / 'bale_client.py'
SPEC = importlib.util.spec_from_file_location('bale_client_under_test', MODULE_PATH)
bale_client = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(bale_client)


class FakeResponse:
    def __init__(self, payload, status=200):
        self.payload = payload
        self.status = status

    def read(self):
        return json.dumps(self.payload, ensure_ascii=False).encode('utf-8')

    def getcode(self):
        return self.status

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        return False


class TestBaleClient(unittest.TestCase):
    def test_send_message_uses_official_endpoint_and_json(self):
        response = FakeResponse({'ok': True, 'result': {'message_id': 42}})
        with patch.object(bale_client, 'urlopen', return_value=response) as mocked:
            result = bale_client.BaleClient('123:abc').send_message('-100123', 'سلام گروه')

        self.assertEqual(result, {'message_id': 42})
        request = mocked.call_args.args[0]
        self.assertEqual(request.full_url, 'https://tapi.bale.ai/bot123:abc/sendMessage')
        self.assertEqual(request.get_method(), 'POST')
        self.assertEqual(json.loads(request.data.decode('utf-8')), {
            'chat_id': '-100123',
            'text': 'سلام گروه',
        })

    def test_invalid_token_error_is_permanent_and_redacted(self):
        body = json.dumps({
            'ok': False,
            'error_code': 401,
            'description': 'Unauthorized token 123:abc',
        }).encode('utf-8')
        error = HTTPError('https://secret.example', 401, 'Unauthorized', {}, None)
        error.read = lambda: body
        error.close = lambda: None
        with patch.object(bale_client, 'urlopen', side_effect=error):
            with self.assertRaises(bale_client.BaleError) as caught:
                bale_client.BaleClient('123:abc').get_me()

        self.assertFalse(caught.exception.retryable)
        self.assertNotIn('123:abc', str(caught.exception))
        self.assertIn('***', str(caught.exception))

    def test_rate_limit_is_retryable(self):
        body = json.dumps({'ok': False, 'description': 'Too Many Requests'}).encode('utf-8')
        error = HTTPError('https://secret.example', 429, 'Too Many Requests', {}, None)
        error.read = lambda: body
        error.close = lambda: None
        with patch.object(bale_client, 'urlopen', side_effect=error):
            with self.assertRaises(bale_client.BaleError) as caught:
                bale_client.BaleClient('123:abc').get_me()
        self.assertTrue(caught.exception.retryable)

    def test_transport_error_does_not_leak_token_url(self):
        with patch.object(
            bale_client, 'urlopen',
            side_effect=URLError('failed https://tapi.bale.ai/bot123:abc/sendMessage'),
        ), self.assertLogs(bale_client._logger, level='WARNING'):
            with self.assertRaises(bale_client.BaleError) as caught:
                bale_client.BaleClient('123:abc').get_me()
        self.assertNotIn('123:abc', str(caught.exception))

    def test_empty_token_is_rejected_before_request(self):
        with patch.object(bale_client, 'urlopen') as mocked:
            with self.assertRaises(bale_client.BaleError):
                bale_client.BaleClient('')
        mocked.assert_not_called()

    def test_malformed_response_is_handled(self):
        response = MagicMock()
        response.read.return_value = b'not-json'
        response.getcode.return_value = 200
        response.__enter__.return_value = response
        with patch.object(bale_client, 'urlopen', return_value=response):
            with self.assertRaises(bale_client.BaleError):
                bale_client.BaleClient('123:abc').get_me()


if __name__ == '__main__':
    unittest.main()
