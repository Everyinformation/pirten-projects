"""用 search 在指定范围内查找第一个匹配项。"""

import sys
from pathlib import Path

# 直接运行脚本时，优先导入项目根目录下的 parse。
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import parse


def main():
    text = "items=3 | ITEMS=12 | items=25"
    template = "items={count:d}"
    start = text.index("ITEMS")
    stop = text.rindex("items")

    first = parse.search(template, text)
    middle = parse.search(template, text, pos=start, endpos=stop)
    strict = parse.search(template, text, pos=start, endpos=stop, case_sensitive=True)
    later = parse.search(template, text, pos=start, case_sensitive=True)

    assert first["count"] == 3
    assert middle["count"] == 12
    assert strict is None
    assert later["count"] == 25

    print("全文首次匹配", first["count"])
    print("只查中间一项", middle["count"])
    print("只查中间一项，区分大小写", strict)
    print("从中间查到末尾，区分大小写", later["count"])


if __name__ == "__main__":
    main()
