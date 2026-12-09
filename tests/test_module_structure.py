# -*- coding: utf-8 -*-

import ast
from pathlib import Path
import unittest
from xml.etree import ElementTree


ROOT = Path(__file__).resolve().parents[1]
MODULE = ROOT / 'odoo_bale'


class TestModuleStructure(unittest.TestCase):
    def test_manifest_data_files_exist_and_xml_is_valid(self):
        manifest = ast.literal_eval((MODULE / '__manifest__.py').read_text(encoding='utf-8'))
        self.assertIn('mail', manifest['depends'])
        self.assertTrue(manifest['version'].startswith('19.0.'))
        for relative_path in manifest['data']:
            path = MODULE / relative_path
            self.assertTrue(path.is_file(), relative_path)
            if path.suffix == '.xml':
                ElementTree.parse(path)

    def test_settings_fields_have_explicit_config_parameters(self):
        tree = ast.parse((MODULE / 'models' / 'res_config_settings.py').read_text(encoding='utf-8'))
        parameters = {
            node.value
            for node in ast.walk(tree)
            if isinstance(node, ast.Constant)
            and isinstance(node.value, str)
            and node.value.startswith('odoo_bale.')
        }
        self.assertEqual(parameters, {
            'odoo_bale.enabled',
            'odoo_bale.bot_token',
            'odoo_bale.chat_id',
            'odoo_bale.send_notes',
            'odoo_bale.skip_odoo_bot',
        })

    def test_odoo19_view_and_message_post_compatibility(self):
        settings_view = (MODULE / 'views' / 'res_config_settings_views.xml').read_text(encoding='utf-8')
        message_view = (MODULE / 'views' / 'bale_message_views.xml').read_text(encoding='utf-8')
        mail_thread = (MODULE / 'models' / 'mail_thread.py').read_text(encoding='utf-8')

        self.assertIn('<xpath expr="//form" position="inside">', settings_view)
        self.assertIn('<app string="بله" name="bale_settings">', settings_view)
        self.assertIn('<list string="صف پیام‌های بله">', message_view)
        self.assertIn('<field name="view_mode">list,form</field>', message_view)
        self.assertIn('<group>', message_view)
        self.assertNotIn('<group expand="0" string="گروه‌بندی">', message_view)
        self.assertNotIn('api.returns', mail_thread)
        self.assertIn('outgoing_email_to=False', mail_thread)
        self.assertIn('incoming_email_to=False', mail_thread)
        self.assertIn('incoming_email_cc=False', mail_thread)


if __name__ == '__main__':
    unittest.main()
