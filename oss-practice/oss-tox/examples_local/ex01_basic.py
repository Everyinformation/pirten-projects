"""用本地 tox 的配置类型查看默认环境和 type 环境的命令。"""

import sys
import tomllib
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    # 未构建的源码缺少版本文件和 CLI 依赖。只登记本地包路径，跳过这两个包的初始化。
    source = ROOT / "src" / "tox"
    for name, folder in (("tox", source), ("tox.execute", source / "execute")):
        spec = spec_from_file_location(name, folder / "__init__.py")
        sys.modules[name] = module_from_spec(spec)

    from tox.config.types import Command, EnvList

    with (ROOT / "tox.toml").open("rb") as file:
        config = tomllib.load(file)

    envs = EnvList(config["env_list"])
    print("默认环境", ", ".join(envs))
    print("type 环境的命令")
    for args in config["env"]["type"]["commands"]:
        print("  " + Command(args).shell)


if __name__ == "__main__":
    main()
