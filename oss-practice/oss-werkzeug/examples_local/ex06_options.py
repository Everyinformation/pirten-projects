"""比较图书封面路由的匹配和 URL 生成选项，不发送网络请求。"""

import sys
from pathlib import Path

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root / "src"))
# 未安装 MarkupSafe 时，使用工作区内相邻的依赖源码。
sys.path.append(str(root.parent / "oss-markupsafe" / "src"))

from werkzeug.routing import Map, MapAdapter, Rule


def cover_adapter(*, build_only=False, sort_parameters=False) -> MapAdapter:
    rule = Rule("/covers/<int:id>", endpoint="cover", build_only=build_only)
    routes = Map([rule], sort_parameters=sort_parameters)
    return routes.bind("example.test", script_name="/library")


if __name__ == "__main__":
    normal = cover_adapter()
    links = cover_adapter(build_only=True, sort_parameters=True)
    values = {"id": 7, "width": 240, "format": "webp"}

    # id 填入路径，width 和 format 默认追加到查询串。
    original = normal.build("cover", values)
    ordered = links.build("cover", values)
    path = links.build("cover", values, append_unknown=False)
    absolute = links.build("cover", values, force_external=True, url_scheme="https")

    assert original == "/library/covers/7?width=240&format=webp"
    assert ordered == "/library/covers/7?format=webp&width=240"
    assert path == "/library/covers/7"
    assert absolute == f"https://example.test{ordered}"
    print("默认顺序 ->", original)
    print("sort_parameters=True ->", ordered)
    print("append_unknown=False ->", path)
    print("force_external=True, url_scheme=https ->", absolute)

    # test() 接收去掉挂载前缀的应用内路径。
    for adapter, build_only in [(normal, False), (links, True)]:
        matched = adapter.test("/covers/7")
        assert matched == (not build_only)
        print(f"build_only={build_only} -> test('/covers/7') = {matched}")
