"""Example extension for Lineage Beauty. Import and register this function locally."""
from lineage_beauty.config import ThemeBundle
from lineage_beauty.palette import Palette


def register(registry):
    registry.register('theme_notes', generate_theme_notes)


def generate_theme_notes(bundle: ThemeBundle, palette: Palette):
    text = f"theme={bundle.theme.name}\nmode={palette.mode}\nseed={bundle.theme.seed.to_hex()}\n"
    return {'extras/theme-notes.txt': text.encode('utf-8')}
