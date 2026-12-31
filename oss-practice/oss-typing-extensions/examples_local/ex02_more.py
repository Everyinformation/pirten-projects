"""用画布配置演示 TypedDict 的字段约束和 get_type_hints 的参数。"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from typing_extensions import ReadOnly, Required, TypedDict, get_type_hints


class CanvasOptions(TypedDict, total=False):
    name: Required[ReadOnly[str]]
    width: int
    height: int


if __name__ == "__main__":
    options: CanvasOptions = {"name": "草图", "width": 800}
    width = options.get("width", 640)
    height = options.get("height", 600)
    print(f"{options['name']} {width} × {height}")

    assert CanvasOptions.__required_keys__ == {"name"}
    assert CanvasOptions.__optional_keys__ == {"width", "height"}
    assert CanvasOptions.__readonly_keys__ == {"name"}
    print("必填键", sorted(CanvasOptions.__required_keys__))
    print("可选键", sorted(CanvasOptions.__optional_keys__))
    print("只读键", sorted(CanvasOptions.__readonly_keys__))

    # 默认只返回基础类型，include_extras=True 保留字段限定符。
    basic = get_type_hints(CanvasOptions)
    detailed = get_type_hints(CanvasOptions, include_extras=True)
    assert basic["name"] is str
    assert detailed["name"] == Required[ReadOnly[str]]
    print("name 的默认标注", basic["name"])
    print("name 的完整标注", detailed["name"])
