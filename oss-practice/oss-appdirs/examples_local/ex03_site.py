"""比较 multipath 对共享数据目录和共享配置目录的影响。"""

import sys
from pathlib import Path

# 直接运行脚本时，优先导入项目根目录中的 appdirs.py。
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import appdirs


def main():
    appname = "MyApp"
    for get_dir in (appdirs.site_data_dir, appdirs.site_config_dir):
        for multipath in (False, True):
            path = get_dir(appname=appname, multipath=multipath)
            print(f"{get_dir.__name__}(multipath={multipath}) -> {path}")


if __name__ == "__main__":
    main()
