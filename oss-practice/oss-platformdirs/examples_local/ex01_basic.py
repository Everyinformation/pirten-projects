"""用 platformdirs 查询应用目录，拼出配置文件路径。"""

import sys
from pathlib import Path
from types import ModuleType


def main() -> None:
    from platformdirs import PlatformDirs, user_data_dir

    # 查一个目录时，直接调用函数。
    print("user_data_dir =", user_data_dir("MyApp", "MyCompany"))

    # 查多个目录时，复用同一个实例。
    dirs = PlatformDirs("MyApp", "MyCompany")
    print("user_config_dir =", dirs.user_config_dir)
    print("user_cache_dir =", dirs.user_cache_dir)
    print("user_state_dir =", dirs.user_state_dir)
    print("user_log_dir =", dirs.user_log_dir)

    # *_path 返回 Path，可以用 / 拼接文件名。这里只计算路径。
    print("config_file =", dirs.user_config_path / "settings.toml")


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
