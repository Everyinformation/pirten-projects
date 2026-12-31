"""解析简写版本号，再推算下一次补丁发布的预发布版和正式版。"""

import sys
from pathlib import Path

# 从本仓库的 src/semver 导入。
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from semver import Version


def main():
    short = "2.4"
    try:
        Version.parse(short)
    except ValueError:
        print(f"默认解析 {short} 失败（ValueError），缺少修订号")

    current = Version.parse(short, optional_minor_and_patch=True)
    beta = current.next_version("prerelease", prerelease_token="beta")
    release = beta.next_version("patch")

    print("补全后的版本", current)
    print("下一个预发布版", beta)
    print("对应的正式版", release)
    assert current < beta < release


if __name__ == "__main__":
    main()
