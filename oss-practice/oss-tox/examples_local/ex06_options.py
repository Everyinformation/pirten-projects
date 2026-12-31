"""离线对比命令前缀的解析规则和日志中参数的显示方式。"""

import sys
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def mask_case(arg: str) -> str:
    """仅遮盖虚构的测试名，保持每个参数的长度。"""
    return "*" * len(arg) if arg == "demo_case" else arg


def main() -> None:
    # 沿用本地示例的加载方式，跳过需要完整 CLI 依赖的包初始化。
    source = ROOT / "src" / "tox"
    for name, folder in (("tox", source), ("tox.execute", source / "execute")):
        spec = spec_from_file_location(name, folder / "__init__.py")
        sys.modules[name] = module_from_spec(spec)

    from tox.config.types import Command
    from tox.execute.request import ExecuteRequest, StdinSource

    args = ["pytest", "-k", "demo_case"]
    default = Command(["-", *args])
    literal = Command(["-", *args], parse_dash=False)
    inverted = Command(["!", *args], parse_dash=False)

    assert default.args == args and default.ignore_exit_code
    assert literal.args == ["-", *args] and not literal.ignore_exit_code
    assert inverted.args == args and inverted.invert_exit_code
    print(f"前缀 -（默认） {default.shell}  ignore_exit_code={default.ignore_exit_code}")
    print(f"前缀 -（parse_dash=False） {literal.shell}  ignore_exit_code={literal.ignore_exit_code}")
    print(f"前缀 !（parse_dash=False） {inverted.shell}  invert_exit_code={inverted.invert_exit_code}")

    # 仅预览请求，不启动 pytest。
    request = ExecuteRequest(
        cmd=default.args,
        cwd=ROOT,
        env={},
        stdin=StdinSource.OFF,
        run_id="preview",
        redactors=(mask_case,),
    )
    print("日志预览", request.shell_cmd_redacted)
    assert request.redact_command(request.cmd) == ["pytest", "-k", "*" * len("demo_case")]
    assert request.cmd == args


if __name__ == "__main__":
    main()
