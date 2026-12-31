"""用 deepfreeze 的逆向转换器跳过已停用的任务批次。"""

import sys
from pathlib import Path

# 优先使用本项目的源码。
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from frozendict import deepfreeze


def active_batches(batches):
    # None 表示停用，空列表表示已启用但暂时没有任务。
    return [batch for batch in batches if batch is not None]


def main():
    batches = (["读取", "校验"], None, [], ["导出"])
    default = deepfreeze(batches)

    # 先将元组转为可编辑的列表，再递归冻结各批次并恢复外层元组。
    active = deepfreeze(batches, custom_inverse_converters={tuple: active_batches})

    assert default == (("读取", "校验"), None, (), ("导出",))
    assert active == (("读取", "校验"), (), ("导出",))
    assert batches == (["读取", "校验"], None, [], ["导出"])
    assert deepfreeze(batches) == default

    print("原始批次", batches)
    print("默认冻结", default)
    print("仅冻结启用的批次", active)


if __name__ == "__main__":
    main()
