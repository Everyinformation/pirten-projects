"""用当前仓库的 hpack 编码和解码一组 HTTP/2 首部。"""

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

    headers = [
        (":method", "GET"),
        (":scheme", "https"),
        (":authority", "example.org"),
        (":path", "/"),
    ]
    encoded = hpack.Encoder().encode(headers)
    decoded = hpack.Decoder().decode(encoded)

    print("原始首部：", headers)
    print("编码结果（十六进制）：", encoded.hex())
    print("解码首部：", decoded)
    assert decoded == headers


if __name__ == "__main__":
    main()
