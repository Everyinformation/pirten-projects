"""用 attrs 的字段选项定义商品标签的比较、显示和赋值规则。"""

import sys
from pathlib import Path

# 优先从本项目的 src 目录导入 attrs 和 attr。
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from attrs import asdict, define, field, setters
from attrs.exceptions import FrozenAttributeError


@define
class ProductTag:
    # 构造时用 sku，比较时忽略大小写，创建后禁止改写编号。
    code: str = field(alias="sku", eq=str.casefold, on_setattr=setters.frozen)
    # 备注只能用关键字传入，不参与比较，也不显示在 repr 中。
    note: str = field(default="", kw_only=True, eq=False, repr=False)


if __name__ == "__main__":
    tag = ProductTag(sku="PEN-01")
    other = ProductTag(sku="pen-01")
    print("编号大小写不同，标签相等", tag == other)

    tag.note = "放在二号货架"
    print("添加备注后仍相等", tag == other)
    print("标签显示", tag)
    print("字典导出", asdict(tag))

    try:
        tag.code = "PEN-02"
    except FrozenAttributeError as exc:
        print("改写编号失败", type(exc).__name__)
