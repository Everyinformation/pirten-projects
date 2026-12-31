"""在内存中模拟 HTTP/2 SETTINGS 配置帧及其 ACK 确认帧。"""

import sys
from importlib.metadata import PackageNotFoundError
from pathlib import Path
from types import ModuleType

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

try:
    from hyperframe.frame import Frame, SettingsFrame
except PackageNotFoundError as exc:
    if exc.name != "hyperframe":
        raise
    # 源码尚未构建或安装时，仅在本进程中补上开发版本号。
    version_module = ModuleType("hyperframe._version")
    version_module.version = "0.0.0-dev"
    sys.modules[version_module.__name__] = version_module
    from hyperframe.frame import Frame, SettingsFrame


def round_trip(outgoing: SettingsFrame) -> SettingsFrame:
    wire = memoryview(outgoing.serialize())
    incoming, length = Frame.parse_frame_header(wire[:9])
    assert isinstance(incoming, SettingsFrame)
    assert len(wire) == 9 + length
    incoming.parse_body(wire[9:])
    assert incoming.stream_id == 0
    assert incoming.flags == outgoing.flags
    assert incoming.settings == outgoing.settings
    return incoming


def main() -> None:
    settings = {
        SettingsFrame.MAX_CONCURRENT_STREAMS: 100,
        SettingsFrame.INITIAL_WINDOW_SIZE: 65536,
    }
    received = round_trip(SettingsFrame(stream_id=0, settings=settings))
    assert received.body_len == 12
    print(f"SETTINGS 流 ID {received.stream_id}，帧体 {received.body_len} 字节")
    print("最大并发流数", received.settings[SettingsFrame.MAX_CONCURRENT_STREAMS])
    print("每个流的初始窗口（字节）", received.settings[SettingsFrame.INITIAL_WINDOW_SIZE])

    # 对端用空帧体确认收到配置，不回传配置项。
    ack = round_trip(SettingsFrame(stream_id=0, flags=["ACK"]))
    assert "ACK" in ack.flags and ack.body_len == 0 and not ack.settings
    print(f"SETTINGS ACK 流 ID {ack.stream_id}，帧体 {ack.body_len} 字节")
    print("确认帧配置项", ack.settings)


if __name__ == "__main__":
    main()
