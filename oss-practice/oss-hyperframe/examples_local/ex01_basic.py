"""在内存中编码并解析一个 HTTP/2 DATA 帧。"""

import sys
from importlib.metadata import PackageNotFoundError
from pathlib import Path
from types import ModuleType

# 优先使用本项目的源码，直接运行示例无需安装本库。
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

try:
    from hyperframe.frame import DataFrame, Frame
except PackageNotFoundError as exc:
    if exc.name != "hyperframe":
        raise
    # 未构建且未安装时，仅在本进程中补上源码约定的开发版本号。
    version_module = ModuleType("hyperframe._version")
    version_module.version = "0.0.0-dev"
    sys.modules[version_module.__name__] = version_module
    from hyperframe.frame import DataFrame, Frame


def main() -> None:
    outgoing = DataFrame(stream_id=1, data=b"hello", flags=["END_STREAM"])
    wire = memoryview(outgoing.serialize())
    print("完整帧（十六进制）", wire.hex(" "))

    # 先解析固定的 9 字节帧头，再按帧头给出的长度读取帧体。
    incoming, length = Frame.parse_frame_header(wire[:9])
    incoming.parse_body(wire[9 : 9 + length])
    print("帧类型", type(incoming).__name__)
    print("流 ID", incoming.stream_id)
    print("标志", sorted(incoming.flags))
    print("帧体长度", length)
    print("数据", incoming.data)


if __name__ == "__main__":
    main()
