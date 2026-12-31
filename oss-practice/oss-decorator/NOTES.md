# decorator 5.1.1 学习笔记

## 这个库解决什么问题

手写装饰器时，常常要反复处理参数转发、默认值和函数元数据。这个库把这些工作集中起来。只需写一个接收原函数和调用参数的函数 `caller(func, *args, **kwargs)`，就可以用 `decorate` 包装一个函数，或用 `decorator` 把这段逻辑变成可复用的装饰器。检查包装后的函数时，仍能看到原函数的签名。

## 公开 API

`decorator.py` 没有定义 `__all__`。下表按用途列出主要入口和兼容接口。

| 接口 | 用途 |
| --- | --- |
| `decorate(func, caller, extras=(), kwsyntax=False)` | 直接返回包装后的函数。调用时把 `extras` 放在原函数与调用参数之间。根据 `caller` 的类型生成普通函数、生成器函数或协程函数。 |
| `decorator(caller, _func=None, kwsyntax=False)` | 把 `caller` 转成装饰器，可写成 `@decorator`，也支持带配置参数的装饰器。`_func` 是旧用法，直接包装函数时推荐用 `decorate`。 |
| `contextmanager(func)` | 把生成器函数转成上下文管理器工厂。返回的 `ContextManager` 实例既能用于 `with`，也能作为函数装饰器，每次调用都会重新创建上下文。 |
| `dispatch_on(*dispatch_args)` | 按参数名指定一个或多个分派依据，运行时根据这些参数的类型选择实现。用 `.register(*types)` 注册实现，用 `.dispatch_info(*types)` 查看查找顺序。找不到匹配时调用原函数。 |
| `decoratorx(caller)` | 通过 `FunctionMaker` 动态生成带显式形参的包装函数，适用于需要检查 `__code__` 中形参信息的场景。 |
| `FunctionMaker` | 为向后兼容保留的函数生成工具。`create` 和 `make` 根据签名及代码模板创建函数，`update` 设置函数元数据。 |

模块中还有两个辅助函数。`fix` 负责绑定参数并补齐默认值，`append` 负责整理类型分派中的虚拟祖先列表。

## 与 functools.wraps 的区别

`functools.wraps` 把原函数的名称、文档等元数据复制到手写的包装函数上，并设置 `__wrapped__`。`inspect.signature` 默认会沿着它找到原签名。参数如何处理由包装函数决定。

`decorate` 还会显式设置 `__signature__`。它的包装函数实际使用 `*args, **kw`，默认在进入 `caller` 前用原签名的 `bind` 校验并绑定参数，再用 `apply_defaults` 补齐默认值。设置 `kwsyntax=True` 可跳过这一步，保留调用时的位置参数和关键字参数形式。

例如，原函数为 `def f(x, y=2)`，调用包装后的函数时只传入 `x=1`。下表记录 `caller` 或手写包装函数收到的参数，不含原函数本身。

| 包装方式 | `args` | `kwargs` |
| --- | --- | --- |
| `decorate` 默认行为 | `(1, 2)` | `{}` |
| `decorate(..., kwsyntax=True)` | `()` | `{'x': 1}` |
| 用 `@functools.wraps(f)` 修饰的 `wrapper(*args, **kwargs)` | `()` | `{'x': 1}` |

三种情况下，`inspect.signature` 默认都显示 `(x, y=2)`。指定 `follow_wrapped=False` 后，前两种仍显示原签名，第三种显示 `(*args, **kwargs)`。

## 示例 01　计时日志与函数签名

在 [ex01_basic.py](examples_local/ex01_basic.py) 中，`@decorator` 把 `timed` 转成计时装饰器。`@timed` 包装了求和函数 `sum_to`，用 `perf_counter()` 记录耗时。脚本通过 `sum_to.__wrapped__` 取得原函数，比较装饰前后的 `__name__` 和 `inspect.signature()`，并用断言核对求和结果。

在项目根目录运行 `python3 -I -B -S examples_local/ex01_basic.py`，以下是一次实测输出。即使在同一环境中，耗时也会波动。复现时可核对函数名、签名和求和结果。

```text
装饰前  __name__=sum_to  签名=(n, *, start=1)
装饰后  __name__=sum_to  签名=(n, *, start=1)
[计时] sum_to 耗时 2.694 ms
求和结果  5000050000
```

装饰后仍能看到函数名 `sum_to`，签名中的 `*` 也保留了下来，表示 `start` 只能按关键字传入，默认值为 `1`。

## 示例 02　带参数的装饰器工厂 repeat(n)

在 [ex02_with_args.py](examples_local/ex02_with_args.py) 中，`repeat(n)` 接收正整数 `n`，用 `@decorator` 把内部函数 `repeated` 转成装饰器并返回。内部函数通过闭包记住 `n`，每次调用都把原参数转发给被装饰函数，按顺序收集每次的返回值。

`@repeat(3)` 在定义 `next_ticket` 时指定重复次数。调用 `next_ticket(numbers, prefix="B")` 时，三次取号共用同一个计数器，每次都使用前缀 `B`。

在项目根目录运行 `python3 -I -B -S examples_local/ex02_with_args.py`，实际输出如下。

```text
重复取号的结果  ['B1', 'B2', 'B3']
下一个序号  4
```

两项断言均通过。三个不同的票号和下一个序号 `4` 验证了原函数确实执行了三次。

## 示例 03　用 contextmanager 管理资源

[ex03_contextmanager.py](examples_local/ex03_contextmanager.py) 使用本库的 `@contextmanager` 把生成器函数 `open_buffer` 转成上下文管理器工厂。进入 `with` 时，生成器创建 `StringIO` 内存缓冲区，`yield buffer` 将它交给 `as` 后的变量。退出时，`finally` 负责关闭缓冲区。

在项目根目录运行 `python3 -I -B -S examples_local/ex03_contextmanager.py`，实际输出如下。

```text
正常退出
[进入] 打开缓冲区
[使用] 读取内容 hello
[退出] 已关闭缓冲区

异常退出
[进入] 打开缓冲区
[使用] 主动抛出异常
[退出] 已关闭缓冲区
[外层] 捕获 ValueError（模拟处理失败）
```

两次对 `.closed` 的断言均通过。第二个 `with` 块抛出 `ValueError` 后，上下文管理器将异常传回生成器暂停的 `yield` 处，触发 `finally`。外层 `except` 捕获异常时，缓冲区已经关闭。

## 示例 04　实例方法和类方法的参数绑定

[ex04_method.py](examples_local/ex04_method.py) 用同一个 `@trace_binding` 装饰实例方法 `add` 和类方法 `get_class`。装饰器用 `receiver` 接收方法的第一个参数，打印它代表的实例或类，再通过 `func(receiver, *args, **kwargs)` 原样传回方法。

类方法的 `@classmethod` 写在 `@trace_binding` 上方。Python 从下往上应用装饰器，先包装普通函数，再由 `classmethod` 负责在访问方法时绑定调用它的类。

在项目根目录运行 `python3 -I -B -S examples_local/ex04_method.py`，实际输出如下。

```text
Counter.add 收到的 self 是 SpecialCounter 实例
调用后 counter.value = 3
Counter.get_class 收到的 cls 是 Counter
Counter.get_class 收到的 cls 是 SpecialCounter
```

四项断言均通过。`add(step=3)` 返回的 `self` 与 `counter` 是同一个对象，且它的值从 0 增至 3。虽然 `get_class` 定义在 `Counter` 中，但通过子类调用时，方法收到并返回的 `cls` 就是 `SpecialCounter`。

## 示例 05　记忆化缓存与命中计数

[ex05_cache.py](examples_local/ex05_cache.py) 用本库的 `decorate` 实现 `@memoize`。每个被装饰函数都有独立的字典，以位置参数和排序后的关键字参数对组成缓存键。命中时直接返回缓存值，未命中时调用原函数并保存结果。这个示例要求参数值可哈希，缓存没有容量上限。

在项目根目录运行 `python3 -I -B -S examples_local/ex05_cache.py`，实际输出如下。

```text
[实际计算] 3 ** 2
[实际计算] 3 ** 3
四次调用的结果  [9, 9, 27, 9]
命中 2 次，未命中 2 次
```

| 调用 | 缓存状态 | 返回值 |
| --- | --- | --- |
| `power(3)` | 未命中 | 9 |
| `power(base=3, exponent=2)` | 命中 | 9 |
| `power(3, exponent=3)` | 未命中 | 27 |
| `power(3)` | 命中 | 9 |

`decorate` 默认按原签名绑定参数并补齐默认值，因此前两次调用使用同一个缓存键。第三次改变了指数，需要重新计算。第四次仍能复用第一次的结果。返回值和计数断言均通过。

## 示例 06　失败重试与次数上限

[ex06_retry.py](examples_local/ex06_retry.py) 用本库的 `@decorator` 实现 `retry(max_retries, exceptions=(Exception,))`。首次调用不计入重试次数，因此最多调用 `max_retries + 1` 次。调用成功就立即返回，遇到指定范围以外的异常则直接向外抛出。最后一次尝试仍失败时，用 `raise` 原样抛出该异常。

两组任务都显式传入 `exceptions=(TimeoutError,)`，并设定前两次调用超时。只有允许重试 2 次的任务能执行到第 3 次并成功。在项目根目录运行 `python3 -I -B -S examples_local/ex06_retry.py`，实际输出如下。

```text
允许重试 2 次
第 1 次调用超时
第 2 次调用超时
第 3 次调用成功
返回结果  完成

允许重试 1 次
第 1 次调用超时
第 2 次调用超时
重试耗尽，外层捕获 TimeoutError（第 2 次调用超时）
```

断言均通过。允许重试 2 次时，第 3 次调用返回“完成”。允许重试 1 次时，共调用 2 次，外层捕获的异常与第 2 次调用抛出的是同一个对象。

## 内部实现

在 5.1.1 版中，`decorator` 和 `decoratorx` 都能让 `inspect.signature` 显示原函数的签名，但只有后者会为包装函数生成显式形参。以 `def scale(x, factor=2, *, offset=1)` 为例，函数体返回 `x * factor + offset`。

### decorator 如何通过 decorate 保留签名

1. `decorator(caller)` 返回装饰器。把它应用到 `scale` 时，`decorate` 用 `inspect.signature(scale)` 取得签名，并根据 `caller` 的类型创建普通函数、生成器函数或协程函数。三种包装函数都接收 `*args, **kw`。
2. 包装函数的 `__wrapped__` 指向原函数，`__signature__` 保存原签名。因此，即使指定 `follow_wrapped=False`，`inspect.signature` 仍能读到原签名。
3. 实际调用时，默认由 `fix` 用 `sig.bind` 校验并绑定参数，再用 `apply_defaults` 补齐默认值。调用 `scale(3)` 时，`caller` 收到原函数、位置参数 `(3, 2)` 和关键字参数 `{'offset': 1}`。设置 `kwsyntax=True` 可跳过这一步。

### decoratorx 如何通过 FunctionMaker 生成函数

`decoratorx` 和 `dispatch_on` 都调用 `FunctionMaker.create`。以 `decoratorx` 为例，`FunctionMaker.__init__` 用 `getfullargspec` 读取原函数的参数和默认值，拼出两段用途不同的文本。

| 属性 | 生成的文本 | 用途 |
| --- | --- | --- |
| `signature` | `x, factor, *, offset=None` | 写在函数定义中，`*` 后的参数只能按关键字传入 |
| `shortsignature` | `x, factor, offset=offset` | 写在调用表达式中，按名称转发 `offset` |

`create` 组装函数定义和函数体模板，`make` 用 `src_templ % vars(self)` 填入函数名和上述两段文本。下面是本地运行时从包装函数的 `__source__` 读出的代码。

```python
def scale(x, factor, *, offset=None):
    return _call_(_func_, x, factor, offset=offset)
```

`make` 先用 `compile(src, filename, 'single')` 编译定义，再用 `exec(code, evaldict)` 执行，最后从 `evaldict[name]` 取出新函数。这里的 `evaldict` 是全局命名空间，`_func_` 指向原函数，`_call_` 指向 `caller`。整个过程没有调用 `eval()`。

生成代码中的 `offset=None` 是占位符。`update` 随后把 `__defaults__` 设为 `(2,)`，把 `__kwdefaults__` 设为 `{'offset': 1}`，并恢复文档、注解等元数据。这样 Python 在调用包装函数时就能按显式形参绑定参数并使用原默认值。

### 本地验证

让 `caller` 直接转发调用，两种包装函数的 `inspect.signature(..., follow_wrapped=False)` 均为 `(x, factor=2, *, offset=1)`，调用 `scale(3)` 均返回 `7`。检查包装函数的 `__code__` 可以看到区别。

| 入口 | 位置形参数量 `co_argcount` | 仅限关键字的形参数量 `co_kwonlyargcount` |
| --- | ---: | ---: |
| `decorator` | 0 | 0 |
| `decoratorx` | 2 | 1 |

这一版的 `FunctionMaker` 不能还原仅限位置参数的 `/` 标记。实测用 `decoratorx` 包装 `def pos(x, /)` 后，`inspect.signature` 默认沿着 `__wrapped__` 读到原签名 `(x, /)`，指定 `follow_wrapped=False` 则读到包装函数的签名 `(x)`。

## 示例 07　装饰 async 函数

[ex07_async.py](examples_local/ex07_async.py) 用两个装饰器分别包装同一个异步函数 `add(x, *, y)`。本库 5.1.1 直接支持协程函数。`decorate` 通过 `inspect.iscoroutinefunction(caller)` 判断是否生成异步包装函数，因此装饰器中 `caller` 的写法会影响结果。

- `trace_async` 用 `async def` 定义，执行 `result = await func(*args, **kwargs)` 后再记录结果。包装后的函数仍能被识别为协程函数。
- `forward_sync` 用普通 `def` 定义，直接返回原函数创建的协程对象。包装函数本身是同步函数，调用者仍可对返回的对象使用 `await`。

在项目根目录运行 `python3 -I -B -S examples_local/ex07_async.py`，实际输出如下。

```text
异步包装后是协程函数  True
[开始] add
[完成] add 返回 7
异步包装的 await 结果  7
同步转发后是协程函数  False
同步转发的 await 结果  7
```

两种写法对 `add(3, y=4)` 的调用都得到 `7`，全部断言通过。若要在异步操作完成后记录结果，或让框架识别出协程函数，推荐使用 `trace_async` 的写法。

## 常见坑

| 示例 | 容易遇到的问题 | 处理方法 |
| --- | --- | --- |
| 01　参数绑定 | `sum_to(10, 2)` 抛出 `TypeError`，因为 `start` 位于 `*` 之后。 | 写成 `sum_to(10, start=2)`。 |
| 02　重复调用 | `repeat(3)` 会把同一个迭代器传给原函数三次，每次取号都会推进计数器。 | 若只想复用同一个票号，调用一次取号函数并保存结果。 |
| 03　异常清理 | 把清理代码直接写在 `yield` 后面，遇到异常时可能跳过清理。 | 用 `try` 包住唯一一次 `yield`，在 `finally` 中释放资源。 |
| 04　类方法 | 把 `@trace_binding` 写在 `@classmethod` 上方，会让它收到 `classmethod` 描述符，无法按普通函数读取签名。 | 把 `@classmethod` 放在最上方，让它负责绑定 `cls`。 |
| 05　缓存 | 用返回值的真假判断是否命中，会漏掉 `0`、`False` 或 `None`。 | 像 `memoize` 一样用 `key in cache` 判断键是否存在。 |
| 06　重试 | 把重试次数当作总调用次数，会多执行一次可能产生副作用的操作。 | 总共最多尝试 3 次时设置 `max_retries=2`，并限定可重试的异常类型。 |
| 07　异步计时 | 用示例 01 的同步 `timed` 包装异步函数，计时会在返回协程对象时结束，函数体尚未执行。 | 参考 `trace_async`，用 `async def` 定义包装逻辑，等待 `await func(...)` 完成后再记录耗时。 |

## 第 16 步　全部本地测试与示例运行汇总

使用 Python 3.12.3 和本地 `decorator.py` 5.1.1 运行，**19 项单元测试和 7 个示例全部通过**，无需修复。

- 在项目根目录执行 `python3 -E -B -S -m unittest discover -v`。装饰器测试 10 项、上下文管理器测试 2 项、缓存测试 3 项、重试测试 4 项。共耗时 0.002 秒，失败、错误和跳过均为 0。
- 按各节命令逐个运行 `examples_local/` 下的 7 个脚本。所有断言通过，退出码均为 0。除示例 01 的耗时正常波动外，输出均与笔记一致。

| 示例 | 本次运行结果 |
| --- | --- |
| 01　计时 | 函数名和签名保持不变，求和结果为 `5000050000`，耗时 2.335 ms。 |
| 02　重复调用 | 依次取得 `B1`、`B2`、`B3`，下一个序号为 4。 |
| 03　上下文管理器 | 两条路径均关闭缓冲区，异常路径在清理后由外层捕获 `ValueError`。 |
| 04　方法绑定 | 实例计数增至 3，类方法分别收到 `Counter` 和 `SpecialCounter`。 |
| 05　缓存 | 4 次调用得到 `[9, 9, 27, 9]`，命中 2 次，未命中 2 次。 |
| 06　重试 | 允许重试 2 次时第 3 次调用成功，允许重试 1 次时外层捕获第 2 次调用的 `TimeoutError`。 |
| 07　异步 | 两种写法的 `await` 结果均为 7，只有异步包装保留协程函数身份。 |

## 总结与适用场景

`decorator` 适合把多处重复的调用逻辑写成可复用的装饰器，同时让依赖 `inspect.signature` 的工具继续看到原函数的参数。库默认负责绑定参数、补齐默认值和保留函数元数据。你在 `caller` 中决定何时调用原函数、如何处理返回值，以及遇到异常时是否重试或清理资源。

| 需求 | 推荐写法 | 使用时要注意 |
| --- | --- | --- |
| 为多个函数或方法统一计时、记录日志 | 用 `@decorator` 定义可复用的装饰器（示例 01、04） | 若要统计失败调用的耗时，把计时结束逻辑放进 `finally`。 |
| 为重复计算保存结果 | 为每个函数创建独立缓存，用 `decorate(func, lookup)` 包装（示例 05） | 适合相同输入能复用结果的计算。示例要求参数可哈希，长期运行时还需考虑缓存容量。 |
| 控制重复执行或失败重试 | 要收集多次调用的结果，用 `repeat(n)`。只在失败后再试，用 `retry(max_retries)`（示例 02、06）。 | 重试前确认重复操作不会产生意外副作用，并限定可重试的异常类型。 |
| 让资源随代码块或函数调用自动释放 | 用 `@contextmanager` 在 `yield` 前获取资源，在 `finally` 中释放（示例 03） | 同时验证正常退出和异常退出时的清理行为。 |
| 在异步任务完成后处理结果 | 用 `async def` 定义 `caller`，在其中 `await` 原函数（示例 07） | 需要识别协程函数的框架还会检查包装函数本身的类型。 |

叠加装饰器时，先想清楚要观察哪一次调用。例如，`@timed` 写在 `@retry(2)` 上方时，计时覆盖包括重试在内的整个过程。交换顺序后，每次尝试都会单独计时。
