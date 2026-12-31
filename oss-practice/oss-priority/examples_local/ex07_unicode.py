"""离线模拟多个流分块传输 UTF-8 文本。"""

import sys
from pathlib import Path

# 直接使用本项目的源码，无需安装 priority。
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from priority import PriorityTree


CHUNK_BYTES = 4


def main():
    # 调度树只接收整数 ID，资源名和正文由应用保存。
    resources = {
        1: ("中文首页.txt", "你好，世界！"),
        3: ("问候🌏.txt", "你好🌏"),
        5: ("café.txt", "咖啡☕"),
    }
    tree = PriorityTree()
    pending = {}
    received = {}
    for stream_id, (_, text) in resources.items():
        tree.insert_stream(stream_id)
        pending[stream_id] = text.encode("utf-8")
        received[stream_id] = bytearray()

    order = []
    while pending:
        stream_id = next(tree)
        order.append(stream_id)
        data = pending[stream_id]
        # 每轮最多传 4 字节，分块处可能落在一个汉字或表情符号中间。
        received[stream_id].extend(data[:CHUNK_BYTES])
        if len(data) > CHUNK_BYTES:
            pending[stream_id] = data[CHUNK_BYTES:]
        else:
            tree.remove_stream(stream_id)
            del pending[stream_id]

    print("调度顺序", order)
    for stream_id, (name, original) in resources.items():
        data = received[stream_id]
        text = data.decode("utf-8")
        assert text == original
        print(f"流 {stream_id} {name}（{len(data)} 字节）{text}")


if __name__ == "__main__":
    main()
