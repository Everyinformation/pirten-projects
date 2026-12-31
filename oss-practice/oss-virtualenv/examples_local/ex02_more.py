"""用 VirtualEnvOptions 查看解释器候选列表、参数来源和日志详细程度。"""

import os
import sys
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path


def main() -> None:
    # 直接加载本地配置子模块，跳过依赖 filelock 的顶层初始化。
    init = Path(__file__).resolve().parents[1] / "src/virtualenv/__init__.py"
    sys.dont_write_bytecode = True
    spec = spec_from_file_location("virtualenv", init)
    if not init.is_file() or spec is None:
        raise ImportError("未找到当前项目的 virtualenv 源码")
    sys.modules["virtualenv"] = module_from_spec(spec)
    from virtualenv.config.cli.parser import ExtendAction, VirtualEnvConfigParser, VirtualEnvOptions

    # 仅使用示例提供的配置，不读取用户的 virtualenv.ini。
    env = {"VIRTUALENV_CONFIG_FILE": os.devnull, "VIRTUALENV_PYTHON": ">=3.11,<3.13"}
    options = VirtualEnvOptions()
    parser = VirtualEnvConfigParser(options=options, env=env)
    parser.add_argument("-p", "--python", type=str, nargs=1, action=ExtendAction, default=[])
    levels = parser.add_mutually_exclusive_group()
    levels.add_argument("-v", "--verbose", action="count", default=2)
    levels.add_argument("-q", "--quiet", action="count", default=0)

    # 每次解析都会更新同一个 options 对象。
    def preview(args: list[str]) -> None:
        parser.parse_args(args)
        print("参数", args)
        print("  解释器候选", options.python, "来源", options.get_source("python"))
        print("  日志详细程度", options.verbosity)

    preview([])
    assert options.python == [">=3.11,<3.13"] and options.verbosity == 2
    assert options.get_source("python") == "env var"

    preview(["-p", "python3.13", "--python", "python3.12", "-vv"])
    assert options.python == ["python3.13", "python3.12"] and options.verbosity == 4
    assert options.get_source("python") == "cli"

    preview(["-qqq"])
    assert options.python == [">=3.11,<3.13"] and options.verbosity == 0
    assert options.get_source("python") == "env var"


if __name__ == "__main__":
    main()
