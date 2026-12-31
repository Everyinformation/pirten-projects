# returns 学习笔记 · 第 1/17 步

## 解决什么问题

解析输入时，调用方往往要逐步检查 `None`、捕获异常，还要弄清哪些步骤会读写外部资源。[`returns`](README.md) 用带类型标注的不可变容器把缺值、失败、副作用、异步计算和依赖写进函数签名。把步骤串起来后，成功值会传给下一步，缺值或失败则可以直接传到统一处理的位置。

例如，读取文件可能失败且涉及外部状态，可返回 `IOResult[str, E]`。把文本解析为整数是纯计算，可返回 `Result[int, E]`。用 `read_text().bind_result(parse_int)` 连接两步，读取失败就跳过解析，最终得到 `IOResult[int, E]`。这样可以单独测试解析逻辑。

## 公开 API 清单

以下按本地源码的导入路径整理。[`returns/__init__.py`](returns/__init__.py) 为空，使用时从子模块导入，例如 `from returns.result import Result, Success, Failure`。下文用 `T` 表示值类型，`E` 表示错误类型，`D` 表示依赖类型。

### 按返回值选容器

| 场景 | 模块与类型 | 构造方式与装饰器 |
| --- | --- | --- |
| 值可能缺失，无需说明原因 | [`returns.maybe`](returns/maybe.py) · `Maybe[T]` | `Some(value)` 表示有值，`Nothing` 是空值单例。`Maybe.from_optional` 和 `@maybe` 将 `None` 转成 `Nothing` |
| 需要保留失败原因 | [`returns.result`](returns/result.py) · `Result[T, E]` | `Success(value)`、`Failure(error)`。`@safe` 在失败时保存异常，`@attempt` 在失败时保存导致异常的单个入参 |
| 同步操作有副作用，无显式失败分支 | [`returns.io`](returns/io.py) · `IO[T]` | `IO(value)`、`@impure`。调用时就执行操作，包装所得的值 |
| 同步操作有副作用且可能失败 | [`returns.io`](returns/io.py) · `IOResult[T, E]` | `IOSuccess(value)`、`IOFailure(error)`、`@impure_safe` |
| 异步计算，无显式失败分支 | [`returns.future`](returns/future.py) · `Future[T]` | `Future(awaitable)`、`@future`。等待后得到 `IO[T]` |
| 异步计算可能失败 | [`returns.future`](returns/future.py) · `FutureResult[T, E]` | `FutureResult` 可包装返回 `Result` 的可等待对象。`FutureSuccess`、`FutureFailure` 是工厂函数，`@future_safe` 包装协程函数。等待后得到 `IOResult[T, E]` |

- `ResultE[T]`、`IOResultE[T]`、`FutureResultE[T]` 分别把对应类型的错误参数固定为 `Exception`。普通 `Failure` 也能保存字符串、错误码等业务错误。
- `@safe`、`@impure_safe`、`@future_safe` 默认捕获 `Exception` 及其子类，可用 `exceptions=(ValueError,)` 限定范围。未匹配的异常仍会向外传播。`@impure`、`@future` 本身不捕获异常。
- 两种异步容器都可先组合，再在事件循环中用 `await obj` 或 `await obj.awaitable()` 求值。`returns.future` 还提供原样返回参数的 `async_identity` 和把同步函数包装为协程函数的 `asyncify`。后者仍会执行原来的阻塞操作。

### 需要配置或服务时用 Reader

[`returns.context`](returns/context/__init__.py) 导出以下可调用容器。先组合依赖同一环境的函数，到调用处再用 `reader(deps)` 一次传入依赖。比如把计分阈值放进 `deps`，测试时就能直接传入不同阈值。

| 类型 | 短别名 | 调用 `reader(deps)` 后得到 | 错误类型固定为 `Exception` 的别名 |
| --- | --- | --- | --- |
| `RequiresContext[T, D]` | `Reader` | `T` | — |
| `RequiresContextResult[T, E, D]` | `ReaderResult` | `Result[T, E]` | `RequiresContextResultE`、`ReaderResultE` |
| `RequiresContextIOResult[T, E, D]` | `ReaderIOResult` | `IOResult[T, E]` | `RequiresContextIOResultE`、`ReaderIOResultE` |
| `RequiresContextFutureResult[T, E, D]` | `ReaderFutureResult` | `FutureResult[T, E]` | `RequiresContextFutureResultE`、`ReaderFutureResultE` |

`ask()` 读取当前依赖，`modify_env(f)` 把新环境转换为原计算需要的环境，`bind_context(f)` 让下一步共享依赖。无需依赖时可用 `NoDeps` 标注类型，用 `Reader.no_args` 占位调用。

### 常用方法

| 操作 | 用法与行为 |
| --- | --- |
| 构造与转换 | `from_value` 包装普通值，Result 系列用 `from_failure` 包装错误。按目标容器选择 `from_result`、`from_io`、`from_ioresult`、`from_future`、`from_future_result`、`from_context` 等转换方法 |
| 转换值 | `map(f)` 接收返回普通值的函数。`apply(container)` 使用另一个容器里包装的函数 |
| 串联步骤 | `bind(f)` 接收返回同类容器的函数，避免多套一层容器。`Failure` 和 `Nothing` 都会跳过后续 `map`、`bind` 的回调 |
| 跨类型串联 | 按回调的返回类型选用 `bind_optional`、`bind_result`、`bind_io`、`bind_ioresult`、`bind_future` 等。`bind_awaitable` 接普通异步函数，`bind_async` 接等待后返回同类容器的函数 |
| 处理失败 | Result 系列用 `alt(f)` 改写错误，`lash(f)` 从失败分支接续计算，`swap()` 交换成功与失败。`Nothing.lash(f)` 会调用 `f(None)`。`IOResult`、`FutureResult` 及相应 Reader 的 `compose_result` 将整个内部 `Result` 交给回调 |
| 取值 | `Maybe`、`Result`、`IOResult` 支持 `value_or(default)`、`unwrap()`、`failure()`。后两者分别取成功值、失败值，分支不符会抛出 `UnwrapFailedError`。`IOResult` 的这三个方法都保留 `IO` 包装 |
| 组合多个值 | 前六种非 Reader 容器都提供 `do`，可用生成器表达式组合，例如 `Result.do(x + y for x in Success(2) for y in Success(3))` 得到 `Success(5)`。异步容器使用 `async for` |

`Maybe.from_optional(None)` 得到 `Nothing`，也就是 `Maybe.empty`。`Maybe.from_value(None)` 得到 `Some(None)`，仍会执行 `map` 的回调。需要延迟计算默认值时可用 `or_else_call(f)`，只有 `Nothing` 会调用 `f()`。

### 用 Maybe 和 Result 区分缺少输入和格式错误

```python
from returns.converters import maybe_to_result
from returns.maybe import Maybe
from returns.result import Failure, Result, Success, safe


@safe(exceptions=(ValueError,))
def parse_int(text: str) -> int:
    return int(text)


def double(text: str | None) -> Result[int, str]:
    present = maybe_to_result(Maybe.from_optional(text), '缺少输入')
    parsed = present.bind(lambda s: parse_int(s).alt(lambda _: '需要整数'))
    return parsed.map(lambda n: n * 2)


assert double('21') == Success(42)
assert double(None) == Failure('缺少输入')
assert double('abc') == Failure('需要整数')
```

缺少输入时，`bind` 跳过解析。输入格式错误时，`alt` 将 `ValueError` 转为业务提示。只有成功解析的整数才会进入最后的 `map`。

### 组合函数与工具

| 模块 | 公开入口与用途 |
| --- | --- |
| [`returns.pipeline`](returns/pipeline.py) | `flow(x, f, g)` 立即计算 `g(f(x))`，`pipe(f, g)` 返回可复用的组合函数。`is_successful` 判断能否成功解包，`managed(use, release)(acquire)` 组织资源的获取、使用和释放 |
| [`returns.converters`](returns/converters.py) | `flatten` 合并成功分支上嵌套的同类容器。`result_to_maybe` 将失败转为 `Nothing`，会丢失错误详情。`maybe_to_result` 可用 `default_error` 指定空值对应的错误，默认是 `None` |
| [`returns.methods`](returns/methods/__init__.py) | `cond` 按条件构造容器，`partition` 将成功值和失败值分成两个列表，`unwrap_or_failure` 取出当前分支的值 |
| [`returns.iterables`](returns/iterables.py) | `Fold.loop` 逐项累积。`Fold.collect` 汇总为容器中的元组，保留失败。`Fold.collect_all` 跳过失败项，收集成功值。`AbstractFold` 供扩展 |
| [`returns.functions`](returns/functions.py) | `identity` 原样返回，`compose` 依次组合两个函数，`tap` 执行函数后返回原输入，`untap` 执行后返回 `None`，`not_` 反转谓词，`raise_exception` 抛出给定异常 |
| [`returns.curry`](returns/curry.py) | `partial` 预填部分参数，`curry` 允许分次传参 |
| [`returns.trampolines`](returns/trampolines.py) | `Trampoline` 封装下一次调用，`@trampoline` 用循环执行这些调用，避免尾递归持续增加调用栈深度 |
| [`returns.unsafe`](returns/unsafe.py) | `unsafe_perform_io` 从 `IO[T]` 取出 `T`，建议集中在程序边界使用 |

[`returns.pointfree`](returns/pointfree/__init__.py) 把容器操作写成可传给 `flow` 或 `pipe` 的函数。例如 `flow(x, bind(f), map_(g))` 等价于 `x.bind(f).map(g)`。

| 用途 | 导出名称 |
| --- | --- |
| 值、错误与条件 | `map_`、`apply`、`bind`、`alt`、`lash`、`bimap`、`cond`、`compose_result`、`unify`。其中 `bimap` 分别映射两个分支，`unify` 在类型上合并前后两步的错误类型 |
| 可选值、结果与副作用 | `bind_optional`、`bind_result`、`bind_io`、`bind_ioresult` |
| 异步 | `bind_future`、`bind_future_result`、`bind_awaitable`、`bind_async`、`bind_async_future`、`bind_async_future_result` |
| 依赖 | `bind_context`、`bind_context2`、`bind_context3`、`bind_context_result`、`bind_context_ioresult`、`bind_context_future_result`、`bind_async_context_future_result`、`modify_env`、`modify_env2`、`modify_env3` |

### 类型、扩展与测试入口

- [`returns.interfaces`](returns/interfaces/) 的子模块用 `MappableN`、`BindableN`、`ApplicativeN`、`ContainerN`、`FailableN`、`Unwrappable` 等接口描述容器能力。[`specific`](returns/interfaces/specific/) 下有 `ResultLikeN`、`MaybeLikeN` 等专用接口。
- [`returns.primitives`](returns/primitives/) 提供 `container.BaseContainer`、`types.Immutable`，以及 `hkt` 中的 `KindN`、`SupportsKindN`、`Kinded`、`kinded`、`dekind`。自定义容器可用 `laws.Lawful` 和 `Law1`、`Law2`、`Law3` 声明应满足的定律。
- `returns.primitives.exceptions` 定义 `UnwrapFailedError` 和 `ImmutableStateError`。[`returns.primitives.tracing`](returns/primitives/tracing.py) 提供 `collect_traces` 和 `copy_trace`，可通过失败对象的 `trace` 属性查看创建位置。
- [`returns.primitives.reawaitable`](returns/primitives/reawaitable.py) 中的 `ReAwaitable` 和 `@reawaitable` 缓存协程成功返回的值，供后续重复等待。[`returns.primitives.asserts`](returns/primitives/asserts.py) 中的 `assert_equal` 支持比较需要依赖或异步求值的容器。
- [`returns.contrib`](returns/contrib/) 提供 mypy 插件 `returns.contrib.mypy.returns_plugin`，辅助检查流水线、柯里化、高阶类型和 `do` 表达式。pytest 的 `returns` 夹具提供 `ReturnsAsserts`，可用 `assert_equal`、`is_error_handled`、`assert_trace` 做断言。`returns.contrib.hypothesis` 下有 `containers.strategy_from_container` 和 `laws.check_all_laws`，用于生成测试数据和检查容器定律。

## 第 2/17 步 · 基础用法

[`examples_local/ex01_basic.py`](examples_local/ex01_basic.py) 用一笔订单演示 `Maybe`、`Result` 和 `IO`。每件 10 元，未填写数量时默认买 1 件。

在项目根目录运行 `python3 -I -B examples_local/ex01_basic.py`，实际输出如下。

```text
数量 <Some: 3> → 小计 <Success: 30>
数量 <Nothing> → 小计 <Success: 10>
数量 <Some: 0> → 小计 <Failure: 数量必须大于 0>
```

- `Maybe.from_optional(None)` 得到 `Nothing`，`value_or(1)` 取默认值。输入 `0` 得到 `Some(0)`，保留原值。
- `check_quantity` 返回 `Success` 或 `Failure`。`map` 只对成功的数量计算小计，因此输入 `0` 时会保留错误提示。
- `@impure` 标记打印操作的副作用。`show_order` 调用时立即打印，返回 `IO(None)`。

## 第 3/17 步 · 用 flow 组合解析、校验和计价

[`examples_local/ex02_more.py`](examples_local/ex02_more.py) 延续订单示例。数量改为文本输入，调用 `subtotal(text, limit=..., unit_price=...)` 时分别指定限购量和单价。

`flow` 从左到右传递每一步的返回值。

1. `@safe(exceptions=(ValueError,))` 将整数解析失败时的 `ValueError` 包装进 `Failure`。`alt` 将该异常改写为“数量必须是整数”。
2. `partial(check_quantity, limit=limit)` 预先填入限购量。`bind(check)` 在解析成功后调用校验函数，直接沿用它返回的 `Result`。校验发生在 `alt` 之后，因此超限时保留具体的限购提示。
3. `map_` 只对校验成功的数量计算小计。数量恰好等于限购量时仍可购买，改变单价会改变小计。

在项目根目录运行 `python3 -I -B examples_local/ex02_more.py`，五组断言全部通过。实际输出如下。

```text
输入 '3'，限购 3 件，单价 10 元 → <Success: 30>
输入 '3'，限购 3 件，单价 8 元 → <Success: 24>
输入 '3'，限购 2 件，单价 8 元 → <Failure: 每单限购 2 件>
输入 '0'，限购 3 件，单价 8 元 → <Failure: 数量必须大于 0>
输入 'abc'，限购 3 件，单价 8 元 → <Failure: 数量必须是整数>
```

## 第 4/17 步 · 缺值、特殊字符与异常输入

[`examples_local/ex03_edge.py`](examples_local/ex03_edge.py) 把输入文本解析成整数，再计算倒数。在项目根目录运行 `python3 -I -B examples_local/ex03_edge.py`，七组输入和一次失败解包检查都通过了。实际输出如下。

```text
输入 None → <Failure: 缺少输入>
输入 '' → <Failure: ValueError>
输入 ' \t' → <Failure: ValueError>
输入 ' ４ ' → <Success: 0.25>
输入 '2#' → <Failure: ValueError>
输入 '0' → <Failure: ZeroDivisionError>
输入 '-2' → <Success: -0.5>
对除零结果调用 unwrap() → UnwrapFailedError，原因为 ZeroDivisionError
```

- `Maybe.from_optional(None)` 得到 `Nothing`。`maybe_to_result` 把它转为 `Failure('缺少输入')`，因此 `bind` 跳过解析。空字符串和纯空白字符串都有值，会进入 `int()` 并触发 `ValueError`。
- Python 的 `int()` 接受两侧有空格的全角数字 `４`，也接受负数。`'2#'` 含有非法字符，无法解析。输入 `'0'` 能解析成整数，计算倒数时才触发 `ZeroDivisionError`。
- `@safe(exceptions=(ValueError, ZeroDivisionError))` 将这两种异常包装为 `Failure`。`evaluate` 用 `alt` 将异常转成类型名，便于比较各组输出。
- 最后一项直接对 `reciprocal('0')` 的结果调用 `unwrap()`，此时容器仍保存异常对象。抛出的 `UnwrapFailedError` 通过 `halted_container` 指向原容器，通过 `__cause__` 保留原始除零异常。

## 第 5/17 步 · 批量审核订单

[`examples_local/ex04_real.py`](examples_local/ex04_real.py) 模拟小店导入订单。脚本在内存中读取六行虚构的 CSV 数据，每行包含订单号、商品编码和数量。审核通过的订单计入总额，拒绝的订单保留订单号和原因，方便逐条更正。

- `review_order(...)` 返回 `ReaderResult`。调用时传入商品目录，提供单价和每单限购量。金额用 `Decimal` 计算。
- `@safe` 把数量解析错误转为 `Failure`，`alt` 将异常改写为提示。解析成功后，`bind` 调用 `Product.subtotal` 校验数量并计价。
- `returns.methods.partition` 将每行的 `Result` 分成通过和拒绝两个列表，各自保持输入顺序。前两条失败记录之后的 D04 仍正常计价，数量刚好达到限购上限。

在项目根目录运行 `python3 -I -B examples_local/ex04_real.py`，实际输出如下。

```text
通过 2 单，合计 48.40 元
  D01  10.00 元
  D04  38.40 元
拒绝 4 单
  D02  每单限购 3 件
  D03  数量必须是整数
  D05  未知商品 BOX
  D06  数量必须大于 0
```

另用断言核对了每笔结果和合计金额。只有表头时两个列表都为空。某行缺少数量时，该行被拒绝，下一行仍正常处理。更换商品目录后，小计按新单价计算。

## 第 9/17 步 · 用标准库和 returns 汇总每日订单

[`examples_local/ex05_compose.py`](examples_local/ex05_compose.py) 在内存中处理六行虚构的 JSON Lines 数据，每行一笔订单。有效金额按日期相加，无效记录按原始行号列出原因。

- `json.loads` 通过 `parse_int=Decimal` 和 `parse_float=Decimal` 将整数和小数直接读成十进制数。`@safe` 把解析异常包装为 `Failure`。
- `pipe` 将解析、`alt` 和 `bind` 串联起来。`alt` 只改写解析错误，`bind` 在解析成功后校验金额和日期。`datetime.date.fromisoformat` 能区分合法的闰日和不存在的 2 月 30 日。
- `partition` 分出有效订单和错误信息。`collections.defaultdict(Decimal)` 为每个日期提供初始金额零，输出时按日期排序。

在项目根目录运行 `python3 -I -B examples_local/ex05_compose.py`，实际输出如下。

```text
2024-02-29  0.30 元
2024-03-01  12.00 元
第 3 行  日期无效
第 4 行  金额必须是正数
第 5 行  JSON 解析失败
```

第 2 行和第 6 行同属 2 月 29 日。中间三行出错后，第 6 行仍计入当天总额，`0.10 + 0.20` 得到 `0.30` 元。

## 第 10/17 步 · 库存检查中的不常用参数

[`examples_local/ex06_options.py`](examples_local/ex06_options.py) 用同一批虚构商品区分“未登记”和“缺货”，并演示怎样把有货商品追加到已有清单。

| 参数 | 示例中的作用 |
| --- | --- |
| `maybe_to_result(..., default_error=...)` | 查不到 BOX 时得到 `Nothing`。省略该参数会返回 `Failure(None)`，传入商品编码和原因后得到 `Failure('BOX 未登记')` |
| `cond(Result, is_success=..., success_value=..., error_value=...)` | BOOK 已登记，库存为零，能进入 `bind` 的回调。条件 `count > 0` 不成立，`error_value` 指定了失败原因。有货时用 `success_value` 返回商品编码 |
| `Fold.collect_all(..., acc=...)` | `acc` 是必传的初始容器。传 `Success(())` 从空清单开始，传 `Success(('BAG',))` 则保留已有的 BAG，再按输入顺序追加成功项 |

在项目根目录运行 `python3 -I -B examples_local/ex06_options.py`，实际输出如下。

```text
BOX 省略 default_error → <Failure: None>
PEN 库存检查 → <Success: PEN>
BOX 库存检查 → <Failure: BOX 未登记>
BOOK 库存检查 → <Failure: BOOK 缺货>
RULER 库存检查 → <Success: RULER>
要求全部有货 → <Failure: BOX 未登记>
只收集有货商品 → <Success: ('PEN', 'RULER')>
追加到已有 BAG 的清单 → <Success: ('BAG', 'PEN', 'RULER')>
```

同样以 `Success(())` 开始，`Fold.collect` 返回首个失败项，`Fold.collect_all` 跳过失败项。因此两条失败记录之后的 RULER 仍出现在有货清单中。

## 内部实现

第 12/17 步沿着订单示例追踪一次失败。订单解析失败后，为什么这一行会跳过校验，下一行却仍能参与汇总？容器的具体子类决定是否调用回调，外层循环决定是否继续读取输入。

### 容器保存了什么

[`BaseContainer`](returns/primitives/container.py#L26-L53) 用 `__slots__` 声明存放内容的 `_inner_value`，构造时通过 `object.__setattr__` 写入对象引用。[`Immutable`](returns/primitives/types.py#L30-L46) 拦截常规属性赋值和删除，抛出 `ImmutableStateError`。这种不可变性只约束容器本身。若把列表传给 `Success`，外部仍可通过原引用修改列表。

| 容器 | `_inner_value` 保存的内容 | 分支或求值方式 |
| --- | --- | --- |
| `Success`、`Failure` | 值或错误对象 | 具体子类标识分支。即使内容相同，`Success(0)` 和 `Failure(0)` 也不相等 |
| `Some`、`Nothing` | 显式提供的值或空状态中的 `None` | [`_Nothing.__new__`](returns/maybe.py#L313-L335) 缓存唯一实例，模块把它公开为 `Nothing` |
| `IO`、`IOResult` | 已得到的值、一个内部 `Result` | [`@impure`](returns/io.py#L261-L268) 调用原函数后包装返回值。[`IOSuccess` 和 `IOFailure`](returns/io.py#L828-L892) 分别把值交给 `Success` 和 `Failure` |
| `Reader`、`ReaderResult` | 接受依赖的函数 | 调用 `reader(deps)` 时才执行函数，分别得到普通值或 `Result` |
| `Future`、`FutureResult` | 经 `ReAwaitable` 包装的可等待对象 | 内层等待得到值或 `Result`，外层等待得到 `IO` 或 `IOResult` |

[`container_equality`](returns/primitives/container.py#L72-L85) 先比较具体类型，再比较内部值。[`Maybe.from_optional`](returns/maybe.py#L290-L306) 只用 `is None` 判断缺值，因此零库存会得到 `Some(0)`。`Some(None)` 也有效，它和 `Nothing` 的内部值相同，具体类型不同。

### 成功和失败如何沿调用链传递

阅读 `Result` 时，基类给出方法签名，运行时实现集中在 [`Success`](returns/result.py#L432-L473) 和 [`Failure`](returns/result.py#L369-L410) 的 `if not TYPE_CHECKING` 分支中。Python 根据接收对象的类型选择方法。

| 调用 | 接收者为 `Success(x)` | 接收者为 `Failure(e)` |
| --- | --- | --- |
| `map(f)` | 返回 `Success(f(x))` | 返回自身 |
| `bind(f)` | 直接返回 `f(x)`，约定它返回容器 | 返回自身 |
| `alt(g)` | 返回自身 | 返回 `Failure(g(e))` |
| `lash(g)` | 返回自身 | 直接返回 `g(e)`，可以恢复为成功 |

因此 `Success(3).map(Success)` 产生 `Success(Success(3))`，而 `Success(3).bind(Success)` 只保留一层。类似地，[`Some.bind_optional`](returns/maybe.py#L422-L436) 把回调结果交给 `Maybe.from_optional`，所以回调返回 `None` 时得到 `Nothing`，用 `map` 则得到 `Some(None)`。

### 异常转换与提前返回

[`safe`](returns/result.py#L554-L581) 用闭包保存要捕获的异常类型。包装函数在 `try` 中调用原函数，正常返回时构造 `Success`，匹配的异常进入 `Failure`。未匹配的异常会继续传播，后续 `map` 中的回调也在这个捕获范围之外。

[`Result.do`](returns/result.py#L199-L234) 利用生成器实现提前返回。`next(expr)` 推动表达式求值，每个 `for` 通过容器的 `__iter__` 执行一次 `unwrap()`。遇到失败时，`unwrap()` 抛出 [`UnwrapFailedError`](returns/primitives/exceptions.py#L9-L24)，`do` 从 `halted_container` 取回原失败容器，后面的表达式不会执行。若所有步骤成功，`do` 将表达式的结果包装为 `Success`。

### 跟踪 ex05 的一行订单

[`pipe`](returns/_internal/pipeline/pipe.py#L34) 返回一个闭包，保存各步函数。收到输入后，它调用 [`flow`](returns/_internal/pipeline/flow.py#L50-L54)，由 `functools.reduce` 从左到右把上一步结果交给下一步。[`pointfree.bind(f)`](returns/pointfree/bind.py#L55-L61) 返回的函数只负责调用 `container.bind(f)`。

把 [`parse_order`](examples_local/ex05_compose.py#L43-L54) 展开，就能看到解析失败和校验失败的区别。

| 输入 | `decode` | `alt` 处理后 | `bind(validate)` 处理后 |
| --- | --- | --- | --- |
| JSON 语法错误 | `Failure(JSONDecodeError(...))` | `Failure('JSON 解析失败')` | 保留失败，跳过 `validate` |
| JSON 合法，日期为 2 月 30 日 | `Success(row)` | 保留成功 | 调用 `validate`，得到 `Failure('日期无效')` |
| 日期和金额都合法 | `Success(row)` | 保留成功 | 返回 `Success((day, amount))` |

这里 `reduce` 仍会调用每个步骤。跳过校验的是 `Failure.bind`。外层的 [`partition`](returns/methods/partition.py#L29-L36) 逐行尝试 `unwrap()`，成功值追加到一个列表，遇到 `UnwrapFailedError` 就把 `failure()` 追加到另一个列表，再读下一行。两组各自保留原顺序。按单次解包为常数时间计算，分组耗时和结果空间均为 O(n)。

### 跟踪 ex06 的累积过程

[`Fold._loop`](returns/iterables.py#L354-L361) 从传入的 `acc` 开始，读到第一项时才用 `acc.from_value` 包装合并函数。空输入直接返回初值。对 [库存示例](examples_local/ex06_options.py#L35-L44) 中的 `Result`，两种算法从相同的 `Success(())` 出发。

| 读入商品 | `Fold.collect` 的累积值 | `Fold.collect_all` 的累积值 |
| --- | --- | --- |
| PEN 有货 | `Success(('PEN',))` | `Success(('PEN',))` |
| BOX 未登记 | `Failure('BOX 未登记')` | `Success(('PEN',))` |
| BOOK 缺货 | `Failure('BOX 未登记')` | `Success(('PEN',))` |
| RULER 有货 | `Failure('BOX 未登记')` | `Success(('PEN', 'RULER'))` |

- [`collect` 的合并步骤](returns/iterables.py#L384-L405) 是 `acc.apply(current.apply(function))`。当前项成功时，内层生成一个把该项追加到元组末尾的函数，外层将它应用到累积值。累积值一旦失败，`Failure.apply` 就始终返回自身，循环仍会消费后续输入。
- [`collect_all` 的合并步骤](returns/iterables.py#L408-L437) 在内层增加 `lash`，把失败项替换为容器中的恒等函数 `identity`，从而保留已有结果。若初始 `acc` 自身是失败，外层仍保留该失败。
- [`_concat_sequence`](returns/iterables.py#L368-L381) 每次用 `(*second, first)` 新建元组。以空元组起步且 n 项全部成功时，复制旧元素引用的总数为 `0 + 1 + … + (n - 1)`，因此元组累积耗时为 O(n²)。只需按成功和失败分组时，`partition` 的列表追加更省时。

### IOResult 怎样保留失败信息

[`IOResult.map`](returns/io.py#L392-L405) 把转换委托给内部的 `Result`，再用 [`from_result`](returns/io.py#L759-L764) 恢复外层包装。遇到失败时，工厂方法将原始 `Failure` 存回 `IOFailure`，保留它创建时采集的调用栈。[`unwrap()`](returns/io.py#L583-L599) 成功时还会把取出的值包进 `IO`，因此调用方仍能看出结果来自有副作用的计算。

[`managed(use, release)`](returns/_internal/pipeline/managed.py#L96-L139) 先用 `bind` 处理资源获取，获取失败就跳过使用和释放。获取成功后，`compose_result` 把使用阶段的整个 `Result` 传给释放逻辑，即使使用阶段返回失败也会释放。释放成功就恢复使用结果，释放失败则返回释放错误。若 `use` 直接抛出未捕获的异常，执行会在进入 `compose_result` 前中断。

### Reader 与 Future 在什么时候执行

[`Reader.bind`](returns/context/requires_context.py#L181-L214) 构造新的闭包。忽略类型辅助函数后，`reader.bind(f)(deps)` 等价于 `f(reader(deps))(deps)`。两步共享同一份依赖。[`ReaderResult.bind`](returns/context/requires_context_result.py#L280-L284) 则在闭包中调用 `self(deps).bind(lambda x: f(x)(deps))`，由内部 `Result` 决定是否执行第二步。

[`FutureResult.bind`](returns/future.py#L815-L822) 把新协程封装进另一个 `FutureResult`。等待时，[`async_bind`](returns/_internal/futures/_future_result.py#L45-L56) 先取得上一步的 `Result`，只在成功时调用并等待下一步。最外层 [`awaitable()`](returns/future.py#L653-L675) 通过 `IOResult.from_result` 把最终结果交给调用方。

[`ReAwaitable`](returns/primitives/reawaitable.py#L51-L56) 保存原始可等待对象 `_coro` 和缓存 `_cache`。[`_awaitable`](returns/primitives/reawaitable.py#L102-L106) 用独立的哨兵对象表示尚未求值。首次正常返回后，再次顺序等待可直接复用结果，包括 `None` 和 [`@future_safe` 的内部协程](returns/future.py#L1614-L1628) 返回的 `Failure`。若协程直接抛出异常，缓存赋值不会完成。这里也没有协调多个并发等待者的逻辑。

### 通用算法如何保留容器类型

[`KindN` 和 `SupportsKindN`](returns/primitives/hkt.py#L100-L129) 把容器类型和内部类型参数分别表示。例如 `Kind2[Result, int, str]` 表达 `Result[int, str]`。这样 `bind` 等通用函数可以声明结果沿用输入的容器类型。运行时 [`kinded`](returns/primitives/hkt.py#L277) 原样返回函数，[`dekind`](returns/primitives/hkt.py#L186) 原样返回对象。静态检查时，[mypy 插件](returns/contrib/mypy/returns_plugin.py#L57-L80) 为这些调用、流水线和 `do` 表达式提供专门的类型推断。
