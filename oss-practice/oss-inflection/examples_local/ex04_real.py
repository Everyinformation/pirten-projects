"""从商品目录的模型名和 API 字段名生成 Markdown 数据字典。"""

import sys
from pathlib import Path

# 直接运行脚本时，优先从项目根目录导入本地包。
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import inflection


def render_dictionary(model, fields):
    """列出 API 字段、数据库列名和后台界面标签的对应关系。"""
    lines = [
        f"## {inflection.titleize(model)} (`{inflection.tableize(model)}`)",
        "",
        "| API 字段 | 数据库列名 | 界面标签 |",
        "| --- | --- | --- |",
    ]
    for field in fields:
        column = inflection.underscore(field)
        label = inflection.humanize(column)
        lines.append(f"| `{field}` | `{column}` | {label} |")
    return "\n".join(lines)


if __name__ == "__main__":
    fields = ["categoryName", "parentCategoryId", "displayOrder", "isActive"]
    print(render_dictionary("ProductCategory", fields))
