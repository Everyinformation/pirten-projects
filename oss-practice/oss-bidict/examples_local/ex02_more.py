# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at http://mozilla.org/MPL/2.0/.

"""用 putall 和 OnDup 批量更新货位，确保每种水果只占一个货位。"""

import sys
from pathlib import Path

# 直接运行脚本时，优先导入项目根目录下的 bidict。
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from bidict import DROP_NEW
from bidict import DROP_OLD
from bidict import OnDup
from bidict import bidict


def main() -> None:
    shelves = bidict({'A1': '苹果'})
    incoming = [('A1', '梨'), ('B1', '梨'), ('B2', '葡萄')]
    print('原有货位', dict(shelves))
    print('本批记录', incoming)

    # 货位重复时替换原来的水果，水果重复时保留先登记的货位。
    shelves.putall(incoming, on_dup=OnDup(key=DROP_OLD, val=DROP_NEW))

    assert shelves == {'A1': '梨', 'B2': '葡萄'}
    assert shelves.inverse == {'梨': 'A1', '葡萄': 'B2'}
    print('按货位查水果', dict(shelves))
    print('按水果查货位', dict(shelves.inverse))


if __name__ == '__main__':
    main()
