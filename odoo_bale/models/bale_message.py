# -*- coding: utf-8 -*-

from datetime import timedelta
import logging

from odoo import api, fields, models

from ..utils.bale_client import BaleError
from ..utils.text import chunk_text

_logger = logging.getLogger(__name__)


class BaleMessage(models.Model):
    _name = 'bale.message'
    _description = 'صف پیام‌های بله'
    _order = 'create_date desc, id desc'

    name = fields.Char(string='عنوان', required=True)
    message_id = fields.Many2one(
        comodel_name='mail.message',
        string='پیام اودوو',
        required=True,
        ondelete='cascade',
    )
    model_name = fields.Char(string='مدل سند')
    record_id = fields.Integer(string='شناسه سند')
    author_name = fields.Char(string='نویسنده')
    text = fields.Text(string='متن ارسالی', required=True)
    company_id = fields.Many2one(
        comodel_name='res.company',
        string='شرکت',
        required=True,
        default=lambda self: self.env.company.id,
    )
    state = fields.Selection(
        selection=[
            ('pending', 'در انتظار ارسال'),
            ('sent', 'ارسال شده'),
            ('failed', 'خطای نهایی'),
        ],
        string='وضعیت',
        required=True,
        default='pending',
        index=True,
    )
    attempts = fields.Integer(string='تعداد تلاش', default=0, readonly=True)
    chunks_sent = fields.Integer(string='تعداد بخش ارسال‌شده', default=0, readonly=True)
    next_attempt = fields.Datetime(
        string='زمان تلاش بعدی',
        default=fields.Datetime.now,
        index=True,
    )
    last_error = fields.Text(string='آخرین خطا', readonly=True)
    sent_at = fields.Datetime(string='زمان ارسال', readonly=True)
    bale_message_id = fields.Char(string='شناسه پیام بله', readonly=True)

    _sql_constraints = [
        ('message_unique', 'UNIQUE(message_id)', 'هر پیام اودوو فقط یک بار در صف بله ثبت می‌شود.'),
    ]

    @api.model
    def _cron_send_pending(self, limit=50):
        """Process a bounded batch so one broken message cannot stall the cron."""
        now = fields.Datetime.now()
        records = self.search([
            ('state', '=', 'pending'),
            ('next_attempt', '<=', now),
        ], limit=limit, order='next_attempt, id')
        for record in records:
            try:
                record._bale_deliver()
            except Exception:
                _logger.exception('Unexpected error while delivering Bale queue item %s', record.id)

    def _mark_failed(self, error, retryable):
        delay_minutes = (1, 5, 15, 60, 180)
        values = {
            'attempts': self.attempts + 1,
            'last_error': str(error)[:2000],
        }
        if retryable and self.attempts + 1 < 5:
            delay = delay_minutes[min(self.attempts, len(delay_minutes) - 1)]
            values.update({
                'state': 'pending',
                'next_attempt': fields.Datetime.now() + timedelta(minutes=delay),
            })
        else:
            values['state'] = 'failed'
        self.write(values)

    def _bale_deliver(self):
        """Deliver unsent chunks; safe to call repeatedly from cron or post-commit."""
        self.ensure_one()
        if self.state != 'pending':
            return False

        connector = self.env['bale.connector'].sudo()
        config = connector._get_config(self.company_id)
        if not config['enabled']:
            # Keep the item until Bale is enabled again.
            return False
        if not config['bot_token'] or not config['chat_id']:
            self._mark_failed('توکن یا شناسه گروه بله تنظیم نشده است.', retryable=False)
            return False

        chunks = chunk_text(self.text)
        try:
            client, _config = connector._get_client(self.company_id)
            for index in range(self.chunks_sent, len(chunks)):
                result = client.send_message(config['chat_id'], chunks[index]) or {}
                message_id = result.get('message_id') if isinstance(result, dict) else result
                self.write({
                    'chunks_sent': index + 1,
                    'bale_message_id': str(message_id or ''),
                })
        except BaleError as error:
            self._mark_failed(error, error.retryable)
            return False
        except Exception as error:
            # Do not store or log raw exception text here: urllib exceptions
            # may contain the token-bearing request URL.
            _logger.error(
                'Unexpected Bale delivery error for queue item %s (%s)',
                self.id, type(error).__name__,
            )
            self._mark_failed('خطای غیرمنتظره در ارسال به بله. لاگ سرور را بررسی کنید.', retryable=True)
            return False

        self.write({
            'state': 'sent',
            'sent_at': fields.Datetime.now(),
            'last_error': False,
            'next_attempt': False,
        })
        return True

    def _bale_deliver_after_commit(self):
        """Deliver in a separate transaction and persist queue state safely."""
        self.ensure_one()
        try:
            with self.env.registry.cursor() as cr:
                queue = self.with_env(self.env(cr=cr))
                queue._bale_deliver()
        except Exception as error:
            # A failure here must not turn a successfully saved Odoo message
            # into an HTTP error for the user.  The cron can retry later.
            _logger.error(
                'Post-commit Bale delivery failed for queue item %s (%s)',
                self.id, type(error).__name__,
            )
            return False
        return True

    def action_retry(self):
        self.ensure_one()
        if self.state == 'sent':
            return
        self.write({
            'state': 'pending',
            'attempts': 0,
            'next_attempt': fields.Datetime.now(),
            'last_error': False,
        })
        if hasattr(self.env.cr, 'postcommit'):
            self.env.cr.postcommit.add(self._bale_deliver_after_commit)
        else:
            self._bale_deliver()
