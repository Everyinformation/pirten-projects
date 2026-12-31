"""用 gzip 压缩响应正文，通过 io.BytesIO 模拟 HTTP/2 DATA 帧的收发。"""

import gzip
import sys
from importlib.metadata import PackageNotFoundError
from io import BytesIO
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


def main() -> None:
    text = "".join(f"第 {i} 次检查：正常\n" for i in range(1, 11))
    original = text.encode("utf-8")
    compressed = gzip.compress(original, compresslevel=6, mtime=0)

    # 先压缩整个响应，再分成小帧，方便观察帧边界。
    wire = BytesIO()
    chunk_size = 32
    for start in range(0, len(compressed), chunk_size):
        chunk = compressed[start : start + chunk_size]
        frame = DataFrame(stream_id=1, data=chunk)
        if start + len(chunk) == len(compressed):
            frame.flags.add("END_STREAM")
        wire.write(frame.serialize(max_size=chunk_size))

    # 假设响应头已声明 Content-Encoding: gzip，且只有流 1 的 DATA 帧。
    wire.seek(0)
    received = bytearray()
    lengths = []
    while True:
        incoming, length = Frame.parse_frame_header(memoryview(wire.read(9)))
        assert isinstance(incoming, DataFrame) and incoming.stream_id == 1
        body = wire.read(length)
        assert len(body) == length
        incoming.parse_body(memoryview(body))
        received.extend(incoming.data)
        lengths.append(length)
        if "END_STREAM" in incoming.flags:
            break

    assert wire.read() == b""
    assert received == compressed
    restored = gzip.decompress(received)
    assert restored == original
    print(f"原始正文 {len(original)} 字节，gzip 压缩后 {len(compressed)} 字节")
    print("各 DATA 帧的帧体长度（字节）", lengths)
    print(f"含帧头共 {wire.tell()} 字节")
    print(f"解压后与原文一致，共 {len(restored.splitlines())} 条记录")


if __name__ == "__main__":
    main()
