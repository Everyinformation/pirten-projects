"""合并示例 INI、环境变量和命令行参数，输出 JSON 配置报告。"""

import configparser
import json
import shlex
import sys
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
from tempfile import TemporaryDirectory


def write_project_config(path: Path) -> None:
    config = configparser.ConfigParser(interpolation=None)
    config["virtualenv"] = {
        "python": "python3.12\npython3.11",
        "no_seed": "no",
        "prompt": "项目默认",
    }
    with path.open("w", encoding="utf-8") as stream:
        config.write(stream)


def main() -> None:
    # 从当前项目加载配置子模块，跳过依赖 filelock 的顶层初始化。
    init = Path(__file__).resolve().parents[1] / "src/virtualenv/__init__.py"
    sys.dont_write_bytecode = True
    spec = spec_from_file_location("virtualenv", init)
    if not init.is_file() or spec is None:
        raise ImportError("未找到当前项目的 virtualenv 源码")
    sys.modules["virtualenv"] = module_from_spec(spec)
    from virtualenv.config.cli.parser import ExtendAction, VirtualEnvConfigParser

    with TemporaryDirectory() as tmp:
        ini = Path(tmp) / "virtualenv.ini"
        write_project_config(ini)
        env = {"VIRTUALENV_CONFIG_FILE": str(ini), "VIRTUALENV_NO_SEED": "yes", "VIRTUALENV_PROMPT": "CI"}
        parser = VirtualEnvConfigParser(env=env)
        parser.add_argument("-p", "--python", type=str, nargs=1, action=ExtendAction, default=[])
        parser.add_argument("--no-seed", "--without-pip", action="store_true")
        parser.add_argument("--prompt", default=None)

        # shlex 只拆分参数，保留引号内的空格。
        options = parser.parse_args(shlex.split('--prompt "离线 测试"'))
        report = {
            key: {"value": getattr(options, key), "source": options.get_source(key)}
            for key in ("python", "no_seed", "prompt")
        }

    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
