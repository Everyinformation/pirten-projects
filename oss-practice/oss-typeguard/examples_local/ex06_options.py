"""演示 check_type 如何处理无法解析的前向引用和检查失败时的回调。"""

import sys
import warnings
from pathlib import Path
from typing import ForwardRef

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from typeguard import (
    ForwardRefPolicy,
    TypeCheckError,
    TypeCheckMemo,
    TypeHintWarning,
    check_type,
)


def show_forward_refs() -> None:
    # 故意引用未定义的类型，观察三种策略的区别。
    expected = ForwardRef("MissingConfig")
    for policy in ForwardRefPolicy:
        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter("always", TypeHintWarning)
            try:
                result = check_type({}, expected, forward_ref_policy=policy)
            except NameError as exc:
                print(f"{policy.name} -> NameError: {exc}")
                continue

        print(f"{policy.name} -> 返回 {result!r}，警告 {len(caught)} 条")
        for warning in caught:
            print(f"  {warning.category.__name__}: {warning.message}")


def default_retries(error: TypeCheckError, memo: TypeCheckMemo) -> int:
    print(f"  回调收到 {error}，提供默认值 0")
    return 0


def show_retry_counts() -> None:
    # 对比同一错误输入的两种返回方式，再验证合法输入不触发回调。
    for value, use_default in [("3", False), ("3", True), (3, True)]:
        print(f"输入 {value!r}，return_callback_result={use_default}")
        result = check_type(
            value,
            int,
            argname="retries",
            typecheck_fail_callback=default_retries,
            return_callback_result=use_default,
        )
        print(f"  返回 {result!r}")


if __name__ == "__main__":
    show_forward_refs()
    show_retry_counts()
