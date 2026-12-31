"""用生成器管理内存缓冲区，演示正常退出和异常退出时的清理。"""

import sys
from io import StringIO
from pathlib import Path

# 直接运行脚本时，优先导入项目根目录下的 decorator.py。
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from decorator import contextmanager


@contextmanager
def open_buffer():
    buffer = StringIO()
    try:
        print("[进入] 打开缓冲区")
        yield buffer
    finally:
        buffer.close()
        print("[退出] 已关闭缓冲区")


if __name__ == "__main__":
    print("正常退出")
    with open_buffer() as normal:
        normal.write("hello")
        print(f"[使用] 读取内容 {normal.getvalue()}")
    assert normal.closed

    print("\n异常退出")
    try:
        with open_buffer() as failed:
            print("[使用] 主动抛出异常")
            raise ValueError("模拟处理失败")
    except ValueError as error:
        assert failed.closed
        print(f"[外层] 捕获 {type(error).__name__}（{error}）")
    else:
        raise AssertionError("异常应传播到 with 块外")
