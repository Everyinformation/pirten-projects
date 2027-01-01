"""Package-to-style mapping with deterministic conflict handling."""
from __future__ import annotations

from dataclasses import dataclass
import fnmatch
from typing import Iterable, List, Optional

from .model import validate_package_name


def _validate_identifier(value: str, label: str) -> str:
    if not isinstance(value, str) or not value or len(value) > 80 or any(char not in 'abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_.-' for char in value):
        raise ValueError(f"{label} contains unsupported characters")
    return value


@dataclass(frozen=True)
class MappingRule:
    pattern: str
    icon: str
    style: str = "default"
    priority: int = 0

    def __post_init__(self) -> None:
        if not isinstance(self.pattern, str) or not self.pattern or len(self.pattern) > 200:
            raise ValueError("pattern must be a non-empty string")
        # Patterns are package names with one optional wildcard, never path fragments.
        if any(char in self.pattern for char in '/\\') or self.pattern.count('*') > 1 or ('*' in self.pattern and not self.pattern.endswith('*')):
            raise ValueError("pattern may only end with one wildcard")
        prefix = self.pattern[:-1] if self.pattern.endswith('*') else self.pattern
        validate_package_name(prefix.rstrip('.'))
        _validate_identifier(self.icon, "icon")
        _validate_identifier(self.style, "style")
        if isinstance(self.priority, bool) or not isinstance(self.priority, int) or not -1000 <= self.priority <= 1000:
            raise ValueError("priority must be between -1000 and 1000")

    def matches(self, package_name: str) -> bool:
        validate_package_name(package_name)
        return fnmatch.fnmatchcase(package_name, self.pattern)


class MappingConflictError(ValueError):
    pass


@dataclass(frozen=True)
class ResolvedMapping:
    package_name: str
    icon: str
    style: str
    source: str


class MappingResolver:
    def __init__(self, rules: Iterable[MappingRule] = (), fallback_icon: str = "generic_app", fallback_style: str = "default") -> None:
        self._rules: List[MappingRule] = []
        self.fallback_icon = _validate_identifier(fallback_icon, "fallback_icon")
        self.fallback_style = _validate_identifier(fallback_style, "fallback_style")
        for rule in rules:
            self.add(rule)

    @property
    def rules(self) -> tuple[MappingRule, ...]:
        return tuple(self._rules)

    def add(self, rule: MappingRule) -> None:
        for existing in self._rules:
            if existing.pattern == rule.pattern and (existing.icon, existing.style) != (rule.icon, rule.style) and existing.priority == rule.priority:
                raise MappingConflictError(f"conflicting mapping for pattern {rule.pattern}")
        self._rules.append(rule)
        self._rules.sort(key=lambda item: (-item.priority, item.pattern, item.icon, item.style))

    def resolve(self, package_name: str) -> ResolvedMapping:
        validate_package_name(package_name)
        for rule in self._rules:
            if rule.matches(package_name):
                return ResolvedMapping(package_name, rule.icon, rule.style, rule.pattern)
        return ResolvedMapping(package_name, self.fallback_icon, self.fallback_style, "fallback")
