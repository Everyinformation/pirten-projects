"""打印当前平台上 MyApp 的四个用户目录。"""

import sys
from pathlib import Path

# 直接运行脚本时，优先导入项目根目录中的 appdirs.py。
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import appdirs


def main():
    appname = "MyApp"
    for get_dir in (
        appdirs.user_data_dir,
        appdirs.user_config_dir,
        appdirs.user_cache_dir,
        appdirs.user_log_dir,
    ):
        print(f"{get_dir.__name__}: {get_dir(appname=appname)}")


if __name__ == "__main__":
    main()
