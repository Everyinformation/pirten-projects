# filelock 学习笔记 · 1/17

## 解决什么问题

两个进程同时读取计数器、加一再写回，可能只增加一次。`filelock` 用文件锁协调跨进程访问，让一次只有一个进程执行完整的“读、改、写”操作。需要允许多个读者并发时，可以用读写锁，让写者独占资源。

各参与方要约定**同一个锁路径和兼容的加锁方式**。例如用 `counter.txt.lock` 保护 `counter.txt`，并把读取和写回都放在锁内。绕过这把锁直接访问数据的程序仍可能造成冲突。

```python
from pathlib import Path
from filelock import FileLock, Timeout

counter = Path("counter.txt")
lock = FileLock("counter.txt.lock", timeout=3)
try:
    with lock:
        value = int(counter.read_text()) if counter.exists() else 0
        counter.write_text(str(value + 1))
except Timeout as exc:
    print(f"未能取得锁 {exc.lock_file}")
```

## 最常用的接口

- `with lock` 在进入时获取锁，退出时释放，即使代码块抛出异常也会尝试释放。同步锁也可用作函数装饰器 `@lock`。
- `lock.acquire()` 与 `lock.release()` 成对使用。也可写 `with lock.acquire(timeout=1)`，只覆盖本次等待时间。进入返回的上下文管理器不会重复加锁。
- `FileLock` 默认阻塞等待。`timeout` 以秒计，默认 `-1` 表示无限等待，`0` 或 `blocking=False` 表示只试一次。`poll_interval` 默认是 0.05 秒。**等待超时只影响申请者，不会解除持有者的锁。**
- 默认情况下，同一线程可以嵌套获取同一个同步锁实例。`lock_counter` 记录层数，最后一次释放才真正解锁。`lock_file` 给出锁路径，`is_locked` 反映当前实例在该上下文中的持锁状态。Unix 原生锁释放后会保留锁文件，不能仅凭文件存在判断占用情况。
- 异步独占锁使用 `async with lock`，也可分别调用 `await lock.acquire()` 和 `await lock.release()`。读写锁用 `read_lock()` 或 `write_lock()` 进入相应上下文，也提供 `acquire_read()`、`acquire_write()`、`release()` 和 `close()`。持锁期间不能直接切换读写模式。

## 公开 API 清单

[README](README.md) 主要给出项目徽章和文档入口。以下按用途列出本地 [filelock.__all__](src/filelock/__init__.py) 声明的 48 个名称，包括按需加载的接口。

| 名称 | 用途 |
| --- | --- |
| `FileLock`、`AsyncFileLock` | 默认独占锁及其异步版本。Windows 选 Windows 原生锁，其他平台有 `fcntl.flock` 时选 Unix 原生锁，否则选软锁。 |
| `UnixFileLock`、`AsyncUnixFileLock` | 用 `flock` 锁定整个锁文件。文件系统不支持该操作时，默认允许回退到软锁。 |
| `WindowsFileLock`、`AsyncWindowsFileLock` | 用 `LockFileEx` 锁定锁文件的第一个字节。 |
| `SoftFileLock`、`AsyncSoftFileLock` | 通过排他创建标记文件竞争锁，可回收同一主机上已退出进程留下的标记。 |
| `MarkerSoftFileLock` | 在标记中保存结构化的持有者记录，通过 `owner` 查看。 |
| `StrictSoftFileLock`、`AsyncStrictSoftFileLock` | 用不可变的声明文件记录占用，不按时间自动清除声明。无法安全判断状态时拒绝授予锁。 |
| `SoftFileLease`、`AsyncSoftFileLease` | 用心跳续租。租约过期后其他参与者可能接管，此时原持有者可能仍在运行。 |
| `ReadWriteLock`、`AsyncReadWriteLock` | 用专用 SQLite 数据库的事务实现共享读、独占写。 |
| `SoftReadWriteLock`、`AsyncSoftReadWriteLock` | 用共享文件系统上的快照、硬链接和心跳协调读写，可通过 `generation` 查看本次持锁的代次。 |
| `lock_descriptor`、`unlock_descriptor` | 对调用方已打开的文件描述符加锁和解锁。非阻塞竞争失败返回 `False`，描述符由调用方关闭。 |
| `Timeout` | 继承 `TimeoutError`。获取锁超时、非阻塞尝试失败或等待中 `cancel_check` 请求停止时抛出，可读 `lock_file`。 |
| `ReleasePendingError` | Windows 严格软锁在 `release_with_timeout()` 到期后仍在释放，可调用异常的 `wait()` 等待完成。 |
| `LeaseSettingsMismatch` | 参与者约定的租期不一致。 |
| `SoftFileLockProtocolError` | 严格软锁或软读写锁无法安全解释或更新协议状态。 |
| `SoftFileLockLifetimeWarning` | 提醒按标记年龄强制过期可能导致多个持有者同时工作。 |
| `BaseFileLock`、`BaseAsyncFileLock` | 同步和异步独占锁的基类。 |
| `LockOptions`、`ContextErrorPolicy`、`CloseErrorPolicy` | 构造选项、上下文与释放同时出错时的处理策略、关闭描述符的错误策略。 |
| `FileLockContext`、`AcquireWait`、`InFlight` | 持锁上下文、单次申请的等待参数、可能需要回滚的申请记录。 |
| `AcquireReturnProxy`、`AsyncAcquireReturnProxy` | 获取锁后返回的上下文管理器，退出时释放一层锁。 |
| `AsyncAcquireReadWriteReturnProxy`、`AsyncAcquireSoftReadWriteReturnProxy` | 两类异步读写锁各自的上下文管理器。 |
| `OwnerRecord`、`OwnerMode` | 软锁标记中的持有者信息和模式。 |
| `StrictSoftFileClaim`、`StrictSoftFileClaimState`、`StrictRelease` | 严格软锁的声明、声明状态及跟踪释放结果的对象。 |
| `LeaseClaim`、`LeaseHeartbeat`、`LeaseCompromise`、`CompromiseReason` | 租约状态、续租心跳、租约丢失记录及原因。 |
| `__version__`、`has_fcntl`、`asyncio` | 版本字符串、`fcntl.flock` 可用性标志、异步子模块。 |

若 Python 缺少 SQLite 支持，`ReadWriteLock`、`AsyncReadWriteLock` 和 `AsyncAcquireReadWriteReturnProxy` 在包顶层的值为 `None`。

[filelock.asyncio](src/filelock/asyncio.py) 还单独导出 5 个辅助类型。上下文与构造相关的有 `AsyncFileLockContext`、`AsyncThreadLocalFileContext` 和 `AsyncFileLockMeta`。负责协调异步加锁、释放操作及报告排队失败的有 `AsyncTransitionGate` 和 `AsyncTransitionUnavailableError`。

## 2/17 · 第一个 FileLock 示例

在项目根目录运行 `python3 -B examples_local/ex01_basic.py`。[示例](examples_local/ex01_basic.py) 在临时目录中用 `counter.txt.lock` 保护计数器的读取和写回。进入 `with lock` 时自动加锁，退出时自动释放。每次运行都从零开始，临时目录在结束时自动清理。

本次实际输出如下。

```text
进入前持锁: False
进入后持锁: True
计数器: 1
退出后持锁: False
```

示例从本项目的 `src/filelock/` 导入。当前源码缺少构建时生成的 `version.py`，示例仅在本次进程的内存中用 `0+local` 占位。

## 3/17 · 锁被占用时如何等待

在项目根目录运行 `python3 -B examples_local/ex02_more.py`。[示例](examples_local/ex02_more.py) 用两个独立的 `FileLock` 实例竞争同一个锁文件，避免同一线程重复获取同一实例时触发重入。

第二个实例设置了 `timeout=0.1` 和 `poll_interval=0.02`。原持有者一直持锁时，两种调用都会抛出 `Timeout`，区别在于是否重试。

| 调用 | 锁被占用时的行为 |
| --- | --- |
| `acquire(blocking=False)` | 只尝试一次，失败后立即抛出异常。 |
| `acquire(blocking=True)` | 每隔约 0.02 秒重试，等待期限为 0.1 秒。 |

两次失败后，原持有者仍然持锁。等它退出 `with`，第二个实例就能通过非阻塞调用取得锁，退出时自动释放。脚本中的断言均通过，实际输出如下。

```text
blocking=False，未取得 example.lock（Timeout）
blocking=True，未取得 example.lock（Timeout）
释放后重试成功，当前持锁 = True
退出后持锁 = False
```

## 4/17 · 特殊字符路径与轮询间隔的边界

在项目根目录运行 `python3 -B examples_local/ex03_edge.py`。[示例](examples_local/ex03_edge.py) 用临时目录里的 `任务 记录 #1.lock` 验证中文、空格和 `#` 可以一起出现在锁文件名中。

第一次调用 `acquire(poll_interval=-0.01)` 时，参数校验抛出 `ValueError`，锁仍未被持有，`lock_counter` 为 0。随后同一实例用合法的下限 `poll_interval=0` 成功获取锁，退出 `with` 后自动释放。这里的 `timeout=0` 限制每次申请只尝试一次，`poll_interval` 控制的是重试间隔。

断言均通过，实际输出如下。

```text
ValueError: poll_interval must be finite and non-negative, not -0.01
参数错误后持锁 = False
poll_interval=0，成功获取 任务 记录 #1.lock
退出后持锁 = False
```

## 5/17 · 两个进程预订最后一件商品

在项目根目录运行 `python3 -B examples_local/ex04_real.py`。[库存预订示例](examples_local/ex04_real.py) 在临时目录中创建 `inventory.json`，初始库存为 1。两个子进程分别处理模拟订单 A 和 B，等双方就绪后同时开始申请 `inventory.lock`。

如果两个进程都在加锁前读到库存为 1，即使写入时排队，也可能都接受订单。因此，**读取库存、判断余量、扣减库存和保存订单结果**都放在同一个 `with lock` 块里。每次更新先写完 `inventory.tmp`，再替换 `inventory.json`。锁文件独立保存，替换数据文件不会改变两个进程竞争的锁。

首次运行的实际输出如下。

```text
订单 A 预订成功
订单 B 库存不足
剩余库存 = 0
```

共运行 6 次，断言全部通过。A 和 B 都曾先取得锁。每次都保留了两笔订单记录，恰好一笔预订成功，另一笔库存不足，最终库存为 0。程序结束后自动清理临时目录。

## 9/17 · 多线程追加 CSV 销售记录

在项目根目录运行 `python3 -B examples_local/ex05_compose.py`。[报表示例](examples_local/ex05_compose.py) 用 `concurrent.futures.ThreadPoolExecutor` 启动三个写入任务，用 `threading.Barrier` 让它们都就绪后再竞争同一把 `sales.csv.lock`。标准库 `csv` 负责读写报表，商品名 `彩笔, 12色` 中的逗号也能正确保留。

**检查文件是否为空和写入表头必须一起加锁。** 否则多个线程可能都看到空文件，重复写入表头。`with lock, report.open(...)` 先获取锁再打开报表，退出时先关闭报表再释放锁，下一位写入者就能看到上一位写入的内容。

所有任务完成后，主线程重新读取报表，确认表头仅出现一次，并忽略写入顺序逐条核对商品和数量。临时目录在运行结束时自动清理。

本次实际输出如下。

```text
表头行数 = 1
销售记录数 = 3
销售总件数 = 9
```

## 10/17 · 复用锁实例与提前取消等待

在项目根目录运行 `python3 -B examples_local/ex06_options.py`。[选项示例](examples_local/ex06_options.py) 用同一个临时锁文件演示两个参数。

- **`is_singleton=True`** 用于构造锁。在同一进程内，锁类、规范化路径相同且选项兼容时，可复用仍然存在的实例。示例分别传入 `Path` 和字符串，同一线程嵌套进入两次，持锁层数升到 2。退出内层后，外层仍持有一层锁。
- **`cancel_check`** 传给 `acquire()`。另一个独立实例在锁被占用时轮询，回调在第 3 次检查时返回 `True`，提前结束最长 5 秒的等待。主动取消和等待超时都会抛出 `Timeout`，示例用检查次数确认取消条件已触发。取消只影响等待者，外层释放后它仍可重试。

本次实际输出如下。

```text
两次构造复用同一实例 = True
嵌套持锁层数 = 2
第 3 次检查时取消等待，捕获 Timeout
取消后外层仍持锁 = True
外层释放后，竞争者取得锁 = True
```

## 内部实现

第 12/17 步以 [ex06 的嵌套加锁](examples_local/ex06_options.py) 为例。同一线程里的 `first` 和 `second` 能连续进入，`waiter` 却要等待。原因在于前两者共享一个实例的重入计数，第三者需要独立竞争文件锁。

### 锁对象和持锁状态

导入包时，[平台选择逻辑](src/filelock/__init__.py#L89) 把 `FileLock` 绑定到具体的锁类。各类通过 [`BaseFileLock`](src/filelock/_core/_lock.py#L55) 复用同步独占锁的获取、重入和释放流程，分别实现底层的 `_acquire()` 和 `_release()`。

| 数据结构 | 保存的内容与作用 |
| --- | --- |
| [`LockSettings`](src/filelock/_core/_settings.py#L82) | 冻结的数据类，保存线程隔离、单例、错误处理等实例级配置。 |
| [`FileLockContext`](src/filelock/_core/_state.py#L64) | 可变的数据类，保存锁路径、默认等待参数、持有的文件描述符 `lock_file_fd` 和嵌套层数 `lock_counter`。同步锁默认通过 [`ThreadLocalFileContext`](src/filelock/_core/_state.py#L185) 为每个线程维护独立的上下文。 |
| [`AcquireWait`](src/filelock/_core/_state.py#L167) | 一次申请的具名元组，保存阻塞标志、取消回调、超时、轮询间隔和开始时间。调用时传入的参数只覆盖本次等待。 |
| [`InFlight`](src/filelock/_core/_state.py#L47) | 上下文的 `in_flight` 列表按调用顺序保存尚未完成的申请。每条记录包含调用帧、原有层数和回滚标志，便于中断后恢复状态。 |

两个字典分别解决对象复用和死锁检测问题。

- [`FileLockMeta._singleton()`](src/filelock/_core/_singleton.py#L110) 在 `is_singleton=True` 时按规范化路径查找实例。每个锁类有自己的 `WeakValueDictionary`，由 `RLock` 保护。缓存不会单独延长实例寿命。命中后还会核对配置，选项冲突会抛出 `ValueError`。
- [`REGISTRY.held`](src/filelock/_core/_registry.py#L18) 为每个线程记录已持有的锁。同步独占锁用路径作为键、持有实例的标识作为值。当前线程若用另一个实例无限期等待自己持有的同一路径，[死锁检查](src/filelock/_core/_acquire.py#L105) 会抛出 `RuntimeError`。ex06 的 `waiter` 设置了有限超时，所以能进入轮询。

### 一次申请如何成功、等待或退出

1. [`BaseFileLock.acquire()`](src/filelock/_core/_lock.py#L150) 合并并校验参数，用 `time.perf_counter()` **记录等待起点**。若需跨线程共享上下文，`thread_local=False` 会让获取和释放操作通过 `_transition_lock` 依次更新状态。
2. [`_acquire_level()`](src/filelock/_core/_acquire.py#L93) 保存原层数，再把**计数加一**。已有可用的锁时跳过底层加锁，否则固定解析后的路径，避免工作目录变化使释放操作指向其他文件。普通独占锁的 [`is_locked`](src/filelock/_core/_state.py#L238) 检查 `lock_file_fd is not None`，所以申请中的计数即使已经为 1，也可能尚未取得锁。
3. [`_poll_until_acquired()`](src/filelock/_core/_acquire.py#L140) **先尝试一次**。若锁被占用，依次检查非阻塞模式、`cancel_check()` 和等待期限，满足任一停止条件就抛出 `Timeout`。普通 `FileLock` 在有限等待时休眠 `min(poll_interval, max(截止时间 - 当前时间, 0))` 秒，再次尝试。因此 `timeout=0` 仍有一次成功的机会。
4. 申请成功后**登记持有者**，返回 [`AcquireReturnProxy`](src/filelock/_core/_acquire.py#L388)。它的 `__enter__()` 直接返回锁对象，所以 `with lock.acquire()` 只加一层。若申请失败，[回滚逻辑](src/filelock/_core/_acquire.py#L324) 会根据原层数和描述符状态清理本次申请，保留已有的外层锁。
5. [`_release_held()`](src/filelock/_core/_release.py#L120) 在正常嵌套时**每次减一层**。最后一层或 `force=True` 才调用底层释放。描述符清空后，`_commit_release()` 将计数归零，删除持有记录并清除固定的路径。

下表追踪 ex06 的 `lock_counter`。特别留意取消回调执行时，`waiter` 的计数已增加，但 `waiter.is_locked` 仍为 `False`。

| 操作 | `first` 与 `second` | `waiter` | 文件锁持有者 |
| --- | ---: | ---: | --- |
| 进入外层 `with first` | 1 | 0 | 单例 |
| 进入内层 `with second` | 2 | 0 | 单例 |
| 退出内层 | 1 | 0 | 单例 |
| 竞争者尝试失败，正在调用 `cancel_check()` | 1 | 1 | 单例 |
| 竞争者第 3 次检查时取消，捕获 `Timeout` | 1 | 0 | 单例 |
| 退出外层 | 0 | 0 | 无 |
| 竞争者以 `blocking=False` 重试成功 | 0 | 1 | 竞争者 |
| 竞争者退出 | 0 | 0 | 无 |

### 不同后端如何实现互斥

| 后端 | 取得锁 | 释放与恢复 |
| --- | --- | --- |
| [Unix 原生锁](src/filelock/_native/_unix.py#L70) | 用 `fcntl.flock` 的 `LOCK_EX` 和 `LOCK_NB` 尝试独占整个文件。文件系统返回 `ENOSYS` 时，若配置允许，可回退到软锁。 | 用 `LOCK_UN` 解锁并关闭描述符，保留路径，让等待者继续指向同一个 inode。删除再重建可能使两个进程分别锁住不同的文件。 |
| [Windows 原生锁](src/filelock/_native/_windows.py#L52) | 用 `LockFileEx` 非阻塞地独占从偏移量 0 开始的一个字节。 | 用 `UnlockFileEx` 解锁并关闭描述符。默认尝试删除锁文件，`preserve_lock_file=True` 时保留。 |
| [普通软锁](src/filelock/_soft/_exclusive/_publication.py#L40) | 通过排他创建标记文件争用同一路径。Unix 使用 `O_CREAT` 和 `O_EXCL`，把检查和创建合成一个原子操作。成功者写入进程号、主机名及可用的进程启动标识。 | 删除前核对设备号和 inode，避免误删后来者的标记。遇到已有标记时，[恢复逻辑](src/filelock/_soft/_exclusive/_recovery.py#L55) 会检查持有者是否失效。默认保留空标记，因为写入可能尚未完成。 |

这也解释了 [ex04](examples_local/ex04_real.py) 为什么单独锁住 `inventory.lock`。程序可以用 `replace()` 替换 `inventory.json`，所有进程仍通过同一个锁文件协调访问。

进程边界也会影响持锁状态。使用 `fork()` 时，[子进程清理逻辑](src/filelock/_core/_fork.py#L345) 会核对设备号和 inode，关闭确认继承的描述符，并重置实例状态、单例缓存和线程登记表。子进程若对继承的独占锁实例调用 `acquire()`，会因[创建进程检查](src/filelock/_core/_acquire.py#L175) 收到 `RuntimeError`，需要重新构造锁实例。

### 其他锁怎样协调申请者

- [严格软锁](src/filelock/_soft/_strict/_lock.py#L206) 先发布 `intent` 声明。若没有已持有的 `held` 声明，且自己的意向文件名排序最小，才发布 `held`。再次扫描确认两份声明都在且自己的标识最小后才进入。声明不会仅因时间流逝而失效。
- [可续租软锁](src/filelock/_soft/_lease.py#L158) 为每次持有分配独立标识，启动心跳线程刷新标记。竞争者用本机单调时钟观察标记，[连续一个租期未变化时可尝试接管](src/filelock/_soft/_lease.py#L321)。原进程可能只是暂停，因此租约过期后仍有并发写入的风险。
- [异步独占锁](src/filelock/_async_lock/_transitions.py#L19) 用双端队列 `deque` 和 `Future` 让同一上下文的加锁、释放操作按顺序更新状态。默认把同步文件操作交给执行器，重试间用 `await asyncio.sleep()` 让出事件循环。[任务在获取途中被取消时](src/filelock/_async_lock/_acquire.py#L94)，会先等后台尝试结束，若已取得锁则尝试回滚。
- [SQLite 读写锁](src/filelock/_sqlite/_transactions.py#L154) 用专用数据库协调进程。读者在 `BEGIN TRANSACTION` 后执行一次 `SELECT` 才取得共享锁，写者用 `BEGIN EXCLUSIVE TRANSACTION` 独占数据库。[`_Hold`](src/filelock/_sqlite/_lock.py#L50) 记录模式、总层数、各读线程的层数和写线程标识。
- [软读写锁](src/filelock/_soft/_read_write/_participant.py#L98) 把代次、写者标识和读者集合存入不可变的 `Snapshot`。参与者根据最新快照计算下一代，通过[硬链接发布快照](src/filelock/_soft/_read_write/_generations.py#L191)。竞争失败就重读并重算。写者先登记自己，阻止新读者进入，等已有读者退出后再写。

## 13/17 · 中文路径与 Unicode 文件名

在项目根目录运行 `python3 -B examples_local/ex07_unicode.py`。[菜单示例](examples_local/ex07_unicode.py) 在临时目录中用两种写法表示同一个文件名。写入方的 `Café` 以单个字符 `é`（U+00E9）结尾，读取方的 `Cafe\u0301` 以 `e` 和组合重音符（U+0301）结尾。两者看起来一样，Python 字符串比较却返回 `False`。

有些文件系统会把这两种写法当成不同的路径。读写双方先用 `unicodedata.normalize("NFC", name)` 统一文件名，再生成菜单路径和独立的锁路径。**文件名规范化由示例代码处理**，`FileLock` 负责协调访问，`encoding="utf-8"` 负责菜单内容的读写。

写入方持锁时，读取方以 `blocking=False` 尝试获取同一把锁，捕获了 `Timeout`。释放后读取方重试成功，读回的中文和 emoji 与原文完全一致。

本次实际输出如下。

```text
原始文件名相等 = False
NFC 统一后的锁路径 = 中文菜单/咖啡馆 ☕ Café.txt.lock
写入方持锁时，读取方捕获 Timeout
释放后读回的内容 = 今日供应拿铁 ☕、抹茶 🍵 和可颂 🥐。
```
