"""演示 tomli.loads 如何处理空文档、特殊字符和重复键。"""

from pathlib import Path
import sys

# 优先导入本仓库 src 目录中的 tomli。
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import tomli


def main():
    empty = tomli.loads("")
    assert empty == {}
    print("空文档", empty)

    # 用原始字符串把 \n 留给 TOML 解析器处理。
    special = tomli.loads(r'message = "你好 #1\n下一行" # 注释')
    assert special == {"message": "你好 #1\n下一行"}
    print("特殊字符", special)

    try:
        tomli.loads("port = 80\nport = 81\n")
    except tomli.TOMLDecodeError as exc:
        assert exc.lineno == 2
        print("重复键", type(exc).__name__, exc)
    else:
        raise AssertionError("重复键应触发 TOMLDecodeError")


if __name__ == "__main__":
    main()
