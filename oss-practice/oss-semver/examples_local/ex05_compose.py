"""结合 csv、io 和 semver 检查依赖是否达到最低版本要求。"""

import csv
import sys
from io import StringIO
from pathlib import Path

# 从本仓库的 src/semver 导入。
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from semver import Version


DEPENDENCIES = """name,installed,minimum
parser,1.9.0,1.10.0
renderer,2.0.0-rc.1,2.0.0
storage,3.1.0+build.7,3.1.0
logger,1.5.0,1.4.2
"""


def main():
    # StringIO 让 DictReader 可以直接读取内存中的 CSV 文本。
    outdated = []
    for row in csv.DictReader(StringIO(DEPENDENCIES)):
        name = row["name"]
        installed = Version.parse(row["installed"])
        minimum = Version.parse(row["minimum"])
        if installed < minimum:
            outdated.append(name)
            status = "需要升级"
        else:
            status = "符合要求"
        print(f"{name}  当前 {installed}  最低 {minimum}  {status}")

    print(f"需要升级的依赖共 {len(outdated)} 个", *outdated)


if __name__ == "__main__":
    main()
