"""离线组合 urllib.parse、json 和 hpack，模拟商品搜索请求。"""

import json
import sys
from importlib.metadata import PackageNotFoundError
from pathlib import Path
from types import SimpleNamespace
from urllib.parse import parse_qsl, urlencode, urlsplit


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

    # 客户端将分类和排序放入查询串，将搜索条件写入 JSON 请求体。
    params = {"category": "文具", "sort": "price"}
    filters = {"keyword": "铅笔", "max_price": 10}
    body = json.dumps(filters, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    headers = [
        (":method", "POST"),
        (":scheme", "https"),
        (":authority", "shop.example.org"),
        (":path", "/api/products/search?" + urlencode(params)),
        ("content-type", "application/json"),
        ("content-length", str(len(body))),
    ]
    block = hpack.Encoder().encode(headers)

    # 服务端分别处理 HPACK 首部块和 JSON 请求体，整个过程只在内存中进行。
    decoded = hpack.Decoder().decode(block)
    assert decoded == headers
    fields = dict(decoded)
    target = urlsplit(fields[":path"])
    query = dict(parse_qsl(target.query))
    assert target.path == "/api/products/search"
    assert query == params
    assert int(fields["content-length"]) == len(body)
    assert json.loads(body) == filters

    print(fields[":method"], fields[":path"])
    print("还原的查询参数：", query)
    print("JSON 请求体：", body.decode("utf-8"))
    print(f"HPACK 首部块 {len(block)} 字节，JSON 请求体 {len(body)} 字节")


if __name__ == "__main__":
    main()
