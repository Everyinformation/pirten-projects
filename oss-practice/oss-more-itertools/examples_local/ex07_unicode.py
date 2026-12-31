"""提取相邻汉字，并按 Unicode 规范化后的拼音去重。"""

import sys
from pathlib import Path
from unicodedata import normalize


def main():
    # 优先导入本项目根目录下的 more_itertools。
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from more_itertools import sliding_window, unique_everseen

    pairs = sliding_window('茶叶市场', 2)
    print('相邻汉字', [''.join(pair) for pair in pairs])

    # á 可以写成一个码点，也可以写成 a 加组合重音符。
    pinyin = ['chá', 'cha\u0301', 'chā', 'chá']
    print('直接去重', ascii(list(unique_everseen(pinyin))))

    # 只规范化比较用的键，保留首次出现的原文。
    distinct = unique_everseen(pinyin, key=lambda s: normalize('NFC', s))
    print('按 NFC 去重', list(distinct))


if __name__ == '__main__':
    main()
