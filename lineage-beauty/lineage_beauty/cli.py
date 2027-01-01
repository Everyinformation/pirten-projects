"""Command line interface for offline theme generation."""
from __future__ import annotations

import argparse
from pathlib import Path
import sys

from .config import ThemeBundle, dump_file, load_file
from .package import build_zip
from .palette import Palette
from .resources import generate_overlay

EXIT_OK = 0
EXIT_USAGE = 2
EXIT_INTERNAL = 3

_SAMPLE = '''{
  "schema_version": 1,
  "name": "my_theme",
  "seed": "#6750A4",
  "mode": "dark",
  "version": 1,
  "metadata": {"author": "local"},
  "components": [],
  "mappings": [],
  "fallback": {"icon": "generic_app", "style": "default"}
}
'''


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="lineage-beauty", description="Offline LineageOS overlay theme generator")
    sub = parser.add_subparsers(dest="command", required=True)
    init = sub.add_parser("init", help="write a starter configuration")
    init.add_argument("path", nargs="?", default="theme.json")
    generate = sub.add_parser("generate", help="generate overlay files into a directory")
    generate.add_argument("config")
    generate.add_argument("output")
    pack = sub.add_parser("pack", help="generate a deterministic ZIP package")
    pack.add_argument("config")
    pack.add_argument("output")
    validate = sub.add_parser("validate", help="validate configuration")
    validate.add_argument("config")
    preview = sub.add_parser("preview", help="print a theme preview report")
    preview.add_argument("config")
    preview.add_argument("--html", action="store_true", help="emit HTML instead of text")
    return parser


def _load_bundle(path: str) -> tuple[ThemeBundle, Palette]:
    bundle = load_file(path)
    return bundle, Palette.generate(bundle.theme.seed, bundle.theme.mode)


def _write_overlay(bundle: ThemeBundle, palette: Palette, output: str) -> int:
    target = Path(output)
    target.mkdir(parents=True, exist_ok=True)
    for relative, content in generate_overlay(bundle.theme, palette).items():
        destination = target / relative
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_bytes(content)
    print(f"generated {len(generate_overlay(bundle.theme, palette))} files in {target}")
    return EXIT_OK


def main(argv: list[str] | None = None) -> int:
    parser = _parser()
    args = parser.parse_args(argv)
    try:
        if args.command == "init":
            path = Path(args.path)
            if path.exists():
                raise ValueError(f"refusing to overwrite existing file: {path}")
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(_SAMPLE, encoding="utf-8", newline="\n")
            print(f"created starter config at {path}")
            return EXIT_OK
        bundle, palette = _load_bundle(args.config)
        if args.command == "validate":
            print(f"valid theme '{bundle.theme.name}' ({bundle.theme.mode})")
            return EXIT_OK
        if args.command == "generate":
            return _write_overlay(bundle, palette, args.output)
        if args.command == "pack":
            files = generate_overlay(bundle.theme, palette)
            Path(args.output).parent.mkdir(parents=True, exist_ok=True)
            Path(args.output).write_bytes(build_zip(files))
            print(f"wrote package {args.output}")
            return EXIT_OK
        if args.command == "preview":
            from .report import html_report, text_report
            print(html_report(bundle, palette) if args.html else text_report(bundle, palette))
            return EXIT_OK
        parser.error(f"unknown command {args.command}")
    except (ValueError, OSError, UnicodeError, KeyError, TypeError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return EXIT_USAGE


if __name__ == "__main__":
    raise SystemExit(main())
