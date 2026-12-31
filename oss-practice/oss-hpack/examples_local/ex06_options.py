"""演示 HPACK 动态表容量与接收端上限如何影响重复首部的编码。"""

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

    headers = [("x-color", "blue")]
    # 该字段占 7 + 4 + 32 = 43 字节，接收端允许的动态表恰好能容纳它。
    limit = 43
    print(f"接收端允许的动态表上限：{limit} 字节")

    for capacity in (limit - 1, limit, limit + 1):
        encoder = hpack.Encoder()
        decoder = hpack.Decoder()
        encoder.header_table_size = capacity
        decoder.max_allowed_table_size = limit

        # 单独发送容量更新，避免把更新指令计入首次发送字段的长度。
        update = encoder.encode([])
        try:
            decoded = decoder.decode(update)
        except hpack.InvalidTableSizeError as error:
            if capacity <= limit:
                raise
            print(f"动态表 {capacity} 字节：接收端拒绝更新（{type(error).__name__}）")
            continue

        assert capacity <= limit
        assert decoded == []
        assert decoder.header_table_size == capacity

        first = encoder.encode(headers)
        second = encoder.encode(headers)
        first_headers = decoder.decode(first)
        second_headers = decoder.decode(second)
        assert first_headers == second_headers == headers
        if capacity < limit:
            assert second == first
        else:
            assert len(second) == 1
        print(f"动态表 {capacity} 字节：首次 {len(first)} 字节，重复 {len(second)} 字节")


if __name__ == "__main__":
    main()
