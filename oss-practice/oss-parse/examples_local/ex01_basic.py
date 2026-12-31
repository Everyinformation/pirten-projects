"""用 parse 从一行文本中提取批次名称和数量。"""

import sys
from pathlib import Path

# 直接运行脚本时，优先导入项目根目录下的 parse。
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import parse


def main():
    template = "{} items={count:d}"
    result = parse.parse(template, "batch items=12")
    print("解析结果", result)
    print("匿名字段", result[0])
    print("命名字段", result["count"], type(result["count"]).__name__)
    print("数量不匹配", parse.parse(template, "batch items=many"))


if __name__ == "__main__":
    main()
