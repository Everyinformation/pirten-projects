# Trio 源码与 README 学习笔记

本笔记根据仓库中的 `README.rst`、`src/trio/` 公开模块和文档中的 API 入口整理。内部以下划线开头的实现细节没有列入日常 API 清单。

## Trio 解决什么问题

Trio 是面向 Python `async/await` 的并发与 I/O 库。它让一个线程中的许多任务在 I/O 等待处交替执行，从而可以同时处理大量网络连接、文件操作或子进程，而不必为每个等待操作创建线程。README 举的典型场景包括并行抓取网页、同时服务多个下载和 WebSocket 连接，以及监控多个子进程。

它的核心目标是让并发程序更容易写对。主要设计包括以下内容。

- 结构化并发。通过 nursery 管理子任务的生命周期，父任务离开 nursery 时会等待其子任务结束，子任务异常会传播给父任务，避免后台任务和异常无主地遗留。
- 可组合的取消。`CancelScope`、超时函数和 `Cancelled` 异常把取消传播到嵌套的工作范围，资源清理可以使用普通的 Python 上下文管理器模式。
- 明确的检查点。Trio 提供的异步阻塞操作会检查取消并给调度器换 task 的机会，`await trio.sleep(0)` 可显式插入检查点。
- 面向接口的 I/O。抽象 stream、listener、channel 和 resource 接口使 TCP、TLS、文件、子进程管道以及测试用内存传输可以使用相同的协议代码。
- 正确的资源和异常处理。库尽量让异常传播，不静默丢弃子任务异常，并通过关闭、背压、忙资源和已关闭资源异常提示错误状态。
- 可测试性和可观测性。运行时统计、instrument、虚拟时钟、内存 stream 和检查点断言支持确定性测试和调试。

底层调度器位于 `trio._core`。它负责任务、取消、时间、调度、线程入口和平台 I/O 后端。公开的高层模块在其上提供同步原语、超时、socket、文件、TLS、子进程和测试工具。Linux、macOS、FreeBSD 与 Windows 的 I/O 后端在源码中分别使用 epoll、kqueue 或 Windows IOCP 相关实现。

## 常见使用模型

程序从同步入口调用 `trio.run`，把一个异步函数交给 Trio 运行。

```python
import trio

async def main():
    async with trio.open_nursery() as nursery:
        nursery.start_soon(worker, "one")
        nursery.start_soon(worker, "two")

async def worker(name):
    await trio.sleep(0)

trio.run(main)
```

`open_nursery()` 返回异步上下文管理器。`Nursery.start_soon()` 启动并发子任务，`Nursery.start()` 适合需要等待子任务完成初始化的服务。退出 nursery 时会等待所有子任务，异常和取消按结构化并发规则处理。

`trio.sleep()` 是最常见的时间等待和检查点。超时可以写成 `move_on_after()` 或 `move_on_at()`，超时时吞掉当前取消并继续执行，也可以写成 `fail_after()` 或 `fail_at()`，超时时抛出 `TooSlowError`。Trio 的异步 I/O 操作通常是检查点，普通同步函数本身不产生检查点。

## 顶层 `trio` API

下面是 `src/trio/__init__.py` 明确重新导出的名称。平台相关名称和 `trio.socket` 的动态常量另行说明。

### 运行、任务、取消和异常

- 运行入口和结构化并发 `run`、`open_nursery`、`Nursery`、`TaskStatus`、`TASK_STATUS_IGNORED`
- 取消对象 `CancelScope`
- 运行状态 `current_time`、`current_effective_deadline`
- 异常 `Cancelled`、`RunFinishedError`、`TrioInternalError`、`WouldBlock`、`BusyResourceError`、`ClosedResourceError`、`BrokenResourceError`、`EndOfChannel`
- 兼容性警告 `TrioDeprecationWarning`

### 时间与超时

- `sleep`、`sleep_until`、`sleep_forever`
- `move_on_after`、`move_on_at`
- `fail_after`、`fail_at`
- `TooSlowError`

### 同步原语

- `Event`、`EventStatistics`
- `Lock`、`LockStatistics`
- `StrictFIFOLock`
- `Condition`、`ConditionStatistics`
- `Semaphore`
- `CapacityLimiter`、`CapacityLimiterStatistics`

这些对象提供异步获取和释放、等待通知或限制并发数量的能力，支持异步上下文管理器的对象可以使用 `async with`。

### 内存 channel

- `open_memory_channel`
- `MemorySendChannel`、`MemoryReceiveChannel`
- `MemoryChannelStatistics`
- `as_safe_channel`

`open_memory_channel(max_buffer_size)` 返回发送端和接收端。有限缓冲区用于传递背压，发送端和接收端可以 clone 或关闭。

### 通用 stream 和网络服务

- stream 工具 `StapledStream`、`aclose_forcefully`
- TCP 客户端和监听 `open_tcp_stream`、`open_tcp_listeners`
- TCP 服务 `serve_tcp`、`serve_listeners`
- Unix stream `open_unix_socket`
- socket stream `SocketStream`、`SocketListener`

### TLS 和 DTLS

- TLS stream `SSLStream`、`SSLListener`、`NeedHandshakeError`
- TLS TCP 工具 `open_ssl_over_tcp_stream`、`open_ssl_over_tcp_listeners`、`serve_ssl_over_tcp`
- DTLS `DTLSEndpoint`、`DTLSChannel`、`DTLSChannelStatistics`

### 文件、路径、信号和子进程

- 异步文件 `open_file`、`wrap_file`
- 异步路径 `Path`、`PosixPath`、`WindowsPath`
- 信号 `open_signal_receiver`
- 子进程 `Process`、`run_process`

### 常用对象方法

顶层名称之外，以下方法构成日常调用这些对象时最重要的接口。

- `Nursery.start_soon()` 启动子任务，`Nursery.start()` 启动并等待带 `task_status` 的初始化
- `CancelScope.cancel()` 发起取消，`CancelScope.cancel_called` 观察当前范围是否触发过取消，`CancelScope.deadline` 和 `CancelScope.shield` 控制范围属性
- `Event.set()`、`Event.wait()`、`Event.is_set()`
- `Lock.acquire()`、`Lock.release()`、`Lock.locked()`，以及 `Condition.wait()`、`Condition.notify()`、`Condition.notify_all()`
- `Semaphore.acquire()`、`Semaphore.release()` 和 `CapacityLimiter.acquire()`、`CapacityLimiter.release()`
- `MemorySendChannel.send()`、`send_nowait()`、`clone()`、`aclose()`，以及 `MemoryReceiveChannel.receive()`、`receive_nowait()`、`clone()`、`aclose()`
- `SendStream.send_all()`、`wait_send_all_might_not_block()`，`ReceiveStream.receive_some()`，`HalfCloseableStream.send_eof()`，`AsyncResource.aclose()`
- `Listener.accept()`
- `Process.wait()`、`poll()`、`send_signal()`、`terminate()`、`kill()`

### 默认导入的子模块和版本

`import trio` 默认准备 `trio.abc`、`trio.from_thread`、`trio.lowlevel`、`trio.socket` 和 `trio.to_thread`。`trio.testing` 需要显式 `import trio.testing`。`__version__` 提供版本字符串。

## `trio.abc` 抽象接口

`trio.abc` 定义可由不同传输实现的稳定协议。

- 运行环境接口 `Clock`、`Instrument`
- 解析和 socket 工厂 `HostnameResolver`、`SocketFactory`
- 资源和 stream `AsyncResource`、`SendStream`、`ReceiveStream`、`Stream`、`HalfCloseableStream`、`Listener`
- channel `SendChannel`、`ReceiveChannel`、`Channel`

`SendStream` 主要提供 `send_all` 和等待发送不会阻塞的方法。`ReceiveStream` 提供 `receive_some` 和异步迭代。`AsyncResource` 统一 `aclose` 以及异步上下文管理器行为。

## `trio.from_thread`

用于从 Trio 之外的线程回到 Trio 上下文。

- `check_cancelled` 检查调用该线程的 Trio 任务是否已取消
- `run` 从线程中调用 Trio 异步函数并等待结果
- `run_sync` 从线程中调用 Trio 线程中的同步函数

## `trio.to_thread`

用于把阻塞的同步工作移出 Trio 线程。

- `run_sync` 在线程池中运行同步函数，并把结果或异常带回 Trio task
- `current_default_thread_limiter` 获取默认的线程并发限制器

## `trio.socket`

这是带 Trio 异步方法的 socket 命名空间。它重新导出当前 Python 平台可用的大多数标准库 socket 大写常量和地址族、协议常量，具体常量集合随平台和 Python 版本变化。

- Trio socket 对象和构造 `SocketType`、`socket`、`socketpair`
- 标准 socket 转换 `from_stdlib_socket`、`fromfd`，在支持的平台上还有 `fromshare`
- 异步名称解析 `getaddrinfo`、`getnameinfo`、`getprotobyname`
- 主机名和 socket 工厂注入 `set_custom_hostname_resolver`、`set_custom_socket_factory`
- 兼容标准库的地址函数 `gaierror`、`herror`、`gethostname`、`htonl`、`htons`、`inet_aton`、`inet_ntoa`、`inet_ntop`、`inet_pton`、`ntohs`，以及平台可用的接口索引和主机名函数

## `trio.lowlevel`

该模块是扩展 Trio 或实现底层传输时使用的公开 API，日常应用优先使用顶层高层 API。

### 任务、运行状态和上下文

`Task`、`TrioToken`、`RunStatistics`、`RunVar`、`RunVarToken`、`current_task`、`current_root_task`、`current_trio_token`、`current_statistics`、`current_clock`、`in_trio_run`、`in_trio_task`。

### 调度、检查点和协程陷阱

`checkpoint`、`checkpoint_if_cancelled`、`cancel_shielded_checkpoint`、`reschedule`、`wait_task_rescheduled`、`Abort`、`RaiseCancelT`、`temporarily_detach_coroutine_object`、`permanently_detach_coroutine_object`、`reattach_detached_coroutine_object`。

### 系统任务、instrument 和线程入口

`spawn_system_task`、`start_guest_run`、`start_thread_soon`、`add_instrument`、`remove_instrument`。

### I/O 和资源等待

`wait_readable`、`wait_writable`、`notify_closing`、`open_process`、`encode_hostname`。

### 运行时工具和平台对象

`ParkingLot`、`ParkingLotStatistics`、`add_parking_lot_breaker`、`remove_parking_lot_breaker`、`UnboundedQueue`、`UnboundedQueueStatistics`、`currently_ki_protected`、`enable_ki_protection`、`disable_ki_protection`。

Unix 平台还提供 `FdStream`。支持 kqueue 的系统提供 `current_kqueue`、`wait_kevent`、`monitor_kevent`。Windows 提供 `current_iocp`、`register_with_iocp`、`wait_overlapped`、`write_overlapped`、`readinto_overlapped`、`monitor_completion_key`，以及 Windows 的 `WaitForSingleObject`。

## `trio.testing`

`trio.testing` 不会随 `import trio` 自动导入，适合测试代码显式导入。

- 测试入口和调度等待 `trio_test`、`wait_all_tasks_blocked`、`wait_all_threads_completed`、`active_thread_count`
- 虚拟时间 `MockClock`
- 内存 stream `MemorySendStream`、`MemoryReceiveStream`、`memory_stream_pump`、`memory_stream_one_way_pair`、`memory_stream_pair`
- 无缓冲 lockstep stream `lockstep_stream_one_way_pair`、`lockstep_stream_pair`
- stream 检查 `check_one_way_stream`、`check_two_way_stream`、`check_half_closeable_stream`
- 测试网络连接 `open_stream_to_socket_listener`
- 顺序控制 `Sequencer`
- 检查点断言 `assert_checkpoints`、`assert_no_checkpoints`
- ExceptionGroup 匹配 `RaisesGroup`、`Matcher`。这两个名称在当前源码中标记为弃用，新的测试应参考 pytest 的对应能力

## 读源码时需要记住的语义

- Trio 任务是协作式调度。任务只有在检查点让出控制权，长时间 CPU 循环应适时使用检查点或移到 `to_thread.run_sync`。
- `Cancelled` 继承自 `BaseException`。捕获它通常只用于清理，清理后应继续传播，否则会破坏调用者的取消语义。
- 取消范围可以嵌套，`move_on_*` 和 `fail_*` 都建立 `CancelScope`。可组合的绝对 deadline 由 `current_effective_deadline` 观察。
- 大多数 Trio API 只能在 `trio.run` 的 Trio 线程或 task 中调用。跨线程交互使用 `to_thread` 和 `from_thread` 提供的入口。
- channel 的缓冲上限是背压的一部分。无界缓冲会隐藏生产者过快的问题，有限缓冲或零缓冲通常更容易观察系统状态。
- `open_nursery`、锁、stream、文件和进程等资源的关闭行为是结构化并发的一部分，应该优先使用 `with` 或 `async with` 管理生命周期。

