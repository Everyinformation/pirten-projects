# Tenacity 学习笔记

## 解决什么问题

当队列暂时为空、资源被占用或函数返回的结果尚未就绪时，稍后再试可能就会成功。Tenacity 把重试循环从业务代码中抽出来，让同步函数、协程和代码块都能复用三类策略：`retry` 判断是否再试，`stop` 限制何时放弃，`wait` 计算下次尝试前要等多久。

例如，从队列取任务时，只在队列为空时重试，最多尝试 3 次（含首次），两次尝试之间等 0.5 秒。若第 3 次仍为空，`reraise=True` 让调用方收到原来的 `Empty` 异常。

```python
from queue import Empty
from tenacity import retry, retry_if_exception_type, stop_after_attempt, wait_fixed

@retry(
    retry=retry_if_exception_type(Empty),
    stop=stop_after_attempt(3),
    wait=wait_fixed(0.5),
    reraise=True,
)
def take_job(queue):
    return queue.get_nowait()
```

**默认行为**　单独使用 `@retry` 或 `@retry()` 时，遇到 `Exception` 及其子类就重试，次数不限（`stop_never`），间隔为零（`wait_none()`）。正常返回即结束，包括返回 `None`。若一直失败，默认配置会持续快速重试。

## 公开 API 清单

以下按用途列出 [`tenacity.__all__`](tenacity/__init__.py) 中的 55 个顶层名称。用法见 [README](README.rst)，子模块和可选接口另列在文末。

### 调用入口与错误处理

| API | 用途 |
| --- | --- |
| `retry` | 装饰函数，自动为协程选择异步控制器。传入 `enabled=False` 可禁用重试。 |
| `Retrying`、`AsyncRetrying` | 直接调用函数，或用 `for`、`async for` 配合 `with attempt:` 重试代码块。 |
| `BaseRetrying`、`AttemptManager` | 控制器基类和管理单次尝试的上下文管理器。 |
| `TryAgain` | 主动抛出以请求重试，跳过普通重试判断，仍受停止条件限制。 |
| `RetryError` | 需要重试但已达到停止条件时默认抛出，`last_attempt` 保存最后一次尝试。 |

不满足重试条件时，函数直接返回结果或抛出原异常。达到停止条件时，可用 `retry_error_cls` 自定义异常类，用 `reraise=True` 重新抛出最后一次异常，或用优先执行的 `retry_error_callback` 自行处理，例如返回最后一次的结果。

### [重试条件](tenacity/retry.py) · `retry=`

| API | 何时请求重试 |
| --- | --- |
| `retry_if_exception`、`retry_if_exception_type` | 异常通过自定义判断，或属于指定类型。 |
| `retry_if_exception_cause_type` | 异常的 `__cause__` 链中存在指定类型。 |
| `retry_if_not_exception_type` | 抛出了指定类型以外的异常。 |
| `retry_unless_exception_type` | 只要没抛出指定类型的异常就重试，正常返回也会重试。 |
| `retry_if_exception_message`、`retry_if_not_exception_message` | 前者要求异常消息完全相等或正则匹配，后者在消息不匹配或正常返回时重试。 |
| `retry_if_result`、`retry_if_not_result` | 正常返回时，对返回值的判断分别为真、为假。例如 `retry_if_result(lambda x: x is None)`。 |
| `retry_any`、`retry_all` | 任一条件成立或全部成立，也可用 `\|`、`&` 组合。 |
| `retry_always`、`retry_never` | 始终或从不请求重试，直接传入实例。 |
| `retry_base` | 自定义重试策略的基类。 |

### [停止条件](tenacity/stop.py) · `stop=`

| API | 何时停止 |
| --- | --- |
| `stop_after_attempt(n)` | 尝试次数达到 n，首次调用计为 1。 |
| `stop_after_delay(t)` | 本次尝试结束时，已用时间达到 t 秒。 |
| `stop_before_delay(t)` | 已用时间加上下次计划等待时间达到 t 秒。两种时间限制都不会中断执行中的调用。 |
| `stop_when_event_set(event)`、`stop_never` | 指定事件已设置时停止，或永不主动停止。 |
| `stop_any`、`stop_all` | 任一条件成立或全部成立时停止，也可用 `\|`、`&` 组合。 |

### [等待策略](tenacity/wait.py)与[休眠](tenacity/nap.py) · `wait=`、`sleep=`

| API | 用途 |
| --- | --- |
| `wait_none`、`wait_fixed`、`wait_random` | 分别等待零秒、固定时长或指定范围内的随机时长。 |
| `wait_incrementing`、`wait_exponential` | 间隔按固定增量或指数增长，可设上限。 |
| `wait_random_exponential`、`wait_full_jitter` | 在指数扩大的区间内随机取值，后者是前者的别名。 |
| `wait_exponential_jitter` | 在指数退避的基础上加随机抖动，再应用上下限。 |
| `wait_exception` | 将异常交给自定义函数计算等待秒数，适用于异常触发的重试。 |
| `wait_combine`、`wait_chain` | 前者把多个间隔相加（`+`），后者按尝试次数依次选用策略，用完后沿用最后一个。 |
| `sleep`、`sleep_using_event` | 执行实际休眠。后者通过事件等待，可提前唤醒。 |

### 回调、状态与辅助类型

| API | 用途 |
| --- | --- |
| `before_log`、`before_nothing` | 每次尝试前记录日志或不做处理。 |
| `after_log`、`after_nothing` | 本次结果触发重试后、判断是否停止前执行，含最终放弃的那次。 |
| `before_sleep_log`、`before_sleep_nothing` | 确定还会再试时，在休眠前执行。 |
| `RetryCallState`、`Future` | 回调参数 `retry_state` 记录尝试次数、耗时等，`outcome` 用 `Future` 保存本次返回值或异常。 |
| `BaseAction`、`RetryAction` | 动作基类和携带下次等待秒数的重试动作。 |
| `DoAttempt`、`DoSleep` | 控制器循环中指示执行一次调用或休眠的标记。 |
| `NO_RESULT`、`WrappedFn` | 表示无结果的哨兵对象、被包装函数的类型变量。 |

对装饰后的函数 `f`，可用 `f.retry` 查看控制器，用 `f.retry_with(...)` 创建覆盖部分配置的新包装函数。调用统计从实际调用的包装函数的 `.statistics` 读取。

### 子模块与可选接口

- [`tenacity.asyncio`](tenacity/asyncio/__init__.py) 导出 `AsyncRetrying`、`WrappedFn` 及支持异步判断的 `retry_if_exception`、`retry_if_result`、`retry_any`、`retry_all`。
- 自定义策略还可继承 `tenacity.stop.stop_base`、`tenacity.wait.wait_base` 或 `tenacity.asyncio.retry.async_retry_base`。
- 安装 Tornado 时，顶层还提供 [`TornadoRetrying`](tenacity/tornadoweb.py)，用于 Tornado 协程。

## 示例 01 · 用 `@retry` 自动重试

在项目根目录运行 [`examples_local/ex01_basic.py`](examples_local/ex01_basic.py)：

```bash
python3 -B -S examples_local/ex01_basic.py
```

实际输出：

```text
第 1 次尝试
第 2 次尝试
第 3 次尝试
读取成功
```

主程序只调用了一次 `read_value()`。前两次尝试都抛出 `RuntimeError`，`@retry` 立即再试。第三次尝试正常返回，重试结束。这里的 3 次由示例函数的逻辑决定，默认的 `@retry` 没有次数上限。

## 示例 02 · 限制尝试次数并固定等待间隔

这次让 `read_value()` 每次都抛出 `RuntimeError`，观察 Tenacity 何时停止。在项目根目录运行 [`examples_local/ex02_more.py`](examples_local/ex02_more.py)：

```bash
python3 -B -S examples_local/ex02_more.py
```

实际输出：

```text
第 1 次失败，等待 0.1 秒后重试
第 2 次失败，等待 0.1 秒后重试
第 3 次失败，停止重试
最后一次异常：RuntimeError('数据尚未就绪')
```

- `stop_after_attempt(3)` 把首次调用也算在内，因此最多重试 2 次。
- `wait_fixed(0.1)` 让每次重试前等待 0.1 秒。`before_sleep` 只在确定要重试时执行，所以只打印了两次等待提示。
- 第 3 次失败后，Tenacity 抛出 `RetryError`。示例捕获它，通过 `error.last_attempt.exception()` 取出最后一次的原始异常。

## 示例 03 · 空字符串、特殊字符与类型错误

[`examples_local/ex03_edge.py`](examples_local/ex03_edge.py) 用迭代器模拟连续读取数据。`retry_if_result(lambda text: text == "")` 只在返回空字符串时请求重试，`stop_after_attempt(2)` 将每组尝试限制在两次以内。

在项目根目录运行：

```bash
python3 -B -S examples_local/ex03_edge.py
```

实际输出：

```text
先空后有值（尝试 2 次）：返回 '已就绪'
连续为空（尝试 2 次）：RetryError，最后返回 ''
特殊字符（尝试 1 次）：返回 '中文 & <标签>\n'
类型错误（尝试 1 次）：TypeError，输入必须是字符串
```

- 首次读到空字符串后会再读一次。若两次都为空，即使函数没有抛出异常，Tenacity 也会抛出 `RetryError`。用 `error.last_attempt.result()` 可以取回最后的空字符串。
- 含特殊字符的非空字符串会原样返回。输出用 `!r` 把末尾的换行符显示为 `\n`。
- 读到 `None` 时，函数抛出 `TypeError`。这里的 `retry_if_result` 替换了默认的异常重试条件，因此异常在第一次尝试后直接传给调用方。

## 示例 04 · 从本地订单队列生成拣货清单

[`examples_local/ex04_real.py`](examples_local/ex04_real.py) 模拟仓库取单。队列起初为空，第一次取单失败后，示例用 `before_sleep` 回调模拟新订单入队。第二次取单成功后，程序用 `Counter` 合并重复商品并打印数量。

在项目根目录运行：

```bash
python3 -B -S examples_local/ex04_real.py
```

实际输出：

```text
第 1 次取单时队列为空，0.1 秒后重试
第 2 次取单成功，拣货清单如下
  笔记本 × 2
  铅笔 × 2
  橡皮 × 1
合计 5 件
```

`fetch` 是一个 `Retrying` 实例。`fetch(orders.get_nowait)` 只对取单操作重试，遇到 `queue.Empty` 时等待 0.1 秒再试，最多尝试 3 次。若队列一直为空，`reraise=True` 让程序捕获原始的 `Empty` 并结束本轮。统计商品和打印清单都在重试范围之外，避免重复处理订单。
