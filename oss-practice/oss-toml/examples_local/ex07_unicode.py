"""对比 TOML 中直接写入的中文、Unicode 转义和字面量字符串。"""

import sys
from pathlib import Path

# 直接运行脚本时，优先导入项目根目录下的 toml 包。
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import toml


# 使用 Python 原始字符串，让 TOML 解析器处理反斜杠。
CONFIG = r"""
["界面"]
"欢迎语" = "你好，世界！🌍"
"转义写法" = "\u4F60\u597D，世界！\U0001F30D"
"字面量" = '\u4F60'
"""


def main():
    config = toml.loads(CONFIG)
    ui = config["界面"]
    assert ui["欢迎语"] == ui["转义写法"] == "你好，世界！🌍"
    assert ui["字面量"] == r"\u4F60"
    print("双引号中的转义：", ui["转义写法"])
    print("单引号中的字面量：", ui["字面量"])

    text = toml.dumps(config)
    assert toml.loads(text) == config
    print("重新生成的 TOML：")
    print(text, end="")


if __name__ == "__main__":
    main()
