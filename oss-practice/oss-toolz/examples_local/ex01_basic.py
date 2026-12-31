"""用同一组单词演示函数组合、去重、计数和分组。"""

import sys
from pathlib import Path

# 直接运行脚本时，优先加载项目根目录下的 toolz。
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from toolz import compose, curry, frequencies, groupby, unique, valmap


def main():
    # compose 从右向左执行，先转小写，再按空白拆词。
    split_words = compose(str.split, str.lower)
    words = split_words("Cat ox dog CAT")
    print("单词", words)
    print("按首次出现顺序去重", list(unique(words)))
    print("词频", frequencies(words))

    # 先用 curry 固定分组规则，再传入单词列表。
    by_length = curry(groupby)(len)
    groups = by_length(words)
    print("按词长分组", groups)
    print("各组数量", valmap(len, groups))


if __name__ == "__main__":
    main()
