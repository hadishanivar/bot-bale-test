# -*- coding: utf-8 -*-

from odoo import fields, models
from odoo.exceptions import UserError

from ..utils.bale_client import BaleError


class ResConfigSettings(models.TransientModel):
    _inherit = 'res.config.settings'

    bale_enabled = fields.Boolean(
        string='فعال‌سازی ارسال به بله',
        config_parameter='odoo_bale.enabled',
        help='پیام‌های Chatter سندات به گروه بله ارسال می‌شوند.',
    )
    bale_bot_token = fields.Char(
        string='توکن ربات بله',
        password=True,
        config_parameter='odoo_bale.bot_token',
        help='توکن دریافتی از BotFather در بله. این مقدار فقط برای مدیر سیستم نمایش داده می‌شود.',
    )
    bale_chat_id = fields.Char(
        string='شناسه گروه / کانال بله',
        config_parameter='odoo_bale.chat_id',
        help='مثلاً 123456789 یا @channel_username. برای گروه «فرتاده» شناسه عددی گروه را وارد کنید.',
    )
    bale_send_notes = fields.Boolean(
        string='ارسال یادداشت‌های داخلی',
        config_parameter='odoo_bale.send_notes',
        help='یادداشت‌های داخلی Odoo و پیام‌های پیگیری تغییرات نیز ارسال شوند.',
    )
    bale_skip_odoo_bot = fields.Boolean(
        string='نادیده‌گرفتن پیام‌های ربات Odoo',
        config_parameter='odoo_bale.skip_odoo_bot',
        default=True,
        help='از ایجاد حلقه ارسال برای پیام‌های ساخته‌شده توسط OdooBot جلوگیری می‌کند.',
    )

    def set_values(self):
        # Password fields return False on read.  Do not erase a stored token
        # when the administrator saves the form without entering a new one.
        if not self.bale_bot_token:
            self.bale_bot_token = self.env['ir.config_parameter'].sudo().get_param(
                'odoo_bale.bot_token', default='',
            )
        return super().set_values()

    def get_values(self):
        values = super().get_values()
        # Never send a stored secret back to the browser.
        values['bale_bot_token'] = False
        return values

    def action_bale_test_connection(self):
        self.ensure_one()
        connector = self.env['bale.connector'].sudo()
        try:
            client, config = connector._get_client()
            bot = client.get_me() or {}
            client.send_message(
                config['chat_id'],
                '✅ اتصال Odoo به ربات بله با موفقیت برقرار شد.',
            )
        except BaleError as error:
            raise UserError(str(error)) from None
        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title': 'اتصال بله موفق',
                'message': 'ربات %s پیام آزمایشی را به گروه ارسال کرد.' % (
                    bot.get('first_name') or config['chat_id']
                ),
                'type': 'success',
                'sticky': False,
            },
        }

    def action_bale_get_chat_id(self):
        self.ensure_one()
        connector = self.env['bale.connector'].sudo()
        try:
            chats = connector._get_recent_chats()
        except BaleError as error:
            raise UserError(str(error)) from None
        if not chats:
            raise UserError(
                'هیچ گفتگویی پیدا نشد. ابتدا در گروه «فرتاده» یک پیام ارسال کنید '
                'و مطمئن شوید ربات عضو گروه است؛ سپس دوباره تلاش کنید.'
            )
        lines = [
            'برای گروه «فرتاده»، شناسه عددی را کپی و در فیلد شناسه گروه وارد کنید:',
            '',
        ]
        lines.extend(
            '%s — شناسه: %s' % (chat['title'], chat['id']) for chat in chats
        )
        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title': 'گفتگوهای اخیر بله',
                'message': '\n'.join(lines),
                'type': 'warning',
                'sticky': True,
            },
        }
