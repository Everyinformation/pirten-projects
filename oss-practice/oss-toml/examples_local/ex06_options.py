"""对比默认编码器和 preserve=True 对 TOML 内联表的处理。"""

import sys
from pathlib import Path

# 直接运行脚本时，优先导入项目根目录下的 toml 包。
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import toml


CONFIG = """
window = {width=800, height=600}

[editor]
font_size = 14
"""


def main():
    config = toml.loads(CONFIG)
    config["window"]["width"] = 1024

    default = toml.dumps(config)
    encoder = toml.TomlEncoder(preserve=True)
    preserved = toml.dumps(config, encoder=encoder)

    print("默认输出：")
    print(default)
    print("启用 preserve=True：")
    print(preserved, end="")

    # 两种写法的表结构相同，只有 window 的表示形式不同。
    assert toml.loads(default) == toml.loads(preserved) == config
    assert "[window]" in default and "window = {" in preserved
    assert "[editor]" in preserved

    # 专用编码器也能启用这一选项。
    inline_encoder = toml.TomlPreserveInlineDictEncoder()
    assert toml.dumps(config, encoder=inline_encoder) == preserved


if __name__ == "__main__":
    main()
