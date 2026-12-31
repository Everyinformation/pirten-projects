"""从本地源码预览一个不安装初始包的虚拟环境，不执行创建。"""

import os
import sys
from importlib.util import find_spec, module_from_spec
from pathlib import Path
from tempfile import TemporaryDirectory


def main():
    src = Path(__file__).resolve().parents[1] / "src"
    sys.path.insert(0, str(src))
    sys.dont_write_bytecode = True
    spec = find_spec("virtualenv")
    if spec is None or spec.origin != str(src / "virtualenv" / "__init__.py"):
        raise ImportError("未找到当前项目的 virtualenv 源码")

    with TemporaryDirectory() as tmp:
        dest = Path(tmp) / "demo"
        args = ["--no-seed", str(dest)]
        env = {"VIRTUALENV_CONFIG_FILE": os.devnull, "VIRTUALENV_OVERRIDE_APP_DATA": tmp}

        try:
            from virtualenv import session_via_cli
        except ModuleNotFoundError as exc:
            if exc.name not in {"filelock", "virtualenv.version"}:
                raise
            print(f"缺少 {exc.name}，仅演示参数解析。")
            # 仅设置本地包的搜索路径，绕过依赖不完整的包初始化。
            sys.modules["virtualenv"] = module_from_spec(spec)
            preview_options(args, env)
        else:
            with session_via_cli(args, env=env, setup_logging=False) as session:
                print("目标目录名", session.creator.dest.name)
                print("解释器相对路径", session.creator.exe.relative_to(session.creator.dest))
                print("安装初始包", session.seeder.enabled)

        print("目标目录已创建", dest.exists())


def preview_options(args, env):
    from virtualenv.config.cli.parser import VirtualEnvConfigParser

    # 只注册示例用到的两个参数，跳过解释器查找和插件加载。
    parser = VirtualEnvConfigParser(env=env)
    parser.add_argument("--no-seed", action="store_true")
    parser.add_argument("dest")
    options = parser.parse_args(args)
    print("目标目录名", Path(options.dest).name)
    print("跳过初始包安装", options.no_seed)
    print("no_seed 参数来源", options.get_source("no_seed"))


if __name__ == "__main__":
    main()
