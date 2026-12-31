"""验证 HTTP/2 DATA 帧的空载荷、特殊字节和填充边界。"""

import sys
from collections.abc import Iterator
from contextlib import contextmanager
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

from hyperframe.exceptions import InvalidDataError, InvalidFrameError, InvalidPaddingError


def check_data(label: str, outgoing: DataFrame, expected_length: int) -> None:
    wire = memoryview(outgoing.serialize())
    incoming, length = Frame.parse_frame_header(wire[:9])
    assert isinstance(incoming, DataFrame)
    assert length == expected_length == len(wire) - 9
    incoming.parse_body(wire[9:])
    assert incoming.data == outgoing.data
    assert incoming.flags == outgoing.flags
    assert incoming.pad_length == outgoing.pad_length
    assert incoming.flow_controlled_length == length
    print(f"{label}：数据 {incoming.data!r}，帧体 {length} 字节")


@contextmanager
def expect_error(label: str, expected: type[Exception]) -> Iterator[None]:
    try:
        yield
    except expected as exc:
        print(f"{label}：{type(exc).__name__}")
    else:
        raise AssertionError(f"{label} 应抛出 {expected.__name__}")


def main() -> None:
    check_data("空载荷", DataFrame(1, data=b"", flags=["END_STREAM"]), 0)
    check_data("特殊字节", DataFrame(1, data=b"\x00\r\n\xff"), 4)

    # 填充长度字段占 1 字节，最大值为 255。
    padded = DataFrame(1, data=b"", flags=["PADDED"], pad_length=255)
    check_data("最大填充", padded, 256)

    with expect_error("空帧头", InvalidFrameError):
        Frame.parse_frame_header(memoryview(b""))

    with expect_error("填充长度为 256", InvalidDataError):
        DataFrame(1, flags=["PADDED"], pad_length=256).serialize()

    with expect_error("声明填充 2 字节但仅剩 1 字节", InvalidPaddingError):
        DataFrame(1, flags=["PADDED"]).parse_body(memoryview(b"\x02\x00"))


if __name__ == "__main__":
    main()
