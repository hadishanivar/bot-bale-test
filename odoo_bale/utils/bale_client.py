# -*- coding: utf-8 -*-

"""Minimal Bale Bot API client.

This module deliberately has no Odoo imports so it can be tested without a
running Odoo server.  API errors never include the bot token.
"""

import json
import logging
from urllib.error import HTTPError, URLError
from urllib.parse import quote
from urllib.request import Request, urlopen

_logger = logging.getLogger(__name__)


class BaleError(Exception):
    """A safe-to-display Bale API error."""

    def __init__(self, message, retryable=True):
        super().__init__(message)
        self.retryable = retryable


class BaleClient:
    BASE_URL = 'https://tapi.bale.ai'
    DEFAULT_TIMEOUT = 15

    def __init__(self, token, timeout=DEFAULT_TIMEOUT, base_url=None):
        self.token = (token or '').strip()
        if not self.token:
            raise BaleError('توکن ربات بله وارد نشده است.', retryable=False)
        self.timeout = timeout
        self.base_url = (base_url or self.BASE_URL).rstrip('/')

    def _safe_detail(self, value):
        """Redact the token from third-party error text."""
        text = str(value or '')
        for secret in (quote(self.token, safe=':'), quote(self.token, safe=''), self.token):
            text = text.replace(secret, '***')
        return text.replace('\n', ' ').strip()[:500]

    def _request(self, method, payload=None):
        encoded_token = quote(self.token, safe=':')
        url = '%s/bot%s/%s' % (self.base_url, encoded_token, method)
        data = json.dumps(payload or {}, ensure_ascii=False).encode('utf-8')
        request = Request(
            url,
            data=data,
            headers={
                'Content-Type': 'application/json; charset=utf-8',
                'Accept': 'application/json',
                'User-Agent': 'Odoo-Bale-Bridge/1.0',
            },
            method='POST',
        )

        try:
            with urlopen(request, timeout=self.timeout) as response:
                response_body = response.read()
                status = response.getcode()
        except HTTPError as exc:
            status = exc.code
            try:
                response_body = exc.read()
            finally:
                exc.close()
        except (URLError, TimeoutError, OSError):
            _logger.warning('Bale API transport error for method %s', method)
            raise BaleError('ارتباط با سرور بله برقرار نشد.', retryable=True) from None

        try:
            result = json.loads(response_body.decode('utf-8'))
        except (UnicodeDecodeError, ValueError):
            raise BaleError(
                'پاسخ نامعتبر از سرور بله دریافت شد (کد %s).' % status,
                retryable=status >= 500 or status == 429,
            ) from None

        if not isinstance(result, dict):
            raise BaleError('ساختار پاسخ سرور بله معتبر نیست.', retryable=True)

        if result.get('ok') is True and 200 <= status < 300:
            return result.get('result')

        detail = self._safe_detail(result.get('description'))
        message = 'خطای بله (کد %s)%s' % (
            status,
            ': %s' % detail if detail else '',
        )
        # Invalid credentials/requests should not be retried forever.  Rate
        # limits, server errors and transport failures are retried by the queue.
        retryable = status == 429 or status >= 500
        raise BaleError(message, retryable=retryable)

    def get_me(self):
        return self._request('getMe')

    def get_updates(self, offset=None, limit=100, timeout=0):
        payload = {'limit': limit, 'timeout': timeout}
        if offset is not None:
            payload['offset'] = offset
        return self._request('getUpdates', payload) or []

    def send_message(self, chat_id, text):
        if not chat_id:
            raise BaleError('شناسه گروه بله وارد نشده است.', retryable=False)
        if not text or not text.strip():
            raise BaleError('متن پیام بله خالی است.', retryable=False)
        return self._request('sendMessage', {
            'chat_id': chat_id,
            'text': text,
        })
