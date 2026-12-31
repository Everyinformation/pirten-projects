"""用 urllib3 和标准库逐行读取 gzip 压缩的 CSV，按类别汇总销量。"""

import csv
import gzip
import io
import sys
from collections import Counter
from pathlib import Path


def sales_by_category(response):
    totals = Counter()
    # 由文本流管理关闭时机，将换行符交给 CSV 解析器处理。
    response.auto_close = False
    with io.TextIOWrapper(response, encoding="utf-8", newline="") as text:
        for row in csv.DictReader(text):
            totals[row["类别"]] += int(row["销量"])
    return totals


def main():
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from ex01_basic import load_local_urllib3

    urllib3 = load_local_urllib3()

    # 在内存中构造报表响应。首件商品名中的逗号属于字段内容。
    report = (
        "类别,商品,销量\r\n"
        '文具,"记号笔,蓝色",8\r\n'
        "收纳,文件夹,6\r\n"
        "文具,便签本,5\r\n"
        "收纳,资料盒,3\r\n"
    )
    response = urllib3.HTTPResponse(
        body=io.BytesIO(gzip.compress(report.encode("utf-8"))),
        status=200,
        headers={"Content-Type": "text/csv; charset=utf-8", "Content-Encoding": "gzip"},
        preload_content=False,
    )
    totals = sales_by_category(response)
    assert totals == {"文具": 13, "收纳": 9}
    assert response.closed

    print("按类别汇总销量")
    for category, quantity in totals.most_common():
        print(f"{category}  {quantity} 件")
    print(f"合计 {totals.total()} 件")


if __name__ == "__main__":
    main()
