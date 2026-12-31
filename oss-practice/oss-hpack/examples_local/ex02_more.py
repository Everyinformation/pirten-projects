"""关闭 Huffman 编码，并以 bytes 形式解码 HTTP/2 首部。"""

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

    # 沿用示例 01 的字段，改用字节串，便于直接核对 raw=True 的结果。
    headers = [
        (b":method", b"GET"),
        (b":scheme", b"https"),
        (b":authority", b"example.org"),
        (b":path", b"/"),
    ]
    encoded = hpack.Encoder().encode(headers, huffman=False)
    decoded = hpack.Decoder().decode(encoded, raw=True)

    print("编码结果：", encoded)
    print("首部块长度：", len(encoded), "字节")
    print("解码首部：", decoded)
    assert b"example.org" in encoded
    assert decoded == headers


if __name__ == "__main__":
    main()
