"""对比空输入、中文源码、缺少末尾换行和括号未闭合的检查结果。"""

import sys
from pathlib import Path


def main():
    # 使用项目根目录的 pycodestyle.py，跳过个人配置。
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    import pycodestyle
    pycodestyle.USER_CONFIG = None

    cases = [
        ("empty.py", ""),
        ("blank.py", "\n"),
        ("unicode.py", '问候 = "你好"\n'),
        ("no_newline.py", '问候 = "你好"'),
        ("unclosed.py", "total = (1 + 2\n"),
    ]
    for filename, source in cases:
        # 保留换行符，让检查器区分空文件、空行和末行缺少换行符。
        lines = source.splitlines(keepends=True)
        checker = pycodestyle.Checker(filename=filename, lines=lines)
        count = checker.check_all()
        print(f"{filename} 问题数：{count}")


if __name__ == "__main__":
    main()
