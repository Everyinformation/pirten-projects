"""在临时目录中比较 .venv 指向文件和 .gitignore 的生成规则。"""

import os
import platform
import sys
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace


def main() -> None:
    # 从本地加载创建器，跳过依赖 filelock 的顶层初始化。
    package = Path(__file__).resolve().parents[1] / "src/virtualenv"
    sys.dont_write_bytecode = True
    init = package / "__init__.py"
    spec = spec_from_file_location("virtualenv", init)
    if not init.is_file() or spec is None:
        raise ImportError("未找到当前项目的 virtualenv 源码")
    sys.modules["virtualenv"] = module_from_spec(spec)
    if not (package / "version.py").is_file():
        # 构建时才生成的版本号仅用于内存中的配置，本例不写 pyvenv.cfg。
        sys.modules["virtualenv.version"] = SimpleNamespace(__version__="0+demo")

    from virtualenv.config.cli.parser import VirtualEnvConfigParser, VirtualEnvOptions
    from virtualenv.create.creator import Creator, CreatorMeta

    class DirectoryOnlyCreator(Creator):
        def create(self) -> None:
            # 只创建空目录，文件生成逻辑仍由本库的 Creator.run() 执行。
            self.dest.mkdir()

    interpreter = SimpleNamespace(
        system_executable=sys.executable,
        implementation=platform.python_implementation(),
        version_info=sys.version_info,
    )

    def preview(project: bool, *flags: str) -> tuple[str, bool]:
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            if project:
                (root / "pyproject.toml").touch()
            parser = VirtualEnvConfigParser(
                options=VirtualEnvOptions(app_data=None), env={"VIRTUALENV_CONFIG_FILE": os.devnull}
            )
            DirectoryOnlyCreator.add_parser_arguments(parser, interpreter, CreatorMeta(), app_data=None)
            dest = root / "demo"
            options = parser.parse_args([*flags, str(dest)])
            DirectoryOnlyCreator(options, interpreter).run()

            redirect = root / ".venv"
            target = redirect.read_text(encoding="utf-8").strip() if redirect.is_file() else "无"
            has_ignore = (dest / ".gitignore").is_file()
            kind = "项目目录" if project else "普通目录"
            print(kind, " ".join(flags) or "默认", f".venv={target}", f".gitignore={has_ignore}", sep="  ")
            return target, has_ignore

    cases = [
        (False, [], ("无", True)),
        (True, [], ("demo", True)),
        (False, ["--venv-redirect"], ("demo", True)),
        (True, ["--no-venv-redirect"], ("无", True)),
        (True, ["--no-vcs-ignore"], ("demo", False)),
    ]
    for project, flags, expected in cases:
        result = preview(project, *flags)
        assert result == expected, (flags, result)


if __name__ == "__main__":
    main()
