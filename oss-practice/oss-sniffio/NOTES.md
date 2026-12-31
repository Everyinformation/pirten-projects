# sniffio 学习笔记

## 解决什么问题

同时支持多个异步框架的 Python 库，需要知道当前代码由哪个框架运行，才能选择对应的实现。例如，同一个协程在 Trio 下可以调用 `trio.sleep()`，在 asyncio 下则调用 `asyncio.sleep()`。sniffio 负责识别当前框架，具体调用由使用方决定。

## 公开 API

`sniffio/__init__.py` 的 `__all__` 列出以下四项。

| 名称 | 用途 |
| --- | --- |
| `sniffio.current_async_library() -> str` | 同步函数，无需 `await`。返回当前异步库的名称，如 `"trio"`、`"asyncio"` 或 `"curio"`。 |
| `sniffio.AsyncLibraryNotFoundError` | 继承自 `RuntimeError`。没有可用的库名标记且无法检测到当前异步库时，`current_async_library()` 会抛出此异常。 |
| `sniffio.current_async_library_cvar` | 上下文变量（`ContextVar`），供异步框架在当前上下文中标记库名，默认值为 `None`。 |
| `sniffio.thread_local` | 线程局部对象，供异步框架通过 `.name` 标记当前线程正在运行的库，默认值为 `None`。 |

包顶层还提供版本信息 `sniffio.__version__`，未列入 `__all__`。

`sniffio/_impl.py` 中的识别顺序是先读 `thread_local.name`，再读 `current_async_library_cvar.get()`，取第一个非 `None` 的值。若两者的值都是 `None`，则对已加载的模块依次检查 asyncio 是否有当前任务、Curio 是否正在运行。全部检查都未命中时抛出 `AsyncLibraryNotFoundError`。

## 示例 01：识别 asyncio

[ex01_basic.py](examples_local/ex01_basic.py) 用 `asyncio.run()` 启动协程，在协程内直接调用 `sniffio.current_async_library()`。已确认导入的是本仓库的 `sniffio/__init__.py`。

在项目根目录运行的命令及实际输出如下。

```console
$ python3 -I -B -S examples_local/ex01_basic.py
当前异步库是 asyncio
```

## 示例 02：临时指定异步库名

[ex02_more.py](examples_local/ex02_more.py) 在 asyncio 协程中调用 `sniffio.current_async_library_cvar.set("demo-lib")`。由于本例的 `thread_local.name` 为 `None`，`sniffio.current_async_library()` 返回上下文中的标记 `"demo-lib"`，协程仍由 asyncio 运行。

把 `set()` 返回的 `token` 传给 `reset(token)` 可以恢复原值。示例在 `finally` 中重置，确保即使断言失败也能恢复原值。

已确认导入本仓库的 `sniffio/__init__.py`，三个阶段的断言均通过。实际输出如下。

```console
$ python3 -I -B -S examples_local/ex02_more.py
设置前： asyncio
设置后： demo-lib
重置后： asyncio
```

## 示例 03：在同步代码中检测异步库

[ex03_edge.py](examples_local/ex03_edge.py) 在普通同步函数中调用 `sniffio.current_async_library()`。此时没有异步任务运行，也没有手动设置库名。函数会抛出 `sniffio.AsyncLibraryNotFoundError`。示例捕获并打印该异常，如果函数意外返回库名，验证就会失败。

已确认导入本仓库的 `sniffio/__init__.py`。实际输出如下。

```console
$ python3 -I -B -S examples_local/ex03_edge.py
AsyncLibraryNotFoundError: unknown async library, or not in async context
```

## 示例 04：批量汇总入库记录

[ex04_real.py](examples_local/ex04_real.py) 用两批模拟 CSV 入库记录，按商品累加数量。同一个 `stock_report(batches)` 入口根据 `sniffio.current_async_library()` 的检测结果选择处理方式。

- 捕获 `AsyncLibraryNotFoundError` 时，示例采用同步方式汇总并返回字典。
- 检测结果为 `"asyncio"` 时，`stock_report(batches)` 返回协程对象。调用方用 `await stock_report(batches)` 取得汇总字典。每批处理完后，`await asyncio.sleep(0)` 让其他就绪任务有机会运行。
- 如果识别出其他异步库，示例会抛出 `RuntimeError`，说明暂不支持该库。

已确认导入本仓库的 `sniffio/__init__.py`。断言验证了两种调用方式的结果都符合预期。实际输出如下。

```console
$ python3 -I -B -S examples_local/ex04_real.py
同步脚本汇总： {'铅笔': 20, '橡皮': 8}
asyncio 任务汇总： {'铅笔': 20, '橡皮': 8}
```

## 示例 05：用 logging 自动标注运行环境

[ex05_compose.py](examples_local/ex05_compose.py) 把自定义的 `logging.Filter` 装到日志处理器上。每条日志输出前，过滤器调用 `sniffio.current_async_library()`，把结果写入 `record.library`，再由 `logging.Formatter` 显示为方括号中的标签。

在 `asyncio.run()` 调用前后，过滤器捕获 `AsyncLibraryNotFoundError`，使用示例自定义的 `sync` 标签。协程内的两条日志则自动标为 `asyncio`。

已确认导入本仓库的 `sniffio/__init__.py`。实际输出如下。

```console
$ python3 -I -B -S examples_local/ex05_compose.py
INFO [sync] 开始处理入库记录
INFO [asyncio] 收到 4 条入库记录
INFO [asyncio] 入库总数为 28 件
INFO [sync] 处理完成
```

## 示例 06：为上下文变量指定读取时的备用值

[ex06_options.py](examples_local/ex06_options.py) 演示 `sniffio.current_async_library_cvar.get("未设置")`。这个可选位置参数属于标准库的 `ContextVar.get()`，`sniffio.current_async_library()` 本身不接收参数。

当上下文中没有设置库名时，`get()` 返回默认值 `None`，而 `get("未设置")` 返回字符串 `"未设置"`。显式调用 `set(None)` 后，两种读法都返回 `None`。备用值只影响这一次读取，以上两种情况下 sniffio 都能检测到正在运行的 asyncio 任务。

已确认导入本仓库的 `sniffio/__init__.py`，断言均通过。实际输出如下。

```console
$ python3 -I -B -S examples_local/ex06_options.py
初始 get()： None
初始状态：get(备用值)=未设置，检测结果=asyncio
set(None)：get(备用值)=None，检测结果=asyncio
set('demo-lib')：get(备用值)=demo-lib，检测结果=demo-lib
重置后：get(备用值)=未设置，检测结果=asyncio
```

## 示例 07：中文库名与 Unicode 规范化

[ex07_unicode.py](examples_local/ex07_unicode.py) 把自定义标记 `异步库-Café` 的两种 Unicode 形式分别写入 `current_async_library_cvar`。NFC 形式的 `é` 占一个码点（`U+00E9`），NFD 形式则由 `e`（`U+0065`）和组合重音符（`U+0301`）组成。

`sniffio.current_async_library()` 原样返回标记，因此两个看起来相同的库名直接比较并不相等。若希望按规范等价性比较，可先用 `unicodedata.normalize("NFC", name)` 统一形式。重置标记后，检测结果恢复为 `asyncio`。

已确认导入本仓库的 `sniffio/__init__.py`，断言均通过。实际输出如下。

```console
$ python3 -I -B -S examples_local/ex07_unicode.py
NFC：异步库-Café（8 个码点）
NFD：异步库-Café（9 个码点）
直接比较： False
统一为 NFC 后比较： True
重置后： asyncio
```

## 常见坑

- **给检测函数加了 `await`。** `current_async_library()` 是同步函数，在协程中也直接调用。示例 04 里需要 `await` 的是异步分支返回的汇总协程。
- **把检测失败当成同步环境的证明。** 即使已经导入 asyncio，当前代码也可能在任务之外运行。遇到无法识别的异步库也会抛出 `AsyncLibraryNotFoundError`。示例 05 的 `sync` 是日志过滤器自定义的标签，通用日志工具可以用 `unknown` 表示检测失败。
- **用 `set(None)` 清理临时标记。** 这样会遮蔽原有标记。按示例 02 的做法保存 `set()` 返回的令牌，并在 `finally` 中调用一次 `reset(token)`，才能恢复先前的值或未设置状态。
- **混淆空字符串、`None` 和未设置状态。** 空字符串会直接成为检测结果。显式设置 `None` 和未设置都会让 sniffio 继续检测，但示例 06 中的 `get("未设置")` 仅在未设置时使用备用值。
- **只凭显示效果比较库名。** 示例 07 中两个库名看起来相同，码点序列却不同。需要把规范等价的名称当作同一个键时，先统一为 NFC 形式。

## 内部实现

[包入口](sniffio/__init__.py) 从 [`_impl.py`](sniffio/_impl.py) 导出四个公开对象。核心函数 `current_async_library()` 每次调用都先读取框架留下的库名标记，必要时再查询运行状态。它不会缓存上一次的检测结果。

### 两种库名标记

| 数据结构 | 值的作用范围 | 如何恢复 |
| --- | --- | --- |
| `thread_local.name` | `_ThreadLocal` 继承 `threading.local`，用类属性 `name = None` 提供默认值。各线程独立赋值，同一线程中的任务共享该线程的值。 | 调度器在执行协程前保存旧值并写入库名，在 `finally` 中写回旧值。 |
| `current_async_library_cvar` | `ContextVar` 按执行上下文保存值，默认值为 `None`。asyncio 创建任务时默认复制当前上下文，因此同一线程上的不同任务可以各自修改标记。 | 保存 `set()` 返回的令牌，在 `finally` 中用 `reset(token)` 恢复先前的绑定。 |

### 检测顺序与异常处理

[`current_async_library()` 的判断逻辑](sniffio/_impl.py#L66-L95) 按以下顺序执行，命中后立即返回。

1. 先读 `thread_local.name`，值为 `None` 时才读 `current_async_library_cvar.get()`。两处都用 `is not None` 判断，因此空字符串也会原样返回。框架可以通过这些标记报告库名，例如返回 `"trio"` 无需专门探测 Trio。
2. 若两个标记都是 `None`，检查已加载模块字典 `sys.modules` 中是否有 `"asyncio"`。若有，优先使用 `asyncio.current_task`，缺少该属性时回退到旧接口 `asyncio.Task.current_task`。调用结果非 `None` 时返回 `"asyncio"`。若没有当前任务，或调用时因没有运行中的事件循环等原因抛出 `RuntimeError`，则继续检查。
3. 若 `"curio"` 在 `sys.modules` 中，调用 `curio.meta.curio_running()`。结果为真时返回 `"curio"`。
4. 所有检查都未命中时，抛出继承自 `RuntimeError` 的 `AsyncLibraryNotFoundError`。

这解释了[示例 05](examples_local/ex05_compose.py) 中日志标签的变化。整个脚本都已导入 asyncio，但只有协程内的两条日志能查到当前任务。调用 `asyncio.run()` 前后，日志过滤器捕获检测异常并填入 `sync`。

## 第 16 步：本地测试与示例运行汇总

使用 Python 3.12.3 在项目根目录离线运行，已核对测试和示例均导入本仓库的 `sniffio/__init__.py`。

| 检查范围 | 运行结果 |
| --- | --- |
| [本地单元测试](test_local.py) | 25 个测试方法全部通过。其中 1 个参数化方法覆盖 9 组标记组合，均通过，未重复计数。 |
| [仓库自带测试](sniffio/_tests/test_sniffio.py) | 3 项通过。按原有的 Python 3.12 兼容性条件跳过 `test_curio`。本机未安装 `pytest`，本次用 `unittest` 在内存中临时适配异常断言和跳过条件。 |
| [本地示例](examples_local/) | 逐个运行示例 01 至 07，7 个脚本退出码均为 0，标准错误输出均为空，标准输出与上文记录逐字节一致。 |

测试合计 28 项通过、1 项跳过、0 项失败。全部示例通过，无需修复。

## 总结与适用场景

当同一段代码可能由不同的异步框架调用，且后续操作取决于当前框架时，适合用 sniffio。在需要选择实现的位置直接调用 `sniffio.current_async_library()`。检测结果只反映当前执行上下文，切换任务后应重新判断。若应用始终使用 asyncio，通常可以直接调用 asyncio 的 API。

| 场景 | 使用建议 |
| --- | --- |
| 编写支持多个框架的库 | 根据库名选择对应实现，例如分别调用 `asyncio.sleep()` 或 `trio.sleep()`。若识别出的框架尚未支持，应明确报告库名。 |
| 为脚本和异步任务共用的函数选择执行方式 | 参考[入库汇总示例](examples_local/ex04_real.py)，说明何时直接返回结果、何时需要 `await`。仅在确认同步执行安全时才回退到同步分支。 |
| 为日志添加运行环境 | 参考[日志示例](examples_local/ex05_compose.py)，在生成每条日志时检测。若无法识别框架，可记录 `unknown` 并保留原始日志。 |
| 测试框架适配代码 | 参考[临时标记示例](examples_local/ex02_more.py)，在 `finally` 中恢复原值。改写标记只能验证按库名选择分支的逻辑，实际调度行为仍需在对应框架中验证。 |

调用方需要区分两种情况。收到陌生的库名，说明已有识别结果，可以据此提示缺少对应实现。捕获 `AsyncLibraryNotFoundError` 则表示没有识别结果，此时应根据操作是否安全决定继续执行还是报告错误。
