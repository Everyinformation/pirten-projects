"""离线演示用 Retry 重试 503 响应，并用 Timeout 分别设置连接和读取超时。"""

import sys
from io import BytesIO
from pathlib import Path
from unittest.mock import call, patch


def main():
    # 在 Python 隔离模式下也能复用同目录的本地源码加载函数。
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from ex01_basic import load_local_urllib3

    urllib3 = load_local_urllib3()
    retries = urllib3.Retry(total=1, allowed_methods={"GET"}, status_forcelist={503})
    timeout = urllib3.Timeout(connect=1.0, read=2.0)

    # 每次响应后关闭连接。两份报文依次供首次请求和自动重试读取。
    with patch("urllib3.util.connection.create_connection") as connect:
        sock = connect.return_value
        sock.makefile.side_effect = [
            BytesIO(b"HTTP/1.1 503 Service Unavailable\r\nConnection: close\r\n\r\n"),
            BytesIO(b"HTTP/1.1 200 OK\r\nConnection: close\r\n\r\nReady"),
        ]
        with urllib3.PoolManager(retries=retries) as http:
            response = http.request(
                "GET", "http://example.invalid/status", timeout=timeout
            )

    # 核对两次尝试实际传给底层连接的超时值。
    assert [attempt.args[1] for attempt in connect.call_args_list] == [1.0, 1.0]
    assert sock.settimeout.call_args_list == [call(2.0), call(2.0)]

    history = response.retries.history
    statuses = [entry.status for entry in history] + [response.status]
    assert statuses == [503, 200]
    assert response.data == b"Ready"
    print("状态码顺序", " -> ".join(map(str, statuses)))
    print("重试次数", len(history))
    print("正文", response.data.decode("utf-8"))


if __name__ == "__main__":
    main()
