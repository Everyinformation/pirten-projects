"""用 SpecifierSet.filter() 筛选发行记录，比较三种预发布版策略。"""

import sys
from operator import itemgetter
from pathlib import Path


def main() -> None:
    sys.dont_write_bytecode = True
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

    from packaging.specifiers import SpecifierSet

    spec = SpecifierSet(">=1.2,<2")
    stable = {"version": "1.4", "format": "wheel"}
    preview = {"version": "1.5rc1", "format": "sdist"}
    outside = {"version": "2.0", "format": "wheel"}
    version_of = itemgetter("version")

    # 第二组仍有正式版 2.0，但它超出了允许的版本范围。
    for candidates in ([stable, preview, outside], [preview, outside]):
        print("候选版本：", [version_of(item) for item in candidates])
        for policy in (None, True, False):
            # key 只提取用于比较的版本号，筛选结果仍是完整的发行记录。
            matches = spec.filter(candidates, prereleases=policy, key=version_of)
            selected = [f"{item['version']} ({item['format']})" for item in matches]
            print(f"  prereleases={policy} -> {selected}")


if __name__ == "__main__":
    main()
