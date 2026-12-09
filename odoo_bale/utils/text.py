# -*- coding: utf-8 -*-

"""Text helpers shared by the Bale bridge and its standalone tests."""

from html.parser import HTMLParser
import re


_BLOCK_TAGS = {
    'address', 'article', 'aside', 'blockquote', 'br', 'dd', 'div', 'dl',
    'dt', 'fieldset', 'figcaption', 'figure', 'footer', 'form', 'h1', 'h2',
    'h3', 'h4', 'h5', 'h6', 'header', 'hr', 'li', 'main', 'nav', 'ol', 'p',
    'pre', 'section', 'table', 'tr', 'ul',
}


class _TextExtractor(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts = []

    def handle_starttag(self, tag, attrs):
        if tag in _BLOCK_TAGS:
            self._break_line()
        if tag == 'li':
            self.parts.append('• ')

    def handle_endtag(self, tag):
        if tag in _BLOCK_TAGS:
            self._break_line()

    def handle_data(self, data):
        self.parts.append(data)

    def _break_line(self):
        if self.parts and not self.parts[-1].endswith('\n'):
            self.parts.append('\n')

    def get_text(self):
        text = ''.join(self.parts).replace('\r\n', '\n').replace('\r', '\n')
        lines = [re.sub(r'[\t \f\v]+', ' ', line).strip() for line in text.split('\n')]
        text = '\n'.join(lines)
        return re.sub(r'\n{3,}', '\n\n', text).strip()


def html_to_text(value):
    """Convert chatter HTML to readable plain text without external libraries."""
    if not value:
        return ''
    parser = _TextExtractor()
    try:
        parser.feed(str(value))
        parser.close()
        return parser.get_text()
    except Exception:
        return re.sub(r'\s+', ' ', re.sub(r'<[^>]*>', '', str(value))).strip()


def escape_markdown(value):
    """Escape user-controlled text for Bale's default Markdown renderer."""
    text = str(value or '')
    text = text.replace('\\', '\\\\')
    for character in ('*', '_', '[', ']', '(', ')', '`'):
        text = text.replace(character, '\\' + character)
    return text


def format_chatter_message(model_label, record_label, author_name, body):
    header = '\n'.join([
        'پیام جدید در اودوو',
        'مدل: %s' % escape_markdown(model_label),
        'سند: %s' % escape_markdown(record_label),
        'نویسنده: %s' % escape_markdown(author_name),
        '────────────────',
        '',
    ])
    return header + escape_markdown(html_to_text(body))


def chunk_text(text, limit=4000):
    """Split text on newlines/word boundaries while respecting the API limit."""
    if limit < 1:
        raise ValueError('limit must be positive')
    text = str(text or '')
    if not text:
        return []

    chunks = []
    remaining = text
    while len(remaining) > limit:
        window = remaining[:limit]
        split_at = window.rfind('\n')
        if split_at < limit // 2:
            split_at = window.rfind(' ')
        if split_at < limit // 2:
            split_at = limit
            # Keep a Markdown escape pair in the same chunk.  An odd number
            # of trailing backslashes means the next character is escaped.
            trailing_backslashes = len(window) - len(window.rstrip('\\'))
            if trailing_backslashes % 2 and split_at > 0:
                split_at -= 1
        else:
            split_at += 1
        chunk = remaining[:split_at].rstrip()
        if chunk:
            chunks.append(chunk)
        remaining = remaining[split_at:].lstrip()
    if remaining:
        chunks.append(remaining)
    return chunks
