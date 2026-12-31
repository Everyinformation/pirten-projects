"""用中文变量名渲染 Unicode 文本，比较 NFC 规范化前后的码位数。"""

import sys
import unicodedata
from pathlib import Path


def nfc(text):
    return unicodedata.normalize("NFC", text)


if __name__ == "__main__":
    # 优先使用本项目的 Jinja。未安装 MarkupSafe 时，可从同级源码目录加载。
    root = Path(__file__).resolve().parents[1]
    sys.path.insert(0, str(root / "src"))
    sys.path.append(str(root.parent / "oss-markupsafe" / "src"))

    from jinja2 import Environment, StrictUndefined

    env = Environment(undefined=StrictUndefined)
    env.filters["nfc"] = nfc
    template = env.from_string(
        "{% set 规范文本 = 文本|nfc %}"
        "{{ 文本 }}（{{ 文本|length }}）→ {{ 规范文本 }}（{{ 规范文本|length }}）"
    )

    # 括号内是码位数。组合重音和零宽连接符都各占一个码位。
    samples = [
        ("中文", "铅笔", "铅笔（2）→ 铅笔（2）"),
        ("单个表情", "📚", "📚（1）→ 📚（1）"),
        ("组合表情", "👩\u200d💻", "👩‍💻（3）→ 👩‍💻（3）"),
        ("组合重音", "e\u0301", "e\u0301（2）→ é（1）"),
    ]
    for label, text, expected in samples:
        result = template.render(文本=text)
        assert result == expected, (label, result)
        print(f"{label}：{result}")
