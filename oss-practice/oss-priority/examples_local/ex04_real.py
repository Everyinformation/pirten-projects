"""离线模拟 HTTP/2 服务器分块发送网页资源。"""

import sys
from pathlib import Path

# 直接使用本项目的源码，无需安装 priority。
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from priority import PriorityTree


CHUNK_KIB = 16


def main():
    tree = PriorityTree()
    tree.insert_stream(stream_id=1)
    tree.insert_stream(stream_id=3, depends_on=1, weight=32)
    tree.insert_stream(stream_id=5, depends_on=1, weight=16)

    # 假设三个响应都已就绪。只模拟数据量，不读取文件或发送网络请求。
    names = {1: "index.html", 3: "style.css", 5: "hero.webp"}
    remaining_kib = {1: 24, 3: 56, 5: 72}

    while remaining_kib:
        stream_id = next(tree)
        sent = min(CHUNK_KIB, remaining_kib[stream_id])
        remaining_kib[stream_id] -= sent
        left = remaining_kib[stream_id]
        print(f"流 {stream_id} {names[stream_id]} 发送 {sent} KiB，剩余 {left} KiB")

        if left == 0:
            tree.remove_stream(stream_id)
            del remaining_kib[stream_id]


if __name__ == "__main__":
    main()
