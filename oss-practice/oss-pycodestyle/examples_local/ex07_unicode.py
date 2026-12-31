"""用中文源码对比 Unicode 码点数、UTF-8 字节数和诊断列号。"""

import sys
from pathlib import Path


def main():
    # 使用项目根目录的 pycodestyle.py，跳过个人配置。
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    import pycodestyle
    pycodestyle.USER_CONFIG = None

    lines = [
        '问候 = "你好"\n',
        '问候 = "你好！"\n',
        '数量=12\n',
    ]
    for number, line in enumerate(lines, start=1):
        text = line.rstrip()
        size = len(text.encode("utf-8"))
        print(f"第 {number} 行：{text}（{len(text)} 个码点，{size} 字节）")

    limit = 9
    print(f"行长上限：{limit} 个码点")
    guide = pycodestyle.StyleGuide(max_line_length=limit)
    count = guide.input_file("unicode_demo.py", lines=lines)
    print(f"问题总数：{count}")


if __name__ == "__main__":
    main()
