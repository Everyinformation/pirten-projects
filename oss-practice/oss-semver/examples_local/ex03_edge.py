"""观察 Version.parse() 如何处理边界输入。"""

import sys
from pathlib import Path

# 从本仓库的 src/semver 导入。
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from semver import Version


def main():
    cases = [
        "",                     # 空字符串
        "1.2.3\n",              # 末尾有换行符
        "1.2.3-rc_1",           # 预发布标识含下划线
        "01.2.3",               # 主版本号有前导零
        "1.2.3-rc.01",          # 纯数字预发布标识有前导零
        "1.2.3-rc.1+build.01",  # 构建元数据允许前导零
        None,                   # 输入类型错误
    ]
    for value in cases:
        try:
            version = Version.parse(value)
        except (ValueError, TypeError) as error:
            print(f"{value!r} -> {type(error).__name__}")
        else:
            print(f"{value!r} -> 解析成功，版本为 {version}")


if __name__ == "__main__":
    main()
