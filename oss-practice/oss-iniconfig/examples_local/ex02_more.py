"""对比解析选项对节名空白和十六进制颜色值的影响。"""

import sys
from pathlib import Path

# 直接运行示例时优先导入本项目的源码。
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from iniconfig import IniConfig


def main() -> None:
    data = """[ theme ]
accent = #336699
"""
    default = IniConfig.parse("theme.ini", data=data)
    custom = IniConfig.parse(
        "theme.ini",
        data=data,
        strip_section_whitespace=True,
        strip_inline_comments=False,
    )

    # 默认解析会把颜色值中的 # 当作行内注释的起点。
    assert default[" theme "]["accent"] == ""
    assert custom["theme"]["accent"] == "#336699"

    for label, config in [("默认", default), ("自定义", custom)]:
        for section in config:
            print(f"{label}  节名={section.name!r}  accent={section['accent']!r}")


if __name__ == "__main__":
    main()
