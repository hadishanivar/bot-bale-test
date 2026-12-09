# -*- coding: utf-8 -*-

from odoo import models

from ..utils.text import format_chatter_message, html_to_text


class MailThread(models.AbstractModel):
    _inherit = 'mail.thread'

    def message_post(self, *, body='', subject=None, message_type='notification',
                     email_from=None, author_id=None, parent_id=False,
                     subtype_xmlid=None, subtype_id=False, partner_ids=None,
                     outgoing_email_to=False, incoming_email_to=False,
                     incoming_email_cc=False, attachments=None,
                     attachment_ids=None, body_is_html=False, **kwargs):
        message = super().message_post(
            body=body,
            subject=subject,
            message_type=message_type,
            email_from=email_from,
            author_id=author_id,
            parent_id=parent_id,
            subtype_xmlid=subtype_xmlid,
            subtype_id=subtype_id,
            partner_ids=partner_ids,
            outgoing_email_to=outgoing_email_to,
            incoming_email_to=incoming_email_to,
            incoming_email_cc=incoming_email_cc,
            attachments=attachments,
            attachment_ids=attachment_ids,
            body_is_html=body_is_html,
            **kwargs
        )

        if message_type not in ('comment', 'note'):
            return message

        company = self.env.company
        if 'company_id' in self._fields and self.company_id:
            company = self.company_id

        connector = self.env['bale.connector'].sudo()
        config = connector._get_config(company)
        if not config['enabled'] or not config['bot_token'] or not config['chat_id']:
            return message
        if message_type == 'note' and not config['send_notes']:
            return message

        odoo_bot = self.env.ref('base.partner_root', raise_if_not_found=False)
        if config['skip_odoo_bot'] and odoo_bot and message.author_id == odoo_bot:
            return message

        plain_body = html_to_text(message.body)
        if not plain_body:
            return message

        model_label = self._description or self._name
        record_label = self.display_name or '%s (%s)' % (model_label, self.id)
        author_name = (message.author_id.display_name or message.email_from or 'نامشخص')[:200]
        text = format_chatter_message(model_label, record_label, author_name, message.body)

        queue = self.env['bale.message'].sudo().create({
            'name': ('%s: %s' % (model_label, record_label))[:250],
            'message_id': message.id,
            'model_name': self._name,
            'record_id': self.id,
            'author_name': author_name[:200],
            'text': text,
            'company_id': company.id,
            'state': 'pending',
        })

        # Send only after the Odoo transaction commits.  If it rolls back, no
        # external message is sent and no phantom queue item remains.
        if hasattr(self.env.cr, 'postcommit'):
            self.env.cr.postcommit.add(queue._bale_deliver_after_commit)
        return message
