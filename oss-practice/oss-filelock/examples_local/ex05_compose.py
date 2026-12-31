"""用 FileLock、线程池和 csv 并发生成一份销售报表。"""

import csv
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Barrier
from types import ModuleType

# 从本项目加载源码，未构建时仅在内存中补上版本信息。
src = Path(__file__).resolve().parents[1] / "src"
sys.path.insert(0, str(src))
if not (src / "filelock" / "version.py").is_file():
    version_module = ModuleType("filelock.version")
    version_module.version = "0+local"
    sys.modules["filelock.version"] = version_module

import filelock

if Path(filelock.__file__).resolve() != src / "filelock" / "__init__.py":
    raise ImportError("请使用本项目的 src/filelock")

HEADER = ["商品", "数量"]


def append_sale(report: Path, sale: tuple[str, int], start: Barrier) -> None:
    lock = filelock.FileLock(report.with_suffix(".csv.lock"), timeout=5)
    start.wait(timeout=5)  # 所有线程就绪后，一起尝试写入。

    # 在锁内检查是否需要表头，并在释放锁前关闭文件、刷出缓冲数据。
    with lock, report.open("a", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream)
        if stream.tell() == 0:
            writer.writerow(HEADER)
        writer.writerow(sale)


def main() -> None:
    sales = [("彩笔, 12色", 3), ("笔记本", 2), ("橡皮", 4)]
    with TemporaryDirectory() as directory:
        report = Path(directory) / "sales.csv"
        start = Barrier(len(sales))
        with ThreadPoolExecutor(max_workers=len(sales)) as pool:
            tasks = [pool.submit(append_sale, report, sale, start) for sale in sales]
            for task in tasks:
                task.result()  # 将工作线程中的异常传回主线程。

        with report.open(encoding="utf-8", newline="") as stream:
            rows = list(csv.reader(stream))

        # 写入顺序由线程调度决定，按内容核对每一行。
        assert rows[0] == HEADER and rows.count(HEADER) == 1
        records = [(name, int(quantity)) for name, quantity in rows[1:]]
        assert sorted(records) == sorted(sales)
        print("表头行数 =", rows.count(HEADER))
        print("销售记录数 =", len(records))
        print("销售总件数 =", sum(quantity for _, quantity in records))


if __name__ == "__main__":
    main()
