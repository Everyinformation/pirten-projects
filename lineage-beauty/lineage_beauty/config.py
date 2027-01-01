"""Versioned JSON and TOML-style configuration I/O."""
from __future__ import annotations

from dataclasses import dataclass
import json
from pathlib import Path
from typing import Any, Dict, Iterable, Mapping, Union

try:
    import tomllib
except ImportError:  # pragma: no cover - Python 3.11 is required by the project
    tomllib = None

from .mapping import MappingResolver, MappingRule
from .model import Color, ComponentConfig, ThemeConfig

CURRENT_VERSION = 1

@dataclass(frozen=True)
class ThemeBundle:
    theme: ThemeConfig
    mappings: MappingResolver


def _theme_to_dict(bundle: ThemeBundle) -> Dict[str, Any]:
    theme = bundle.theme
    return {
        "schema_version": CURRENT_VERSION,
        "name": theme.name,
        "seed": theme.seed.to_hex(include_alpha=theme.seed.alpha != 255),
        "mode": theme.mode,
        "version": theme.version,
        "metadata": dict(sorted(theme.metadata.items())),
        "components": [
            {"name": item.name, "background": item.background.to_hex(include_alpha=item.background.alpha != 255),
             "foreground": item.foreground.to_hex(include_alpha=item.foreground.alpha != 255),
             "enabled": item.enabled, "min_contrast": item.min_contrast}
            for item in theme.components
        ],
        "mappings": [
            {"pattern": item.pattern, "icon": item.icon, "style": item.style, "priority": item.priority}
            for item in bundle.mappings.rules
        ],
        "fallback": {"icon": bundle.mappings.fallback_icon, "style": bundle.mappings.fallback_style},
    }


def _migrate(raw: Mapping[str, Any]) -> Dict[str, Any]:
    data = dict(raw)
    version = data.get("schema_version", 0)
    if isinstance(version, bool) or not isinstance(version, int) or version < 0:
        raise ValueError("schema_version must be a non-negative integer")
    if version > CURRENT_VERSION:
        raise ValueError(f"unsupported schema_version {version}")
    if version == 0:
        # v0 accepted `colour` and had no explicit mode or component list.
        if "seed" not in data and "colour" in data:
            data["seed"] = data.pop("colour")
        data.setdefault("mode", "dark")
        data.setdefault("components", [])
        data.setdefault("metadata", {})
        data.setdefault("mappings", [])
        data.setdefault("fallback", {"icon": "generic_app", "style": "default"})
        data["schema_version"] = CURRENT_VERSION
    return data


def bundle_from_dict(raw: Mapping[str, Any]) -> ThemeBundle:
    if not isinstance(raw, Mapping):
        raise ValueError("configuration root must be an object")
    data = _migrate(raw)
    data.setdefault("components", [])
    data.setdefault("mappings", [])
    data.setdefault("metadata", {})
    data.setdefault("fallback", {"icon": "generic_app", "style": "default"})
    required = {"name", "seed", "mode", "components", "metadata", "mappings", "fallback"}
    missing = required - set(data)
    if missing:
        raise ValueError("missing configuration fields: " + ", ".join(sorted(missing)))
    if not isinstance(data["components"], (list, tuple)):
        raise ValueError("components must be a list")
    if not isinstance(data["mappings"], (list, tuple)):
        raise ValueError("mappings must be a list")
    if not isinstance(data["metadata"], Mapping):
        raise ValueError("metadata must be an object")
    components = []
    for item in data["components"]:
        if not isinstance(item, Mapping):
            raise ValueError("component entries must be objects")
        if not {"name", "background", "foreground"} <= set(item):
            raise ValueError("component requires name, background, and foreground")
        enabled = item.get("enabled", True)
        if not isinstance(enabled, bool):
            raise ValueError("component enabled must be a boolean")
        try:
            minimum = float(item.get("min_contrast", 4.5))
        except (TypeError, ValueError) as exc:
            raise ValueError("component min_contrast must be numeric") from exc
        components.append(ComponentConfig(
            item["name"], Color.parse(item["background"]), Color.parse(item["foreground"]), enabled, minimum))
    fallback = data["fallback"]
    if not isinstance(fallback, Mapping):
        raise ValueError("fallback must be an object")
    resolver = MappingResolver(fallback_icon=str(fallback.get("icon", "generic_app")), fallback_style=str(fallback.get("style", "default")))
    for item in data["mappings"]:
        if not isinstance(item, Mapping):
            raise ValueError("mapping entries must be objects")
        if not {"pattern", "icon"} <= set(item):
            raise ValueError("mapping requires pattern and icon")
        try:
            priority = int(item.get("priority", 0))
        except (TypeError, ValueError) as exc:
            raise ValueError("mapping priority must be an integer") from exc
        resolver.add(MappingRule(item["pattern"], item["icon"], item.get("style", "default"), priority))
    return ThemeBundle(ThemeConfig(str(data["name"]), Color.parse(str(data["seed"])), str(data["mode"]), tuple(components), dict(data["metadata"]), int(data.get("version", 1))), resolver)


def dump_json(bundle: ThemeBundle, *, indent: int = 2) -> str:
    return json.dumps(_theme_to_dict(bundle), ensure_ascii=False, indent=indent, sort_keys=True) + "\n"


def load_json(text: str) -> ThemeBundle:
    try:
        raw = json.loads(text, parse_constant=lambda value: (_ for _ in ()).throw(ValueError(f"non-standard JSON constant: {value}")))
    except json.JSONDecodeError as exc:
        raise ValueError(f"invalid JSON at line {exc.lineno}: {exc.msg}") from exc
    except ValueError as exc:
        raise ValueError(f"invalid JSON: {exc}") from exc
    return bundle_from_dict(raw)


def dump_toml(bundle: ThemeBundle) -> str:
    data = _theme_to_dict(bundle)
    lines = [f"schema_version = {data['schema_version']}", f"name = {json.dumps(data['name'], ensure_ascii=False)}", f"seed = {json.dumps(data['seed'])}", f"mode = {json.dumps(data['mode'])}", f"version = {data['version']}", ""]
    lines.append("[metadata]")
    for key, value in data["metadata"].items():
        lines.append(f"{key} = {json.dumps(value, ensure_ascii=False)}")
    lines.append("")
    lines.append("[fallback]")
    lines.append(f"icon = {json.dumps(data['fallback']['icon'])}")
    lines.append(f"style = {json.dumps(data['fallback']['style'])}")
    for component in data["components"]:
        lines.extend(["", "[[components]]"])
        for key in ("name", "background", "foreground", "enabled", "min_contrast"):
            value = component[key]
            lines.append(f"{key} = {json.dumps(value) if isinstance(value, str) else str(value).lower() if isinstance(value, bool) else value}")
    for mapping in data["mappings"]:
        lines.extend(["", "[[mappings]]"])
        for key in ("pattern", "icon", "style", "priority"):
            value = mapping[key]
            lines.append(f"{key} = {json.dumps(value) if isinstance(value, str) else value}")
    return "\n".join(lines) + "\n"


def load_toml(text: str) -> ThemeBundle:
    if tomllib is None:
        raise RuntimeError("TOML support requires Python 3.11+")
    try:
        raw = tomllib.loads(text)
    except tomllib.TOMLDecodeError as exc:
        raise ValueError(f"invalid TOML: {exc}") from exc
    return bundle_from_dict(raw)


def load_file(path: Union[str, Path]) -> ThemeBundle:
    file_path = Path(path)
    text = file_path.read_text(encoding="utf-8")
    if file_path.suffix.lower() == ".toml":
        return load_toml(text)
    return load_json(text)


def dump_file(bundle: ThemeBundle, path: Union[str, Path]) -> None:
    file_path = Path(path)
    text = dump_toml(bundle) if file_path.suffix.lower() == ".toml" else dump_json(bundle)
    file_path.write_text(text, encoding="utf-8", newline="\n")
