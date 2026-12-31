"""用同一个扩展帧演示 strict、flag_byte 和 max_size。"""

import sys
from importlib.metadata import PackageNotFoundError
from pathlib import Path
from types import ModuleType

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

try:
    from hyperframe.frame import ExtensionFrame, Frame
except PackageNotFoundError as exc:
    if exc.name != "hyperframe":
        raise
    # 未构建且未安装时，仅在本进程中补上开发版本号。
    version_module = ModuleType("hyperframe._version")
    version_module.version = "0.0.0-dev"
    sys.modules[version_module.__name__] = version_module
    from hyperframe.frame import ExtensionFrame, Frame

from hyperframe.exceptions import InvalidFrameError, UnknownFrameError


def main() -> None:
    # 0xFE 是当前库未注册的类型，扩展帧直接使用原始标志字节。
    outgoing = ExtensionFrame(type=0xFE, stream_id=1, flag_byte=0xA5, body=b"demo")
    wire = memoryview(outgoing.serialize())
    header = wire[:9]

    incoming, length = Frame.parse_frame_header(header, strict=False)
    assert isinstance(incoming, ExtensionFrame)
    incoming.parse_body(wire[9 : 9 + length])
    assert (incoming.type, incoming.flag_byte, incoming.body) == (0xFE, 0xA5, b"demo")
    print(
        f"strict=False：{type(incoming).__name__}，"
        f"标志 0x{incoming.flag_byte:02X}，帧体 {incoming.body!r}"
    )

    try:
        Frame.parse_frame_header(header, strict=True)
    except UnknownFrameError as exc:
        assert (exc.frame_type, exc.length) == (0xFE, 4)
        print(
            f"strict=True：{type(exc).__name__}，"
            f"类型 0x{exc.frame_type:02X}，帧体 {exc.length} 字节"
        )
    else:
        raise AssertionError("严格模式应拒绝未知帧类型")

    # max_size 只限制帧体，9 字节帧头不计入上限。
    encoded = incoming.serialize(max_size=4)
    assert encoded == wire.tobytes()
    print(f"max_size=4：完整帧 {len(encoded)} 字节，与原始字节一致")

    try:
        incoming.serialize(max_size=3)
    except InvalidFrameError as exc:
        print(f"max_size=3：{type(exc).__name__}，帧体超过上限")
    else:
        raise AssertionError("帧体超过上限时应拒绝序列化")


if __name__ == "__main__":
    main()
