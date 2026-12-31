"""观察缺值、特殊字符和除零错误在 Maybe 与 Result 中的表现。"""

import sys
from pathlib import Path

# 直接运行脚本时，优先导入项目根目录下的 returns。
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from returns.converters import maybe_to_result
from returns.maybe import Maybe
from returns.primitives.exceptions import UnwrapFailedError
from returns.result import Failure, Result, Success, safe


@safe(exceptions=(ValueError, ZeroDivisionError))
def reciprocal(text: str) -> float:
    return 1 / int(text)


def evaluate(raw: str | None) -> Result[float, str]:
    # 只有 None 表示缺值，空字符串也会进入整数解析。
    present = maybe_to_result(Maybe.from_optional(raw), '缺少输入')
    return present.bind(
        lambda text: reciprocal(text).alt(lambda exc: type(exc).__name__),
    )


def check_failed_unwrap() -> None:
    failed = reciprocal('0')
    try:
        failed.unwrap()
    except UnwrapFailedError as exc:
        assert exc.halted_container is failed
        assert isinstance(exc.__cause__, ZeroDivisionError)
        print(
            f'对除零结果调用 unwrap() → {type(exc).__name__}，'
            f'原因为 {type(exc.__cause__).__name__}',
        )
    else:
        raise AssertionError('失败的 Result 不应成功解包')


if __name__ == '__main__':
    cases = (
        (None, Failure('缺少输入')),
        ('', Failure('ValueError')),
        (' \t', Failure('ValueError')),
        (' ４ ', Success(0.25)),
        ('2#', Failure('ValueError')),
        ('0', Failure('ZeroDivisionError')),
        ('-2', Success(-0.5)),
    )
    for raw, expected in cases:
        result = evaluate(raw)
        assert result == expected, (raw, result, expected)
        print(f'输入 {raw!r} → {result}')
    check_failed_unwrap()
