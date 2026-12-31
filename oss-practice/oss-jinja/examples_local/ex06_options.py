"""逐项调整 Jinja 的缩进和换行选项，比较同一份模板的输出。"""

import sys
from pathlib import Path

SOURCE = """清单
  {% if item %}
  - {{ item }}
  {% endif %}
结束
"""


def show(label, env, expected):
    text = env.from_string(SOURCE).render(item="铅笔")
    assert text == expected, (label, text)
    # 用 repr 显示空行、不同的换行符和末尾换行。
    print(f"{label} -> {text!r}")


if __name__ == "__main__":
    # 优先使用本项目的 Jinja。未安装 MarkupSafe 时，可从同级源码目录加载。
    root = Path(__file__).resolve().parents[1]
    sys.path.insert(0, str(root / "src"))
    sys.path.append(str(root.parent / "oss-markupsafe" / "src"))

    from jinja2 import Environment

    # 每次用 overlay 保留上一组设置，只改变一个选项。
    base = Environment()
    stripped = base.overlay(lstrip_blocks=True)
    trimmed = stripped.overlay(trim_blocks=True)
    trailing = trimmed.overlay(keep_trailing_newline=True)
    crlf = trailing.overlay(newline_sequence="\r\n")

    show("默认", base, "清单\n  \n  - 铅笔\n  \n结束")
    show("+ lstrip_blocks", stripped, "清单\n\n  - 铅笔\n\n结束")
    show("+ trim_blocks", trimmed, "清单\n  - 铅笔\n结束")
    show("+ keep_trailing_newline", trailing, "清单\n  - 铅笔\n结束\n")
    show("+ newline_sequence=CRLF", crlf, "清单\r\n  - 铅笔\r\n结束\r\n")
