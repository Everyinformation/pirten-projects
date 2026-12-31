"""在 CI 运行测试前检查 pyvenv.cfg。无参数时仅检查临时样例。"""

import argparse
import sys
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
from tempfile import TemporaryDirectory


REQUIRED_PYTHON = "3.12"


def check(folder: Path) -> list[str]:
    from virtualenv.create.pyenv_cfg import PyEnvCfg

    try:
        if not (folder / "pyvenv.cfg").is_file():
            return ["找不到 pyvenv.cfg"]
        config = PyEnvCfg.from_folder(folder).content
    except (OSError, ValueError):
        return ["无法读取 pyvenv.cfg"]

    problems = []
    # 兼容只记录完整版本号的配置，例如 version = 3.12.4。
    version = config.get("python-version") or config.get("version_info") or config.get("version", "")
    parts = version.split(".")
    if len(parts) < 2 or not all(part.isdecimal() for part in parts[:2]):
        problems.append("Python 版本缺失或格式错误")
    elif (actual := ".".join(parts[:2])) != REQUIRED_PYTHON:
        problems.append(f"需要 Python {REQUIRED_PYTHON}，配置为 {actual}")

    shared = config.get("include-system-site-packages", "").lower()
    if shared == "true":
        problems.append("启用了系统第三方包")
    elif shared != "false":
        problems.append("未明确禁用系统第三方包")
    return problems


def report(folder: Path) -> bool:
    problems = check(folder)
    if problems:
        print(f"[未通过] {folder.name}  {'，'.join(problems)}")
        return False
    print(f"[通过] {folder.name}  Python {REQUIRED_PYTHON}，系统第三方包已禁用")
    return True


def demo() -> None:
    # 仅写入虚构的配置样本，不创建或运行虚拟环境。
    samples = {
        "web": "python-version = 3.12\ninclude-system-site-packages = false\n",
        "worker": "version = 3.11.9\ninclude-system-site-packages = true\n",
        "docs": None,
    }
    with TemporaryDirectory() as tmp:
        for name, content in samples.items():
            folder = Path(tmp) / name
            folder.mkdir()
            if content is not None:
                (folder / "pyvenv.cfg").write_text(content, encoding="utf-8")
            passed = report(folder)
            assert passed == (name == "web")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", nargs="?", type=Path, help="要检查的虚拟环境目录")
    args = parser.parse_args()

    # 只加载当前项目的子模块，绕过依赖 filelock 的顶层初始化。
    init = Path(__file__).resolve().parents[1] / "src/virtualenv/__init__.py"
    sys.dont_write_bytecode = True
    spec = spec_from_file_location("virtualenv", init)
    if not init.is_file() or spec is None:
        raise ImportError("未找到当前项目的 virtualenv 源码")
    sys.modules["virtualenv"] = module_from_spec(spec)

    if args.folder is None:
        demo()
        return 0
    return 0 if report(args.folder) else 1


if __name__ == "__main__":
    raise SystemExit(main())
