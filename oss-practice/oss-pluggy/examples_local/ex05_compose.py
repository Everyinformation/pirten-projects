"""用 csv 读取库存表，交给 pluggy 插件检查，再用 Counter 汇总。"""

from collections import Counter
import csv
from io import StringIO
from pathlib import Path
import sys

# 优先使用本仓库 src/ 下的 pluggy。
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import pluggy


PROJECT = "inventory"
hookspec = pluggy.HookspecMarker(PROJECT)
hookimpl = pluggy.HookimplMarker(PROJECT)

INVENTORY = """item,quantity,minimum
铅笔,12,5
"便签,黄色",2,5
橡皮,-1,3
直尺,4,4
"""


class InventorySpec:
    @hookspec(firstresult=True)
    def check_stock(self, quantity, minimum):
        """返回首个库存问题，未发现问题时返回 None。"""


class NegativeStock:
    @hookimpl(tryfirst=True)
    def check_stock(self, quantity):
        # 负数也低于补货线，优先提示核对数据。
        if quantity < 0:
            return "数量异常"
        return None


class LowStock:
    @hookimpl
    def check_stock(self, quantity, minimum):
        if quantity < minimum:
            return "需要补货"
        return None


def main():
    pm = pluggy.PluginManager(PROJECT)
    pm.add_hookspecs(InventorySpec)
    pm.register(NegativeStock())
    pm.register(LowStock())

    counts = Counter()
    with StringIO(INVENTORY, newline="") as table:
        for row in csv.DictReader(table):
            status = pm.hook.check_stock(
                quantity=int(row["quantity"]), minimum=int(row["minimum"])
            )
            if status is None:
                status = "库存正常"
            counts[status] += 1
            print(f"{row['item']} -> {status}")

    print("汇总", "，".join(f"{status} {n} 项" for status, n in counts.items()))


if __name__ == "__main__":
    main()
