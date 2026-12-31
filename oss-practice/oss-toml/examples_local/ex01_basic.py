"""用 loads 读取 TOML 配置，修改后用 dumps 生成 TOML 文本。"""

import sys
from pathlib import Path

# 直接运行脚本时，优先导入项目根目录下的 toml 包。
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import toml


def main():
    text = """[app]
name = "demo"
enabled = true
"""
    config = toml.loads(text)
    print("解析后的字典：")
    print(config)

    config["app"]["enabled"] = False
    print("修改后的 TOML：")
    print(toml.dumps(config), end="")


if __name__ == "__main__":
    main()
