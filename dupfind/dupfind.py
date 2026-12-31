import argparse
import hashlib
import json
import sys
from collections import defaultdict
from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path
from stat import S_ISDIR, S_ISREG
from typing import TypedDict


_KEEP_CHOICES = ("first", "newest", "oldest")
_DEFAULT_CHUNK = 1024 * 1024


class FileError(TypedDict):
    path: str
    operation: str
    error: str


def _record_error(
    errors: list[FileError] | None, path: Path, operation: str, exc: OSError
) -> None:
    if errors is not None:
        message = f"{type(exc).__name__} {exc.strerror or exc}".rstrip()
        errors.append({"path": str(path), "operation": operation, "error": message})


def scan_files(
    root: str | Path,
    follow_symlinks: bool = False,
    *,
    errors: list[FileError] | None = None,
) -> list[tuple[Path, int]]:
    """递归列出普通文件的路径和字节数。默认跳过符号链接，始终跳过断链。

    无法访问的条目会跳过。传入 errors 列表可收集路径、失败操作和错误信息。
    """
    root = Path(root)
    files = []
    pending = [(root, frozenset())]
    while pending:
        path, ancestors = pending.pop()
        try:
            info = path.stat(follow_symlinks=follow_symlinks)
        except OSError as exc:
            _record_error(errors, path, "stat", exc)
            continue

        if S_ISREG(info.st_mode) and path != root:
            files.append((path, info.st_size))
        if not S_ISDIR(info.st_mode):
            continue

        if follow_symlinks:
            # 只检查当前路径的祖先，保留从其他路径访问同一目录的链接。
            identity = (info.st_dev, info.st_ino)
            if identity in ancestors:
                continue
            ancestors = ancestors | {identity}

        try:
            pending.extend((child, ancestors) for child in path.iterdir())
        except OSError as exc:
            _record_error(errors, path, "iterdir", exc)
    return files


def _validate_chunk(chunk: int) -> None:
    if not isinstance(chunk, int) or isinstance(chunk, bool) or chunk <= 0:
        raise ValueError("chunk 必须是正整数（字节）")


def _sha256(path: Path, chunk: int = _DEFAULT_CHUNK) -> bytes:
    """每次最多读取 chunk 字节，增量计算 SHA-256。"""
    _validate_chunk(chunk)
    digest = hashlib.sha256()
    with path.open("rb") as file:
        while block := file.read(chunk):
            digest.update(block)
            # 在下一次 read 分配新块前释放当前块。
            del block
    return digest.digest()


def human_bytes(size: int) -> str:
    """按 1024 进制显示字节数，KB 及以上保留两位小数，最大单位为 GB。"""
    for scale, unit in ((1024**3, "GB"), (1024**2, "MB"), (1024, "KB")):
        if size >= scale:
            return f"{size / scale:.2f} {unit}"
    return f"{size} B"


@dataclass
class _FileLinks:
    paths: list[Path]
    nlink: int


@dataclass
class _DuplicateGroup:
    size: int
    digest: bytes
    paths: list[Path]
    keep: Path
    files: list[_FileLinks]

    @property
    def duplicates(self) -> list[Path]:
        return [path for path in self.paths if path != self.keep]

    @property
    def hardlinks(self) -> list[_FileLinks]:
        return [file for file in self.files if file.nlink > 1]

    @property
    def reclaimable(self) -> int:
        """每个 inode 只计一次，保留项和仍有其他链接的文件不计入。"""
        return self.size * sum(
            1 for file in self.files
            if self.keep not in file.paths and len(file.paths) == file.nlink
        )


def _build_group(
    size: int,
    digest: bytes,
    paths: list[Path],
    keep: str,
    errors: list[FileError] | None,
) -> _DuplicateGroup | None:
    # 在哈希匹配后查询当前链接数和修改时间。不同设备可能有相同的 inode 编号。
    files: dict[tuple[int, int] | Path, _FileLinks] = {}
    mtimes = {}
    for path in sorted(paths, key=str):
        try:
            info = path.stat()
        except OSError as exc:
            _record_error(errors, path, "stat" if keep == "first" else "mtime", exc)
            continue
        mtimes[path] = info.st_mtime_ns
        identity = (info.st_dev, info.st_ino) if info.st_ino else path
        if identity not in files:
            files[identity] = _FileLinks([], info.st_nlink)
        files[identity].paths.append(path)

    matches = list(mtimes)
    if len(matches) < 2:
        return None
    preferred = matches[0]
    if keep != "first":
        # 修改时间相同时，min 和 max 均选字典序第一项。
        select = max if keep == "newest" else min
        preferred = select(matches, key=mtimes.__getitem__)
    return _DuplicateGroup(size, digest, matches, preferred, list(files.values()))


def find_duplicates(
    root: str | Path,
    min_size: int = 0,
    include_empty: bool = False,
    include_exts: Iterable[str] | None = None,
    follow_symlinks: bool = False,
    keep: str = "first",
    *,
    chunk: int = _DEFAULT_CHUNK,
    errors: list[FileError] | None = None,
) -> list[list[Path]]:
    """按文件大小和 SHA-256 分组，只返回包含至少两个文件的路径组。

    min_size 是非负的字节数下限，包含边界值。
    仅当 include_empty 为 True 且 min_size 为 0 时才计入空文件。
    include_exts 接受单个扩展名或多个扩展名，忽略大小写和前导点。
    只匹配文件名的最后一个后缀。None 表示不限，空集合不匹配任何文件。
    follow_symlinks 为 True 时跟随文件和目录链接，结果保留链接路径。
    每组首项为建议保留的路径，其他项为重复副本。默认按路径字符串字典序
    选第一项，newest 和 oldest 按修改时间选择，时间相同时按字典序选择。
    同一文件的硬链接路径全部保留，命令行报告会标记这些路径。
    chunk 为计算哈希时每次读取的字节数，默认 1 MiB。
    传入 errors 列表可收集扫描、读取和查询修改时间时遇到的文件系统错误。
    """
    groups = _find_duplicate_groups(
        root,
        min_size=min_size,
        include_empty=include_empty,
        include_exts=include_exts,
        follow_symlinks=follow_symlinks,
        keep=keep,
        chunk=chunk,
        errors=errors,
    )
    return [[group.keep, *group.duplicates] for group in groups]


def _find_duplicate_groups(
    root: str | Path,
    *,
    min_size: int = 0,
    include_empty: bool = False,
    include_exts: Iterable[str] | None = None,
    follow_symlinks: bool = False,
    keep: str = "first",
    chunk: int = _DEFAULT_CHUNK,
    errors: list[FileError] | None = None,
) -> list[_DuplicateGroup]:
    _validate_chunk(chunk)
    if min_size < 0:
        raise ValueError("min_size 不能为负数")
    if keep not in _KEEP_CHOICES:
        raise ValueError(f"keep 必须是 {', '.join(_KEEP_CHOICES)} 之一")

    allowed_exts = None
    if include_exts is not None:
        if isinstance(include_exts, str):
            include_exts = (include_exts,)
        allowed_exts = {"." + ext.removeprefix(".").casefold() for ext in include_exts}

    by_size: dict[int, list[Path]] = defaultdict(list)
    for path, size in scan_files(root, follow_symlinks=follow_symlinks, errors=errors):
        if size < min_size or (size == 0 and not include_empty):
            continue
        if allowed_exts is not None and path.suffix.casefold() not in allowed_exts:
            continue
        by_size[size].append(path)

    duplicates = []
    for size, paths in by_size.items():
        if len(paths) < 2:
            continue
        by_hash: dict[bytes, list[Path]] = defaultdict(list)
        for path in paths:
            try:
                digest = _sha256(path, chunk=chunk)
            except OSError as exc:
                _record_error(errors, path, "read", exc)
                continue
            by_hash[digest].append(path)
        for digest, matches in by_hash.items():
            if len(matches) < 2:
                continue
            group = _build_group(size, digest, matches, keep, errors)
            if group is not None:
                duplicates.append(group)
    return duplicates


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="递归查找目录中内容相同的文件。")
    parser.add_argument("path", metavar="PATH", type=Path, help="要扫描的目录")
    parser.add_argument("--json", action="store_true", help="以 JSON 格式输出重复组")
    parser.add_argument(
        "--keep",
        choices=_KEEP_CHOICES,
        default="first",
        help="仅提供保留建议。first 按路径字典序（默认），newest 选最新修改，oldest 选最早修改",
    )
    args = parser.parse_args(argv)
    errors: list[FileError] = []
    groups = []
    try:
        root_info = args.path.stat()
    except (FileNotFoundError, NotADirectoryError):
        parser.error(f"PATH 必须是已存在的目录，收到 {args.path}")
    except OSError as exc:
        _record_error(errors, args.path, "stat", exc)
    else:
        if not S_ISDIR(root_info.st_mode):
            parser.error(f"PATH 必须是目录，收到 {args.path}")
        groups = _find_duplicate_groups(args.path, keep=args.keep, errors=errors)
    groups.sort(key=lambda group: str(group.paths[0]))
    total_reclaimable = sum(group.reclaimable for group in groups)

    if args.json:
        records = []
        for group in groups:
            record = {
                "size": group.size,
                "size_human": human_bytes(group.size),
                "hash": group.digest.hex(),
                "paths": [str(path) for path in group.paths],
                "keep": str(group.keep),
                "duplicates": [str(path) for path in group.duplicates],
                "reclaimable": group.reclaimable,
                "reclaimable_human": human_bytes(group.reclaimable),
            }
            if group.hardlinks:
                record["hardlinks"] = [
                    {"paths": [str(path) for path in links.paths], "nlink": links.nlink}
                    for links in group.hardlinks
                ]
            records.append(record)
        report = {
            "groups": records,
            "total_reclaimable": total_reclaimable,
            "total_reclaimable_human": human_bytes(total_reclaimable),
        }
        if errors:
            report["errors"] = errors
        print(json.dumps(report, ensure_ascii=False, indent=2))
        return 0

    if errors:
        print(f"扫描结果不完整，遇到 {len(errors)} 个错误。", file=sys.stderr)
        for item in errors:
            print(
                f"  {item['path']}  ({item['operation']})  {item['error']}",
                file=sys.stderr,
            )

    if not groups:
        print("在已检查的文件中未发现重复文件。" if errors else "未发现重复文件。")

    for number, group in enumerate(groups, start=1):
        print(f"重复组 {number}（可回收 {human_bytes(group.reclaimable)}）")
        file_size = human_bytes(group.size)
        labels = {}
        for index, links in enumerate(group.hardlinks, start=1):
            label = f"硬链接组 {index}"
            if len(links.paths) < links.nlink:
                label += f"（仅找到 {len(links.paths)}/{links.nlink} 个路径）"
            for path in links.paths:
                labels[path] = label
        for path in [group.keep, *group.duplicates]:
            label = labels.get(path, "重复副本")
            if path == group.keep:
                label = f"建议保留（{label}）" if path in labels else "建议保留"
            print(f"  {label}  {path}  ({file_size})")
    print(f"可回收空间总计 {human_bytes(total_reclaimable)}")
    return 0


if __name__ == "__main__":
    # 命令行报告统一使用 UTF-8，确保中文路径在管道和重定向中完整输出。
    sys.stdout.reconfigure(encoding="utf-8", errors=sys.stdout.errors)
    sys.stderr.reconfigure(encoding="utf-8", errors=sys.stderr.errors)
    raise SystemExit(main())
