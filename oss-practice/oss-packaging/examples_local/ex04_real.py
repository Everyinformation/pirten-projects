"""离线部署前，根据模拟的 wheel 缓存清单选择安装文件。"""

import sys
from pathlib import Path


WHEELS = (
    "data_kit-1.9-cp311-cp311-win_amd64.whl",
    "data_kit-1.10-py3-none-any.whl",
    "data_kit-1.10-cp311-cp311-win_amd64.whl",
    "data_kit-1.11-cp312-cp312-win_amd64.whl",
    "data_kit-2.0-py3-none-any.whl",
    "report_tools-3.1-py3-none-any.whl",
    "image_core-1.0-cp311-cp311-manylinux_2_17_x86_64.whl",
)


def main() -> None:
    sys.dont_write_bytecode = True
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

    from packaging import tags
    from packaging.requirements import Requirement
    from packaging.utils import canonicalize_name, parse_wheel_filename

    # 指定部署目标，运行脚本的电脑可以使用其他系统或 Python 版本。
    platforms = ["win_amd64"]
    supported = [
        *tags.cpython_tags((3, 11), abis=["cp311"], platforms=platforms),
        *tags.compatible_tags((3, 11), interpreter="cp311", platforms=platforms),
    ]
    select = tags.create_compatible_tags_selector(supported)

    # 按规范化包名和版本分组，同一版本可能有多个不同平台的 wheel。
    cache = {}
    for filename in WHEELS:
        name, version, _, wheel_tags = parse_wheel_filename(filename)
        versions = cache.setdefault(name, {})
        versions.setdefault(version, []).append((filename, wheel_tags))

    print("部署目标：CPython 3.11 / Windows x86-64")
    for dependency in ("data-kit>=1.8,<2", "report-tools>=3", "image-core>=1"):
        req = Requirement(dependency)
        versions = cache.get(canonicalize_name(req.name), {})
        allowed = req.specifier.filter(versions, prereleases=False)

        # 从最新的正式版开始，优先选择该版本中标签最匹配的文件。
        for version in sorted(allowed, reverse=True):
            best = next(select(versions[version]), None)
            if best is not None:
                print(f"{dependency} -> {best}")
                break
        else:
            print(f"{dependency} -> 缓存中没有兼容的 wheel")


if __name__ == "__main__":
    main()
