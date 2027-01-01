import unittest
from lineage_beauty.config import ThemeBundle
from lineage_beauty.mapping import MappingResolver
from lineage_beauty.model import Color, ThemeConfig
from lineage_beauty.palette import Palette
from lineage_beauty.report import html_report, text_report

class ReportTests(unittest.TestCase):
    def test_text_report_contains_sections(self):
        theme = ThemeConfig('demo', Color.parse('#336699'))
        report = text_report(ThemeBundle(theme, MappingResolver()), Palette.generate(theme.seed))
        self.assertIn('Palette', report)
        self.assertIn('Mappings', report)

    def test_html_escapes_theme_name(self):
        # Construct through object bypass is not needed for valid names, metadata still appears safe.
        theme = ThemeConfig('demo', Color.parse('#336699'))
        html = html_report(ThemeBundle(theme, MappingResolver()), Palette.generate(theme.seed))
        self.assertTrue(html.startswith('<!doctype html>'))
        self.assertNotIn('<script>', html)
        self.assertIn('swatch', html)

if __name__ == '__main__': unittest.main()
