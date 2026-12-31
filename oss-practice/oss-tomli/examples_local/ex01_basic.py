"""用 tomli.loads 解析 TOML 字符串并读取嵌套配置。"""

from pathlib import Path
import sys

# 优先导入本仓库 src 目录中的 tomli。
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import tomli


def main():
    text = """
title = "Demo"

[server]
port = 8080
enabled = true
"""
    config = tomli.loads(text)
    print(config)
    print("服务端口", config["server"]["port"])


if __name__ == "__main__":
    main()
