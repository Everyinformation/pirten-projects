"""Generate plain-text overlay resources and module templates."""
from __future__ import annotations

from html import escape
import re
from typing import Dict, Mapping

from .model import ThemeConfig
from .palette import Palette


def _xml_text(value: str) -> str:
    return escape(value, quote=True)


def _safe_module_value(value: str, label: str) -> str:
    if not isinstance(value, str) or not value.strip() or any(char in value for char in "\r\n"):
        raise ValueError(f"{label} must be a non-empty single line")
    return value.strip()


def _xml_document(body: str) -> str:
    return '<?xml version="1.0" encoding="utf-8"?>\n<resources>\n' + body + '</resources>\n'


def generate_resources(theme: ThemeConfig, palette: Palette) -> Dict[str, bytes]:
    if palette.seed != theme.seed:
        raise ValueError("palette seed does not match theme seed")
    prefix = theme.resource_prefix
    colors = [f'    <color name="{_xml_text(prefix + "_" + name)}">{_xml_text(color.to_hex())}</color>' for name, color in sorted(palette.colors.items())]
    styles = [
        f'    <style name="{_xml_text(prefix + "_Theme")}" parent="android:style/Theme.Material.NoActionBar">',
        f'        <item name="android:colorAccent">@color/{_xml_text(prefix + "_accent")}</item>',
        f'        <item name="android:windowLightStatusBar">{"false" if palette.mode == "dark" else "true"}</item>',
        '    </style>',
    ]
    dimens = [
        f'    <dimen name="{_xml_text(prefix + "_corner_radius")}">12dp</dimen>',
        f'    <dimen name="{_xml_text(prefix + "_content_padding")}">16dp</dimen>',
    ]
    return {
        "res/values/colors.xml": _xml_document("\n".join(colors)).encode("utf-8"),
        "res/values/styles.xml": _xml_document("\n".join(styles)).encode("utf-8"),
        "res/values/dimens.xml": _xml_document("\n".join(dimens)).encode("utf-8"),
    }


def generate_module_prop(theme: ThemeConfig, module_id: str = "lineage_beauty_theme", author: str = "Lineage Beauty") -> bytes:
    if not isinstance(module_id, str) or not re.fullmatch(r"[a-z][a-z0-9_.-]{2,63}", module_id):
        raise ValueError("module_id must contain lowercase ASCII letters, digits, dot, dash, or underscore")
    lines = {
        "id": module_id,
        "name": f"Lineage Beauty: {theme.name}",
        "version": "1.0.0",
        "versionCode": "1",
        "author": _safe_module_value(author, "author"),
        "description": f"Offline overlay theme ({theme.mode})",
    }
    return ("\n".join(f"{key}={_safe_module_value(value, key)}" for key, value in lines.items()) + "\n").encode("utf-8")


def generate_install_script() -> bytes:
    return b"#!/system/bin/sh\n# Template only. The build never executes this script.\nSKIPMOUNT=true\nPROPFILE=false\nPOSTFSDATA=false\nLATESTARTSERVICE=false\nui_print \"Lineage Beauty overlay files installed\"\n"


def generate_overlay(theme: ThemeConfig, palette: Palette, module_id: str = "lineage_beauty_theme", author: str = "Lineage Beauty") -> Dict[str, bytes]:
    result = generate_resources(theme, palette)
    result["module.prop"] = generate_module_prop(theme, module_id, author)
    result["customize.sh"] = generate_install_script()
    return result
