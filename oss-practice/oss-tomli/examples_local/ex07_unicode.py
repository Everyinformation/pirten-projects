"""解析中文表名、键名和 Unicode 转义。"""

from io import BytesIO
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
import tomli


def main():
    # 使用 Python 原始字符串，让 Tomli 处理反斜杠转义。
    text = r"""
    ["问候"]
    "直接书写" = "你好，世界 🌍"
    "双引号" = "\u4F60\u597D，\u4E16\u754C \U0001F30D"
    "单引号" = '\u4F60\u597D，\u4E16\u754C \U0001F30D'
    """
    with BytesIO(text.encode("utf-8")) as fp:
        config = tomli.load(fp)
    assert config == tomli.loads(text)

    greeting = config["问候"]
    assert greeting["直接书写"] == greeting["双引号"] == "你好，世界 🌍"
    assert greeting["单引号"] == r"\u4F60\u597D，\u4E16\u754C \U0001F30D"
    for key, value in greeting.items():
        print(key, value)


if __name__ == "__main__":
    main()
