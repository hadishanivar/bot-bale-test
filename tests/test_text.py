# -*- coding: utf-8 -*-

import importlib.util
from pathlib import Path
import unittest


MODULE_PATH = Path(__file__).resolve().parents[1] / 'odoo_bale' / 'utils' / 'text.py'
SPEC = importlib.util.spec_from_file_location('bale_text_under_test', MODULE_PATH)
text_utils = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(text_utils)


class TestTextHelpers(unittest.TestCase):
    def test_html_to_text_preserves_paragraphs_and_entities(self):
        value = '<p>سلام &amp; خوش آمدید</p><p>خط دوم<br>ادامه</p>'
        self.assertEqual(text_utils.html_to_text(value), 'سلام & خوش آمدید\nخط دوم\nادامه')

    def test_html_to_text_handles_empty_and_plain_values(self):
        self.assertEqual(text_utils.html_to_text(''), '')
        self.assertEqual(text_utils.html_to_text('متن ساده'), 'متن ساده')

    def test_markdown_characters_are_escaped(self):
        self.assertEqual(text_utils.escape_markdown('a*b_[c](d)`e`'), r'a\*b\_\[c\]\(d\)\`e\`')

    def test_chunk_text_respects_limit_for_unbroken_text(self):
        chunks = text_utils.chunk_text('الف' * 5000, limit=4000)
        self.assertEqual([len(chunk) for chunk in chunks], [4000, 4000, 4000, 3000])
        self.assertEqual(''.join(chunks), 'الف' * 5000)

    def test_chunk_text_prefers_newlines(self):
        chunks = text_utils.chunk_text('a' * 30 + '\n' + 'b' * 30, limit=40)
        self.assertEqual(chunks, ['a' * 30, 'b' * 30])

    def test_chunk_text_keeps_markdown_escape_pair_together(self):
        chunks = text_utils.chunk_text('a' * 3999 + '\\*', limit=4000)
        self.assertEqual(chunks, ['a' * 3999, '\\*'])

    def test_chatter_message_contains_context_and_escaped_body(self):
        result = text_utils.format_chatter_message(
            'فاکتور', 'فاکتور ۱۲۳', 'علی *رضی*', '<p>سلام *گروه*</p>',
        )
        self.assertIn('مدل: فاکتور', result)
        self.assertIn('سند: فاکتور ۱۲۳', result)
        self.assertIn('نویسنده: علی \\*رضی\\*', result)
        self.assertIn('سلام \\*گروه\\*', result)


if __name__ == '__main__':
    unittest.main()
