"""用本地 pycodestyle 检查一行 Python 代码。"""

import sys
from pathlib import Path


def main():
    # 优先导入项目根目录的 pycodestyle.py，跳过个人配置。
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    import pycodestyle
    pycodestyle.USER_CONFIG = None

    checker = pycodestyle.Checker(filename="example.py", lines=["x=1\n"])
    count = checker.check_all()
    print(f"问题总数：{count}")


if __name__ == "__main__":
    main()
