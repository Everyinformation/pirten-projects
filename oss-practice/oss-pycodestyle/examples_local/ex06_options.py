"""对比闭括号缩进、注释行长和报告行号偏移三个选项。"""

import sys
from pathlib import Path


SOURCE = """# Keep the newest orders first.
orders = [
    102,
    101,
]
"""


def check(guide, *, line_offset=0):
    lines = SOURCE.splitlines(keepends=True)
    count = guide.input_file("orders.py", lines=lines, line_offset=line_offset)
    print(f"问题总数：{count}")


def main():
    # 使用项目根目录的 pycodestyle.py，跳过个人配置。
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    import pycodestyle
    pycodestyle.USER_CONFIG = None

    print("默认设置")
    check(pycodestyle.StyleGuide())

    print("hang_closing=True")
    check(pycodestyle.StyleGuide(hang_closing=True))

    print("max_doc_length=24")
    check(pycodestyle.StyleGuide(max_doc_length=24))

    # 假设这段代码来自原文件的第 41 行。
    print("同时启用两项检查，line_offset=40")
    guide = pycodestyle.StyleGuide(hang_closing=True, max_doc_length=24)
    check(guide, line_offset=40)


if __name__ == "__main__":
    main()
