# AnyIO 学习笔记

## AnyIO 解决什么问题

AnyIO 让 Python 程序用同一套接口管理异步任务和网络 I/O。当前项目要求 Python 3.11 及以上，默认使用 `asyncio`，也可选用 Trio。只依赖 AnyIO 接口的代码可以在两个后端之间切换，已有异步项目也能逐步引入它。

- **谁负责等待和清理子任务？** 任务组把子任务的生命周期限定在一个 `async with` 块内。正常退出时等待所有子任务结束。若子任务抛出未处理的普通异常，任务组会取消其余任务，等它们清理完毕，再以异常组向外传播错误。
- **怎样避免一个阻塞调用拖住整个事件循环？** 把同步函数交给工作线程，当前任务等待结果时，其他任务仍可运行。AnyIO 的异步文件读写也采用这种方式。
- **不同数据源怎样共用收发逻辑？** 套接字、文件和子进程管道都可以用字节流接口处理。字节流的一次接收可能只读到一次发送的部分数据，也可能合并多次发送。对象流则保留每条消息的边界，适合任务间传递 Python 对象。

## 先认识三个入口

| 调用方式 | 何时使用 |
| --- | --- |
| `anyio.run(main, *args, backend="asyncio")` | 从同步代码运行协程函数，返回它的结果。传入函数 `main`，当前线程不能已有运行中的事件循环。切换后端可用 `backend="trio"`。 |
| `async with anyio.create_task_group() as tg:` | 在异步代码中管理一组任务。`tg.start_soon(worker, arg)` 接收协程函数和参数，`tg.create_task(worker(arg))` 接收协程对象。两者都返回可等待的 `TaskHandle`。 |
| `await anyio.to_thread.run_sync(func, *args)` | 在工作线程执行同步函数并取回结果。`to_thread` 是子模块。若指定 `abandon_on_cancel=True`，调用方取消后可停止等待，已开始的线程仍会继续执行。 |

若后续操作依赖子任务就绪，例如服务必须先完成监听，可用 `await tg.start(serve)`。子任务调用 `task_status.started(value)` 后，调用方默认收到 `value`。要取消整组任务，可调用 `tg.cancel()`。

## 公开 API 清单

清单按当前源码的[顶层导出](src/anyio/__init__.py)、[抽象接口导出](src/anyio/abc/__init__.py)和各子模块的 `__all__` 整理，列出模块级名称，类的方法只选取常用项。下表省略 `anyio.` 前缀。

### 运行、并发与协调

| 用途 | 顶层名称 |
| --- | --- |
| 运行及查询后端 | `run`、`get_all_backends`（内置后端）、`get_available_backends`（本机可用后端）、`get_cancelled_exc_class` |
| 事件循环时钟与暂停 | `current_time`、`sleep`、`sleep_until`、`sleep_forever` |
| 任务组、启动通知与结果 | `create_task_group`、`TASK_STATUS_IGNORED`、`TaskHandle`、`Future` |
| 收集并发结果 | `gather` 按输入顺序返回结果元组，`amap` 对各项并发调用协程函数并按输入顺序返回列表，`as_completed` 通过异步上下文管理器提供按完成顺序迭代的任务句柄流 |
| 取消与截止时间 | `CancelScope`、`current_effective_deadline`。用 `with` 进入取消作用域，`shield=True` 可暂时屏蔽外层取消 |
| 超时后抛出 `TimeoutError` | `fail_after`（相对秒数）、`fail_at`（事件循环时钟的绝对时刻） |
| 超时后退出代码块并继续 | `move_on_after`（相对秒数）、`move_on_at`（绝对时刻） |
| 同步与并发限制 | `Event`、`Lock`、`Condition`、`Semaphore`、`CapacityLimiter`、`ResourceGuard` |
| 同步原语的统计信息 | `EventStatistics`、`LockStatistics`、`ConditionStatistics`、`SemaphoreStatistics`、`CapacityLimiterStatistics` |
| 任务间通信 | `create_memory_object_stream` 返回发送端和接收端。默认缓冲容量为 0，发送方要等到有接收方接手消息 |
| 任务检查与测试 | `TaskInfo`、`get_current_task`、`get_running_tasks`、`wait_all_tasks_blocked` |

### 网络、文件与系统资源

| 用途 | 顶层名称 |
| --- | --- |
| TCP 与 Unix 域连接、监听 | `connect_tcp`、`connect_unix`、`create_tcp_listener`、`create_unix_listener` |
| 封装可重复使用的连接目标 | `TCPConnectable`、`UNIXConnectable`、`as_connectable` |
| UDP 与 Unix 域数据报 | `create_udp_socket`、`create_connected_udp_socket`、`create_unix_datagram_socket`、`create_connected_unix_datagram_socket` |
| 地址解析与 I/O 就绪通知 | `getaddrinfo`、`getnameinfo`、`wait_readable`、`wait_writable`、`notify_closing` |
| 文件与路径 | `open_file`、`wrap_file`、`AsyncFile`、`Path` |
| 临时文件与目录 | `TemporaryFile`、`NamedTemporaryFile`、`SpooledTemporaryFile`、`TemporaryDirectory`、`mkstemp`、`mkdtemp`、`gettempdir`、`gettempdirb` |
| 外部命令与信号 | `run_process` 等待命令结束并返回结果，`open_process` 返回可交互的进程对象，`open_signal_receiver` 接收系统信号 |
| 资源关闭与上下文管理 | `aclose_forcefully`、`ContextManagerMixin`、`AsyncContextManagerMixin` |
| 带类型的附加属性 | `typed_attribute`、`TypedAttributeSet`、`TypedAttributeProvider` |

### 公开子模块

| 模块 | 导出名称与用途 |
| --- | --- |
| `anyio.to_thread` | `run_sync`、`current_default_thread_limiter`，执行同步函数并限制工作线程并发量 |
| `anyio.from_thread` | `run`、`run_sync` 从工作线程回到事件循环执行异步或同步函数。`check_cancelled` 检查取消请求。外部线程可通过 `BlockingPortal`、`BlockingPortalProvider`、`start_blocking_portal` 调用事件循环中的代码 |
| `anyio.to_process` | `run_sync` 在工作进程中执行 Python 函数，`current_default_process_limiter` 获取默认限制器，`process_worker` 是工作进程入口 |
| `anyio.to_interpreter` | `run_sync`、`current_default_interpreter_limiter`，在子解释器中执行函数。需要 Python 3.13 及以上，3.13 的实现依赖私有接口 |
| `anyio.lowlevel` | 调度与取消检查点 `checkpoint`、`checkpoint_if_cancelled`、`cancel_shielded_checkpoint`，事件循环令牌 `current_token`、`EventLoopToken`，事件循环范围的变量 `RunVar`、`RunvarToken` |
| `anyio.functools` | 缓存与归约工具 `cache`、`lru_cache`、`reduce`，相关类型 `AsyncLRUCacheWrapper`、`AsyncCacheInfo`、`AsyncCacheParameters` |
| `anyio.itertools` | 异步迭代工具 `Chain`、`accumulate`、`batched`、`combinations`、`combinations_with_replacement`、`compress`、`count`、`cycle`、`dropwhile`、`filterfalse`、`groupby`、`islice`、`pairwise`、`permutations`、`product`、`repeat`、`starmap`、`takewhile`、`tee`、`zip_longest`。模块还定义了可直接调用的 `chain` 实例 |

### 流的具体实现与包装器

| 模块 | 导出名称 |
| --- | --- |
| `anyio.streams.memory` | `MemoryObjectSendStream`、`MemoryObjectReceiveStream`、`MemoryObjectStreamStatistics` |
| `anyio.streams.buffered` | `BufferedByteReceiveStream`、`BufferedByteStream`、`BufferedConnectable`，支持按长度或分隔符读取 |
| `anyio.streams.file` | `FileReadStream`、`FileWriteStream`、`FileStreamAttribute` |
| `anyio.streams.text` | `TextReceiveStream`、`TextSendStream`、`TextStream`、`TextConnectable`，负责字节与字符串之间的转换 |
| `anyio.streams.tls` | `TLSStream`、`TLSListener`、`TLSConnectable`、`TLSAttribute` |
| `anyio.streams.stapled` | `StapledByteStream`、`StapledObjectStream` 将收发端组合为双向流，`MultiListener` 合并多个监听器 |

### 抽象接口与类型别名（`anyio.abc`）

| 类别 | 导出名称 |
| --- | --- |
| 后端、资源与任务 | `AsyncBackend`、`AsyncResource`、`TaskGroup`、`TaskStatus`、`Process`、`TestRunner` |
| 字节流 | `ByteReceiveStream`、`ByteSendStream`、`ByteStream`、`ByteStreamConnectable` |
| 对象流 | `ObjectReceiveStream`、`ObjectSendStream`、`ObjectStream`、`ObjectStreamConnectable` |
| 无可靠交付保证的对象流 | `UnreliableObjectReceiveStream`、`UnreliableObjectSendStream`、`UnreliableObjectStream` |
| 接受字节流或传输字节的对象流 | `AnyByteReceiveStream`、`AnyByteSendStream`、`AnyByteStream`、`AnyByteStreamConnectable`、`AnyUnreliableByteReceiveStream`、`AnyUnreliableByteSendStream`、`AnyUnreliableByteStream` |
| 监听器与套接字 | `Listener`、`SocketListener`、`SocketStream`、`UNIXSocketStream`、`UDPSocket`、`ConnectedUDPSocket`、`UNIXDatagramSocket`、`ConnectedUNIXDatagramSocket` |
| 套接字属性、地址与数据报 | `SocketAttribute`、`IPAddressType`、`IPSockAddrType`、`UDPPacketType`、`UNIXDatagramPacketType` |

### 顶层异常（`anyio`）

| 场景 | 异常 |
| --- | --- |
| 事件循环与工作单元 | `NoEventLoopError`、`RunFinishedError`、`BrokenWorkerProcess`、`BrokenWorkerInterpreter` |
| 任务句柄与 Future | `TaskCancelled`、`TaskFailed`、`TaskNotFinished`、`FutureCancelled`、`FutureFailed`、`FutureNotFinished`、`FutureAlreadyFinished` |
| 连接、流与缓冲读取 | `ConnectionFailed`、`EndOfStream`、`IncompleteRead`、`DelimiterNotFound` |
| 资源状态与属性 | `BrokenResourceError`、`BusyResourceError`、`ClosedResourceError`、`WouldBlock`、`TypedAttributeLookupError` |

### pytest 插件与兼容名称

- [pytest 插件](src/anyio/pytest_plugin.py)支持异步测试和异步 fixture。使用 `@pytest.mark.anyio` 标记测试，或设置 `anyio_mode = "auto"`。默认的 `anyio_backend` 会遍历可用后端，`anyio_backend_name` 和 `anyio_backend_options` 分别提供名称和选项。端口相关 fixture 有 `free_tcp_port`、`free_udp_port`、`free_tcp_port_factory`、`free_udp_port_factory`，后两者返回 `FreePortFactory`。
- 旧接口 `wait_socket_readable`、`wait_socket_writable` 已弃用，改用 `wait_readable`、`wait_writable`。旧拼写 `BrokenWorkerIntepreter` 对应 `BrokenWorkerInterpreter`。`anyio.abc` 中的 `CapacityLimiter`、`Condition`、`Event`、`Lock`、`Semaphore`、`CancelScope` 已迁至顶层，`BlockingPortal` 已迁至 `anyio.from_thread`。

## 从入口追到实现

[README](README.rst) 概述了设计目标。[事件循环入口](src/anyio/_core/_eventloop.py)负责选择后端。[任务组工厂](src/anyio/_core/_tasks.py)和[线程入口](src/anyio/to_thread.py)都把具体操作交给当前后端。[asyncio 后端](src/anyio/_backends/_asyncio.py)管理任务集合和取消作用域，[Trio 后端](src/anyio/_backends/_trio.py)则使用 Trio 原生的 nursery 管理子任务。两者遵循同一份[任务组接口](src/anyio/abc/_tasks.py)。

## 示例运行说明

以下示例都从项目根目录运行。每个脚本先把本仓库的 `src/` 放到模块搜索路径首位，以便导入当前源码。命令中的 `-B` 禁止写入字节码缓存。

记录输出时使用 Python 3.12.3 和默认的 `asyncio` 后端。各条命令都假定当前环境已满足 [项目依赖](pyproject.toml#L28)。本机自带的 `typing_extensions` 4.10.0 缺少 `sentinel`，运行这七个示例时都通过 `PYTHONPATH` 临时加载了本机缓存的 4.16.0 wheel。

## 第 02 步 · ex01 基本用法

[ex01_basic.py](examples_local/ex01_basic.py) 用 `anyio.run(main)` 启动异步函数。`await anyio.sleep(0)` 把控制权交回事件循环，协程恢复后打印第二行。

运行 `python3 -B examples_local/ex01_basic.py`，实际输出如下。

```text
你好，AnyIO！
协程恢复执行。
```

## 第 03 步 · ex02 用任务组启动带参数的协程

[ex02_more.py](examples_local/ex02_more.py) 用 `async with anyio.create_task_group() as tg` 管理两个计算平方的任务。

- 在 `tg.start_soon(square, 3, name="3 的平方")` 中，`3` 传给协程函数 `square`，`name` 指定任务名。`start_soon()` 直接返回 `TaskHandle`，调用时无需 `await`。
- 两个任务都用 `await anyio.sleep(0)` 让出执行权。任务组正常退出后，两个结果都已就绪。按 `(first, second)` 的顺序读取 `handle.name` 和 `handle.return_value`，输出顺序由这次遍历决定，与任务完成顺序无关。

运行 `python3 -B examples_local/ex02_more.py`，实际输出如下。

```text
3 的平方 = 9
4 的平方 = 16
```

## 第 04 步 · ex03 休眠时长的边界值

[ex03_edge.py](examples_local/ex03_edge.py) 依次把 `0`、`-1` 和 `math.nan` 传给 `anyio.sleep()`，每次单独捕获 `ValueError`，让后续输入也能得到验证。

`0` 是合法的最小时长，协程让出执行权后正常恢复。[时长检查](src/anyio/_core/_eventloop.py)使用 `if not delay >= 0`。负数和 NaN 都不满足 `delay >= 0`，因此都会触发异常。这里若只检查 `delay < 0`，就会漏掉 NaN。

运行 `python3 -B examples_local/ex03_edge.py`，实际输出如下。

```text
sleep(0) -> 正常返回
sleep(-1) -> ValueError: delay must be a non-negative number
sleep(nan) -> ValueError: delay must be a non-negative number
```

## 第 05 步 · ex04 咖啡店收银汇总

[ex04_real.py](examples_local/ex04_real.py) 模拟咖啡店打烊时核对当天收入。示例内置四笔已付款订单，用 `Decimal` 按元计算堂食、外带的实收金额和全天合计。

`create_task_group()` 并发运行两个任务。`send_orders` 逐笔发送订单，`print_report` 用 `async for` 接收并按渠道累加。`create_memory_object_stream[Order](max_buffer_size=2)` 最多缓存两笔订单。缓冲区满时，发送任务会等待接收方腾出空间。

最后一笔发出后，`async with sender` 自动关闭发送端。接收方读完剩余订单，循环自然结束，此时才打印报表。

运行 `python3 -B examples_local/ex04_real.py`，实际输出如下。

```text
堂食实收 42.50 元
外带实收 27.80 元
共 4 笔订单，合计 70.30 元
```

## 第 09 步 · ex05 用 AnyIO 和标准库分批生成补货清单

[ex05_compose.py](examples_local/ex05_compose.py) 用 `io.StringIO` 把模拟库存表作为内存文件交给 `csv.DictReader`。生成器逐行计算目标库存与现有库存的差额，只保留需要补货的商品。牛奶库存刚好达标，吸管库存超过目标，两者都不会出现在清单中。

`anyio.itertools.batched(restock_items(), 2)` 接受同步生成器，供 `async for` 每次取出最多两项。默认的 `strict=False` 会保留最后不足两项的一批。`json.dumps(..., ensure_ascii=False)` 将每一批输出为一行 JSON，保留中文商品名。

运行 `python3 -B examples_local/ex05_compose.py`，实际输出如下。

```jsonl
[{"商品": "咖啡豆", "补货量": 3}, {"商品": "纸杯", "补货量": 65}]
[{"商品": "滤纸", "补货量": 12}]
```

## 第 10 步 · ex06 用 `return_handle=True` 分别读取启动值和最终结果

[ex06_options.py](examples_local/ex06_options.py) 模拟库存盘点。三个箱子分别装有 12、8、15 件商品。主任务先查看箱数，再通知子任务汇总件数。

- 子任务调用 `task_status.started(len(items_per_box))`，将箱数 `3` 作为启动值。
- 示例指定了 `name="库存盘点", return_handle=True`，因此 `await tg.start(...)` 在子任务就绪时返回 `TaskHandle`。主任务通过 `handle.name` 和 `handle.start_value` 读取任务名和箱数。若省略 `return_handle=True`，`start()` 默认直接返回箱数 `3`。
- 子任务在 `await confirmed.wait()` 处等待。主任务调用 `confirmed.set()` 后，子任务继续计算，主任务通过 `await handle` 得到最终结果 `35`。

运行 `python3 -B examples_local/ex06_options.py`，实际输出如下。

```text
库存盘点已就绪，共 3 箱
盘点完成，共 35 件
```

## 内部实现

以下按当前仓库的源码追踪调用过程。带下划线的名称用于定位实现，应用代码仍使用公开 API。

### 从 `run()` 到事件循环

[`anyio.run()`](src/anyio/_core/_eventloop.py#L32) 先检查当前线程是否已有事件循环，避免嵌套运行。随后 [`get_async_backend()`](src/anyio/_core/_eventloop.py#L189) 用后端名查找 `loaded_backends` 字典。首次使用时，它动态导入对应模块，等导入成功后才缓存模块的 `backend_class`。后续调用复用这个类，每次运行仍由后端管理各自的事件循环。

| 操作 | asyncio 后端 | Trio 后端 |
| --- | --- | --- |
| 运行入口协程 | [用 `Runner` 运行包装协程](src/anyio/_backends/_asyncio.py#L2490)，进入时登记主任务，退出时清除记录 | [调用 `trio.run()`](src/anyio/_backends/_trio.py#L1078) |
| 管理一组子任务 | [用集合跟踪任务，完成回调负责移除](src/anyio/_backends/_asyncio.py#L618) | [用 `trio.open_nursery()` 管理任务](src/anyio/_backends/_trio.py#L215)，包装 nursery 的取消作用域 |

### 任务组怎样区分启动和完成

[`start_soon()`](src/anyio/abc/_tasks.py#L135) 调用传入的函数得到协程对象，再交给 `create_task()`。在 asyncio 后端，[`_spawn()`](src/anyio/_backends/_asyncio.py#L697) 创建句柄，调度 `handle._run_coro()`，把底层任务加入 `TaskGroup._tasks` 集合。完成回调移除任务，集合清空时唤醒正在退出任务组的父任务。若已启动的子任务抛出未处理的普通异常，任务组把异常存入 `_exceptions` 列表，取消其余任务，等待清理完成后再抛出异常组。

[`ex06_options.py`](examples_local/ex06_options.py) 用的是 `await tg.start(..., return_handle=True)`。这里有两次独立的通知。

1. **已就绪，共 3 箱。** asyncio 后端的 [`start()`](src/anyio/_backends/_asyncio.py#L822) 创建一个 `asyncio.Future` 等待启动值。子任务调用 [`task_status.started(len(items_per_box))`](src/anyio/_backends/_asyncio.py#L598) 时，将箱数写入这个 Future，并将子任务的取消作用域挂到目标任务组下。父任务拿到的句柄已有 `start_value`，此时子任务仍在等待确认。
2. **已完成，共 35 件。** 父任务设置 `confirmed` 事件，子任务继续计算。[`TaskHandle._run_coro()`](src/anyio/_core/_tasks.py#L320) 保存返回值或异常，在 `finally` 中设置 `_finished_event`。[`await handle`](src/anyio/_core/_tasks.py#L455) 等待这个事件，再读取 `return_value`。

结果的顺序也取决于用哪种结构收集句柄。[`gather()`](src/anyio/_core/_concurrency_utils.py#L80) 按输入顺序把句柄存入列表，任务组退出后依次取值。[`as_completed()`](src/anyio/_core/_concurrency_utils.py#L97) 让每个任务在结束时把句柄写入同一条内存对象流，调用方可以先处理先完成的任务。

### 取消怎样传播，超时何时生效

asyncio 后端用 [`WeakKeyDictionary`](src/anyio/_backends/_asyncio.py#L561) 将底层任务映射到 `TaskState`，记录父任务 ID 和当前取消作用域。作用域通过 `_parent_scope` 和 `_child_scopes` 形成树，每个作用域另有一个集合保存直接归属的任务。

- **向下传递取消。** [`_deliver_cancellation()`](src/anyio/_backends/_asyncio.py#L412) 遍历任务，递归处理未屏蔽外层取消、也未自行发起取消的子作用域。如果仍有任务需要处理，就用 `call_soon()` 安排下一轮。这解释了为什么在已取消的作用域内，捕获取消异常后继续等待，仍可能再次收到取消。
- **向上查找截止时间。** [`current_effective_deadline()`](src/anyio/_backends/_asyncio.py#L2576) 从当前作用域向外取最早的截止时间，遇到 `shield=True` 就停止向外查找。没有时限时返回正无穷，发现生效的取消请求时返回负无穷。
- **把超时转成异常。** [`fail_after()`](src/anyio/_core/_tasks.py#L156) 用事件循环时钟加上相对秒数得到截止时间。`None` 对应正无穷。到期会请求取消，任务在可中断的等待点响应。退出时，[`fail_at()`](src/anyio/_core/_tasks.py#L144) 确认该作用域捕获了自身的取消且已经到期，才抛出 `TimeoutError`。这也是 [零超时测试](test_local.py) 在作用域内调用 `checkpoint()` 的原因。

### 内存对象流怎样排队和结束

[`create_memory_object_stream()`](src/anyio/_core/_streams.py#L36) 让发送端和接收端共享一个 [`_MemoryObjectStreamState`](src/anyio/streams/memory.py#L56)。其中 `buffer` 是双端队列 `deque`，从右侧追加，从左侧取出。`waiting_senders` 和 `waiting_receivers` 是以 `Event` 为键的有序字典，既能取出最早的等待者，也能在任务取消时按键删除对应记录。

以 [订单汇总示例](examples_local/ex04_real.py) 的容量 2 为例，假设发送方先连续提交三笔订单，记为 A、B、C。

| 操作 | 操作后的缓冲区 | 等待与唤醒 |
| --- | --- | --- |
| 依次发送 A、B | `[A, B]` | 两笔都能入队 |
| 发送 C | `[A, B]` | 缓冲区已满，`send()` 把 C 和对应事件登记到等待表并挂起 |
| 接收一笔 | `[B, C]` | `receive_nowait()` 把 C 追加到队尾，唤醒发送方，再从队首取出 A |

如果接收方先等待，[`send_nowait()`](src/anyio/streams/memory.py#L241) 会跳过已有取消请求的接收方，把消息直接交给最早可用的接收方。这使容量为 0 的流也能传递消息。

流通过计数器追踪仍打开的收发端，包括 `clone()` 创建的副本。最后一个发送端关闭且缓存读空后，[`receive_nowait()`](src/anyio/streams/memory.py#L103) 抛出 `EndOfStream`，[`__anext__()`](src/anyio/abc/_streams.py#L35) 将其转为 `StopAsyncIteration`。因此 `async for` 会自然结束，`None` 仍可作为普通消息传递。

### 工作线程怎样把结果交回事件循环

在 asyncio 后端，[`to_thread.run_sync()` 的底层实现](src/anyio/_backends/_asyncio.py#L2625) 先向 `CapacityLimiter` 申请一个名额，再复制当前上下文并提交任务。[`WorkerThreadPool`](src/anyio/_backends/_asyncio.py#L879) 用锁保护工作线程集合和空闲线程字典。它优先复用最近空闲的线程，若没有空闲线程才创建新线程。每个线程通过自己的 `Queue` 接收任务。

同步函数执行完毕后，[工作线程](src/anyio/_backends/_asyncio.py#L960) 先把自己登记为空闲，再用 `loop.call_soon_threadsafe()` 安排事件循环写入 Future 的结果或异常。Future 完成时，回调归还并发名额。即使设置 `abandon_on_cancel=True` 让调用方提前停止等待，仍在执行的工作也会占用名额，直到它完成。

### 同步迭代器怎样分批供异步代码使用

[补货示例](examples_local/ex05_compose.py) 传入的是同步生成器。[`_iterate()`](src/anyio/itertools.py#L69) 将它包装成异步迭代器，每次取值前检查取消，取值后让出执行权。`next()` 仍在事件循环线程执行，因此这里适合读取内存中的 CSV。

[`batched()`](src/anyio/itertools.py#L175) 逐项填充临时列表，收满 `n` 项就生成一个元组。输入耗尽时，空列表直接结束，非空列表默认形成最后一批，开启 `strict=True` 则抛出 `ValueError`。分批过程只需保存当前批次，额外空间为 `O(n)`。示例中三种商品分成两批，最后一批只含滤纸。

## 第 13 步 · ex07 跨数据块解码中文和 emoji

[ex07_unicode.py](examples_local/ex07_unicode.py) 将 `你好，AnyIO！🌏` 编码为 UTF-8，拆成三块。脚本用 `len(chunks)` 把内存对象流的容量设为 3，在同一任务中先写完三块并关闭发送端，再通过 [`TextReceiveStream`](src/anyio/streams/text.py#L35) 逐步解码。

第一块只有“你”的前两个字节，解码器会保留它们，等第二块补齐第三个字节后才输出文字。第二块末尾还有 🌏 的前两个字节，第三块补齐余下两个字节后才输出 🌏。因此三块字节产生了两个文本片段。脚本用断言验证拼接后的文本与原文完全相同。

运行 `python3 -B examples_local/ex07_unicode.py`，实际输出如下。

```text
各块字节数 [2, 17, 2]
解码片段 ['你好，AnyIO！', '🌏']
还原文本 你好，AnyIO！🌏
```

## 常见坑

| 示例 | 容易遇到的问题 | 怎么处理 |
| --- | --- | --- |
| ex01 | 在已有事件循环的线程中调用 `anyio.run(main)` 会抛出 `RuntimeError`。 | 同步入口传函数 `main`。在异步函数中直接写 `await main()`。 |
| ex02 | 任务仍处于 `PENDING` 时读取 `handle.return_value` 会抛出 `TaskNotFinished`。 | 像示例一样等任务组正常退出后取值，或在组内用 `await handle` 等待结果。 |
| ex03 | 用 `delay < 0` 检查输入会漏掉 NaN，随后 `sleep()` 会抛出 `ValueError`。 | 用 `delay >= 0` 判断时长是否合法。零秒允许任务让出执行权，不能保证其他任务已经完成。 |
| ex04 | 订单已发完，接收端的 `async for` 却一直在等。 | 用 `async with sender` 管理发送端。如果用过 `clone()`，还要关闭所有发送端副本。 |
| ex05 | 把两行补货清单一起交给 `json.loads()` 会报错。 | 每行都是独立的 JSON 数组，逐行解析。最后一批可以只有一项。 |
| ex06 | 在 `confirmed.set()` 前执行 `await handle`，父子任务会互相等待。 | 先读取 `handle.start_value`，再发出确认，最后等待总件数。 |
| ex07 | 把缓冲容量改为 2 后，第三次发送会一直等待，程序无法进入接收循环。 | 先发完再读时，容量要能容纳全部数据块。块数未知时，可像 ex04 一样用两个任务并发收发。 |
| ex07 | 对每块单独调用 `decode("utf-8")`，遇到跨块字符会抛出 `UnicodeDecodeError`。 | 让同一个 `TextReceiveStream` 持续解码。若流结束时字符仍不完整，默认严格模式也会报错。 |

## 第 16 步 · 本地测试与示例运行汇总

在项目根目录离线运行，使用 Python 3.12.3、`asyncio` 后端和本仓库的 `src/anyio/`。通过 `PYTHONPATH` 临时加载本机缓存的 `typing_extensions` 4.16.0。

| 范围 | 运行结果 |
| --- | --- |
| [test_local.py](test_local.py) | 执行 `python3 -B -m unittest -v test_local.py`，19 个测试全部通过，0 失败、0 错误、0 跳过。 |
| [examples_local](examples_local/) 下的 ex01 至 ex07 | 逐个独立运行，7 个脚本均以退出码 0 结束，标准输出与各节记录逐字一致。 |

ex03 中的两条 `ValueError` 由示例捕获并打印，符合负数和 NaN 的预期行为。本次没有需要修复的失败。

## 第 17 步 · 总结与适用场景

AnyIO 适合需要协调多项异步 I/O 的程序，也适合希望同时支持 asyncio 和 Trio 的库。设计时先明确谁负责等待子任务结束、任务之间如何传递数据，以及超时时哪些工作应该一起取消。

以[咖啡店订单汇总](examples_local/ex04_real.py)为例，任务组等待收银和报表两个任务结束。对象流最多缓存两笔订单，发送端关闭后，报表任务读完剩余订单就能结算。若要给整次汇总设置时限，可在任务组外层使用 `with anyio.fail_after(...)`，让时限覆盖收发和等待子任务结束的过程。

### 按场景选择 API

| 需求 | 建议做法 |
| --- | --- |
| 多项独立的 I/O 都要完成 | 如 [ex02](examples_local/ex02_more.py) 用 `create_task_group()` 管理子任务。只需按输入顺序收集结果时，可用 `gather()`。 |
| 下一步依赖服务已就绪 | 如 [ex06](examples_local/ex06_options.py) 用 `await tg.start(...)` 等待就绪通知。还需要最终结果时加上 `return_handle=True`。 |
| 生产速度可能超过消费速度 | 用有界内存对象流让发送方在缓冲区满时等待。若要限制同时执行的操作数量，可用 `CapacityLimiter`。 |
| 处理批量记录或分块文本 | [ex05](examples_local/ex05_compose.py) 用 `batched()` 按记录数量分批。[ex07](examples_local/ex07_unicode.py) 用 `TextReceiveStream` 处理跨块的 UTF-8 字符。 |
| 异步流程需要调用阻塞式同步 I/O | 用 `await anyio.to_thread.run_sync(func, *args)` 把调用交给工作线程。调用方取消等待后，已经开始的同步操作仍可能产生副作用。 |

**适用边界。** 如果工作只是对少量内存数据做顺序计算，普通循环通常更简单。任务组的优势在于让多个任务在等待 I/O 时交替推进，并统一处理失败和取消。像 ex02 中的平方计算只用于演示任务管理，增加协程数量不会让这类计算自动获得多核加速。
