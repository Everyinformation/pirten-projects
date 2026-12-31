"""验证空首部列表、Unicode 字段值以及截断的 HPACK 首部块。"""

import sys
from importlib.metadata import PackageNotFoundError
from pathlib import Path
from types import SimpleNamespace


def main() -> None:
    src = Path(__file__).resolve().parents[1] / "src"
    sys.path.insert(0, str(src))
    try:
        import hpack
    except PackageNotFoundError:
        # 未构建的源码没有版本信息，仅在当前进程中补上开发版标记。
        sys.modules["hpack._version"] = SimpleNamespace(version="0.0.0-dev")
        import hpack

    if Path(hpack.__file__).resolve() != src / "hpack" / "__init__.py":
        raise ImportError("未加载当前仓库的 hpack")

    empty_block = hpack.Encoder().encode([])
    empty_headers = hpack.Decoder().decode(empty_block)
    assert empty_block == b""
    assert empty_headers == []
    print(f"空首部列表：[] → {empty_block!r} → {empty_headers!r}")

    headers = [("x-note", "你好，HPACK！")]
    block = hpack.Encoder().encode(headers)
    decoded = hpack.Decoder().decode(block)
    assert decoded == headers
    print("Unicode 字段解码结果：", decoded)

    # 同一个首部块少了最后一个字节，字段值的实际长度小于声明长度。
    try:
        hpack.Decoder().decode(block[:-1])
    except hpack.HPACKDecodingError as error:
        print(f"截断首部块：{type(error).__name__}: {error}")
    else:
        raise AssertionError("解码截断的首部块时应抛出 HPACKDecodingError")


if __name__ == "__main__":
    main()
