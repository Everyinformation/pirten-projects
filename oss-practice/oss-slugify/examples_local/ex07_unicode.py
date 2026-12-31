"""用 Unicode 模式处理中文标题和中英文混排文本。"""

import sys
from pathlib import Path

# 直接运行脚本时，优先导入本项目的 slugify 包。
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from slugify import slugify


if __name__ == "__main__":
    titles = [
        "你好，世界！",
        "Python入门指南",
        "Python 入门 指南",
        "Ｐｙｔｈｏｎ ３：入门",
        "中文\u200b标题",  # 两个词之间有零宽空格。
        "读书📚笔记",
    ]
    for title in titles:
        # 用 !r 让输入中的零宽空格在输出中可见。
        print(f"{title!r} -> {slugify(title, allow_unicode=True)}")
