import unittest

from app import create_app
from app.lib.content_parser import add_abbreviations


class ContentParserTestCase(unittest.TestCase):
    def setUp(self):
        self.app = create_app("config.Test").test_client()

    def test_add_abbreviations(self):
        source = "<p>This is TNA.</p>"
        self.assertEqual(
            add_abbreviations(source),
            '<p>This is <abbr title="The National Archives">TNA</abbr>.</p>',
        )
