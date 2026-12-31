# Blinker 学习笔记

## 用途

Blinker 是一个轻量的 Python 信号分发库，支持对象间通信和事件广播，需要 Python 3.9 或更高版本。多个接收函数可以订阅同一信号，也可以只接收指定发送者的事件。

## 公开 API

`blinker` 顶层导出以下名称。

- `Signal()` 创建独立的匿名信号。
- `signal(name)` 在默认命名空间中获取或创建 `NamedSignal`（具名信号）。同名调用返回同一对象。
- `Namespace()` 创建独立的命名空间，`default_namespace` 是全局默认实例。
- `ANY` 表示匹配任意发送者。

## 信号的常用方法

- `connect(receiver, sender=ANY)` 订阅信号，`disconnect(receiver, sender=ANY)` 取消对应订阅。
- `send(sender, **kwargs)` 同步发送信号，`await send_async(sender, **kwargs)` 异步发送。两者都返回由接收函数及其返回值组成的二元组列表。
- `connect_via(sender)` 用作订阅装饰器。上下文管理器 `connected_to(receiver)` 和 `muted()` 分别用于临时订阅和临时静音。
- `has_receivers_for(sender)` 检查是否有匹配的接收函数，`receivers_for(sender)` 遍历这些函数。

## 示例 01：两个接收者

运行 `PYTHONPATH=src python3 -B examples_local/ex01_basic.py`，本次输出如下。

```text
log_round 记录 棋局 A 第 1 轮开始
notify_players 通知玩家：棋局 A 第 1 轮开始
```

两次 `connect()` 将两个函数订阅到同一个信号。调用一次 `started.send("棋局 A", round_number=1)`，两个函数各收到一次相同的发送者和轮次。示例遍历 `send()` 返回的两对结果，打印函数名和返回值。默认调用顺序没有保证。

## 示例 02：按发送者过滤

运行 `PYTHONPATH=src python3 -B examples_local/ex02_sender.py`，断言通过，本次输出如下。

```text
watch_all 收到 棋局 A
watch_a 收到 棋局 A
watch_all 收到 棋局 B
```

`game_a` 和 `game_b` 是两个不同的 `Game` 实例，分别通过同一个信号发送事件。

- `started.connect(watch_a, sender=game_a)` 只让 `watch_a` 收到棋局 A 的事件。
- `started.connect(watch_all, sender=ANY)` 让 `watch_all` 收到两局的事件，效果与省略 `sender` 相同。

## 示例 03：取消订阅

运行 `PYTHONPATH=src python3 -B examples_local/ex03_disconnect.py`，断言通过，输出如下。

```text
disconnect(never_connected) 返回 None
watch 收到 棋局 A
disconnect(watch) 返回 None
断开 watch 后，send() 返回 []
```

- 对从未订阅的 `never_connected` 调用 `disconnect()` 没有抛出异常，已订阅的 `watch` 仍能收到信号。
- 断开唯一的接收者 `watch` 后，再次发送同一信号时没有接收者被调用，`send()` 返回空列表。
- 两次 `disconnect()` 都返回 `None`，无法据此判断接收者之前是否已订阅。

## 示例 04：弱引用与自动断开

运行 `PYTHONPATH=src python3 -B examples_local/ex04_weak.py`，断言通过，输出如下。

```text
watch 收到 棋局 A
实例已回收 True
回收后，send() 返回 []
```

`connect(watcher.watch, weak=True)` 使用默认的弱引用方式订阅。第一次发送时，实例方法被调用一次。执行 `del watcher` 和 `gc.collect()` 后，`watcher_ref()` 返回 `None`，确认实例已回收。此时 `has_receivers_for("棋局 A")` 返回 `False`，再次发送也没有触发回调，说明订阅已自动断开。

第一次发送只保留结果数量，因为 `send()` 返回的列表包含绑定方法，保存整个列表会让实例仍被强引用。

## 示例 05：强引用与弱引用

运行 `PYTHONPATH=src python3 -B examples_local/ex05_strong.py`，断言通过，输出如下。

```text
收到信号的接收者 ['weak=False', 'weak=True']
弱引用实例已回收 True
强引用实例已回收 False
收到信号的接收者 ['weak=False']
断开后，强引用实例已回收 True
```

两个实例最初都能收到信号。删除外部引用并调用 `gc.collect()` 后，只有通过 `weak=False` 订阅的实例仍能收到信号：信号强引用了绑定方法，绑定方法又持有实例。使用默认值 `weak=True` 的实例已被回收，订阅自动断开。

显式调用 `disconnect()` 并删除用于断开的临时引用后，原先通过 `weak=False` 订阅的实例也被回收。

## 示例 06：命名信号的获取与复用

运行 `PYTHONPATH=src python3 -B examples_local/ex06_namespace.py`，断言通过，输出如下。

```text
默认命名空间内同名复用 True
自建命名空间内同名复用 True
跨命名空间同名复用 False
watch 收到 棋局 A
自建命名空间中 send() 返回 []
```

`signal("round-started")` 在默认命名空间中首次创建信号，后续按同名获取时返回同一对象。通过 `started` 订阅的 `watch`，也能收到通过 `again` 发送的事件。

用 `games = Namespace()` 创建独立命名空间后，多次调用 `games.signal("round-started")` 也会复用同一对象。它与默认命名空间中的同名信号相互独立，因此在 `games` 中发送事件不会触发上述 `watch`。

## 示例 07：发送结果与异常传播

运行 `PYTHONPATH=src python3 -B examples_local/ex07_results.py`，断言通过，输出如下。

```text
正常返回 [('audit', '棋局 A 第 1 轮'), ('check', 1), ('notify', None)]
捕获异常 ValueError 轮次必须为正数
异常时实际调用 ['audit', 'check']
```

正常发送时，`send()` 返回由 `(接收函数, 返回值)` 组成的列表。输出中用函数名展示接收函数。即使 `notify` 没有显式返回值，列表中也会保留它对应的 `None`。

默认调用顺序没有保证。为观察异常前后的行为，示例中的 `DemoSignal` 仅重写 `receivers_for()`，按函数名排序，沿用原有的 `send()`。

轮次为 0 时，`audit` 已执行，随后 `check` 抛出 `ValueError`。异常直接传给 `send()` 的调用方，后续的 `notify` 没有执行，调用方也没有收到部分结果列表。

## 示例 08：接收者存储与发送者索引

`src/blinker/base.py` 中的 `Signal.connect()` 把接收者和订阅关系分开存储。下表中的结构属于内部实现，公开 API 仅保证可以用 `if signal.receivers:` 判断该字典是否非空。

| 属性 | 键 | 值 |
| --- | --- | --- |
| `receivers` | 接收者 ID | 默认保存弱引用，`weak=False` 时直接保存接收函数 |
| `_by_sender` | 发送者 ID | 订阅该发送者的接收者 ID 集合 |
| `_by_receiver` | 接收者 ID | 该接收者订阅的发送者 ID 集合 |
| `_weak_senders` | 支持弱引用的具体发送者 ID | 指向发送者的弱引用，用于回收时清理订阅关系 |

`ANY` 的索引键为 `0`。其余标识由 `_utilities.py` 的 `make_id()` 计算：字符串和整数用值本身，绑定方法用函数和实例的 ID 二元组，普通函数和一般实例用 `id(obj)`。

发送时，`receivers_for(sender)` 从 `_by_sender` 取出指定发送者和 `ANY` 对应的两个集合，取并集去重，再按接收者 ID 查 `receivers`。这样只需查找匹配的接收者，无需遍历所有订阅。

`receivers` 是普通 `dict`，可以同时保存强引用和弱引用。默认使用 `weakref.ref`，绑定方法使用 `weakref.WeakMethod`，避免信号延长接收者的生命周期。接收者被回收时，弱引用回调会移除其字典条目和索引关系。

运行 `PYTHONPATH=src python3 -B examples_local/ex08_receivers.py`，断言通过。将每次运行都会变化的 ID 简写为 `G = id(game_a)`、`A = id(watch_a)`、`W = id(watch_all)`，打印结果可简写为：

```text
receivers       {W: watch_all, A: weakref(watch_a)}
_by_sender      {0: {W}, G: {A}}
_by_receiver    {W: {0}, A: {G}}
_weak_senders   {G: weakref(game_a)}
```

`game_a` 匹配两个接收者，其他棋局只匹配 `watch_all`。删除 `watch_a` 并执行 `gc.collect()` 后，`receivers` 只剩 `watch_all`，`_by_sender[G]` 留下一个空集合。

## 示例 09：用 connected_to 临时订阅

运行 `PYTHONPATH=src python3 -B examples_local/ex09_connected_to.py`，断言通过，输出如下。

```text
进入前 []
块内 ['watch 收到 棋局 A']
退出后 []
```

三次调用 `started.send("棋局 A")`，只有在 `with started.connected_to(watch):` 块内触发了 `watch`。块内一行仅展示接收函数的返回值。退出时，`connected_to` 在 `finally` 中自动调用 `disconnect(watch)`，因此再次发送时结果为空。

## 示例 10：用 muted 临时静默信号

运行 `PYTHONPATH=src python3 -B examples_local/ex10_muted.py`，断言通过，输出如下。

```text
watch 收到 棋局 A
静默期间 send() 返回 []
watch 收到 棋局 C
```

在 `with started.muted():` 块内，`receivers_for("棋局 B")` 仍能找到 `watch`，但 `send()` 检测到 `is_muted` 为真，直接返回空列表。退出时，`muted()` 在 `finally` 中解除静默。`watch` 无需重新订阅就能收到棋局 C 的事件，棋局 B 的事件也不会补发。

## 示例 11：接收者的调用顺序

**默认的 `Signal` 不保证按 `connect()` 的顺序调用接收者。** `Signal.set_class` 默认为 `set`，`receivers_for()` 遍历接收者 ID 集合时没有按订阅顺序排序。

独立运行 `PYTHONPATH=src python3 -B examples_local/ex11_order.py` 5 次。每次用同一组接收者分别按正序和逆序订阅两个信号，每个信号连续发送 3 次。下表记录接收函数实际执行的顺序。

| 订阅顺序 | 运行 1 | 运行 2 | 运行 3 | 运行 4 | 运行 5 |
| --- | --- | --- | --- | --- | --- |
| ABCDE | ADCBE | ADCBE | ADCBE | ADCBE | ADCBE |
| EDCBA | EDCBA | EDACB | EDCBA | EDACB | EDCBA |

每组连续 3 次发送的调用顺序都相同，但独立运行时可能变化。共发送 30 次，每次 5 个接收者都各执行一次，其中 9 次的调用顺序恰好与订阅顺序一致。示例只断言各接收者都执行一次，不断言具体顺序。

## 本地测试：信号分发的边界行为

运行 `PYTHONPATH=src python3 -B tests_local.py -v`，9 项测试全部通过。新增的 3 项测试验证了以下行为。

| 场景 | 验证结果 |
| --- | --- |
| 新建信号，未连接任何接收者 | `send("棋局 A")` 返回空列表 `[]`。 |
| 对同一信号连续调用两次 `connect(watch)` | 发送一次只调用一次 `watch`，结果列表中只有一个 `(watch, None)`。 |
| 接收者抛出 `ValueError` | `send()` 将异常原样传给调用方，捕获到的异常和接收者抛出的是同一个对象。 |

## 示例 12：订单状态变化与日志订阅

运行 `PYTHONPATH=src python3 -B examples_local/ex12_app.py`，断言通过，输出如下。

```text
[订单 A1001] 无 -> created
[订单 A1001] created -> paid
[订单 A1001] paid -> shipped
```

`Order` 在创建、付款和发货时先更新状态，再发送对应的具名信号。三个信号共用一个日志订阅者 `log_change`。它从发送者 `sender` 读取订单号和当前状态，从关键字参数 `previous` 读取原状态。

订单 A1001 的三次状态变化各产生一条日志，最终状态为 `shipped`。日志顺序由订单操作的先后决定。

## 总结：Blinker、直接回调列表与观察者模式

**观察者模式**描述一对多的通知关系。一个对象的状态发生变化时，订阅了该变化的观察者会收到通知。直接维护回调列表和使用 Blinker 都能实现这种模式。

在常见的观察者模式实现中，每个被观察对象维护自己的观察者集合。示例 12 把订阅关系交给 `Signal` 管理，订单只负责更新状态并发出信号。因此，日志函数只需订阅一次 `paid` 就能接收所有订单的付款事件，也可以用 `paid.connect(log_change, sender=order)` 只订阅某个订单。

| 比较项 | 直接遍历 Python 回调列表 | Blinker 默认行为 |
| --- | --- | --- |
| 调用顺序 | 按列表顺序调用 | 不保证按订阅顺序调用 |
| 重复订阅 | 同一函数追加两次会调用两次 | 同一信号、发送者和接收者重复连接只调用一次 |
| 对象生命周期 | 列表持有强引用，通常需要手动移除 | `connect()` 默认使用弱引用，接收者被回收后自动断开 |
| 按发送者过滤 | 需自行组织列表或编写筛选逻辑 | 可指定 `sender` 或用 `ANY` 匹配所有发送者 |

少量回调需要按固定顺序执行时，直接遍历列表更直观。多个模块需要独立订阅同一事件时，Blinker 可以集中管理订阅。以订单为例，付款后才能发货的规则应由 `Order` 明确检查，不能依赖接收者的执行顺序。同步 `send()` 会向上传播接收者异常，日志函数出错也可能中断调用方。
