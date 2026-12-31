"""演示空字典、特殊字符和 TOML 不支持的值。"""

import sys
from pathlib import Path

# 优先导入本项目 src 目录中的 tomli_w。
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import tomli_w


if __name__ == "__main__":
    # 用 repr 显示空字符串，避免把它误看成一个空行。
    print("空字典的输出", repr(tomli_w.dumps({})))

    # 键中的点号属于键名，值中包含双引号、换行和反斜杠。
    config = {"log.message": '打开 "demo"\n目录 docs\\draft'}
    print(tomli_w.dumps(config), end="")

    try:
        tomli_w.dumps({"timeout": None})
    except TypeError as exc:
        print(type(exc).__name__, exc)
