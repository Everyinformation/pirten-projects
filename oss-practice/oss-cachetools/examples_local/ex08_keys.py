"""比较 hashkey、typedkey 和 methodkey 对参数类型与实例的处理。"""

from cachetools.keys import hashkey, methodkey, typedkey


def main():
    first, second = object(), object()
    values = (1, 1.0, True)
    print(f"依次传入 {values}")

    # methodkey 的第一个位置参数代表调用方法的实例。
    for make_key, prefix, expected in (
        (hashkey, (), 1),
        (typedkey, (), 3),
        (methodkey, (first,), 1),
    ):
        keys = [make_key(*prefix, value) for value in values]
        count = len(dict.fromkeys(keys))
        print(f"{make_key.__name__} 生成 {keys}，字典中有 {count} 个不同的键")
        assert count == expected

    print("保持参数 1 不变，只更换实例")
    for make_key in (hashkey, typedkey, methodkey):
        same = make_key(first, 1) == make_key(second, 1)
        print(f"{make_key.__name__} 的两个键相等吗？{same}")
        assert same == (make_key is methodkey)

    assert methodkey(first, 1) == hashkey(1)
    assert hashkey(x=1, y=2) == hashkey(y=2, x=1)
    assert typedkey(x=1) != typedkey(x=True)


if __name__ == "__main__":
    main()
