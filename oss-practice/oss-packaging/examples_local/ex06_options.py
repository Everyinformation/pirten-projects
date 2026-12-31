"""比较版本规范化、已安装版本检查和压缩标签解析的可选参数。"""

import sys
from pathlib import Path


def main() -> None:
    sys.dont_write_bytecode = True
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

    from packaging.specifiers import SpecifierSet
    from packaging.tags import TooManyTagsError, UnsortedTagsError, parse_tag
    from packaging.utils import canonicalize_version

    raw = "v1.4.0RC1"
    normalized = canonicalize_version(raw, strip_trailing_zero=False)
    print(f"规范化 {raw}")
    print("  默认 ->", canonicalize_version(raw))
    print("  strip_trailing_zero=False ->", normalized)

    # 模拟检查已安装的预发布版，版本范围仍然生效。
    spec = SpecifierSet(">=1,<2", prereleases=False)
    print("检查 >=1,<2，prereleases=False")
    for version in (normalized, "2.1rc1"):
        default = spec.contains(version)
        installed = spec.contains(version, installed=True)
        print(f"  {version}：默认 -> {default}，installed=True -> {installed}")

    # 同一个压缩标签分别触发顺序检查和数量限制。
    compressed = "py3.py2-none-any"
    print(f"解析 {compressed}")
    print("  默认 ->", sorted(map(str, parse_tag(compressed))))
    try:
        parse_tag(compressed, validate_order=True)
    except UnsortedTagsError as exc:
        print("  validate_order=True ->", type(exc).__name__)
    try:
        parse_tag(compressed, limit=1)
    except TooManyTagsError as exc:
        print("  limit=1 ->", type(exc).__name__)


if __name__ == "__main__":
    main()
