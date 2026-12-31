"""比较异步装饰器和同步转发装饰器对协程函数的影响。"""

import asyncio
import inspect
import sys
from pathlib import Path

# 直接运行脚本时，优先导入项目根目录下的 decorator.py。
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from decorator import decorator


@decorator
async def trace_async(func, *args, **kwargs):
    print(f"[开始] {func.__name__}")
    result = await func(*args, **kwargs)
    print(f"[完成] {func.__name__} 返回 {result}")
    return result


@decorator
def forward_sync(func, *args, **kwargs):
    return func(*args, **kwargs)


async def add(x, *, y):
    await asyncio.sleep(0)
    return x + y


async def main():
    traced = trace_async(add)
    forwarded = forward_sync(add)

    print(f"异步包装后是协程函数  {inspect.iscoroutinefunction(traced)}")
    assert inspect.iscoroutinefunction(traced)
    result = await traced(3, y=4)
    assert result == 7
    print(f"异步包装的 await 结果  {result}")

    print(f"同步转发后是协程函数  {inspect.iscoroutinefunction(forwarded)}")
    assert not inspect.iscoroutinefunction(forwarded)
    pending = forwarded(3, y=4)
    assert inspect.isawaitable(pending)
    result = await pending
    assert result == 7
    print(f"同步转发的 await 结果  {result}")


if __name__ == "__main__":
    asyncio.run(main())
