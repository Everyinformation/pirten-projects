"""对比 bump_prerelease() 的 bump_when_empty 和 token 选项。"""

import sys
from pathlib import Path

# 从本仓库的 src/semver 导入。
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from semver import Version


def main():
    stable = Version.parse("1.2.3")
    default = stable.bump_prerelease()
    candidate = stable.bump_prerelease(bump_when_empty=True)
    print(f"默认设置 {default} > {stable} 为 {default > stable}")
    print(f"bump_when_empty=True {candidate} > {stable} 为 {candidate > stable}")

    # 固定修订号的递增方式，只改变预发布标识的前缀。
    for token in (None, "", "beta"):
        version = stable.bump_prerelease(token=token, bump_when_empty=True)
        print(f"token={token!r} -> {version}")

    # 已有预发布标识时，只递增末尾的数字。
    next_candidate = candidate.bump_prerelease(bump_when_empty=True)
    print(f"再次设置 bump_when_empty=True {candidate} -> {next_candidate}")


if __name__ == "__main__":
    main()
