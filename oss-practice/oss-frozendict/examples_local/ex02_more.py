"""比较 deepfreeze 的默认规则和仅本次生效的自定义规则。"""

import sys
from pathlib import Path

# 优先使用本项目的源码。
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from frozendict import deepfreeze, frozendict


def main():
    config = {"formats": ["png", "jpg", "png"]}

    default = deepfreeze(config)
    unique = deepfreeze(config, custom_converters={list: frozenset})

    assert isinstance(default, frozendict) and isinstance(unique, frozendict)
    assert default["formats"] == ("png", "jpg", "png")
    formats = unique["formats"]
    assert isinstance(formats, frozenset) and formats == {"png", "jpg"}
    assert config["formats"] == ["png", "jpg", "png"]
    assert deepfreeze(config) == default

    print("原始列表", config["formats"])
    print("默认转换", default["formats"])
    # frozenset 无序，仅在展示时排序，保证输出稳定。
    print("自定义转换", type(formats).__name__, sorted(formats))


if __name__ == "__main__":
    main()
