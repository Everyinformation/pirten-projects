# aiosignal 学习笔记

## 解决的问题

`aiosignal` 面向 `asyncio` 项目管理异步回调。它提供一个 `Signal`，用于保存一组已注册的异步回调，并在事件发生时把同一组位置参数和关键字参数依次传给每个回调。

一个信号有明确的生命周期：

1. 创建后，可以用列表操作注册、替换或删除回调，例如 `append()`、下标赋值和 `del`。
2. 调用 `freeze()` 后，信号进入冻结状态，不能再添加、替换或删除回调。
3. 只有冻结后的信号才能 `await signal.send(...)`，它会按当前注册顺序逐个等待回调完成。

这样可以先完成信号配置，再在运行期间安全地触发固定的一组异步处理器。库基于 `frozenlist.FrozenList` 实现，回调本身应是可等待的异步函数或其他返回 awaitable 的可调用对象。

## 公开 API

### `aiosignal.Signal`

`Signal` 是包的主要公开对象，也是 `aiosignal.__all__` 中列出的对象。

- `Signal(owner)`
  - 创建信号。`owner` 会被保存，并出现在对象的字符串表示中。
  - `Signal` 继承 `FrozenList`，因此在未冻结时可使用列表风格的操作管理回调，包括 `append()`、下标读取、下标赋值、`del`，以及其他由基类提供的列表操作。
- `signal.freeze()`
  - 冻结信号，禁止之后的修改。
- `await signal.send(*args, **kwargs)`
  - 向所有已注册回调依次传递参数，并逐个等待其完成。
  - 信号未冻结时调用会抛出 `RuntimeError`，不会调用回调。
  - 回调不是可等待对象时，等待过程会抛出相应的 `TypeError`。
- `@signal`
  - `Signal` 实例可作为装饰器使用。被装饰的函数会被追加到信号并原样返回。
- `repr(signal)`
  - 显示信号类型、`owner`、冻结状态和当前回调列表，便于检查状态。

### `aiosignal.__version__`

包源码定义了版本字符串，当前值为 `"1.4.0"`。它不是 `__all__` 导出的主要功能 API，但可通过模块属性读取。

## 使用要点

```python
from aiosignal import Signal

signal = Signal(owner)

@signal
async def on_event(value):
    ...

signal.freeze()
await signal.send(value)
```

注册阶段应在冻结前完成。冻结后只能发送信号，不能再改变回调集合。

## 示例运行记录：`examples_local/ex01_basic.py`

运行命令（使用工作区已有的本地 `frozenlist` 源码依赖，未联网）：

```text
PYTHONPATH=/home/hatch/workspace/pirten-projects/oss-frozenlist python3 examples_local/ex01_basic.py
```

实际输出：

```text
frozen: True
greeted Ada
```

## 示例运行记录：`examples_local/ex02_more.py`

这个示例把一个位置参数和一个关键字参数传给两个已注册回调，展示回调按注册顺序依次执行。

运行命令（使用工作区已有的本地 `frozenlist` 源码依赖，未联网）：

```text
PYTHONPATH=/home/hatch/workspace/pirten-projects/oss-frozenlist python3 examples_local/ex02_more.py
```

实际输出：

```text
item: count=2
summary: ITEM x2
```

## 示例运行记录：`examples_local/ex03_edge.py`

这个边界示例覆盖未冻结时发送、无回调的冻结信号、包含特殊字符的参数，以及回调对空输入抛出的异常。

运行命令（使用工作区已有的本地 `frozenlist` 源码依赖，未联网）：

```text
PYTHONPATH=/home/hatch/workspace/pirten-projects/oss-frozenlist python3 examples_local/ex03_edge.py
```

实际输出：

```text
before freeze: RuntimeError: Cannot send non-frozen signal.
empty frozen signal: completed
received: '雪 ☃ <&>'
empty input: ValueError: value cannot be empty
```

## 示例运行记录：`examples_local/ex04_real.py`

这个示例模拟订单服务。创建订单后，冻结的 `order_created` 信号按注册顺序异步调用库存更新和客户通知两个处理器，让业务流程与后续副作用解耦。

运行命令（使用工作区已有的本地 `frozenlist` 源码依赖，未联网）：

```text
PYTHONPATH=/home/hatch/workspace/pirten-projects/oss-frozenlist python3 examples_local/ex04_real.py
```

实际输出：

```text
created order order-42
inventory updated: notebook -3 (order-42)
customer notified: order-42 (3 x notebook)
```

## 本地 unittest 运行记录：`test_local.py`

测试覆盖回调注册顺序、位置和关键字参数、装饰器注册、冻结前发送错误、冻结后的修改限制，以及空冻结信号发送。

运行命令（使用工作区已有的本地 `frozenlist` 源码依赖，未联网）：

```text
PYTHONPATH=/home/hatch/workspace/pirten-projects/oss-frozenlist python3 -m unittest -v test_local.py
```

实际结果：6 个测试全部通过（`Ran 6 tests in 0.002s`，`OK`）。

## 边界测试运行记录：`test_local.py`

新增边界测试覆盖 `None` owner、`None` 事件参数、空字符串和超大整数参数。

运行命令（执行 `test_local.py` 的全部 unittest，使用工作区已有的本地 `frozenlist` 源码依赖，未联网）：

```text
PYTHONPATH=/home/hatch/workspace/pirten-projects/oss-frozenlist python3 -m unittest -v test_local.py
```

实际结果：8 个测试全部通过（`Ran 8 tests in 0.002s`，`OK`）。

## 错误路径测试运行记录：`test_local.py`

新增错误路径测试覆盖非可调用回调、同步回调返回非 awaitable，以及异步回调异常向 `send()` 调用方传播。

运行命令（执行 `test_local.py` 的全部 unittest，使用工作区已有的本地 `frozenlist` 源码依赖，未联网）：

```text
PYTHONPATH=/home/hatch/workspace/pirten-projects/oss-frozenlist python3 -m unittest -v test_local.py
```

实际结果：11 个测试全部通过（`Ran 11 tests in 0.002s`，`OK`）。

## 示例运行记录：`examples_local/ex05_compose.py`

这个示例把 `Signal` 与标准库 `dataclasses` 和 `asyncio.Queue` 组合成消息总线。不可变的 `Message` 由信号处理器入队并审计，之后由队列消费者取出。

运行命令（使用工作区已有的本地 `frozenlist` 源码依赖，未联网）：

```text
PYTHONPATH=/home/hatch/workspace/pirten-projects/oss-frozenlist python3 examples_local/ex05_compose.py
```

实际输出：

```text
queued: build.finished
audit: build.finished (13 chars)
consumed: build.finished -> package ready
```

## 示例运行记录：`examples_local/ex06_options.py`

这个示例演示较少直接使用的构造方式 `Signal[str, int](owner)`。类型参数描述回调接收的两个位置参数，`owner` 会保存在信号中并显示在 `repr()` 中；`frozen` 属性用于查看冻结状态。

运行命令（使用工作区已有的本地 `frozenlist` 源码依赖，未联网）：

```text
PYTHONPATH=/home/hatch/workspace/pirten-projects/oss-frozenlist python3 examples_local/ex06_options.py
```

实际输出：

```text
initial: <Signal owner=<Worker>, frozen=False, []>
frozen: True
received: deploy x2
```

## ex05/ex06 逻辑测试运行记录：`test_local.py`

新增测试覆盖 ex05 的不可变 `Message`、`MessageBus` 信号入队和队列消费，以及 ex06 的 `Worker` owner、类型参数信号和位置参数分发。

运行命令（执行 `test_local.py` 的全部 unittest，使用工作区已有的本地 `frozenlist` 源码依赖，未联网）：

```text
PYTHONPATH=/home/hatch/workspace/pirten-projects/oss-frozenlist python3 -m unittest -v test_local.py
```

实际结果：13 个测试全部通过（`Ran 13 tests in 0.003s`，`OK`）。

## 内部实现

实现集中在 `aiosignal/__init__.py`，核心只有 `Signal` 类。

### 数据结构

- `Signal` 继承 `frozenlist.FrozenList`，自身没有另建回调容器。回调按注册顺序保存在父类提供的列表结构中，列表读取、追加、下标替换、删除和 `freeze()` 等行为沿用 `FrozenList`。
- 类声明为 `FrozenList[Callable[[Unpack[_Ts]], Awaitable[object]]]`。`_Ts` 是 `TypeVarTuple`，用于描述回调可以接收的任意数量位置参数。源码根据 Python 版本从 `typing` 或 `typing_extensions` 导入 `Unpack` 和 `TypeVarTuple`，这只影响静态类型，不改变运行时分发。
- `__slots__ = ("_owner",)` 只为实例增加一个 owner 槽位，避免为每个 `Signal` 创建实例字典。回调列表和 `frozen` 状态由父类维护。

### 初始化和表示

`__init__` 先调用 `FrozenList` 的初始化，再保存传入的 `owner`。owner 不参与回调调度，主要用于标识信号。`__repr__` 读取当前类名、owner、父类的 `frozen` 状态，并用 `list(self)` 生成当前回调列表的表示。

### 冻结和修改策略

冻结逻辑由 `FrozenList` 提供。`Signal` 在创建后允许使用列表方法配置回调，调用 `freeze()` 后，父类会拒绝后续修改。`send()` 还会在开始遍历前显式检查 `self.frozen`，因此未冻结时立即抛出 `RuntimeError`，不会调用任何回调。冻结的空信号可以正常发送，因为检查通过后遍历的是空列表。

### `send()` 的分发算法

1. 检查信号是否冻结。
2. 按列表当前顺序遍历每个 `receiver`。
3. 对每个 receiver 执行 `await receiver(*args, **kwargs)`。
4. 前一个回调完成后才开始下一个回调。

因此一次发送是线性遍历，回调按注册顺序串行执行，不会在这里创建并发任务，也不会自动收集或吞掉异常。某个回调抛出异常或返回不可等待对象时，异常直接传回 `send()` 的调用方，遍历会在该处停止，后续回调不会被调用。

### 装饰器路径

`Signal.__call__` 把实例当作装饰器时，直接调用 `self.append(func)`，再返回同一个 `func`。这同时完成注册并保留原函数绑定关系。由于注册仍经过父类的修改检查，冻结后的信号不能再通过装饰器添加回调。

## 示例运行记录：`examples_local/ex07_unicode.py`

这个示例验证信号参数可以传递中文事件名、中文消息和 Unicode 表情符号，回调按原样输出接收到的文本。

运行命令（使用工作区已有的本地 `frozenlist` 源码依赖，未联网）：

```text
PYTHONPATH=/home/hatch/workspace/pirten-projects/oss-frozenlist python3 examples_local/ex07_unicode.py
```

实际输出：

```text
收到事件: 用户.已登录
消息内容: 你好，世界 🌏
```

## 参数化多用例测试运行记录：`test_local.py`

新增 `unittest.subTest` 用例组，覆盖普通文本、空文本、Unicode 文本、负数和超大整数参数组合。每个子用例都创建信号、冻结并验证回调收到的参数。

运行命令（执行 `test_local.py` 的全部 unittest，使用工作区已有的本地 `frozenlist` 源码依赖，未联网）：

```text
PYTHONPATH=/home/hatch/workspace/pirten-projects/oss-frozenlist python3 -m unittest -v test_local.py
```

实际结果：14 个测试全部通过（`Ran 14 tests in 0.004s`，`OK`）。

## 常见坑

- 必须先完成回调注册再调用 `freeze()`。未冻结时调用 `send()` 会抛出 `RuntimeError`，冻结后再 `append()`、下标赋值、删除或使用装饰器注册也会失败。
- `send()` 只负责执行 `await receiver(*args, **kwargs)`。回调应是异步函数或返回 awaitable 的可调用对象，普通同步函数、非可调用对象和不匹配的函数签名会在发送时引发 `TypeError`。
- 同一组参数会原样传给每个回调，所有回调的签名都要能接收这些位置参数和关键字参数。参数类型标注不会在运行时自动校验。
- 回调按注册顺序串行执行。前一个回调完成后才会开始下一个，某个回调抛出的异常会直接传回 `send()` 调用方，并停止后续分发。
- `owner` 只是信号保存和展示的标识，不会自动作为参数传给回调，也不会改变调度逻辑。
- `Signal[str, int]` 这类下标参数主要服务于静态类型检查。它不会替运行时检查参数类型，实际发送的参数仍由回调调用规则决定。
- 信号冻结保护的是回调列表结构。回调对象自身的内部状态、外部队列或其他资源仍需由应用代码管理。

## 第 16 步：本地回归汇总

已运行全部本地验证内容：

- `test_local.py`：使用 `python3 -m unittest -v test_local.py`，14 个测试全部通过。
- 仓库原有 `tests/test_signals.py`：当前环境没有安装 `pytest`，直接执行 `python3 -m pytest -q` 得到 `No module named pytest`。在不联网、不改文件的前提下，使用仅存在于本次命令中的兼容层提供该文件实际使用的 `fixture` 和 `raises`，逐个执行 13 个测试函数，全部通过。
- `examples_local/*.py`：逐个运行 `ex01_basic.py` 到 `ex07_unicode.py`，7 个示例全部正常退出，输出与前文记录一致。

本次没有发现源码或示例逻辑失败，因此没有修改源码或示例文件。`pytest` 缺失是运行环境限制，未通过联网安装处理。

## 总结与适用场景

`aiosignal` 用一个轻量的、可冻结的异步回调列表表达应用事件。使用者先注册回调，再冻结信号，最后在事件发生时用 `await signal.send(...)` 按注册顺序串行通知所有回调。它把事件发布点和处理逻辑分开，同时保留了清晰的生命周期和失败传播行为。

适用场景包括 asyncio 服务的启动、清理和生命周期钩子，HTTP 服务的请求或应用事件通知，插件系统的扩展点，以及需要按固定顺序运行多个异步处理器的内部事件总线。`owner` 可用于标识信号所属的服务或组件，类型参数可帮助静态检查回调参数。

使用时应注意，信号默认串行等待回调，不会自动并发执行、隔离异常、重试失败处理器或校验参数类型。运行期间需要动态增删监听器、要求广播失败互不影响，或需要复杂队列和重试策略时，应由应用层额外实现这些机制。

## 第 17 步：最终测试汇总

最后一次运行全部本地测试，结果如下：

- `test_local.py`：14 个 `unittest` 测试通过，包含 1 组 `subTest` 参数组合。
- `tests/test_signals.py`：13 个测试函数通过。当前环境仍没有 `pytest`，因此使用不落盘的临时兼容层执行该文件实际使用的 `fixture` 和 `raises`，没有联网安装依赖。
- 合计：27 个测试用例通过，失败数为 0。
