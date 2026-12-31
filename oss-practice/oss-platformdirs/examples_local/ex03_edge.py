"""观察空应用名、特殊字符和非法路径对用户数据目录的影响。"""

import sys
from pathlib import Path
from types import ModuleType


def main() -> None:
    from platformdirs import user_data_path

    # 即使传入了版本号，应用名为空时也只返回基础目录。
    base = user_data_path()
    for name in (None, ""):
        path = user_data_path(name, version="2.0")
        print(f"appname={name!r} -> {path}")
        assert path == base

    # 中文、空格和 # 会原样保留。关闭作者目录，方便比较路径。
    name = "示例 应用 #1"
    path = user_data_path(name, appauthor=False, version="2.0")
    print(f"appname={name!r} -> {path}")
    assert path == base / name / "2.0"

    # 分别尝试父目录路径、绝对路径和含空字节的名字。
    for name in ("../MyApp", "/MyApp", "My\x00App"):
        try:
            user_data_path(name)
        except ValueError as error:
            print(f"appname={name!r} -> ValueError: {error}")
        else:
            raise AssertionError(f"预期 {name!r} 会触发 ValueError")


if __name__ == "__main__":
    # 从本项目的 src 导入。未构建时，仅在内存中补齐构建工具生成的版本信息。
    src = Path(__file__).resolve().parents[1] / "src"
    sys.path.insert(0, str(src))
    if not (src / "platformdirs" / "version.py").is_file():
        version = ModuleType("platformdirs.version")
        version.__version__ = "0+local"
        version.__version_tuple__ = (0, "local")
        sys.modules[version.__name__] = version
    main()
