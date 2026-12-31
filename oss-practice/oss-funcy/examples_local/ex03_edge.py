"""检查空序列、正则特殊字符和无效分块长度。"""

import sys
from pathlib import Path


def main():
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from funcy import first, lchunks, lfilter, take

    # first 无法区分空序列和首项为 None 的序列，take(1, ...) 可以。
    for items in ([], [None]):
        head = first(items)
        prefix = take(1, items)
        assert head is None and prefix == items
        print(f"first({items}) = {head}, take(1, {items}) = {prefix}")

    # lfilter 把字符串当作正则表达式。匹配文件名中的句点需要转义。
    names = ["demo.py", "demoxpy", "demo.txt"]
    wildcard = lfilter(r".py$", names)
    literal = lfilter(r"\.py$", names)
    assert wildcard == ["demo.py", "demoxpy"]
    assert literal == ["demo.py"]
    print("模式 .py$", wildcard)
    print(r"模式 \.py$", literal)

    try:
        lchunks(0, [1, 2, 3])
    except ValueError as error:
        print("分块长度为 0", type(error).__name__, error)
    else:
        raise AssertionError("分块长度为 0 时应抛出 ValueError")


if __name__ == "__main__":
    main()
