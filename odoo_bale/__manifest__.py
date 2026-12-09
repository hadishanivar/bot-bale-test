# -*- coding: utf-8 -*-

{
    'name': 'Bale Chatter Bridge',
    'summary': 'ارسال پیام‌های Chatter اودوو به گروه بله',
    'description': """
ارسال پیام‌های نوشته‌شده روی سندات اودوو به یک گروه یا کانال بله.
پیام‌ها ابتدا در صف داخلی ذخیره می‌شوند و در صورت خطای شبکه،
به‌صورت خودکار تلاش مجدد انجام می‌شود.
    """,
    'version': '19.0.1.0.0',
    'category': 'Discuss',
    'author': 'FarTadeh',
    'website': 'https://www.odoo.com',
    'license': 'LGPL-3',
    'depends': ['base', 'mail', 'web'],
    'data': [
        'security/ir.model.access.csv',
        'data/ir_cron.xml',
        'views/res_config_settings_views.xml',
        'views/bale_message_views.xml',
        'views/bale_menus.xml',
    ],
    'installable': True,
    'application': False,
    'auto_install': False,
}
