"""从本地发布列表中挑选同一主版本下的最新正式版。"""

import sys
from pathlib import Path

# 从本仓库的 src/semver 导入。
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from semver import Version


def available_updates(current, releases):
    updates = []
    for label in releases:
        try:
            version = Version.parse(label)
        except ValueError:
            continue  # 跳过 latest 等非版本标签

        if version.major != current.major or version.prerelease is not None:
            continue
        if version > current:
            updates.append(version)

    return sorted(updates)


def main():
    current = Version.parse("1.9.0")
    releases = ["1.10.0", "2.0.0", "1.9.1", "1.11.0-rc.1", "1.8.4", "latest"]
    updates = available_updates(current, releases)

    print("当前版本", current)
    print("本地发布列表", *releases)
    if updates:
        print("可升级的正式版", *updates)
        print("建议升级到", updates[-1])
    else:
        print("当前主版本下没有更新的正式版")


if __name__ == "__main__":
    main()
