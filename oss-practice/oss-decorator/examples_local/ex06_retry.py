"""用本地模拟任务演示失败重试和重试耗尽。"""

import sys
from pathlib import Path

# 直接运行脚本时，优先导入项目根目录下的 decorator.py。
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from decorator import decorator


def retry(max_retries, exceptions=(Exception,)):
    """首次调用失败后，遇到指定异常最多再试 max_retries 次。"""
    if type(max_retries) is not int or max_retries < 0:
        raise ValueError("max_retries 必须是非负整数")

    @decorator
    def call(func, /, *args, **kwargs):
        for attempt in range(max_retries + 1):
            try:
                return func(*args, **kwargs)
            except exceptions:
                if attempt == max_retries:
                    raise

    return call


def make_task(max_retries):
    """模拟前两次超时、第三次成功的任务，记录每次调用的结果。"""
    history = []

    @retry(max_retries, exceptions=(TimeoutError,))
    def task():
        attempt = len(history) + 1
        if attempt <= 2:
            error = TimeoutError(f"第 {attempt} 次调用超时")
            print(error)
            history.append(error)
            raise error
        print(f"第 {attempt} 次调用成功")
        history.append("完成")
        return "完成"

    return task, history


if __name__ == "__main__":
    print("允许重试 2 次")
    task, history = make_task(max_retries=2)
    result = task()
    assert result == "完成"
    assert len(history) == 3
    print(f"返回结果  {result}")

    print("\n允许重试 1 次")
    task, history = make_task(max_retries=1)
    try:
        task()
    except TimeoutError as error:
        assert len(history) == 2
        assert error is history[-1]
        print(f"重试耗尽，外层捕获 TimeoutError（{error}）")
    else:
        raise AssertionError("重试耗尽后应抛出最后一次异常")
