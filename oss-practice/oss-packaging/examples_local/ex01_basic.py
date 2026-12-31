"""用本地 packaging 比较版本、解析依赖并筛选候选版本。"""

import sys
from pathlib import Path


def main() -> None:
    # 优先使用本项目的源码，避免导入系统安装的 packaging。
    sys.dont_write_bytecode = True
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

    from packaging.requirements import Requirement
    from packaging.version import Version

    version = Version("1.10")
    print("1.10 比 1.9 新：", version > Version("1.9"))

    req = Requirement('demo[fast]>=1.2,<2; python_version >= "3.10"')
    print("包名：", req.name)
    print("可选功能：", sorted(req.extras))
    if req.marker is not None:
        applies = req.marker.evaluate({"python_version": "3.11"})
        print("在 Python 3.11 下生效：", applies)

    # req.specifier 是一个 SpecifierSet，可检查单个版本，也可批量筛选。
    print("版本约束：", req.specifier)
    print("1.10 满足约束：", version in req.specifier)
    candidates = ["1.1", "1.10", "2.0"]
    print("筛选结果：", list(req.specifier.filter(candidates)))


if __name__ == "__main__":
    main()
