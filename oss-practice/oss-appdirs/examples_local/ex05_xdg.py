"""对比 Linux 上设置 XDG 环境变量前后的应用目录。"""

import os
import sys
from pathlib import Path
from unittest.mock import patch

# 直接运行脚本时，优先导入项目根目录中的 appdirs.py。
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import appdirs


def print_paths(dirs):
    print("user_data_dir:", dirs.user_data_dir)
    print("user_config_dir:", dirs.user_config_dir)
    print("user_cache_dir:", dirs.user_cache_dir)
    print("user_state_dir:", dirs.user_state_dir)
    print("user_log_dir:", dirs.user_log_dir)
    print("site_data_dir:", dirs.site_data_dir)
    print("site_config_dir:", dirs.site_config_dir)


def main():
    if not appdirs.system.startswith("linux"):
        print("此示例演示 Linux 上的 XDG 目录设置。")
        return

    dirs = appdirs.AppDirs("MyApp", multipath=True)
    # 使用示例主目录，退出 with 后恢复原环境。
    with patch.dict(os.environ, {"HOME": "/tmp/appdirs-demo-home"}, clear=True):
        print("设置前（XDG 默认值）")
        print_paths(dirs)

        print("\n设置以下环境变量")
        settings = {
            "XDG_DATA_HOME": "/tmp/xdg/data",
            "XDG_CONFIG_HOME": "/tmp/xdg/config",
            "XDG_CACHE_HOME": "/tmp/xdg/cache",
            "XDG_STATE_HOME": "/tmp/xdg/state",
            "XDG_DATA_DIRS": "/opt/demo/share:/srv/share",
            "XDG_CONFIG_DIRS": "/opt/demo/xdg:/srv/xdg",
        }
        for name, value in settings.items():
            os.environ[name] = value
            print(f"{name}={value}")

        print("\n设置后（同一个 AppDirs 实例）")
        print_paths(dirs)


if __name__ == "__main__":
    main()
