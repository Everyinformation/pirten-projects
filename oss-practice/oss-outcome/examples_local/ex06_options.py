"""演示 capture 转发关键字参数，以及 send(gen=...) 如何传递结果。"""

import sys
from contextlib import closing
from pathlib import Path


def describe_result():
    try:
        word = yield
    except ValueError:
        yield "没有候选词，也没有提供默认值"
    else:
        yield f"选中 {word!r}"


def main():
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
    from outcome import capture

    # key 和 default 都是 max 的关键字参数，由 capture 原样转发。
    cases = [
        (["zoo", "apple"], {}),
        ([], {"default": "备用词"}),
        ([], {}),
    ]
    for words, options in cases:
        result = capture(max, words, key=len, **options)
        with closing(describe_result()) as receiver:
            next(receiver)  # 让生成器停在第一个 yield，等待接收值或异常。
            message = result.send(gen=receiver)
        print(f"候选词 {words}，额外参数 {options} -> {type(result).__name__} -> {message}")


if __name__ == "__main__":
    main()
