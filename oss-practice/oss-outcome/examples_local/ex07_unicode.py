"""用 outcome 比较中文和表情符号在三种编码下的往返结果。"""

import sys
from pathlib import Path


def main():
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
    from outcome import capture

    text = "你好，世界🌏"
    print(f"原文：{text}（{len(text)} 个 Unicode 码点）")
    for encoding in ("utf-8", "gbk", "gb18030"):
        encoded = capture(text.encode, encoding)
        kind = type(encoded).__name__
        try:
            data = encoded.unwrap()
        except UnicodeEncodeError as exc:
            # start 和 end 是原字符串中的索引，可定位无法编码的字符。
            chars = exc.object[exc.start:exc.end]
            print(
                f"{encoding} -> {kind}：{type(exc).__name__}，"
                f"索引 {exc.start} 处的 {chars!r} 无法编码"
            )
            continue

        restored = capture(data.decode, encoding).unwrap()
        assert restored == text
        print(f"{encoding} -> {kind}：{len(data)} 字节，解码得到 {restored}")


if __name__ == "__main__":
    main()
