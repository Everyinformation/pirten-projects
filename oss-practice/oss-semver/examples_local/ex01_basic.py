"""用本地 semver 解析、匹配和递增版本号。"""

import sys
from pathlib import Path

# 优先加载本仓库的 src/semver，无需安装。
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from semver import Version


def main():
    version = Version.parse("1.2.3")
    print("版本号", version)
    print("主版本号、次版本号、修订号", version.major, version.minor, version.patch)
    print("满足 >=1.2.0", version.match(">=1.2.0"))

    updated = version.bump_patch()
    print("递增修订号后", updated)
    print("新版本高于原版本", updated > version)
    print("原版本仍为", version)


if __name__ == "__main__":
    main()
