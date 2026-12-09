# -*- coding: utf-8 -*-

from odoo import api, models

from ..utils.bale_client import BaleClient


class BaleConnector(models.AbstractModel):
    _name = 'bale.connector'
    _description = 'Bale API connector'

    @api.model
    def _as_bool(self, value):
        if isinstance(value, bool):
            return value
        return str(value).strip().lower() in ('1', 'true', 'yes', 'on')

    @api.model
    def _get_config(self, company=None):
        # Settings are global for the database.  The optional company argument
        # is kept for queue records that may belong to different companies.
        parameter = self.env['ir.config_parameter'].sudo()
        return {
            'enabled': self._as_bool(parameter.get_param(
                'odoo_bale.enabled', default=False,
            )),
            'bot_token': parameter.get_param(
                'odoo_bale.bot_token', default='',
            ) or '',
            'chat_id': parameter.get_param(
                'odoo_bale.chat_id', default='',
            ) or '',
            'send_notes': self._as_bool(parameter.get_param(
                'odoo_bale.send_notes', default=False,
            )),
            'skip_odoo_bot': self._as_bool(parameter.get_param(
                'odoo_bale.skip_odoo_bot', default=True,
            )),
        }

    @api.model
    def _get_client(self, company=None):
        config = self._get_config(company)
        return BaleClient(config['bot_token']), config

    @api.model
    def _send_text(self, text, company=None):
        client, config = self._get_client(company)
        return client.send_message(config['chat_id'], text)

    @api.model
    def _get_recent_chats(self, limit=25):
        """Return recent Bale chats to help administrators find the group ID."""
        client, _config = self._get_client()
        updates = client.get_updates(limit=100)
        chats = {}
        for update in reversed(updates or []):
            if not isinstance(update, dict):
                continue
            message = update.get('message') or update.get('edited_message') or {}
            chat = message.get('chat') if isinstance(message, dict) else None
            if not isinstance(chat, dict) or not chat.get('id'):
                continue
            chat_id = str(chat['id'])
            chats.setdefault(chat_id, {
                'id': chat_id,
                'title': chat.get('title') or ' '.join(filter(None, [
                    chat.get('first_name'), chat.get('last_name'),
                ])) or chat.get('username') or chat_id,
                'type': chat.get('type') or '',
            })
            if len(chats) >= limit:
                break
        return list(chats.values())
