# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at http://mozilla.org/MPL/2.0/.

"""验证空输入、特殊字符以及重复值导致的批量写入回滚。"""

import sys
from pathlib import Path

# 直接运行脚本时，优先导入项目根目录下的 bidict。
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from bidict import ValueDuplicationError
from bidict import bidict


def main() -> None:
    symbols: bidict[str, str] = bidict([])
    assert not symbols and not symbols.inverse
    print('空输入的条目数', len(symbols))

    symbols.putall([('', '空字符串'), ('\n', '换行符'), ('🍎', '苹果')])
    assert symbols[''] == '空字符串'
    assert symbols.inverse['换行符'] == '\n'
    print('特殊字符映射', dict(symbols))
    print('反查换行符', repr(symbols.inverse['换行符']))

    # 第一条可以写入，第二条的值已被 🍎 占用。
    before = dict(symbols)
    before_inverse = dict(symbols.inverse)
    try:
        symbols.putall([('🍐', '梨'), ('🍏', '苹果')])
    except ValueDuplicationError as exc:
        print('重复值异常', type(exc).__name__, exc)
    else:
        raise AssertionError('重复值应触发 ValueDuplicationError')

    assert symbols == before
    assert symbols.inverse == before_inverse
    print('回滚后的正向映射', dict(symbols))
    print('回滚后的反向映射', dict(symbols.inverse))


if __name__ == '__main__':
    main()
