"""用 version 和 multipath 查看应用数据目录的搜索顺序。"""

import sys
from pathlib import Path
from types import ModuleType


def main() -> None:
    from platformdirs import PlatformDirs, site_data_dir

    # 默认只返回第一个共享目录。version 用来区分应用版本。
    first = site_data_dir("MyApp", version="2.0")
    print("site_data_dir (multipath=False) =", first)

    # 支持多个共享目录时，*_dir 可以返回多个位置，*_path 仍只取第一项。
    dirs = PlatformDirs("MyApp", version="2.0", multipath=True)
    print("site_data_dir (multipath=True)  =", dirs.site_data_dir)
    print("site_data_path =", dirs.site_data_path)
    assert dirs.site_data_path == Path(first)

    # 逐个获取 Path，包含用户目录和共享目录。
    for index, path in enumerate(dirs.iter_data_paths(), start=1):
        print(f"iter_data_paths [{index}] = {path}")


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
