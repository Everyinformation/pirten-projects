"""根据虚构的文具库存生成一段可嵌入网页的 HTML 补货报告。"""

import sys
from pathlib import Path

REPORT = """<section>
  <h2>文具补货清单</h2>
  <ul>
  {% for row in rows %}
    <li>{{ row.name }}：库存 {{ row.stock }} 件，需补 {{ row.quantity }} 件</li>
  {% else %}
    <li>库存充足，无需补货。</li>
  {% endfor %}
  </ul>
  {% if rows %}
  <p>共 {{ rows|length }} 种，合计补货 {{ rows|sum(attribute="quantity") }} 件。</p>
  {% endif %}
</section>"""


def restock_rows(inventory):
    """只列出库存低于目标的商品，按差额补货。"""
    return [
        {
            "name": item["name"],
            "stock": item["stock"],
            "quantity": item["target"] - item["stock"],
        }
        for item in inventory
        if item["stock"] < item["target"]
    ]


if __name__ == "__main__":
    # 优先使用本项目的 Jinja。未安装 MarkupSafe 时，可从同级源码目录加载。
    root = Path(__file__).resolve().parents[1]
    sys.path.insert(0, str(root / "src"))
    sys.path.append(str(root.parent / "oss-markupsafe" / "src"))

    from jinja2 import Environment, StrictUndefined

    env = Environment(
        autoescape=True,
        undefined=StrictUndefined,
        trim_blocks=True,
        lstrip_blocks=True,
    )
    template = env.from_string(REPORT)
    inventory = [
        {"name": "蓝色中性笔", "stock": 4, "target": 12},
        {"name": "便签纸", "stock": 10, "target": 10},
        {"name": "文件夹（黑 & 白）", "stock": 2, "target": 5},
    ]
    report = template.render(rows=restock_rows(inventory))

    assert "便签纸" not in report
    assert "文件夹（黑 &amp; 白）" in report
    assert "共 2 种，合计补货 11 件" in report
    assert "无需补货" in template.render(rows=[])
    print(report)
