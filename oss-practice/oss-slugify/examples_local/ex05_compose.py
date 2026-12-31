"""用 csv、io 和 slugify 给文章清单添加 slug 列。"""

import csv
import sys
from io import StringIO
from pathlib import Path

# 直接运行脚本时，优先导入本项目的 slugify 包。
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from slugify import slugify


def add_slug_column(articles_csv: str) -> str:
    rows = csv.DictReader(StringIO(articles_csv, newline=""))
    output = StringIO(newline="")
    writer = csv.DictWriter(output, fieldnames=["id", "title", "slug"], lineterminator="\n")
    writer.writeheader()
    for row in rows:
        row["slug"] = slugify(row["title"], allow_unicode=True)
        writer.writerow(row)
    return output.getvalue()


if __name__ == "__main__":
    articles = """id,title
1,"Hello, World!"
2,Python 入门
3,CSV & JSON
"""
    print(add_slug_column(articles), end="")
