"""用 StyleGuide 选择检查规则并设置行长上限。"""

import sys
from pathlib import Path


def main():
    # 使用项目根目录的 pycodestyle.py，跳过个人配置。
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    import pycodestyle
    pycodestyle.USER_CONFIG = None

    lines = [
        "x=1  \n",  # 故意保留行尾空格。等号两侧缺空格的 E225 未选中。
        'message = "Hello, world!"\n',
    ]
    guide = pycodestyle.StyleGuide(select=["E501", "W291"], max_line_length=20)
    count = guide.input_file("example.py", lines=lines)
    print(f"问题总数：{count}")


if __name__ == "__main__":
    main()
