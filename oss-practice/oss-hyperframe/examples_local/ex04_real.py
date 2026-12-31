"""离线模拟监控客户端接收两个交错传输的 HTTP/2 JSON 响应。"""

import json
import sys
from collections.abc import Iterable, Iterator
from importlib.metadata import PackageNotFoundError
from pathlib import Path
from types import ModuleType

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

try:
    from hyperframe.frame import DataFrame, Frame
except PackageNotFoundError as exc:
    if exc.name != "hyperframe":
        raise
    # 未构建且未安装时，仅在本进程中补上开发版本号。
    version_module = ModuleType("hyperframe._version")
    version_module.version = "0.0.0-dev"
    sys.modules[version_module.__name__] = version_module
    from hyperframe.frame import DataFrame, Frame


def read_responses(chunks: Iterable[bytes]) -> Iterator[tuple[int, bytes]]:
    """假设响应头已处理，每个流的最后一个 DATA 帧带有 END_STREAM。"""
    buffer = bytearray()
    bodies: dict[int, bytearray] = {}
    for chunk in chunks:
        buffer.extend(chunk)
        while len(buffer) >= 9:
            frame, length = Frame.parse_frame_header(memoryview(buffer[:9]))
            end = 9 + length
            if len(buffer) < end:
                break  # 帧体还未收齐，保留帧头，等待下一批字节。
            if not isinstance(frame, DataFrame):
                raise ValueError("本示例只处理 DATA 帧")
            frame.parse_body(memoryview(buffer[9:end]))
            del buffer[:end]

            bodies.setdefault(frame.stream_id, bytearray()).extend(frame.data)
            if "END_STREAM" in frame.flags:
                yield frame.stream_id, bytes(bodies.pop(frame.stream_id))

    if buffer or bodies:
        raise ValueError("输入结束时仍有不完整的帧或未结束的响应")


def main() -> None:
    paths = {1: "/health", 3: "/queue"}
    health = '{"status":"正常"}'.encode("utf-8")
    split = len(b'{"status":"') + 1  # 在“正”的 UTF-8 字节序列中间分帧。
    frames = [
        DataFrame(1, data=health[:split]),
        DataFrame(3, data=b'{"pending":'),
        DataFrame(3, data=b"3}", flags=["PADDED", "END_STREAM"], pad_length=2),
        DataFrame(1, data=health[split:], flags=["END_STREAM"]),
    ]
    wire = b"".join(frame.serialize() for frame in frames)
    chunks = (wire[i : i + 7] for i in range(0, len(wire), 7))

    completed = {}
    for stream_id, body in read_responses(chunks):
        payload = json.loads(body)
        completed[stream_id] = payload
        print(f"流 {stream_id} {paths[stream_id]} 收到 {len(body)} 字节正文")
        print(json.dumps(payload, ensure_ascii=False))

    assert list(completed) == [3, 1]
    assert completed == {1: {"status": "正常"}, 3: {"pending": 3}}


if __name__ == "__main__":
    main()
