"""离线模拟商品目录翻页，比较复用 HTTP/2 连接与每页新建连接的首部大小。"""

import sys
from importlib.metadata import PackageNotFoundError
from pathlib import Path
from types import SimpleNamespace


# 模拟服务端的两页商品数据，无需发送网络请求。
PAGES = {
    "/api/products?page=1": ["铅笔", "橡皮"],
    "/api/products?page=2": ["直尺", "笔记本"],
}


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

    # 同一连接的请求方向，客户端和服务端分别维护自己的动态表。
    client = hpack.Encoder()
    server = hpack.Decoder()
    reused_total = fresh_total = 0
    products = []

    for page in (1, 2):
        headers = [
            (":method", "GET"),
            (":scheme", "https"),
            (":authority", "shop.example.org"),
            (":path", f"/api/products?page={page}"),
            ("accept", "application/json"),
            ("user-agent", "catalog-demo/1.0"),
        ]
        block = client.encode(headers)
        decoded = server.decode(block)
        assert decoded == headers

        path = dict(decoded)[":path"]
        items = PAGES[path]
        products.extend(items)

        # 用全新的编码器编码完全相同的请求，单独计算每页新建连接的开销。
        fresh_size = len(hpack.Encoder().encode(headers))
        reused_total += len(block)
        fresh_total += fresh_size
        print(f"GET {path} → {'、'.join(items)}")
        print(f"请求首部块：复用连接 {len(block)} 字节，新建连接 {fresh_size} 字节")

    assert products == ["铅笔", "橡皮", "直尺", "笔记本"]
    assert reused_total < fresh_total
    print(f"共获取 {len(products)} 件商品，复用连接共节省 {fresh_total - reused_total} 字节的请求首部。")


if __name__ == "__main__":
    main()
