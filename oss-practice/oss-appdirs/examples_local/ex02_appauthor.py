"""比较 appauthor 和 version 对用户数据目录的影响。"""

import sys
from pathlib import Path

# 直接运行脚本时，优先导入项目根目录中的 appdirs.py。
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import appdirs


def main():
    appname = "MyApp"
    print(f"user_data_dir(appname={appname!r})")
    # 前三组只改变作者，后三组固定作者并比较版本。
    for appauthor, version in (
        (None, None),
        (False, None),
        ("MyCompany", None),
        ("MyCompany", "1.0"),
        ("MyCompany", "2.0"),
    ):
        path = appdirs.user_data_dir(
            appname=appname, appauthor=appauthor, version=version
        )
        print(f"appauthor={appauthor!r}, version={version!r} -> {path}")


if __name__ == "__main__":
    main()
