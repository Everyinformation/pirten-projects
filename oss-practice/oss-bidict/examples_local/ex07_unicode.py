# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at http://mozilla.org/MPL/2.0/.

"""用中文站名和带声调的拼音演示 Unicode 规范化与双向查询。"""

import sys
from pathlib import Path
from unicodedata import normalize

# 直接运行脚本时，优先导入项目根目录下的 bidict。
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from bidict import ValueDuplicationError
from bidict import bidict


def main() -> None:
    stations = bidict({'星河站': normalize('NFC', 'Xīnghé')})
    stored = stations['星河站']
    print('中文站名查拼音 星河站 →', stored)

    # 输入末尾的 é 由字母 e 和组合重音符 U+0301 两个码点组成。
    query = 'Xīnghe\u0301'
    print(f'已存 {stored}（{len(stored)} 个码点），输入 {query}（{len(query)} 个码点）')
    assert query not in stations.inverse
    print('直接反查 →', stations.inverse.get(query, '未找到'))

    pinyin = normalize('NFC', query)
    assert pinyin == stored
    assert stations.inverse[pinyin] == '星河站'
    print('NFC 规范化后反查 →', stations.inverse[pinyin])

    # “星禾”和“星河”同音，同一个拼音不能同时指向两个站名。
    try:
        stations.put('星禾站', pinyin)
    except ValueDuplicationError as exc:
        print('添加同音站名 星禾站 →', type(exc).__name__)
    else:
        raise AssertionError('同音站名应触发值冲突')

    assert '星禾站' not in stations
    assert stations.inverse[pinyin] == '星河站'


if __name__ == '__main__':
    main()
