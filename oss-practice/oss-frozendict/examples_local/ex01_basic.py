"""演示 frozendict 的创建、读取、遍历和更新。"""

import sys
from pathlib import Path

# 优先使用本项目的源码。
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from frozendict import frozendict


def main():
    config = frozendict(timeout=10, retries=2)
    print("超时时间（秒）", config["timeout"])
    print("调试模式", config.get("debug", False))

    for key, value in config.items():
        print(f"{key} = {value}")

    updated = config.set("retries", 3)
    print("原配置", config)
    print("新配置", updated)


if __name__ == "__main__":
    main()
