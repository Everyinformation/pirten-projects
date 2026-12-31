"""最基本的 Hypothesis 属性测试示例。"""

from hypothesis import given, settings
from hypothesis import strategies as st


@settings(max_examples=5, derandomize=True, database=None)
@given(st.integers(min_value=-10, max_value=10))
def test_integer_is_an_integer(value: int) -> None:
    """Hypothesis 生成整数，并把每个实际测试输入打印出来。"""
    print(f"value={value}")
    assert isinstance(value, int)


if __name__ == "__main__":
    test_integer_is_an_integer()
