# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at http://mozilla.org/MPL/2.0/.

"""用打印队列演示 OrderedBidict 的 last=False 参数。"""

import sys
from pathlib import Path

# 直接运行脚本时，优先导入项目根目录下的 bidict。
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from bidict import OrderedBidict


def main() -> None:
    jobs = OrderedBidict({'J01': '封面', 'J02': '目录', 'J03': '校样'})
    print('初始队列', list(jobs.items()))

    # 按文档名把校样移到队首，正向映射也会同步调整顺序。
    jobs.inverse.move_to_end('校样', last=False)
    assert list(jobs) == ['J03', 'J01', 'J02']
    assert list(jobs.inverse) == ['校样', '封面', '目录']
    print('校样加急后', list(jobs.items()))

    first = jobs.popitem(last=False)
    assert first == ('J03', '校样')
    print('从队首取出打印', first)

    last = jobs.popitem()
    assert last == ('J02', '目录')
    print('默认从队尾撤回', last)

    assert jobs == {'J01': '封面'}
    assert jobs.inverse == {'封面': 'J01'}
    print('剩余队列', list(jobs.items()))


if __name__ == '__main__':
    main()
