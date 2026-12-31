"""用 Jinja 模板把一个变量渲染成文本。"""

import sys
from pathlib import Path

if __name__ == "__main__":
    # 优先使用本项目的 Jinja。未安装 MarkupSafe 时，可从同级源码目录加载。
    root = Path(__file__).resolve().parents[1]
    sys.path.insert(0, str(root / "src"))
    sys.path.append(str(root.parent / "oss-markupsafe" / "src"))

    from jinja2 import Template

    template = Template("Hello, {{ name }}!")
    print(template.render(name="Jinja"))
