"""在 Linux 上对比 appdirs、固定默认路径和手工读取 XDG 的写法。"""

import os
import sys
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import appdirs


def compare_paths(appname):
    home = Path.home()
    for get_dir, variable, default in (
        (appdirs.user_data_dir, "XDG_DATA_HOME", home / ".local" / "share"),
        (appdirs.user_config_dir, "XDG_CONFIG_HOME", home / ".config"),
        (appdirs.user_cache_dir, "XDG_CACHE_HOME", home / ".cache"),
        (appdirs.user_state_dir, "XDG_STATE_HOME", home / ".local" / "state"),
    ):
        library = Path(get_dir(appname))
        fixed = default / appname
        manual = Path(os.environ.get(variable, default)) / appname

        print(f"{get_dir.__name__} ({variable})")
        print(f"  appdirs       {library}")
        print(f"  固定默认目录  {fixed}")
        print(f"  手工读取 XDG  {manual}")
        if library != manual:
            raise ValueError(f"{get_dir.__name__} 与手工读取 XDG 的结果不一致")


def main():
    if not appdirs.system.startswith("linux"):
        print("此示例仅对比 Linux 的 XDG 路径。")
        return

    with patch.dict(os.environ, {"HOME": "/tmp/appdirs-demo-home"}, clear=True):
        print("未设置 XDG 环境变量")
        compare_paths("MyApp")

        os.environ.update(
            XDG_DATA_HOME="/tmp/xdg/data",
            XDG_CONFIG_HOME="/tmp/xdg/config",
            XDG_CACHE_HOME="/tmp/xdg/cache",
            XDG_STATE_HOME="/tmp/xdg/state",
        )
        print("\n自定义 XDG 目录")
        compare_paths("MyApp")


if __name__ == "__main__":
    main()
