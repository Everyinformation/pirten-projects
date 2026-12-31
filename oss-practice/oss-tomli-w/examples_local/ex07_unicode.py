"""用 UTF-8 写入并读回中文、表情符号和重音字符（Python 3.11+）。"""

from io import BytesIO
from pathlib import Path
import sys
import tomllib

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import tomli_w


if __name__ == "__main__":
    config = {
        "界面": {
            "标题": "你好，世界 🌏",
            "提示.打开": '点击"打开"按钮',
        },
        # 两种写法看起来相同，但 Unicode 码点序列不同。
        "重音字符": {"预组合": "\u00e9", "分解": "e\u0301"},
    }

    stream = BytesIO()
    tomli_w.dump(config, stream)
    stream.seek(0)
    if tomllib.load(stream) != config:
        raise ValueError("读回的 Unicode 文本与原配置不一致")
    print(stream.getvalue().decode("utf-8"), end="")
