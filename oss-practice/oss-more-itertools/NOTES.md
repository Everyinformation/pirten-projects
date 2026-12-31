# more_itertools 学习笔记

## 第 1/17 步 · 库的用途与公开 API

### 解决什么问题

`more-itertools` 扩展了 Python 标准库的 `itertools`。处理列表、文件行或只能读一次的生成器时，经常需要分批、比较相邻项、预读、去重或汇总。这个库把这些操作封装成可组合的函数和迭代器，省去手写循环、维护缓冲区和处理末尾不足一批的逻辑。

例如，同一组读数可以每三条保存一批，也可以每次向前移动一条，观察最近三条读数的变化。

```pycon
>>> from more_itertools import chunked, windowed
>>> readings = [10, 12, 15, 14, 16]
>>> list(chunked(readings, 3))
[[10, 12, 15], [14, 16]]
>>> list(windowed(readings, 3))
[(10, 12, 15), (12, 15, 14), (15, 14, 16)]
```

- `chunked(iterable, n, strict=False)` 依次产出互不重叠的列表。默认保留较短的末批，设为 `strict=True` 时，读到不足一批的数据会抛出 `ValueError`。
- `windowed(seq, n, fillvalue=None, step=1)` 产出定长元组，默认每次移动一位。非空输入不足一个窗口时，会用 `fillvalue` 补齐。只想要完整窗口时可用 `sliding_window`。

示例用 `list()` 展示结果。实际处理时可以逐批或逐窗读取，两个工具都能处理无限输入。对只能读一次的迭代器，还要留意每个工具会读走多少数据。用 `spy` 预读后，继续使用它返回的迭代器就能从头读到全部元素。`ilen` 会耗尽迭代器，`map_reduce` 会先收集所有分组再汇总。

### 公开 API 清单

本地版本为 `11.2.1`。`more_itertools/__init__.py` 从两个模块重新导出名称，均可直接从 `more_itertools` 导入。以下按用途列出两个模块的 `__all__` 中全部 **176 个名称**，包括类、异常和别名。

- [more.py](more_itertools/more.py) 提供 120 个扩展工具及相关类型。
- [recipes.py](more_itertools/recipes.py) 提供 56 个名称，主要来自标准库 `itertools` 文档中的示例配方。

[README.rst](README.rst) 的分类表列出其中 171 个。下表用 † 标出其余 5 个。源码自 11.0.0 起将 `pairwise` 和 `callback_iter` 标为已弃用。

### 分批、切分与分组

| 用途 | API |
| --- | --- |
| 按固定数量分批，分别产出列表、子迭代器或元组 | `chunked`、`ichunked`、`batched` |
| 均衡批次长度、按序列切片、限制每批总大小 | `chunked_even`、`sliced`、`constrained_batches` |
| 固定组长，末组可补齐、丢弃或报错 | `grouper` |
| 分成指定份数，分别轮流分发或按原序连续切分 | `distribute`、`divide` |
| 按分隔项切分，或在匹配项之前、之后切分 | `split_at`、`split_before`、`split_after` |
| 按相邻两项的关系或指定的各段长度切分 | `split_when`、`split_into` |
| 按键分桶、按条件分成假和真两路、把行拆成列 | `bucket`、`partition`、`unzip` |
| 按相邻同键项分组并转换、提取连续段、游程编码与解码 | `groupby_transform`、`consecutive_groups`、`run_length` |

### 预读、回看与窗口

| 用途 | API |
| --- | --- |
| 预读前几项、查看下一项或向前插入、缓存并跳转 | `spy`、`peekable`、`seekable` |
| 滑动窗口、仅完整窗口、同时返回窗口前后的全部内容 | `windowed`、`sliding_window`、`windowed_complete` |
| 相邻两项、相邻三项、按指定偏移取多项 | `pairwise`、`triplewise`、`stagger` |
| 枚举连续片段，可附带起止索引或按起点排列 | `substrings`、`substrings_indexes`、`subslices` |

### 选择、查找与去重

| 用途 | API |
| --- | --- |
| 取首项、末项、指定位置、越界时取末项、首个满足条件的项 | `first`、`last`、`nth`、`nth_or_last`、`first_true` |
| 要求恰好一项、至多一项或恰好指定数量 | `one`、`only`、`strictly_n` |
| 取前几项、末几项、按索引提取、支持负数的迭代器切片 | `take`、`tail`、`extract`、`islice_extended` |
| 按条件从两端、左端或右端去除元素 | `strip`、`lstrip`、`rstrip` |
| 在首次不满足条件处切成两路、取到并包含该项、取最长公共前缀 | `before_and_after`、`takewhile_inclusive`、`longest_common_prefix` |
| 按条件正向或反向查找索引、查找给定值的位置、替换匹配片段 | `locate`、`rlocate`、`iter_index`、`replace` |
| 保留首次出现项、折叠连续重复项、窗口内去重、排序去重 | `unique_everseen`、`unique_justseen`、`unique_in_window`、`unique` |
| 提取全局或连续重复项、标记两种重复情况、找各输入独有的项 | `duplicates_everseen`、`duplicates_justseen`、`classify_unique`、`unique_to_each` |

### 补充、转换与合并

| 用途 | API |
| --- | --- |
| 插入分隔项、按需补齐 | `intersperse`、`padded` |
| 在末尾无限补充 None | `pad_none`（别名 `padnone`†） |
| 逐项重复、持续重复末项、整段重复、附带循环轮次 | `repeat_each`、`repeat_last`、`ncycles`、`count_cycle` |
| 标记首尾、标记匹配项及周边、计算相邻差分 | `mark_ends`、`adjacent`、`difference` |
| 按条件转换、转换后跳过结果为 None 的项、用字典解包调用函数 | `map_if`、`filter_map`、`doublestarmap` |
| 遇指定异常时跳过该项，分别保留原值或转换结果 | `filter_except`、`map_except` |
| 展平一层或多层嵌套、在开头添加一项、串接单值与可迭代对象 | `flatten`、`collapse`、`prepend`、`value_chain` |
| 轮流取项，最短输入耗尽时停止 | `interleave` |
| 轮流取项，跳过已耗尽的输入，直到全部取完 | `interleave_longest`、`roundrobin` |
| 按长度均匀穿插或随机穿插 | `interleave_evenly`、`interleave_randomly` |
| 错位配对、广播标量、联动排序多列、按键合并映射 | `zip_offset`、`zip_broadcast`、`sort_together`、`join_mappings` |

### 判断、汇总与统计

| 用途 | API |
| --- | --- |
| 统计总数、计算满足条件的项数、判断是否恰有指定数量满足条件 | `ilen`、`quantify`、`exactly_n` |
| 判断元素全等、互异、有序，或多个输入逐项相等 | `all_equal`、`all_unique`、`is_sorted`、`iequals` |
| 取最小值或最大值首次出现的索引、一次遍历取两端极值 | `argmin`、`argmax`、`minmax` |
| 按键归类并汇总、无放回抽样 | `map_reduce`、`sample` |
| 累计或滑窗计算最小值、最大值、均值和中位数 | `running_min`、`running_max`、`running_mean`、`running_median` |
| 同时计算上述统计量及样本数，逐步产出统计记录 | `running_statistics`、`Stats`† |

### 排列组合与数学

| 用途 | API |
| --- | --- |
| 循环移位、错排、去重组合与排列 | `circular_shifts`、`derangements`、`distinct_combinations`、`distinct_permutations` |
| 保序分段、集合划分、以元组或集合表示幂集中的子集 | `partitions`、`set_partitions`、`powerset`、`powerset_of_sets` |
| 每步改变一个位置遍历笛卡尔积、只覆盖各输入取值、计算广义外积 | `gray_product`、`partial_product`、`outer_product` |
| 由结果求组合、可重复组合、排列或笛卡尔积中的索引 | `combination_index`、`combination_with_replacement_index`、`permutation_index`、`product_index` |
| 由索引直接求对应结果 | `nth_combination`、`nth_combination_with_replacement`、`nth_permutation`、`nth_product` |
| 随机取组合、可重复组合、排列、错排或笛卡尔积中的一项 | `random_combination`、`random_combination_with_replacement`、`random_permutation`、`random_derangement`、`random_product` |
| 随机顺序遍历整数范围、生成支持更多数值类型的等步长序列 | `random_ordered_range`、`numeric_range` |
| 点积、平方和、矩阵乘法、转置与形状变换 | `dotproduct`、`sum_of_squares`、`matmul`、`transpose`、`reshape` |
| 卷积、离散傅里叶变换及逆变换 | `convolve`、`dft`、`idft` |
| 由根生成多项式系数、求导、求值 | `polynomial_from_roots`、`polynomial_derivative`、`polynomial_eval` |
| 筛选素数、判素、按序号取素数、分解质因数、计算欧拉函数 | `sieve`、`is_prime`、`nth_prime`、`factor`、`totient` |
| 计算多重集的不同排列数、计算错排数 | `multinomial`、`subfactorial` |

### 迭代控制、包装与并发

| 用途 | API |
| --- | --- |
| 反复应用函数、按递增整数求值、重复调用函数、控制循环次数 | `iterate`、`tabulate`、`repeatfunc`、`loops` |
| 统一输入为迭代器、反向遍历、提供动态只读序列视图 | `always_iterable`、`always_reversible`、`SequenceView` |
| 统计已读取项数、提供已知长度、限制迭代时间 | `countable`、`sized_iterator`、`time_limited` |
| 推进或耗尽迭代器、在迭代时执行额外操作、在上下文管理器中迭代 | `consume`、`side_effect`、`with_iter` |
| 重复调用直到指定异常、遇指定异常停止迭代、通过函数调用抛出异常 | `iter_except`、`iter_suppress`、`raise_`† |
| 将生成器推进到首个暂停点、把迭代工具转换成装饰器 | `consumer`、`make_decorator` |
| 为不同线程分出独立迭代器、为共享迭代器加锁、包装返回迭代器的函数 | `concurrent_tee`、`serialize`、`synchronized` |
| 将回调参数转成迭代项，以及中止回调时使用的异常 | `callback_iter`†、`AbortThread`† |

## 第 2/17 步 · 基本用法

在项目根目录运行 [ex01_basic.py](examples_local/ex01_basic.py)，脚本从本地 `more_itertools/` 导入三个函数。

```sh
python3 -I -B -S examples_local/ex01_basic.py
```

实际输出

```text
chunked [[10, 12, 15], [14, 16]]
flatten [10, 12, 15, 14, 16]
windowed [(10, 12, 15), (12, 15, 14), (15, 14, 16)]
```

`chunked` 每三条分一批，最后两条单独成批。`flatten` 将这两批读数按原顺序展平。`windowed` 每次只向前移一条，所以相邻两个窗口共享两条读数。

## 第 3/17 步 · windowed 的步长与填充值

[ex02_more.py](examples_local/ex02_more.py) 沿用上一步的五条读数，固定窗口宽度 `n=4`，依次调整 `step` 和 `fillvalue`。在项目根目录运行以下命令。

```sh
python3 -I -B -S examples_local/ex02_more.py
```

实际输出

```text
默认步长 [(10, 12, 15, 14), (12, 15, 14, 16)]
步长为 2 [(10, 12, 15, 14), (15, 14, 16, None)]
步长为 2，用 - 补齐 [(10, 12, 15, 14), (15, 14, 16, '-')]
```

默认步长为 1，第二个窗口从第 2 条读数开始，正好有四条。改为 `step=2` 后，第二个窗口从第 3 条读数开始，只剩 `15, 14, 16`，末位默认补 `None`。指定 `fillvalue='-'` 后，只有这个补位变成了 `'-'`。

## 第 4/17 步 · 分批与滑窗的边界情况

在项目根目录运行 [ex03_edge.py](examples_local/ex03_edge.py)。

```sh
python3 -I -B -S examples_local/ex03_edge.py
```

实际输出

```text
chunked 空输入 []
windowed 空输入 []
chunked 短文本 [['雨', '\n', '☀']]
windowed 短文本 [('雨', '\n', '☀', '-')]
严格模式首批 [10, 12, 15]
严格模式末批 ValueError iterable is not divisible by n.
步长为 0 ValueError step must be >= 1
```

- **空输入**时，两个函数都不产出结果。即使指定了填充值，`windowed` 也不会生成全是填充值的窗口。
- **短文本** `'雨\n☀'` 中，汉字、换行符和太阳符号各占一项。长度设为 4 时，`chunked` 保留这三项，`windowed` 用 `'-'` 补足第四项。
- **严格分批**时，`chunked(..., strict=True)` 先返回完整的首批。再次调用 `next()` 读到只剩两项的末批时，才抛出 `ValueError`。
- **无效步长** `step=0` 会在开始迭代 `windowed` 时触发 `ValueError`。脚本捕获并打印了两次预期异常。

## 第 5/17 步 · 机房持续高温告警

[ex04_real.py](examples_local/ex04_real.py) 模拟每分钟一次的机房温度采样。示例设定连续三次读数均达到或超过 30 °C 时打印一次告警。持续高温期间不重复提醒，温度降至阈值以下后重新计数。

`sliding_window(readings, 3)` 每次给出最近三条读数，采样不足三条时不产生窗口。脚本按输入顺序判断连续性，时间标签只用于显示。`active` 记录上一个窗口是否已满足告警条件，避免相邻窗口重复触发。

在项目根目录运行以下命令。

```sh
python3 -I -B -S examples_local/ex04_real.py
```

实际输出

```text
09:05 机房高温告警，当前温度 32.0 °C
09:10 机房高温告警，当前温度 31.5 °C
```

09:01 的短时升温没有触发告警。09:03 至 09:06 连续四次达到阈值，09:05 是这段高温的第三次采样，触发首次告警。09:06 仍处于告警状态，所以没有重复提醒。09:07 降到 28.0 °C 后，又连续三次达到阈值，因此 09:10 再次告警。

## 第 9/17 步 · 用标准库和 map_reduce 汇总 CSV 数据

[ex05_compose.py](examples_local/ex05_compose.py) 用 `io.StringIO` 将模拟的 CSV 文本作为内存文件交给 `csv.DictReader`，逐行读取字典。两间机房的记录按时间交错排列，可以直接交给 `map_reduce`，无需先按机房排序。

- `keyfunc` 用 `operator.itemgetter('room')` 取出机房编号作为分组键。
- `valuefunc` 把每行的 `temp_c` 字段从字符串转换成浮点数。
- `reducefunc` 用 `statistics.fmean` 计算每组的平均温度。

汇总完成后，脚本用 `sorted(averages.items())` 按机房编号排列输出。

在项目根目录运行以下命令。

```sh
python3 -I -B -S examples_local/ex05_compose.py
```

实际输出

```text
机房 A 平均温度 29.5 °C
机房 B 平均温度 25.5 °C
```

## 第 10/17 步 · constrained_batches 的分批选项

[ex06_options.py](examples_local/ex06_options.py) 用模拟的机房状态消息演示如何同时限制每批的总大小和消息条数。在项目根目录运行以下命令。

```sh
python3 -I -B -S examples_local/ex06_options.py
```

实际输出

```text
每批最多 8 个字符 [('OK', 'OK', 'OK', '高温'), ('恢复',)]
每批最多 8 字节 [('OK', 'OK', 'OK'), ('高温',), ('恢复',)]
每批最多 8 字节且最多 2 条 [('OK', 'OK'), ('OK', '高温'), ('恢复',)]
strict=True ValueError item size exceeds maximum size
strict=False [('机房高温',), ('恢复',)]
```

- **自定义大小**。默认的 `get_len=len` 按字符数计算字符串长度。改用 `get_len=utf8_size` 后按 UTF-8 字节数计算。`'高温'` 有 2 个字符，占 6 字节，所以不能和三条共 6 字节的 `'OK'` 放进同一个 8 字节的批次。
- **限制条数**。加上 `max_count=2` 后，前两条 `'OK'` 就组成一批。第三条和 `'高温'` 合起来正好 8 字节，组成下一批。
- **处理超长消息**。`'机房高温'` 单条就占 12 字节。默认的 `strict=True` 会在读取时抛出 `ValueError`，示例捕获并打印了这个异常。`strict=False` 允许超长消息单独成批，保留完整内容。

## 第 12/17 步 · 内部实现

### 第一个结果要读多少数据

用一个依次产出 0 到 5 的生成器记录读取次数，每次调用都换一个新生成器 `it`。下面是本地版本 `11.2.1` 的实测结果。后两列统计的是从源生成器取出的元素总数。

| 调用 | 第一次 `next()` 的结果 | 刚创建时 | 取到首个结果时 |
| --- | --- | ---: | ---: |
| `chunked(it, 3)` | `[0, 1, 2]` | 0 | 3 |
| `constrained_batches(it, 3, get_len=lambda _: 1)` | `(0, 1, 2)` | 0 | 4 |
| `sliding_window(it, 3)` | `(0, 1, 2)` | 2 | 3 |

### 分批与展平

- [chunked](more_itertools/more.py#L215) 用 `partial` 把批长和同一个源迭代器绑定到 [take](more_itertools/recipes.py#L113)。核心表达式 `iter(partial(take, n, iter(iterable)), [])` 每次调用 `take` 取一批，遇到空列表就停止。对于正整数批长 `n`，`take` 通过 `list(islice(iterator, n))` 最多读取 `n` 项。严格模式在产出每一批前检查长度，因此末批不足时，前面的完整批次仍可先被处理。
- [constrained_batches](more_itertools/more.py#L4983) 用列表保存当前批，另用两个计数器记录总大小和条数。每读一项，先用 `get_len` 计算大小，再判断加入它是否会超限。上表中读到 3 时才知道要结束上一批，于是先产出元组 `(0, 1, 2)`。生成器恢复执行后清空列表，把 3 放入下一批。
- [flatten](more_itertools/recipes.py#L301) 用 `chain.from_iterable` 依次读完每个子迭代器，只展开一层。[collapse](more_itertools/more.py#L1421) 用双端队列 `deque` 作栈，保存各层的深度和迭代器。遇到嵌套对象时先处理子层，完成后从父层原来的位置继续。这是深度优先遍历，栈大小随嵌套深度增长。

### 滑动窗口

[windowed](more_itertools/more.py#L1039) 用 `deque(maxlen=n)` 保存最近的 `n` 项。队列满后，从右端加入新项会自动移除最左项。第 3 步中，窗口宽度为 4，步长为 2，队列的变化如下。

| 操作 | 队列内容 | 是否产出元组 |
| --- | --- | --- |
| 用 `islice` 读取前四项 | `[10, 12, 15, 14]` | 是 |
| 追加 16 | `[12, 15, 14, 16]` | 否，刚移动一位 |
| 追加填充值 | `[15, 14, 16, '-']` | 是，已移动两位 |

首窗填满后，`chain` 在剩余输入后接上 `min(n, step) - 1` 个填充值。`map(window.append, ...)` 逐项更新队列，`islice` 每推进 `step` 项就触发一次 `yield tuple(window)`。队列两端的更新各需 O(1) 时间，每次复制出独立的窗口元组需 O(n) 时间。逐窗处理时，内部缓冲占 O(n) 空间。

[sliding_window](more_itertools/recipes.py#L789) 只产出完整窗口。宽度为 1 时用 `zip`，为 2 时用 `pairwise`，为 3 到 20 时用 `tee` 分出多路，再用 `islice` 错开起点。第 5 步的三路分别跳过 0、1、2 项，因此创建时已读两项。`zip` 每次从各路取一项，任一路耗尽就停止。宽度超过 20 时，当前实现改用定长双端队列。

### 预读、分流与去重

| 工具 | 数据结构与操作 | 缓存何时增长 |
| --- | --- | --- |
| [spy](more_itertools/more.py#L1258) | `tee` 分两路，一路用 `take` 得到预览列表，另一路交给调用者从头读取 | 两路之间的进度差决定需要暂存多少项 |
| [peekable](more_itertools/more.py#L382) | `peek()` 查看队首，缓存为空才从源读取。`next()` 优先用 `popleft()` 取走队首 | 正索引会缓存到目标位置，负索引会读完剩余输入 |
| [partition](more_itertools/recipes.py#L429) | 两个生成器共享一个源，按条件把每项放进真、假两个队列之一 | 只读取一路时，另一路尚未取走的元素会累积 |
| [unique_everseen](more_itertools/recipes.py#L495) | 用 `set` 记住已见的键，首次出现时产出原元素 | 随不同键的数量增长，键必须可哈希 |
| [unique_in_window](more_itertools/more.py#L4786) | 用定长队列记录到达顺序，用字典统计每个键的次数。旧键移出时减一，计数归零就删除 | 最多保留最近 `n` 项的键，空间为 O(n) |

例如，输入 `'ABBA'` 时，全局去重得到 `['A', 'B']`。若窗口宽度为 3，最后一个 A 到达时，第一个 A 已移出窗口，因此得到 `['A', 'B', 'A']`。

### 分组汇总与在线统计

第 9 步的 [map_reduce](more_itertools/more.py#L3408) 分两轮处理数据。第一轮用 `defaultdict(list)` 按机房收集转换后的温度，即使记录交错也会进入各自的列表。读完全部记录后，第二轮对每个列表调用 `fmean`，用均值替换该列表。即使最终每间机房只返回一个数，汇总前仍要保存全部读数。

如果只关心最近几次采样，可以复用上一个窗口的计算结果。

- [running_mean](more_itertools/recipes.py#L1427) 设置 `maxlen` 后用队列保存窗口内的读数，同时维护它们的总和。每次更新时，从总和中减去移出窗口的旧值，再加上新值。用更新后的总和除以当前项数，窗口未满时也能给出结果。
- [running_min](more_itertools/recipes.py#L1472) 设置 `maxlen` 后用单调队列保存 `(索引, 值)`。先从队首移除过期项，再从队尾删除比新值大的项，因为新值更小且更晚过期。新值入队后，队首就是最小值。每项只入队一次、最多出队一次，所以每次更新的均摊时间为 O(1)。

## 第 13/17 步 · 中文滑窗与 Unicode 规范化

在项目根目录运行 [ex07_unicode.py](examples_local/ex07_unicode.py)，观察相邻汉字和带声调拼音的处理结果。

```sh
python3 -I -B -S examples_local/ex07_unicode.py
```

实际输出

```text
相邻汉字 ['茶叶', '叶市', '市场']
直接去重 ['ch\xe1', 'cha\u0301', 'ch\u0101']
按 NFC 去重 ['chá', 'chā']
```

- **相邻汉字**。`sliding_window('茶叶市场', 2)` 每次取两个相邻的 Unicode 码点。这里每个汉字恰好占一个码点，所以也会得到跨越词界的“叶市”。滑窗只看位置，不判断词义。
- **直接去重**。四条拼音中，第 1 条和第 4 条完全相同，去重后留下三项。第 1 条和第 2 条看起来都是 `chá`，前者的 `á` 是单个码点（U+00E1），后者用了 `a` 加组合重音符（U+0301）。第二行用 `ascii()` 显示这两种写法的区别。
- **按 NFC 去重**。`unique_everseen` 用 `unicodedata.normalize('NFC', s)` 生成比较键，让两种写法共用一个键，输出首次出现的原文。声调不同的 `chā` 仍然保留。

## 第 15/17 步 · 常见坑

| 示例 | 容易遇到的问题 | 处理方法 |
| --- | --- | --- |
| `ex01` | 把读数列表换成生成器后，分批读完再滑窗，结果为空 | 两次遍历各建一个生成器。数据量小时，也可以像示例一样复用列表 |
| `ex02` | 原始读数里也有 `None`，与默认填充值混在一起 | 用 `missing = object()` 创建专用标记，传入 `fillvalue=missing`，再用 `is missing` 判断。只需要完整窗口且步长为 1 时可用 `sliding_window` |
| `ex03` | 只在创建迭代器时捕获异常，漏掉末批不足或步长无效的错误 | 把实际取值的 `next()` 或 `for` 循环放进 `try`。严格分批时，读到末尾才能确认最后一批是否完整 |
| `ex04` | 缺了一分钟的读数，前后两条仍会在窗口里相邻 | 如果要求每分钟连续采样，先检查时间间隔，遇到缺口就重新开始一段 |
| `ex05` | 用 `itertools.groupby` 直接处理交错记录，同一机房会分成多组 | 保留示例中的 `map_reduce`，或先按机房排序再用 `groupby` |
| `ex06` | 只统计消息正文，拼接后加入的分隔符使整批超过字节上限 | 按最终编码计入分隔符等额外字节。若上限必须严格遵守，保留 `strict=True` 并单独处理超长消息 |
| `ex07` | 先对拼音滑窗，可能把字母和组合重音符拆开 | 对示例中的拼音先做 NFC 规范化再滑窗。一般文本若需按用户看到的字符切分，还要考虑 Unicode 字素簇 |
