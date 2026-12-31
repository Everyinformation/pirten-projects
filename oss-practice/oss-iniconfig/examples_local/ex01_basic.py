"""从字符串解析 INI 配置，读取已有的键并为缺失的键提供默认值。"""

import sys
from pathlib import Path

# 直接运行示例时优先导入本项目的源码。
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from iniconfig import IniConfig


def main() -> None:
    data = """[app]
name = demo
theme = dark
"""
    ini = IniConfig.parse("demo.ini", data=data)
    print("应用名称:", ini["app"]["name"])
    print("主题:", ini["app"]["theme"])
    print("语言:", ini.get("app", "language", default="zh-CN"))


if __name__ == "__main__":
    main()
