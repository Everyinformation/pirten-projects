import unittest
from lineage_beauty.model import Color
from lineage_beauty.palette import Palette, adjust_for_contrast, blend

class PaletteTests(unittest.TestCase):
    def test_generation_is_deterministic_and_has_roles(self):
        seed = Color.parse('#6750A4')
        first = Palette.generate(seed, 'dark')
        second = Palette.generate(seed, 'dark')
        self.assertEqual(first.as_hex(), second.as_hex())
        self.assertTrue({'primary', 'surface', 'on_surface', 'accent'} <= set(first.colors))

    def test_accessibility_adjustment(self):
        background = Color.parse('#777777')
        adjusted = adjust_for_contrast(Color.parse('#888888'), background, 4.5)
        self.assertGreaterEqual(adjusted.contrast_ratio(background), 4.5)
        with self.assertRaises(ValueError): adjust_for_contrast(Color.parse('#888888'), background, 22)

    def test_modes_and_blend_validation(self):
        self.assertEqual(Palette.generate(Color.parse('#336699'), 'auto').mode, 'dark')
        self.assertEqual(Palette.generate(Color.parse('#FFFFFF'), 'auto').mode, 'light')
        with self.assertRaises(ValueError): Palette.generate(Color.parse('#000000'), 'neon')
        with self.assertRaises(ValueError): blend(Color(0, 0, 0), Color(1, 1, 1), 2)

if __name__ == '__main__': unittest.main()
