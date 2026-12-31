"""用中文和表情符号演示 HPACK 的 UTF-8 转换与 Huffman 编码。"""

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

    value = "你好，世界🌏"
    utf8 = value.encode("utf-8")
    headers = [("x-greeting", value)]
    print(f"字段值：{value}（{len(value)} 个 Unicode 码点，{len(utf8)} 个 UTF-8 字节）")

    # 每次使用新编码器，避免动态表复用影响首部块长度的比较。
    for huffman in (False, True):
        block = hpack.Encoder().encode(headers, huffman=huffman)
        text_headers = hpack.Decoder().decode(block)
        raw_headers = hpack.Decoder().decode(block, raw=True)
        assert text_headers == headers
        assert raw_headers == [(b"x-greeting", utf8)]
        print(f"huffman={huffman}：首部块 {len(block)} 字节，解码值 {text_headers[0][1]}")
        print("raw=True 的字段值（十六进制）：", raw_headers[0][1].hex(" "))


if __name__ == "__main__":
    main()
