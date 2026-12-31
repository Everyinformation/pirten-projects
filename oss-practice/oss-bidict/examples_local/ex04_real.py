# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at http://mozilla.org/MPL/2.0/.

"""用虚构包裹编号模拟快递柜的入柜、查询和取件。"""

import sys
from pathlib import Path

# 直接运行脚本时，优先导入项目根目录下的 bidict。
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from bidict import bidict


LOCKERS = ('A01', 'A02')


def store(occupied: bidict[str, str], parcel: str) -> str | None:
    """按编号分配第一个空柜，重复扫码返回原柜号，满柜时返回 None。"""
    if parcel in occupied.inverse:
        return occupied.inverse[parcel]
    for locker in LOCKERS:
        if locker not in occupied:
            occupied.put(locker, parcel)
            return locker
    return None


def main() -> None:
    occupied: bidict[str, str] = bidict()
    for parcel in ('P01', 'P02', 'P03'):
        locker = store(occupied, parcel)
        if locker is None:
            print(f'柜满，{parcel} 等待入柜')
        else:
            print(f'入柜 {parcel} → {locker}')

    assert occupied == {'A01': 'P01', 'A02': 'P02'}
    print('盘点 A01 →', occupied['A01'])
    print('查询 P01 →', occupied.inverse['P01'])

    # 确认取件后，按包裹编号删除记录，同时释放对应的柜格。
    released = occupied.inverse.pop('P01')
    print('P01 已取件，释放', released)
    assert released not in occupied and 'P01' not in occupied.inverse

    assigned = store(occupied, 'P03')
    assert assigned == released
    assert occupied.inverse == {'P02': 'A02', 'P03': 'A01'}
    print('重试入柜 P03 →', assigned)


if __name__ == '__main__':
    main()
