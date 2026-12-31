"""统计出现次数最多的词，以 JSON 输出。省略单词时使用示例数据。

Usage:
  ex05_compose.py [options] [--] [<word>...]

Options:
  -i --ignore-case  忽略大小写
  -n --top=N        最多显示多少个词 [default: 3]
  -h --help         显示帮助
"""

import json
import sys
from collections import Counter
from pathlib import Path


SAMPLE = ["Python", "测试", "python", "测试", "Python"]


if __name__ == "__main__":
    # 优先使用项目根目录中的 docopt.py。
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from docopt import docopt

    args = docopt(__doc__)
    try:
        limit = int(args["--top"])
        if limit < 1:
            raise ValueError
    except ValueError:
        sys.exit("--top 必须是正整数")

    words = args["<word>"] or SAMPLE
    if args["--ignore-case"]:
        words = [word.casefold() for word in words]
    counts = Counter(words)
    print(json.dumps(dict(counts.most_common(limit)), ensure_ascii=False))
