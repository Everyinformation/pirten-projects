# priority 学习笔记（17/17）

## 解决什么问题

一条 HTTP/2 连接上可能有多个流同时等待发送数据。服务器的发送能力有限，下一次该轮到哪个流？`priority` 用纯 Python 实现了 RFC 7540 §5.3 的流优先级机制。它根据客户端的优先级偏好选出下一个流 ID，由调用方负责发送数据。

调度时，父流能发送就优先于其子流。父流阻塞时，子流才有机会发送。同一父流下，持续可发送的兄弟流按相对权重分享调度机会。例如权重为 32 和 16 的两个流，长期获得的发送机会约为 2∶1。

## 公开 API

以下名称由 `src/priority/__init__.py` 导出，当前 `priority.__version__` 为 `"2.0.0"`。接口行为见 `README.rst` 和 `src/priority/priority.py`。

### PriorityTree

`priority.PriorityTree(maximum_streams=1000)` 创建一棵调度树。容量参数须为正整数，插入时的计数包含根节点（虚拟流 0）和已阻塞的流。

| 接口 | 行为 |
| --- | --- |
| `insert_stream(stream_id, depends_on=None, weight=16, exclusive=False)` | 加入一个初始可发送的流。 |
| `reprioritize(stream_id, depends_on=None, weight=16, exclusive=False)` | 调整已有流的依赖和权重。省略这两个参数会将流移到根节点下，并将权重重设为 16。 |
| `block(stream_id)` | 标记流暂时无法发送，例如受流量控制限制。可重复调用。 |
| `unblock(stream_id)` | 恢复流的发送资格。可重复调用。 |
| `remove_stream(stream_id)` | 删除流，将其子流交给原父流。重复删除会抛出 `MissingStreamError`。 |
| `iter(tree)`、`next(tree)`、`tree.next()` | 树本身是迭代器。每次推进返回一个流 ID，同一 ID 可多次出现。空树或所有流都阻塞时抛出 `DeadlockError`，`for` 循环不会自然结束。 |

插入和调整优先级时，`depends_on` 指定父流 ID，默认为根节点。若父流不存在，树会自动补建并阻塞它。`exclusive=True` 使目标流成为父流唯一的直接子流，原有的其他子流转到目标流下。

### Stream

`priority.Stream(stream_id, weight=16)` 表示一个流节点。节点按 `stream_id` 比较，`weight` 可读写，取值为 1 至 256 的整数。`active` 表示能否发送，`parent` 和 `children` 记录依赖关系，`child_queue` 和 `last_weight` 保存调度状态。

| 接口 | 行为 |
| --- | --- |
| `add_child(child)` | 添加直接子流。 |
| `add_child_exclusive(child)` | 添加独占子流，并将原有子流移到它下面。 |
| `remove_child(child, strip_children=True)` | 移除子流。默认接管它的子流，传入 `False` 时保留被移除节点的子树。 |
| `schedule()` | 从阻塞节点向下查找，返回下一个可发送的后代流 ID。找不到时抛出 `IndexError`，树的迭代接口将其转换为 `DeadlockError`。 |

### 异常

`priority.PriorityError` 是库内所有自定义异常的基类。

| 异常 | 触发条件 |
| --- | --- |
| `DeadlockError` | 迭代时没有可发送的流。 |
| `PriorityLoop` | 流依赖自身，或检查父链时超过遍历上限。 |
| `DuplicateStreamError` | 插入已存在的流 ID。 |
| `MissingStreamError` | 操作的目标流不存在。该异常也继承自 `KeyError`。 |
| `TooManyStreamsError` | 插入时未通过容量检查。 |
| `BadWeightError` | 权重不是整数或超出 1 至 256 的范围。 |
| `PseudoStreamError` | 尝试调整、删除、阻塞或解除阻塞虚拟流 0。 |

## 第 2 步 · 基本用法

在项目根目录运行 [ex01_basic.py](examples_local/ex01_basic.py)，实际输出如下。

```console
$ python3 -I -B examples_local/ex01_basic.py
[1, 3, 1, 3, 1, 3]
```

流 1 和流 3 都使用默认权重 16，直接依赖根节点。连续调用 6 次 `next(tree)`，两个流交替被选中，各获得 3 次发送机会。

## 第 3 步 · 流依赖与权重

[ex02_more.py](examples_local/ex02_more.py) 用 `depends_on=1` 让流 3 和流 5 都依赖流 1，并将它们的 `weight` 分别设为 32 和 16。在项目根目录运行，实际输出如下。

```console
$ python3 -I -B examples_local/ex02_more.py
父流可发送时 [1, 1, 1]
父流阻塞时 [3, 5, 3, 3, 5, 3]
父流恢复后 [1, 1, 1]
```

流 3 的权重虽高于父流 1，但只要流 1 能发送，流 3 就要等待。调用 `tree.block(1)` 后，流 3 和流 5 在 6 次调度中分别被选中 4 次和 2 次，符合兄弟流的 2∶1 权重比。调用 `tree.unblock(1)` 后，流 1 恢复优先发送。

## 第 4 步 · 空树与权重边界

[ex03_edge.py](examples_local/ex03_edge.py) 先对空树调用 `next(tree)`，再为每个权重单独建树，尝试插入并调度流 1。在项目根目录运行，实际输出如下。

```console
$ python3 -I -B examples_local/ex03_edge.py
空树调度 → DeadlockError（No unblocked streams to schedule.）
weight=0 → BadWeightError（Stream weight must be between 1 and 256 (inclusive)）
weight=1 → 选中流 1
weight=256 → 选中流 1
weight=257 → BadWeightError（Stream weight must be between 1 and 256 (inclusive)）
weight=1.5 → BadWeightError（Stream weight should be an integer）
```

空树没有可调度的流，调用 `next(tree)` 会抛出 `DeadlockError`。权重的两个端点 1 和 256 都有效。0 和 257 超出范围，1.5 虽在范围内却不是整数，三者都会在插入时触发 `BadWeightError`。

## 第 5 步 · 模拟 HTTP/2 服务器发送网页资源

[ex04_real.py](examples_local/ex04_real.py) 假设同一连接上的 HTML（24 KiB）、样式表（56 KiB）和图片（72 KiB）都已就绪。样式表和图片都依赖 HTML 流，权重分别为 32 和 16。程序用 `next(tree)` 选择流，每轮模拟发送最多 16 KiB，发完就调用 `tree.remove_stream(stream_id)` 移除该流。整个过程只在内存中更新剩余数据量。

在项目根目录运行，实际输出如下。

```console
$ python3 -I -B examples_local/ex04_real.py
流 1 index.html 发送 16 KiB，剩余 8 KiB
流 1 index.html 发送 8 KiB，剩余 0 KiB
流 3 style.css 发送 16 KiB，剩余 40 KiB
流 5 hero.webp 发送 16 KiB，剩余 56 KiB
流 3 style.css 发送 16 KiB，剩余 24 KiB
流 3 style.css 发送 16 KiB，剩余 8 KiB
流 5 hero.webp 发送 16 KiB，剩余 40 KiB
流 3 style.css 发送 8 KiB，剩余 0 KiB
流 5 hero.webp 发送 16 KiB，剩余 24 KiB
流 5 hero.webp 发送 16 KiB，剩余 8 KiB
流 5 hero.webp 发送 8 KiB，剩余 0 KiB
```

HTML 在前两轮发完。移除流 1 后，样式表和图片成为根节点的直接子流，接下来 6 轮分别获得 4 次和 2 次发送机会。样式表发完后，只剩图片流，最后 3 轮都选中了它。共 11 轮，三个响应合计 152 KiB。

## 第 9 步 · 用标准库统计调度次数和占比

[ex05_compose.py](examples_local/ex05_compose.py) 将 `PriorityTree` 实例 `tree` 传给 `itertools.islice`，只取前 70 次调度结果。`collections.Counter` 边读取流 ID 边计数，无需先把调度序列存入列表。

在项目根目录运行，实际输出如下。

```console
$ python3 -I -B examples_local/ex05_compose.py
前 70 次调度
流 1（权重 64）获选 40 次，占 57.1%
流 3（权重 32）获选 20 次，占 28.6%
流 5（权重 16）获选 10 次，占 14.3%
```

三个兄弟流始终可发送。本次统计的调度次数之比为 4∶2∶1，与权重比一致。

## 第 10 步 · 用 exclusive 调整依赖关系

[ex06_options.py](examples_local/ex06_options.py) 从两棵结构相同的树开始。流 1 原有两个子流 3 和 5，流 7 直接依赖根节点。两次都用 `reprioritize(7, depends_on=1, exclusive=...)` 将流 7 移到流 1 下，再阻塞流 1，观察子流的调度顺序。

在项目根目录运行，实际输出如下。

```console
$ python3 -I -B examples_local/ex06_options.py
exclusive=False
流 7 可发送时 [3, 5, 7, 3, 5, 7]
流 7 阻塞后 [3, 5, 3, 5]
exclusive=True
流 7 可发送时 [7, 7, 7, 7, 7, 7]
流 7 阻塞后 [3, 5, 3, 5]
```

默认的 `exclusive=False` 让流 3、5、7 成为等权重的兄弟流，三者轮流发送。`exclusive=True` 让流 7 成为流 1 唯一的直接子流，流 3 和 5 改为依赖流 7，因此要等流 7 阻塞后才轮到它们。

## 内部实现

### 字典、依赖树和最小堆

[PriorityTree](src/priority/priority.py#L301) 用字典 `_streams` 将流 ID 映射到 [Stream](src/priority/priority.py#L84) 对象。虚拟流 0 是根节点 `_root_stream`，始终处于阻塞状态。每个节点用两种方式组织同一批直接子流。

| 字段 | 用途 |
| --- | --- |
| `parent`、`children` | 父节点引用和直接子节点列表，用于沿父链检查依赖、移动子树和接管子流。 |
| `child_queue` | 用 `heapq` 维护的最小堆，元素为 `(level, child)`。先选 `level` 最小的子流，相同时由 `Stream.__lt__` 选 ID 较小者。 |

`block()` 和 `unblock()` 通过字典找到节点，只切换 `active`，平均耗时为 O(1)。阻塞的节点仍在堆里，因此调度器可以沿它找到可发送的后代。

### 一次 next(tree) 如何选出流

1. [PriorityTree.__next__](src/priority/priority.py#L495) 从根节点调用 [Stream.schedule()](src/priority/priority.py#L176)。每一层都从自己的堆中弹出一个子流，记入临时列表 `popped_streams`。
2. 子流可发送就选中它的 ID。若它阻塞，则递归搜索它的子树。子树的堆耗尽时，`heappop` 抛出 `IndexError`，上一层继续尝试下一个兄弟流。根节点也找不到候选时，迭代器把异常转换为 `DeadlockError`。
3. 每层退出前，`finally` 都会更新本层弹出的**所有**子流并重新入堆，包括没有找到可发送后代的分支。因此，即使本轮调度失败，之后解除阻塞仍可继续调度。

### 权重怎样影响下次调度

每个父节点只比较自己的直接子流。`level` 越小，子流越早被尝试。[重新入堆的计算](src/priority/priority.py#L206) 可以等价写成下面几行。

```python
self.last_weight = level
step, child._deficit = divmod(256 + child._deficit, child.weight)
heapq.heappush(self.child_queue, (level + step, child))
```

父节点的 `last_weight` 保存最后一个弹出项更新前的 `level`，新加入的子流从这个值起步。权重越大，平均步长越小，子流越快再次排到堆顶。`_deficit` 把整除的余数带到下一轮。例如权重为 3 时，前三次步长依次为 85、85、86，合计正好是 256。

以第 3 步的示例为例，流 1 阻塞后，流 3 和流 5 的权重分别为 32 和 16，对应步长为 8 和 16。

| 轮次 | 选择前流 3 的 level | 选择前流 5 的 level | 选中流 ID |
| --- | ---: | ---: | ---: |
| 1 | 0 | 0 | 3 |
| 2 | 8 | 0 | 5 |
| 3 | 8 | 16 | 3 |
| 4 | 16 | 16 | 3 |

第 4 轮两个值再次相等，流 3 凭较小的 ID 胜出。这解释了第 3、4 轮为何连续选中同一个流。

### 依赖关系如何更新

- **插入**时，若父流缺失，`_get_or_insert_parent()` 会在根下补建并阻塞它。独占插入会重置父节点的子流列表、堆和 `last_weight`，再把原来的子流逐个挂到新节点下。
- **删除**时，[remove_child()](src/priority/priority.py#L141) 从列表移除目标，逐项弹出旧堆中的元素，跳过目标并重建堆。默认由原父节点接管目标的直接子流。若原有 k 个直接子流，单是重建堆就需要 O(k log k) 时间。
- **调整优先级**时，[reprioritize()](src/priority/priority.py#L383) 用 `strip_children=False` 移走节点，让它带着子树一起迁移。若新父流是该节点的后代，先把新父流提到该节点的原父流下，避免成环。例如在 `0 → 1 → 3 → 5` 中让流 1 依赖流 5，结果为 `0 → 5 → 1 → 3`。直接依赖自身，或 [沿父链检查](src/priority/priority.py#L254) 100 步仍未遇到目标节点或根节点，都会触发 `PriorityLoop`。

## 第 13 步 · 分块传输中文和 Unicode 文本

[ex07_unicode.py](examples_local/ex07_unicode.py) 在内存中模拟三个等权重流交替传输文本。`PriorityTree` 只调度整数流 ID，应用用字典将 ID 映射到 Unicode 资源名和正文。每轮最多传输 4 字节，传完就移除该流。

在项目根目录运行，实际输出如下。

```console
$ python3 -I -B examples_local/ex07_unicode.py
调度顺序 [1, 3, 5, 1, 3, 5, 1, 3, 5, 1, 1]
流 1 中文首页.txt（18 字节）你好，世界！
流 3 问候🌏.txt（10 字节）你好🌏
流 5 café.txt（9 字节）咖啡☕
```

以流 3 为例，`你好🌏` 的三个字符分别占 3、3、4 个 UTF-8 字节。第一块的末尾只有“好”的第一个字节，单独解码会失败。示例为每个流分别用 `bytearray` 按顺序拼接字节，收齐后再解码。三份正文均通过了与原文一致的断言。

## 常见坑

| 容易遇到的问题 | 原因与处理方式 |
| --- | --- |
| `list(tree)` 一直运行（ex01、ex05） | 只要有可发送的流，迭代器就会反复返回 ID。只看前 6 次时可用 `list(islice(tree, 6))`。 |
| 没有可发送的流时循环报错（ex02、ex03、ex04） | 空树或所有流都阻塞时，`next(tree)` 会抛出 `DeadlockError`。全部阻塞时先暂停调度，有流恢复后调用 `tree.unblock(stream_id)`。ex04 用 `while remaining_kib:` 在待发送字典清空时退出。 |
| 调度次数符合权重比，数据量却不成比例（ex04） | 权重分配的是发送机会。第 3 至 8 轮，样式表与图片的获选次数为 4∶2，但样式表最后一块只有 8 KiB，因此实际发送量分别为 56 和 32 KiB。 |
| 只想改权重，却改变了依赖（ex06） | `reprioritize()` 省略 `depends_on` 会把流移到根下。要让流 7 继续依赖流 1 并改为权重 32，可用 `tree.reprioritize(7, depends_on=1, weight=32)`。加上 `exclusive=True` 还会把流 1 的其他直接子流移到流 7 下。 |
| 中文或表情符号解码失败（ex07） | 分块边界可能落在字符中间。按流 ID 分开收集字节，拼完整后解码。需要边收边显示时，可为每个流单独创建 UTF-8 增量解码器。 |

## 第 16 步 · 本地测试与示例运行汇总

在项目根目录使用 Python 3.12.3 离线运行，已确认测试和示例均从本项目的 `src/priority/` 加载库。

| 运行范围 | 结果 |
| --- | --- |
| `python3 -I -B test_local.py -v` | 34 项单元测试全部通过，失败、错误、跳过均为 0。 |
| `examples_local/` 下的 ex01 至 ex07 | 7 个示例全部正常退出，标准错误为空。共 35 行标准输出，与上文记录逐一核对，完全一致。 |

ex03 捕获的 `DeadlockError` 和 `BadWeightError` 是预期的边界行为。本次没有需要修复的失败。

## 总结与适用场景

`priority` 实现了 RFC 7540 §5.3 的 HTTP/2 流优先级模型。使用时先确定依赖关系，再为兄弟流设置相对权重。**如果两个响应都需要持续推进，就把它们设为兄弟流。** 若把图片设为 HTML 的子流，只要 HTML 一直可发送，调高图片权重也无法让它提前发送。

| 场景 | 如何使用 | 对应示例 |
| --- | --- | --- |
| 为同一连接上的多个响应安排发送顺序 | 每次用 `next(tree)` 选出一个流，发送一块数据，响应完成后移除该流。 | ex04、ex07 |
| 处理流量控制或上游数据暂时不足 | 用 `block()` 暂停该流，数据和发送窗口都就绪后用 `unblock()` 恢复。依赖变化时用 `reprioritize()` 调整。 | ex02、ex06 |
| 离线比较不同调度策略 | 对相同数量的调度结果计数，比较各流获得的发送机会。要评估吞吐量，还需记录实际发送字节数与耗时。 | ex01、ex05 |

### 使用限制

调度树只返回流 ID。调用方负责管理数据、检查流量控制窗口、执行网络读写并同步流状态。权重无法保证固定带宽或响应时限。若要让字节分配比例接近权重比，可像 ex04 那样限制每轮发送量，并留意最后一块和窗口不足时的实际大小。

### 最终测试结果

本次运行了 `test_local.py` 的全部 34 项测试，34 项通过，失败、错误和跳过均为 0。当前离线环境缺少 `pytest` 和 `hypothesis`，仓库原有的 `test/test_priority.py` 未能运行，未计入上述总数。
