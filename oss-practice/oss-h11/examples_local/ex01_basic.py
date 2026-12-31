"""在内存中用 h11 完成一次 GET 请求和响应。"""

import sys
from pathlib import Path

# 直接运行脚本时，优先导入项目根目录下的 h11。
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import h11


def show_message(receiver, message):
    """一次传入整条消息的字节，逐个打印接收端解析出的事件。"""
    print(message)
    receiver.receive_data(message)
    while True:
        event = receiver.next_event()
        if event is h11.NEED_DATA or event is h11.PAUSED:
            raise RuntimeError(f"消息尚未解析完毕，收到 {event}")
        print(event)
        if isinstance(event, h11.EndOfMessage):
            break


def main():
    client = h11.Connection(h11.CLIENT)
    server = h11.Connection(h11.SERVER)

    request = h11.Request(method="GET", target="/", headers=[("Host", "example.test")])
    # 合并同一条消息的输出，避免把 send() 返回的空字节串当作 EOF。
    request_bytes = client.send(request) + client.send(h11.EndOfMessage())
    print("服务端收到的请求")
    show_message(server, request_bytes)

    body = b"Hello, h11!"
    response = h11.Response(
        status_code=200,
        reason="OK",
        headers=[("Content-Length", str(len(body)))],
    )
    response_bytes = (
        server.send(response)
        + server.send(h11.Data(data=body))
        + server.send(h11.EndOfMessage())
    )
    print("\n客户端收到的响应")
    show_message(client, response_bytes)


if __name__ == "__main__":
    main()
