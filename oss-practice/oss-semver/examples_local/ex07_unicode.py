"""演示 UTF-8 输入、中文标识和全角数字的解析结果。"""

import sys
import unicodedata
from pathlib import Path

# 从本仓库的 src/semver 导入。
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from semver import Version


def main():
    fullwidth = "１.２.３"
    print("版本校验结果（同一文本分别以 str 和 UTF-8 bytes 传入）")
    for text in ("1.2.3-rc.1+build.4", "1.2.3-候选.1", "1.2.3+构建.4", fullwidth):
        data = text.encode("utf-8")
        print(f"{text}  str={Version.is_valid(text)}  bytes={Version.is_valid(data)}")

    # 如果应用允许全角输入，可以先显式规范化，再交给 semver 解析。
    normalized = unicodedata.normalize("NFKC", fullwidth)
    print(f"全角数字经 NFKC 规范化后  {fullwidth} -> {Version.parse(normalized)}")

    # 中文用于展示，版本号本身保留 ASCII 标识。
    version = Version.parse(b"1.2.3-rc.1")
    print(f"中文发布说明  候选版本 {version}")


if __name__ == "__main__":
    main()
