"""演示中文字符串排序和 Unicode 规范化对去重的影响。"""

import sys
from pathlib import Path
from unicodedata import normalize

# 优先加载本项目 src 目录中的 sortedcontainers。
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))

from sortedcontainers import SortedList, SortedSet


def nfc(text):
    return normalize('NFC', text)


def main():
    # Python 默认按 Unicode 码点逐个比较字符串。
    teas = SortedList(['绿茶', '红茶拿铁', '乌龙茶', '红茶', '白茶'])
    selected = list(teas.irange('红茶', '绿茶', inclusive=(True, False)))
    print('茶名默认顺序', list(teas))
    print('从红茶到绿茶（不含绿茶）', selected)
    assert list(teas) == ['乌龙茶', '白茶', '红茶', '红茶拿铁', '绿茶']
    assert selected == ['红茶', '红茶拿铁']

    # 同一个 é 可以写成单个码点，也可以由 e 和组合重音符组成。
    names = ['Café', 'Cafe\u0301']
    for name in names:
        print(name, ' '.join(f'U+{ord(char):04X}' for char in name))

    # key 只决定排序。要合并规范等价的名称，先规范化再放入集合。
    by_key = SortedSet(names, key=nfc)
    normalized = SortedSet(nfc(name) for name in names)
    print('仅用 NFC 排序时的条目数', len(by_key))
    print('先做 NFC 规范化再去重', list(normalized))
    assert len(by_key) == 2
    assert list(normalized) == ['Café']


if __name__ == '__main__':
    main()
