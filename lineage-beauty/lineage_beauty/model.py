"""Domain models and validation for offline Lineage Beauty themes."""
from __future__ import annotations

from dataclasses import dataclass, field
import re
from typing import Mapping, Tuple

_HEX_RE = re.compile(r"^#[0-9a-fA-F]{6}(?:[0-9a-fA-F]{2})?$")
_NAME_RE = re.compile(r"^[a-z][a-z0-9_]{0,63}$")
_PACKAGE_RE = re.compile(r"^[a-zA-Z][a-zA-Z0-9_]*(?:\.[a-zA-Z0-9_]+)+$")


def _check_name(value: str, label: str = "name") -> str:
    if not isinstance(value, str) or not _NAME_RE.fullmatch(value):
        raise ValueError(f"{label} must match lowercase resource naming rules")
    return value


@dataclass(frozen=True, order=True)
class Color:
    """An sRGB color represented by integer channels and optional alpha."""

    red: int
    green: int
    blue: int
    alpha: int = 255

    def __post_init__(self) -> None:
        for label, value in (("red", self.red), ("green", self.green), ("blue", self.blue), ("alpha", self.alpha)):
            if isinstance(value, bool) or not isinstance(value, int) or not 0 <= value <= 255:
                raise ValueError(f"{label} must be an integer between 0 and 255")

    @classmethod
    def parse(cls, value: str) -> "Color":
        if not isinstance(value, str) or not _HEX_RE.fullmatch(value):
            raise ValueError("color must use #RRGGBB or #RRGGBBAA format")
        raw = value[1:]
        channels = tuple(int(raw[index:index + 2], 16) for index in range(0, len(raw), 2))
        if len(channels) == 3:
            return cls(*channels)
        return cls(channels[0], channels[1], channels[2], channels[3])

    def to_hex(self, include_alpha: bool = False) -> str:
        base = f"#{self.red:02X}{self.green:02X}{self.blue:02X}"
        return base + (f"{self.alpha:02X}" if include_alpha else "")

    def with_alpha(self, alpha: int) -> "Color":
        return Color(self.red, self.green, self.blue, alpha)

    def relative_luminance(self) -> float:
        def linear(channel: int) -> float:
            value = channel / 255.0
            return value / 12.92 if value <= 0.04045 else ((value + 0.055) / 1.055) ** 2.4
        return 0.2126 * linear(self.red) + 0.7152 * linear(self.green) + 0.0722 * linear(self.blue)

    def contrast_ratio(self, other: "Color") -> float:
        if not isinstance(other, Color):
            raise TypeError("contrast target must be a Color")
        first, second = self.relative_luminance(), other.relative_luminance()
        light, dark = max(first, second), min(first, second)
        return (light + 0.05) / (dark + 0.05)


@dataclass(frozen=True)
class ComponentConfig:
    name: str
    background: Color
    foreground: Color
    enabled: bool = True
    min_contrast: float = 4.5

    def __post_init__(self) -> None:
        _check_name(self.name, "component name")
        if not isinstance(self.enabled, bool):
            raise ValueError("enabled must be a boolean")
        if isinstance(self.min_contrast, bool) or not isinstance(self.min_contrast, (int, float)) or not 1.0 <= self.min_contrast <= 21.0:
            raise ValueError("min_contrast must be between 1 and 21")
        if self.background.contrast_ratio(self.foreground) < float(self.min_contrast):
            raise ValueError(f"component {self.name} does not meet minimum contrast")


@dataclass(frozen=True)
class ThemeConfig:
    name: str
    seed: Color
    mode: str = "dark"
    components: Tuple[ComponentConfig, ...] = field(default_factory=tuple)
    metadata: Mapping[str, str] = field(default_factory=dict)
    version: int = 1

    def __post_init__(self) -> None:
        _check_name(self.name, "theme name")
        if self.mode not in {"dark", "light", "auto"}:
            raise ValueError("mode must be dark, light, or auto")
        if isinstance(self.version, bool) or not isinstance(self.version, int) or self.version < 1:
            raise ValueError("version must be a positive integer")
        if not isinstance(self.components, (tuple, list)):
            raise ValueError("components must be a sequence")
        components = tuple(self.components)
        if any(not isinstance(component, ComponentConfig) for component in components):
            raise ValueError("components must contain ComponentConfig values")
        object.__setattr__(self, "components", components)
        names = [component.name for component in components]
        if len(names) != len(set(names)):
            raise ValueError("component names must be unique")
        if not isinstance(self.metadata, Mapping):
            raise ValueError("metadata must be a mapping")
        copied_metadata = {}
        for key, value in self.metadata.items():
            if not isinstance(key, str):
                raise ValueError("metadata keys must be strings")
            _check_name(key, "metadata key")
            if not isinstance(value, str) or len(value) > 256:
                raise ValueError("metadata values must be strings up to 256 characters")
            copied_metadata[key] = value
        object.__setattr__(self, "metadata", dict(sorted(copied_metadata.items())))

    @property
    def resource_prefix(self) -> str:
        return f"lb_{self.name}"


def validate_package_name(package_name: str) -> str:
    if not isinstance(package_name, str) or not _PACKAGE_RE.fullmatch(package_name) or len(package_name) > 200:
        raise ValueError("package name must be a dotted Android-style identifier")
    return package_name
