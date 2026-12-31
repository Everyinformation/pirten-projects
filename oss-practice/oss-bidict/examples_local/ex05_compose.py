# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at http://mozilla.org/MPL/2.0/.

"""用 csv、io 和 bidict 读取虚构站点表，双向查询并导出反向索引。"""

import csv
import sys
from io import StringIO
from pathlib import Path

# 直接运行脚本时，优先导入项目根目录下的 bidict。
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from bidict import bidict


STATIONS_CSV = """站点编号,站名
S01,云杉路
S02,星河湾
S03,月光桥
"""


def main() -> None:
    stations: bidict[str, str] = bidict()
    with StringIO(STATIONS_CSV, newline='') as source:
        rows = csv.DictReader(source)
        stations.putall((row['站点编号'], row['站名']) for row in rows)

    assert stations['S02'] == '星河湾'
    assert stations.inverse['月光桥'] == 'S03'
    print('按编号查询 S02 →', stations['S02'])
    print('按站名查询 月光桥 →', stations.inverse['月光桥'])

    print('反向索引 CSV')
    writer = csv.writer(sys.stdout, lineterminator='\n')
    writer.writerow(['站名', '站点编号'])
    writer.writerows(stations.inverse.items())


if __name__ == '__main__':
    main()
