"""检查 pyvenv.cfg 的空配置、换行和 UTF-8 字节数边界，不写入文件。"""

import sys
from collections import OrderedDict
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path


def main() -> None:
    # 直接从当前项目加载配置子模块，跳过依赖 filelock 的顶层初始化。
    init = Path(__file__).resolve().parents[1] / "src/virtualenv/__init__.py"
    sys.dont_write_bytecode = True
    spec = spec_from_file_location("virtualenv", init)
    if not init.is_file() or spec is None:
        raise ImportError("未找到当前项目的 virtualenv 源码")
    sys.modules["virtualenv"] = module_from_spec(spec)
    from virtualenv.create.pyenv_cfg import PyEnvCfg

    path = Path("pyvenv.cfg")
    cfg = PyEnvCfg(OrderedDict(), path)
    empty = cfg.serialize()
    assert empty == b""
    print("空配置", empty)

    # 提示符可以把换行替换成空格，但路径必须保留原值。
    cfg["prompt"] = "项目\n测试 = A"
    text = cfg.serialize().decode("utf-8")
    assert text == 'prompt = "项目 测试 = A"\n'
    print("含换行的提示符", repr(text))

    def expect_error(config: PyEnvCfg, label: str, message: str) -> None:
        try:
            config.serialize()
        except ValueError as exc:
            assert message in str(exc)
            print(label, type(exc).__name__, exc)
        else:
            raise AssertionError(f"{label} 应触发 ValueError")

    bad_path = PyEnvCfg(OrderedDict(home="demo\npython"), path)
    expect_error(bad_path, "含换行的 home", "cannot record home")

    # 先计算整个配置的实际字节数，再用单字节字符补到 32 KiB 以下一字节。
    cfg["implementation"] = "CPython"
    cfg["python-version"] = "3.11"
    limit = 32 * 1024
    cfg["prompt"] += "x" * (limit - 1 - len(cfg.serialize()))
    size = len(cfg.serialize())
    assert size == limit - 1
    print(size, "字节，序列化成功")

    cfg["prompt"] += "x"
    expect_error(cfg, f"{limit} 字节", "smaller than 32 KiB")


if __name__ == "__main__":
    main()
