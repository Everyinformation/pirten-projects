"""验证空模板、空字符串、缺失变量和未闭合的表达式。"""

import sys
from pathlib import Path

if __name__ == "__main__":
    # 优先使用本项目的 Jinja。未安装 MarkupSafe 时，可从同级源码目录加载。
    root = Path(__file__).resolve().parents[1]
    sys.path.insert(0, str(root / "src"))
    sys.path.append(str(root.parent / "oss-markupsafe" / "src"))

    from jinja2 import Environment, StrictUndefined, TemplateSyntaxError, UndefinedError

    env = Environment()
    strict_env = Environment(undefined=StrictUndefined)

    empty = env.from_string("").render()
    assert empty == ""
    print(f"空模板 -> {empty!r}")

    source = "{{ item }}"
    missing = env.from_string(source).render()
    assert missing == ""
    print(f"默认模式，缺少 item -> {missing!r}")

    strict_template = strict_env.from_string(source)
    blank = strict_template.render(item="")
    assert blank == ""
    print(f"严格模式，item 为空字符串 -> {blank!r}")

    try:
        strict_template.render()
    except UndefinedError as exc:
        assert "item" in str(exc)
        print(f"严格模式，缺少 item -> {type(exc).__name__}: {exc}")
    else:
        raise AssertionError("严格模式下输出缺失变量应触发 UndefinedError")

    # 未闭合的表达式在创建模板时就会报错。
    try:
        env.from_string("清单\n{{ item")
    except TemplateSyntaxError as exc:
        assert exc.lineno == 2
        print(f"表达式未闭合 -> {type(exc).__name__}（第 {exc.lineno} 行）: {exc.message}")
    else:
        raise AssertionError("未闭合的表达式应触发 TemplateSyntaxError")
