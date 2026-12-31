"""用本地 flit_core 检查空配置、特殊字符和无效版本号。"""

import os
import sys
from pathlib import Path
from tempfile import TemporaryDirectory


def project_config(name="demo-pkg", version="0.1.0"):
    return f"""\
[project]
name = "{name}"
version = "{version}"
description = "支持中文摘要"
"""


def main():
    core_root = Path(__file__).resolve().parents[1] / "flit_core"
    sys.path.insert(0, str(core_root))
    from flit_core import buildapi

    if Path(buildapi.__file__).resolve() != core_root / "flit_core" / "buildapi.py":
        raise RuntimeError("未加载本仓库的 flit_core.buildapi")

    from flit_core.common import InvalidVersion
    from flit_core.config import ConfigError

    # 每次只改变一项输入，同时检查异常类型和报错原因。
    cases = [
        ("空配置", "", ConfigError, "No [project] table"),
        ("项目名含 @", project_config(name="demo@pkg"), ConfigError, "name demo@pkg"),
        ("无效版本号", project_config(version="latest"), InvalidVersion, "PEP 440"),
    ]

    with TemporaryDirectory() as tmp:
        original_dir = Path.cwd()
        try:
            os.chdir(tmp)
            Path("demo_pkg.py").write_text("", encoding="utf-8")
            config = Path("pyproject.toml")
            for label, content, error, reason in cases:
                config.write_text(content, encoding="utf-8")
                try:
                    buildapi.get_requires_for_build_wheel()
                except error as exc:
                    if reason not in str(exc):
                        raise
                    print(f"{label} → {type(exc).__name__}: {exc}")
                else:
                    raise AssertionError(f"{label} 应触发 {error.__name__}")

            # 对照组使用合法的连字符和中文摘要。
            config.write_text(project_config(), encoding="utf-8")
            requirements = buildapi.get_requires_for_build_wheel()
            if requirements != []:
                raise AssertionError(f"出现意外的构建依赖 {requirements}")
            print(f"项目名含连字符，摘要含中文 → 额外构建依赖 {requirements}")
        finally:
            os.chdir(original_dir)


if __name__ == "__main__":
    sys.dont_write_bytecode = True
    # 确保本次运行按默认规则拒绝无效版本号。
    os.environ.pop("FLIT_ALLOW_INVALID", None)
    main()
