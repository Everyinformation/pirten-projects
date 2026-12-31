# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at http://mozilla.org/MPL/2.0/.

"""用元素符号和名称演示双向查找与写入。"""

import sys
from pathlib import Path

# 直接运行脚本时，优先导入项目根目录下的 bidict。
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from bidict import bidict


def main() -> None:
    elements = bidict({'H': 'hydrogen'})
    print('正向查询 H →', elements['H'])
    print('反向查询 hydrogen →', elements.inverse['hydrogen'])

    elements['He'] = 'helium'
    print('正向添加后，反查 helium →', elements.inverse['helium'])

    elements.inv['lithium'] = 'Li'
    print('反向添加后，正查 Li →', elements['Li'])


if __name__ == '__main__':
    main()
