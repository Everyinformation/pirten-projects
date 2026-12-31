"""验证 ExecuteRequest 对空命令、空字符串参数和特殊字符的处理。"""

import shlex
import sys
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    # 沿用前两个示例的本地加载方式，跳过依赖完整 CLI 的包初始化。
    source = ROOT / "src" / "tox"
    for name, folder in (("tox", source), ("tox.execute", source / "execute")):
        spec = spec_from_file_location(name, folder / "__init__.py")
        sys.modules[name] = module_from_spec(spec)

    from tox.execute.request import ExecuteRequest, StdinSource

    def make_request(args: list[str]) -> ExecuteRequest:
        return ExecuteRequest(cmd=args, cwd=ROOT, env={}, stdin=StdinSource.OFF, run_id="edge")

    try:
        make_request([])
    except ValueError as exc:
        assert str(exc) == "cannot execute an empty command"
        print(f"空命令触发 {type(exc).__name__}({str(exc)!r})")
    else:
        raise AssertionError("空命令应触发 ValueError")

    # -c 后的空字符串是一个独立参数。这里只查看命令行，不运行它。
    args = ["python", "-c", "", "分组 A", "a'b", "a&b"]
    request = make_request(args)
    assert request.cmd == args
    print("参数列表", request.cmd)
    print("命令预览", request.shell_cmd)
    if sys.platform != "win32":
        # Windows 使用另一套命令行引号规则。
        assert shlex.split(request.shell_cmd) == args


if __name__ == "__main__":
    main()
