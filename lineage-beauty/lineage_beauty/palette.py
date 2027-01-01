"""Deterministic palette generation and accessibility adjustments."""
from __future__ import annotations

from dataclasses import dataclass
import colorsys
from typing import Dict

from .model import Color


def blend(first: Color, second: Color, amount: float) -> Color:
    if not 0.0 <= amount <= 1.0:
        raise ValueError("blend amount must be between 0 and 1")
    return Color(*(round(a + (b - a) * amount) for a, b in zip((first.red, first.green, first.blue), (second.red, second.green, second.blue))))


def _hue_shift(color: Color, degrees: float, saturation_scale: float = 1.0, value_scale: float = 1.0) -> Color:
    hue, saturation, value = colorsys.rgb_to_hsv(color.red / 255, color.green / 255, color.blue / 255)
    hue = (hue + degrees / 360.0) % 1.0
    saturation = max(0.0, min(1.0, saturation * saturation_scale))
    value = max(0.0, min(1.0, value * value_scale))
    red, green, blue = colorsys.hsv_to_rgb(hue, saturation, value)
    return Color(round(red * 255), round(green * 255), round(blue * 255))


def adjust_for_contrast(foreground: Color, background: Color, minimum: float = 4.5) -> Color:
    """Move foreground toward black or white until the requested ratio is met."""
    if not 1.0 <= minimum <= 21.0:
        raise ValueError("minimum contrast must be between 1 and 21")
    if foreground.contrast_ratio(background) >= minimum:
        return foreground
    black, white = Color(0, 0, 0), Color(255, 255, 255)
    target = white if white.contrast_ratio(background) >= black.contrast_ratio(background) else black
    if target.contrast_ratio(background) < minimum:
        raise ValueError("requested contrast is impossible for this background")
    low, high = 0.0, 1.0
    for _ in range(32):
        middle = (low + high) / 2.0
        candidate = blend(foreground, target, middle)
        if candidate.contrast_ratio(background) >= minimum:
            high = middle
        else:
            low = middle
    return blend(foreground, target, high)


@dataclass(frozen=True)
class Palette:
    seed: Color
    colors: Dict[str, Color]
    mode: str

    @classmethod
    def generate(cls, seed: Color, mode: str = "dark") -> "Palette":
        if mode not in {"dark", "light", "auto"}:
            raise ValueError("mode must be dark, light, or auto")
        effective_mode = "dark" if mode == "auto" and seed.relative_luminance() < 0.5 else ("light" if mode == "auto" else mode)
        if effective_mode == "dark":
            surface = blend(Color(8, 10, 14), seed, 0.18)
            surface_variant = blend(surface, seed, 0.35)
            on_surface = adjust_for_contrast(Color(220, 225, 232), surface, 7.0)
            on_surface_variant = adjust_for_contrast(Color(170, 180, 192), surface_variant, 4.5)
            primary = blend(seed, Color(255, 255, 255), 0.18)
            primary_container = blend(surface, primary, 0.6)
        else:
            surface = blend(Color(250, 250, 252), seed, 0.08)
            surface_variant = blend(surface, seed, 0.18)
            on_surface = adjust_for_contrast(Color(35, 38, 44), surface, 7.0)
            on_surface_variant = adjust_for_contrast(Color(75, 80, 88), surface_variant, 4.5)
            primary = blend(seed, Color(0, 0, 0), 0.12)
            primary_container = blend(surface, primary, 0.16)
        accent = _hue_shift(seed, 32, 0.9, 1.08 if effective_mode == "dark" else 0.9)
        accent = adjust_for_contrast(accent, surface, 3.0)
        return cls(seed, {
            "primary": primary,
            "primary_container": primary_container,
            "secondary": _hue_shift(seed, -24, 0.72, 1.0),
            "accent": accent,
            "surface": surface,
            "surface_variant": surface_variant,
            "on_surface": on_surface,
            "on_surface_variant": on_surface_variant,
            "outline": adjust_for_contrast(blend(surface, seed, 0.5), surface, 3.0),
            "error": Color(255, 110, 110) if effective_mode == "dark" else Color(179, 30, 30),
        }, effective_mode)

    def contrast_table(self) -> Dict[str, float]:
        surface = self.colors["surface"]
        return {name: color.contrast_ratio(surface) for name, color in self.colors.items() if name.startswith("on_") or name in {"accent", "outline"}}

    def as_hex(self) -> Dict[str, str]:
        return {name: color.to_hex() for name, color in self.colors.items()}
