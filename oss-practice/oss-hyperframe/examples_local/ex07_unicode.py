"""用 UTF-8 增量解码器还原跨 HTTP/2 DATA 帧的中文和 emoji。"""

import codecs
import sys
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


def main() -> None:
    text = "你好🌍！"
    payload = text.encode("utf-8")
    print(f"原文“{text}”包含 {len(text)} 个码点，UTF-8 共 {len(payload)} 字节")

    # 按字节分帧，刻意把“好”和“🌍”拆到相邻帧中。
    size = 4
    decoder = codecs.getincrementaldecoder("utf-8")()
    parts = []
    for index, start in enumerate(range(0, len(payload), size), 1):
        chunk = payload[start : start + size]
        outgoing = DataFrame(stream_id=1, data=chunk)
        if start + len(chunk) == len(payload):
            outgoing.flags.add("END_STREAM")

        wire = memoryview(outgoing.serialize())
        incoming, length = Frame.parse_frame_header(wire[:9])
        assert isinstance(incoming, DataFrame)
        incoming.parse_body(wire[9 : 9 + length])
        assert incoming.data == chunk

        # 同一个流复用解码器，最后一帧检查是否有残缺的 UTF-8 序列。
        final = "END_STREAM" in incoming.flags
        part = decoder.decode(incoming.data, final=final)
        parts.append(part)
        print(f"帧 {index} [{incoming.data.hex(' ')}] 解码得到 {part!r}")

    restored = "".join(parts)
    assert restored == text
    print(f"还原结果 {restored}")


if __name__ == "__main__":
    main()
