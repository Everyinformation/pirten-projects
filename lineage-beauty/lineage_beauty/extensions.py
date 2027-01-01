"""Small extension point for user-provided resource generators."""
from __future__ import annotations

from dataclasses import dataclass
import re
from pathlib import PurePosixPath
from typing import Callable, Dict, Mapping, MutableMapping

from .config import ThemeBundle
from .palette import Palette

Generator = Callable[[ThemeBundle, Palette], Mapping[str, bytes]]
_NAME_RE = re.compile(r"^[a-z][a-z0-9_]{1,31}$")


class ExtensionError(ValueError):
    pass


@dataclass
class GeneratorRegistry:
    _generators: MutableMapping[str, Generator]

    def __init__(self) -> None:
        self._generators = {}

    def register(self, name: str, generator: Generator, *, replace: bool = False) -> None:
        if not isinstance(name, str) or not _NAME_RE.fullmatch(name):
            raise ExtensionError("generator name must be lowercase snake_case")
        if not callable(generator):
            raise ExtensionError("generator must be callable")
        if name in self._generators and not replace:
            raise ExtensionError(f"generator already registered: {name}")
        self._generators[name] = generator

    def unregister(self, name: str) -> None:
        self._generators.pop(name, None)

    def names(self) -> tuple[str, ...]:
        return tuple(sorted(self._generators))

    def run(self, bundle: ThemeBundle, palette: Palette) -> Dict[str, bytes]:
        result: Dict[str, bytes] = {}
        for name in self.names():
            generated = self._generators[name](bundle, palette)
            if not isinstance(generated, Mapping):
                raise ExtensionError(f"generator {name} must return a mapping")
            for path, content in generated.items():
                if not isinstance(path, str) or not path or path.startswith('/') or "\\" in path or "//" in path:
                    raise ExtensionError(f"extension output has unsafe path: {path!r}")
                path_parts = PurePosixPath(path).parts
                if any(part in {"", ".", ".."} for part in path_parts):
                    raise ExtensionError(f"extension output has unsafe path: {path!r}")
                if path in result:
                    raise ExtensionError(f"extension output collision at {path}")
                if not isinstance(content, (bytes, bytearray)):
                    raise ExtensionError(f"extension output {path} must be bytes")
                result[path] = bytes(content)
        return result
