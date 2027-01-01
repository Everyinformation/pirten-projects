"""Human-readable preview reports."""
from __future__ import annotations

from html import escape
from typing import Iterable

from .config import ThemeBundle
from .palette import Palette


def text_report(bundle: ThemeBundle, palette: Palette) -> str:
    lines = [
        f"Theme: {bundle.theme.name}",
        f"Mode: {palette.mode}",
        f"Seed: {bundle.theme.seed.to_hex()}",
        "",
        "Palette",
        "-------",
    ]
    for name, color in sorted(palette.colors.items()):
        lines.append(f"{name:20} {color.to_hex()}  contrast(surface)={color.contrast_ratio(palette.colors['surface']):.2f}")
    lines.extend(["", "Components", "----------"])
    if bundle.theme.components:
        for component in bundle.theme.components:
            lines.append(f"{component.name}: {'enabled' if component.enabled else 'disabled'} ({component.background.to_hex()} / {component.foreground.to_hex()})")
    else:
        lines.append("(none)")
    lines.extend(["", "Mappings", "--------"])
    if bundle.mappings.rules:
        for rule in bundle.mappings.rules:
            lines.append(f"{rule.pattern} -> icon={rule.icon}, style={rule.style}, priority={rule.priority}")
    else:
        lines.append("(none)")
    lines.append(f"fallback -> icon={bundle.mappings.fallback_icon}, style={bundle.mappings.fallback_style}")
    return "\n".join(lines) + "\n"


def html_report(bundle: ThemeBundle, palette: Palette) -> str:
    esc = lambda value: escape(str(value), quote=True)
    color_rows = []
    for name, color in sorted(palette.colors.items()):
        color_rows.append(f'<tr><td>{esc(name)}</td><td><span class="swatch" style="background:{esc(color.to_hex())}"></span>{esc(color.to_hex())}</td><td>{color.contrast_ratio(palette.colors["surface"]):.2f}</td></tr>')
    mapping_rows = []
    for rule in bundle.mappings.rules:
        mapping_rows.append(f'<tr><td>{esc(rule.pattern)}</td><td>{esc(rule.icon)}</td><td>{esc(rule.style)}</td><td>{rule.priority}</td></tr>')
    return f'''<!doctype html>
<html lang="en"><head><meta charset="utf-8"><title>{esc(bundle.theme.name)} preview</title>
<style>body{{font-family:sans-serif;background:#f4f4f4;color:#202124;margin:2rem}} table{{border-collapse:collapse;background:white}}td,th{{padding:.5rem;border:1px solid #ccc}} .swatch{{display:inline-block;width:2rem;height:1rem;margin-right:.5rem;vertical-align:middle;border:1px solid #555}}</style></head>
<body><h1>{esc(bundle.theme.name)}</h1><p>Mode: {esc(palette.mode)} · Seed: {esc(bundle.theme.seed.to_hex())}</p>
<h2>Palette</h2><table><tr><th>Name</th><th>Color</th><th>Contrast on surface</th></tr>{''.join(color_rows)}</table>
<h2>Mappings</h2><table><tr><th>Pattern</th><th>Icon</th><th>Style</th><th>Priority</th></tr>{''.join(mapping_rows) or '<tr><td colspan="4">(none)</td></tr>'}</table>
<p>Fallback icon: {esc(bundle.mappings.fallback_icon)} · style: {esc(bundle.mappings.fallback_style)}</p></body></html>\n'''
