"""Safe URL and search-input handling for MiniBrowser."""
from __future__ import annotations

from dataclasses import dataclass
import ipaddress
import posixpath
import re
from typing import Optional
from urllib.parse import quote, unquote, urlsplit, urlunsplit

ALLOWED_SCHEMES = frozenset({"http", "https", "about", "file"})
DANGEROUS_SCHEMES = frozenset({"javascript", "vbscript", "data"})
_SCHEME_RE = re.compile(r"^[A-Za-z][A-Za-z0-9+.-]*:")
_HOST_RE = re.compile(r"^[^/?#]+")


class URLSecurityError(ValueError):
    """Raised when an input contains a blocked or malformed URL."""


@dataclass(frozen=True)
class NormalizedInput:
    kind: str  # "url" or "search"
    value: str
    original: str
    scheme: Optional[str] = None

    @property
    def is_url(self) -> bool:
        return self.kind == "url"

    @property
    def is_search(self) -> bool:
        return self.kind == "search"


def _idna_host(host: str) -> str:
    if not host:
        return host
    if any(ch.isspace() or ord(ch) < 32 for ch in host):
        raise URLSecurityError("whitespace in host")
    # Preserve bracketed IPv6 while validating it.
    if host.startswith("[") and host.endswith("]"):
        try:
            ipaddress.IPv6Address(host[1:-1])
        except ValueError as exc:
            raise URLSecurityError("invalid IPv6 host") from exc
        return host.lower()
    try:
        ipaddress.ip_address(host)
        return host.lower()
    except ValueError:
        pass
    labels = host.rstrip(".").split(".")
    if any(not label for label in labels):
        raise URLSecurityError("invalid host")
    try:
        encoded = ".".join(label.encode("idna").decode("ascii") for label in labels)
    except UnicodeError as exc:
        raise URLSecurityError("invalid internationalized host") from exc
    if len(encoded) > 253 or any(len(label) > 63 for label in encoded.split(".")):
        raise URLSecurityError("host is too long")
    return encoded.lower()


def _normalise_url(raw: str) -> str:
    parts = urlsplit(raw)
    scheme = parts.scheme.lower()
    if scheme in DANGEROUS_SCHEMES or scheme not in ALLOWED_SCHEMES:
        raise URLSecurityError(f"scheme not allowed: {scheme or 'unknown'}")
    if scheme in {"http", "https"}:
        if not parts.netloc or not parts.hostname:
            raise URLSecurityError("web URL needs a host")
        if parts.username is not None or parts.password is not None:
            raise URLSecurityError("credentials in URL are not allowed")
        host = _idna_host(parts.hostname)
        try:
            port = parts.port
        except ValueError as exc:
            raise URLSecurityError("invalid port") from exc
        netloc = host
        if ":" in host and not host.startswith("["):
            netloc = f"[{host}]"
        if port is not None and not ((scheme == "http" and port == 80) or (scheme == "https" and port == 443)):
            netloc += f":{port}"
        path = parts.path or "/"
        return urlunsplit((scheme, netloc, path, parts.query, parts.fragment))
    if scheme == "about":
        token = parts.path.lower()
        if token not in {"blank", "home", "newtab"} or parts.netloc or parts.query:
            raise URLSecurityError("about page is not permitted")
        return f"about:{token}"
    # file URLs are deliberately local and normalized. A hostname is disallowed
    # to prevent accidental UNC/network access.
    if parts.netloc not in {"", "localhost"}:
        raise URLSecurityError("network file host is not permitted")
    path = unquote(parts.path)
    if "\x00" in path:
        raise URLSecurityError("NUL in file URL")
    if not path.startswith("/"):
        raise URLSecurityError("file URL must be absolute")
    normalized = posixpath.normpath(path)
    if normalized == "/.." or normalized.startswith("/../") or any(p == ".." for p in path.split("/")):
        raise URLSecurityError("file path traversal is not permitted")
    return urlunsplit(("file", "", quote(normalized, safe="/%:@-._~!$&'()*+,;="), parts.query, parts.fragment))


def normalize_input(value: str, search_template: str = "https://www.google.com/search?q=%s") -> NormalizedInput:
    """Return a safe URL or an encoded search request.

    Bare domains become HTTPS URLs. Inputs with whitespace are searches. A
    scheme-looking input is always validated and never silently searched.
    """
    if not isinstance(value, str):
        raise TypeError("address must be text")
    original = value
    text = value.strip()
    if len(text) > 8192:
        raise URLSecurityError("address is too long")
    if not text:
        return NormalizedInput("search", "", original)
    if any(ord(ch) < 32 for ch in text):
        raise URLSecurityError("control character in address")
    if _SCHEME_RE.match(text):
        return NormalizedInput("url", _normalise_url(text), original, urlsplit(text).scheme.lower())
    if " " in text or "\t" in text:
        return _search_result(text, original, search_template)
    # A host-like input is interpreted as HTTPS. Avoid treating arbitrary
    # punctuation as a hostname.
    candidate = "https://" + text
    try:
        normalized = _normalise_url(candidate)
    except URLSecurityError:
        return _search_result(text, original, search_template)
    return NormalizedInput("url", normalized, original, "https")


def _search_result(query: str, original: str, template: str) -> NormalizedInput:
    if not isinstance(template, str) or "%s" not in template:
        raise ValueError("search template must contain %s")
    parsed = urlsplit(template.replace("%s", "query-placeholder", 1))
    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        raise ValueError("search template must be an HTTP(S) URL")
    return NormalizedInput("search", template.replace("%s", quote(query, safe=""), 1), original, parsed.scheme.lower())


def is_allowed_url(value: str) -> bool:
    try:
        normalize_input(value)
        return True
    except (TypeError, ValueError):
        return False
