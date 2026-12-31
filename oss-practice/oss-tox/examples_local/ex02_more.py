"""把 tox 配置中的命令转换为执行请求，预览参数而不启动子进程。"""

import sys
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    # 与 ex01 相同，只登记本地源码路径，跳过依赖完整 CLI 的包初始化。
    source = ROOT / "src" / "tox"
    for name, folder in (("tox", source), ("tox.execute", source / "execute")):
        spec = spec_from_file_location(name, folder / "__init__.py")
        sys.modules[name] = module_from_spec(spec)

    from tox.config.types import Command
    from tox.execute.request import ExecuteRequest, StdinSource

    # 开头的 "-" 交给 tox 处理，pytest 只接收其后的参数。
    command = Command(["-", "python", "-m", "pytest", "-k", "fast or smoke"])
    request = ExecuteRequest(
        cmd=command.args,
        cwd=ROOT,
        env={},
        stdin=StdinSource.OFF,
        run_id="commands[0]",
        capture=True,
    )

    assert command.ignore_exit_code and command.raw_args == ["-", *request.cmd]
    assert request.cmd == ["python", "-m", "pytest", "-k", "fast or smoke"]
    assert request.stdin is StdinSource.OFF and request.capture

    print(f"忽略非零退出码 = {command.ignore_exit_code}")
    print(f"{request.run_id} = {request.shell_cmd}")
    print(f"stdin = {request.stdin.name}, capture = {request.capture}")


if __name__ == "__main__":
    main()
