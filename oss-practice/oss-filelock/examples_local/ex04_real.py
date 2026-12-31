"""两个进程同时预订最后一件商品，用文件锁防止超卖。"""

import json
import sys
from multiprocessing import get_context
from multiprocessing.synchronize import Barrier
from pathlib import Path
from tempfile import TemporaryDirectory
from types import ModuleType

# 主进程和子进程都从本项目加载源码，未构建时仅在内存中补上版本信息。
src = Path(__file__).resolve().parents[1] / "src"
sys.path.insert(0, str(src))
if not (src / "filelock" / "version.py").is_file():
    version_module = ModuleType("filelock.version")
    version_module.version = "0+local"
    sys.modules["filelock.version"] = version_module

import filelock

if Path(filelock.__file__).resolve() != src / "filelock" / "__init__.py":
    raise ImportError("请使用本项目的 src/filelock")


def reserve(inventory: Path, order_id: str, start: Barrier) -> None:
    lock = filelock.FileLock(inventory.with_suffix(".lock"), timeout=5)
    start.wait(timeout=10)  # 两个进程都准备好后再竞争同一把锁。

    # 查库存、扣库存和记录订单必须在同一次持锁期间完成。
    with lock:
        data = json.loads(inventory.read_text(encoding="utf-8"))
        if data["stock"] > 0:
            data["stock"] -= 1
            data["orders"][order_id] = "预订成功"
        else:
            data["orders"][order_id] = "库存不足"

        # 先写完同目录下的临时文件，再一次性替换库存文件。
        pending = inventory.with_suffix(".tmp")
        pending.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
        pending.replace(inventory)


def main() -> None:
    with TemporaryDirectory() as directory:
        inventory = Path(directory) / "inventory.json"
        inventory.write_text('{"stock": 1, "orders": {}}', encoding="utf-8")

        ctx = get_context("spawn")
        order_ids = ("A", "B")
        start = ctx.Barrier(len(order_ids))
        workers = [ctx.Process(target=reserve, args=(inventory, order, start)) for order in order_ids]
        for worker in workers:
            worker.start()
        for worker in workers:
            worker.join()
        if any(worker.exitcode != 0 for worker in workers):
            raise RuntimeError("预订进程异常退出")

        result = json.loads(inventory.read_text(encoding="utf-8"))
        orders = result["orders"]
        assert set(orders) == set(order_ids)
        assert sorted(orders.values()) == sorted(["预订成功", "库存不足"])
        assert result["stock"] == 0
        for order in order_ids:
            print(f"订单 {order} {orders[order]}")
        print("剩余库存 =", result["stock"])


if __name__ == "__main__":
    main()
