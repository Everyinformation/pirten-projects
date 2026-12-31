"""用一个 AppDirs 实例查询所有用户目录和共享目录。"""

import sys
from pathlib import Path

# 直接运行脚本时，优先导入项目根目录中的 appdirs.py。
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import appdirs


def main():
    dirs = appdirs.AppDirs(
        appname="MyApp", appauthor="MyCompany", version="1.0", multipath=True
    )

    print("user_data_dir:", dirs.user_data_dir)
    print("user_config_dir:", dirs.user_config_dir)
    print("user_cache_dir:", dirs.user_cache_dir)
    print("user_state_dir:", dirs.user_state_dir)
    print("user_log_dir:", dirs.user_log_dir)
    print("site_data_dir:", dirs.site_data_dir)
    print("site_config_dir:", dirs.site_config_dir)


if __name__ == "__main__":
    main()
