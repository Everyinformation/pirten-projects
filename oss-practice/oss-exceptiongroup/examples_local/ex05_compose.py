"""用线程池解析模拟入库记录，按异常类型汇总 JSON 和数量错误。"""

import json
import sys
from concurrent.futures import ThreadPoolExecutor
from functools import partial
from pathlib import Path
from types import ModuleType

RECORDS = (
    '{"quantity": 12}',
    '{"quantity": -2}',
    '{"quantity": }',
    '{"quantity": "5"}',
    '{"quantity": 8}',
)


def read_quantity(text):
    record = json.loads(text)
    if not isinstance(record, dict) or "quantity" not in record:
        raise ValueError("缺少 quantity 字段")
    quantity = record["quantity"]
    if type(quantity) is not int or quantity <= 0:
        raise ValueError(f"数量必须是正整数，收到 {quantity!r}")
    return quantity


def report(label, group):
    print(f"{label}（{len(group.exceptions)} 条）")
    for record in group.exceptions:
        for error in record.exceptions:
            print(f"- {record.message}：{error}")


def main():
    from exceptiongroup import ExceptionGroup, catch

    quantities = []
    failures = []
    with ThreadPoolExecutor(max_workers=3) as pool:
        tasks = [pool.submit(read_quantity, text) for text in RECORDS]
        # 按提交顺序取结果，确保记录编号和报告顺序稳定。
        for index, task in enumerate(tasks, start=1):
            try:
                quantities.append(task.result())
            except ValueError as error:
                failures.append(ExceptionGroup(f"第 {index} 条", [error]))

    # JSONDecodeError 继承 ValueError，先匹配更具体的类型。
    handlers = {
        json.JSONDecodeError: partial(report, "JSON 语法错误"),
        ValueError: partial(report, "数量校验错误"),
    }
    with catch(handlers):
        if failures:
            raise ExceptionGroup("入库数据错误", failures)

    print(f"有效记录 {len(quantities)} 条，合计入库 {sum(quantities)} 件。")


if __name__ == "__main__":
    src = Path(__file__).resolve().parents[1] / "src"
    sys.path.insert(0, str(src))

    # 未构建的源码缺少 _version.py，仅在当前进程中补上版本信息。
    if not (src / "exceptiongroup" / "_version.py").is_file():
        version = ModuleType("exceptiongroup._version")
        version.version = "0+local"
        sys.modules[version.__name__] = version

    main()
