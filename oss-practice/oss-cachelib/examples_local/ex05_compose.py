"""用标准库汇总 CSV 销量，并用 SimpleCache 复用相同数据的汇总结果。"""

import csv
import hashlib
import io
import sys
from collections import Counter
from pathlib import Path

# 优先使用本项目 src 目录下的 CacheLib。
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from cachelib import SimpleCache


def sales_summary(cache: SimpleCache, csv_text: str) -> dict[str, int]:
    # 数据变化后，摘要和缓存键也会随之改变。
    digest = hashlib.sha256(csv_text.encode("utf-8")).hexdigest()
    key = f"sales:{digest}"
    cached = cache.get(key)
    if cached is not None:
        print("命中缓存，复用汇总结果")
        return cached

    print("缓存未命中，解析 CSV")
    totals = Counter()
    for row in csv.DictReader(io.StringIO(csv_text)):
        totals[row["product"]] += int(row["quantity"])

    summary = dict(totals)
    cache.set(key, summary, timeout=60)
    return summary


def main() -> None:
    cache = SimpleCache()
    sales = "product,quantity\n绿茶,3\n红茶,2\n绿茶,4\n"
    print(sales_summary(cache, sales))
    print(sales_summary(cache, sales))

    print("新增一笔红茶销量")
    sales += "红茶,5\n"
    print(sales_summary(cache, sales))


if __name__ == "__main__":
    main()
