"""Deterministic and safe ZIP packaging."""
from __future__ import annotations

from hashlib import sha256
from io import BytesIO
from pathlib import PurePosixPath
import zipfile
from typing import Dict, Mapping

_FIXED_TIME = (1980, 1, 1, 0, 0, 0)
_MANIFEST = "META-INF/manifest.sha256"


def _safe_member_name(name: str) -> str:
    if not isinstance(name, str) or not name or '\\' in name or name.startswith('/') or '//' in name:
        raise ValueError(f"unsafe archive member path: {name!r}")
    path = PurePosixPath(name)
    if path.is_absolute() or any(part in {'', '.', '..'} for part in path.parts):
        raise ValueError(f"unsafe archive member path: {name!r}")
    if name.endswith('/'):
        raise ValueError("directory members are not accepted")
    return str(path)


def _manifest(entries: Mapping[str, bytes]) -> bytes:
    rows = []
    for name in sorted(entries):
        rows.append(f"{sha256(entries[name]).hexdigest()}  {name}")
    return ("\n".join(rows) + "\n").encode("utf-8")


def build_zip(files: Mapping[str, bytes]) -> bytes:
    if not files:
        raise ValueError("cannot package an empty file set")
    normalized: Dict[str, bytes] = {}
    for raw_name, content in files.items():
        name = _safe_member_name(raw_name)
        if name == _MANIFEST:
            raise ValueError("manifest is generated automatically")
        if not isinstance(content, (bytes, bytearray)):
            raise TypeError(f"content for {name} must be bytes")
        if name in normalized:
            raise ValueError(f"duplicate archive member: {name}")
        normalized[name] = bytes(content)
    normalized[_MANIFEST] = _manifest(normalized)
    output = BytesIO()
    with zipfile.ZipFile(output, 'w', compression=zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
        for name in sorted(normalized):
            info = zipfile.ZipInfo(name, date_time=_FIXED_TIME)
            info.compress_type = zipfile.ZIP_DEFLATED
            info.create_system = 3
            info.external_attr = 0o100644 << 16
            archive.writestr(info, normalized[name])
    return output.getvalue()


def inspect_zip(data: bytes) -> Dict[str, str]:
    """Return member names and hashes for verification without extracting."""
    if not isinstance(data, (bytes, bytearray)):
        raise TypeError("zip data must be bytes")
    with zipfile.ZipFile(BytesIO(data), 'r') as archive:
        result = {}
        for info in archive.infolist():
            name = _safe_member_name(info.filename)
            if name in result:
                raise ValueError(f"duplicate archive member: {name}")
            if info.is_dir() or ((info.external_attr >> 16) & 0o170000) == 0o120000:
                raise ValueError(f"unsupported archive member type: {name}")
            result[name] = sha256(archive.read(info)).hexdigest()
        return result
