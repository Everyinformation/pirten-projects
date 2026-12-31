"""离线比较本项目两个 tox 环境通过 dependency_groups 声明的依赖。"""

import argparse
import sys
import tomllib
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path

from packaging.utils import canonicalize_name

ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    # 只加载当前项目的依赖组解析器，跳过未构建的 tox 顶层包初始化。
    spec = spec_from_file_location("tox", ROOT / "src/tox/__init__.py")
    sys.modules["tox"] = module_from_spec(spec)
    from tox.tox_env.errors import Fail
    from tox.tox_env.python.dependency_groups import resolve

    with (ROOT / "tox.toml").open("rb") as file:
        config = tomllib.load(file)

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("envs", nargs="*", metavar="ENV", help="基准环境和目标环境，默认 docs type")
    names = parser.parse_args().envs or ["docs", "type"]
    if len(names) != 2:
        parser.error("请提供两个环境名，或省略参数使用默认值")

    known = set(config["env_list"]) | set(config["env"])
    base_groups = config["env_run_base"]["dependency_groups"]
    requirements = []
    for name in names:
        if name not in known:
            parser.error(f"未知环境 {name}，可选环境有 {', '.join(sorted(known))}")
        env = config["env"].get(name, {})
        groups = {canonicalize_name(group) for group in env.get("dependency_groups", base_groups)}
        try:
            requirements.append(resolve(ROOT, groups))
        except Fail as exc:
            parser.error(f"{name} 的依赖组解析失败，{exc}")

    before, after = requirements
    print(f"{names[0]} → {names[1]}")
    print(f"依赖声明共 {len(before)} → {len(after)} 条，两边共有 {len(before & after)} 条")
    for label, diff in (("新增", after - before), ("移除", before - after)):
        print(f"{label} {len(diff)} 条")
        for requirement in sorted(map(str, diff)):
            print(f"  {requirement}")


if __name__ == "__main__":
    main()
