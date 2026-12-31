"""按模板名加载 HTML 和纯文本模板，比较自动转义的结果。"""

import sys
from pathlib import Path

if __name__ == "__main__":
    # 优先使用本项目的 Jinja。未安装 MarkupSafe 时，可从同级源码目录加载。
    root = Path(__file__).resolve().parents[1]
    sys.path.insert(0, str(root / "src"))
    sys.path.append(str(root.parent / "oss-markupsafe" / "src"))

    from jinja2 import DictLoader, Environment, select_autoescape

    templates = {
        "note.html": "<p>{{ message }}</p>",
        "note.txt": "{{ message }}",
    }
    env = Environment(
        loader=DictLoader(templates),
        autoescape=select_autoescape(enabled_extensions=("html",), default=False),
    )

    message = "A & B <C>"
    html = env.get_template("note.html").render(message=message)
    plain = env.get_template("note.txt").render(message=message)

    assert html == "<p>A &amp; B &lt;C&gt;</p>"
    assert plain == message
    print(f"note.html -> {html}")
    print(f"note.txt  -> {plain}")
