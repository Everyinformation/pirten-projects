"""演示 toml.loads 如何处理空输入、特殊字符和重复键。"""

import sys
from pathlib import Path

# 直接运行脚本时，优先导入项目根目录下的 toml 包。
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import toml


def main():
    empty = toml.loads("")
    assert empty == {}
    print("空输入：", empty)

    # 用原始字符串把 \n 留给 TOML 解析器处理。
    text = r'message = "你好 #1\n第二行" # 行尾注释'
    config = toml.loads(text)
    assert config == {"message": "你好 #1\n第二行"}
    assert toml.loads(toml.dumps(config)) == config
    print("特殊字符：", config)

    try:
        toml.loads("port = 8000\nport = 8001")
    except toml.TomlDecodeError as exc:
        assert (exc.lineno, exc.colno) == (2, 1)
        print(f"重复键：{type(exc).__name__} — {exc}")
    else:
        raise AssertionError("重复定义 port 应触发 TomlDecodeError")


if __name__ == "__main__":
    main()
