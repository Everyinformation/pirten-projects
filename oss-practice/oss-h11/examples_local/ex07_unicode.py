"""用 h11 传递中文路径和 UTF-8 正文，处理跨两次读取的汉字。"""

import codecs
import sys
from pathlib import Path
from urllib.parse import quote, unquote

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import h11


def main():
    client = h11.Connection(h11.CLIENT)
    server = h11.Connection(h11.SERVER)

    path = "/留言"
    text = "你好，h11！"
    body = text.encode("utf-8")
    request = h11.Request(
        method="POST",
        target=quote(path),
        headers=[
            ("Host", "example.test"),
            ("Content-Type", "text/plain; charset=utf-8"),
            ("Content-Length", str(len(body))),
        ],
    )
    head = client.send(request)
    payload = client.send(h11.Data(data=body)) + client.send(h11.EndOfMessage())

    # 第一次读到完整的“你”和“好”的第一个字节。
    split = len("你".encode("utf-8")) + 1
    server.receive_data(head + payload[:split])
    received = server.next_event()
    assert isinstance(received, h11.Request)
    target = received.target.decode("ascii")
    decoded_path = unquote(target, errors="strict")
    assert decoded_path == path
    length = int(dict(received.headers)[b"content-length"])
    assert length == len(body)
    print(f"请求路径 {target} -> {decoded_path}")
    print(f"正文共 {len(text)} 个字符，Content-Length 为 {length} 字节")

    # 同一个增量解码器会保留尚未凑齐的 UTF-8 字节。
    decoder = codecs.getincrementaldecoder("utf-8")()
    first = server.next_event()
    assert isinstance(first, h11.Data)
    prefix = decoder.decode(first.data)
    assert prefix == "你"
    print(f"第一段 {len(first.data)} 字节，已解码「{prefix}」")
    pending = server.next_event()
    assert pending is h11.NEED_DATA

    server.receive_data(payload[split:])
    second = server.next_event()
    end = server.next_event()
    assert isinstance(second, h11.Data)
    assert isinstance(end, h11.EndOfMessage)
    suffix = decoder.decode(second.data, final=True)
    assert prefix + suffix == text
    print(f"第二段 {len(second.data)} 字节，继续解码「{suffix}」")
    print(f"还原正文「{prefix + suffix}」")


if __name__ == "__main__":
    main()
