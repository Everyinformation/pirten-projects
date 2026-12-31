"""观察空输入、特殊字符和错误的依赖声明如何被处理。"""

import sys
from pathlib import Path


def main() -> None:
    sys.dont_write_bytecode = True
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

    from packaging.requirements import InvalidRequirement, Requirement
    from packaging.specifiers import SpecifierSet
    from packaging.utils import InvalidName, canonicalize_name
    from packaging.version import InvalidVersion, Version

    # 空约束允许所有正式版，互相矛盾的约束则没有匹配项。
    candidates = ["1.0", "2.0"]
    for spec in ("", ">=2,<1"):
        matches = list(SpecifierSet(spec).filter(candidates))
        print(f"SpecifierSet({spec!r}).filter({candidates}) -> {matches}")

    # 版本号不能为空，但允许前缀 v 和本地版本标记。
    for raw in ("", "v1.0+Build_01"):
        try:
            version = Version(raw)
        except InvalidVersion as exc:
            print(f"Version({raw!r}) -> {type(exc).__name__}: {exc}")
        else:
            print(f"Version({raw!r}) -> {version}")

    # 开启校验，区分可合并的分隔符和非法字符。
    for name in ("Demo._-Pkg", "demo!pkg"):
        try:
            normalized = canonicalize_name(name, validate=True)
        except InvalidName as exc:
            print(f"包名 {name!r} -> {type(exc).__name__}: {exc}")
        else:
            print(f"包名 {name!r} -> {normalized}")

    # 两个可选功能之间少了逗号，异常会标出错误位置。
    try:
        Requirement("demo[fast slow]>=1")
    except InvalidRequirement as exc:
        print(f"{type(exc).__name__}: {exc}")


if __name__ == "__main__":
    main()
