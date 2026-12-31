"""用 capture 保存整数转换的结果，再用 unwrap 取值或重新抛出异常。"""

import sys
from pathlib import Path


def main():
    # 优先导入本项目 src 目录下的 outcome。
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
    from outcome import capture

    for text in ("42", "abc"):
        result = capture(int, text)
        print(f"capture(int, {text!r}) -> {result!r}")
        try:
            value = result.unwrap()
        except ValueError as exc:
            print(f"unwrap() 抛出 ValueError: {exc}")
        else:
            print(f"unwrap() 返回 {value}")


if __name__ == "__main__":
    main()
