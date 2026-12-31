"""把简化的 tox.ini 转成 JSON 执行计划，只预览环境顺序。"""

import configparser
import json
import sys
from fnmatch import fnmatchcase
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path

INI = """
[tox]
env_list = report, py312, py311, py312

[testenv:report]
depends = py3*
"""


def main() -> None:
    # 沿用本地示例的加载方式，跳过需要完整 CLI 依赖的包初始化。
    source = Path(__file__).resolve().parents[1] / "src" / "tox"
    for name, folder in (("tox", source), ("tox.execute", source / "execute")):
        spec = spec_from_file_location(name, folder / "__init__.py")
        sys.modules[name] = module_from_spec(spec)

    from tox.config.loader.section import Section
    from tox.config.types import EnvList
    from tox.util.graph import stable_topological_sort

    config = configparser.ConfigParser(interpolation=None)
    config.read_string(INI)
    selected = EnvList([item.strip() for item in config["tox"]["env_list"].split(",")])

    # 只在已选环境中匹配依赖。未声明 depends 的环境可以直接运行。
    graph = {}
    for env in selected:
        section = Section("testenv", env).key
        patterns = config.get(section, "depends", fallback="").split(",")
        graph[env] = {
            other
            for other in selected
            if other != env and any(fnmatchcase(other, pattern.strip()) for pattern in patterns)
        }

    order = stable_topological_sort(graph)
    plan = {"selected": list(selected), "order": order}
    print(json.dumps(plan, indent=2))


if __name__ == "__main__":
    main()
