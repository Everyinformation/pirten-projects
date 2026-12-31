"""捕获 UTF-8 解码的边界情况，并验证每个结果只能解包一次。"""

import sys
from pathlib import Path


def main():
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
    from outcome import AlreadyUsedError, Error, Value, capture

    for data in (b"", "雪\n\x00".encode("utf-8"), b"\xff"):
        result = capture(bytes.decode, data, "utf-8")
        print(f"输入 {data!r} -> {type(result).__name__}")
        try:
            text = result.unwrap()
        except UnicodeDecodeError as exc:
            assert data == b"\xff"
            assert isinstance(result, Error) and exc is result.error
            print("  首次解包抛出 UnicodeDecodeError")
        else:
            assert isinstance(result, Value) and text.encode("utf-8") == data
            print(f"  首次解包返回 {text!r}")

        # 即使首次解包抛出了异常，也不能再解包同一个结果。
        try:
            result.unwrap()
        except AlreadyUsedError:
            print("  再次解包抛出 AlreadyUsedError")
        else:
            raise AssertionError("重复解包应当失败")


if __name__ == "__main__":
    main()
