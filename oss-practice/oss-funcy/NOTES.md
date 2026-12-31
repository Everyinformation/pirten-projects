# Funcy 学习笔记 · 17/17

## Funcy 解决什么问题

Funcy 是一组实用的 Python 函数式工具。它把常见的循环、参数绑定和调用控制
封装成可以独立使用、也可以组合的小函数，减少重复代码。

- **组合计算**。先用 `partial` 固定部分参数，再用 `compose` 把多个步骤组合成一个函数。
- **处理数据**。按需读取序列，筛选、分组或展平元素，也能直接变换字典的键和值。
- **管理函数调用**。用装饰器或上下文管理器复用缓存、异常处理、重试和计时逻辑。

例如，要把每个数翻倍再加一，并且只取前三个结果，可以这样写。

```python
from operator import mul
from funcy import compose, count, inc, map, partial, take

double = partial(mul, 2)
transform = compose(inc, double)
assert transform(10) == 21
assert take(3, map(transform, count(1))) == [3, 5, 7]
```

这里的 `double` 和 `transform` 是示例中定义的函数。`count(1)` 产生无限序列，
`map` 按需计算，`take` 取满三个结果就停止。

## 读源码时值得记住的约定

- **组合方向**。`compose(f, g)(x)` 等于 `f(g(x))`，`rcompose(f, g)(x)` 等于 `g(f(x))`。
  `juxt(f, g)` 则让两个函数分别处理同一组输入，按顺序产生两个结果。
- **参数绑定**。`partial` 和 `reduce` 由 `functools` 重新导出。
  `partial(f, a)(b)` 调用 `f(a, b)`，`rpartial(f, a)(b)` 调用 `f(b, a)`。
  对二元函数，`curry(f)(a)(b)` 可以分两次传入参数。
- **惰性与立即求值**。许多序列操作默认返回迭代器。对应的 `l` 前缀版本把结果收集成列表，
  如 `map` 与 `lmap`。拆分时，`split` 返回一对迭代器，`lsplit` 返回一对列表。
- **扩展函数参数**。`funcy/funcmakers.py` 让 `map`、`filter` 等接受多种简写。
  整数或切片表示取项，字典表示查表，集合表示成员测试。字符串按正则表达式处理，
  用于映射时提取匹配结果，用于筛选时判断是否匹配。
- **保留容器类型**。`walk` 和 `select` 尽量保留输入类型。处理字典时，回调接收
  `(键, 值)` 对。只想修改值时，`walk_values(inc, {"a": 1})` 得到 `{"a": 2}`。

## 顶层公开 API

按 `funcy/__init__.py` 汇总的 `funcy.__all__` 统计，13 个模块共导出 **202 个名称**，
包括标准库的重新导出和别名。下列名称都可以从 `funcy` 直接导入。

### `funcs` · 函数构造与组合（16）

- **基本函数** `identity`、`constantly`、`caller`
- **绑定参数** `partial`、`rpartial`、`func_partial`
- **柯里化** `curry`、`rcurry`、`autocurry`
- **组合与归约** `compose`、`rcompose`、`juxt`、`ljuxt`、`reduce`
- **条件执行与取反** `iffy`、`complement`

### `funcolls` · 组合多个判断函数（5）

- **判断是否全部、至少一个、没有或恰好一个条件成立** `all_fn`、`any_fn`、`none_fn`、`one_fn`
- **返回首个真值结果** `some_fn`

### `seqs` · 序列与迭代器（66）

- **生成序列** `count`、`cycle`、`repeat`、`repeatedly`、`iterate`
- **截取与跳过** `take`、`drop`、`rest`、`butlast`、`takewhile`、`dropwhile`
- **取元素** `first`、`second`、`nth`、`last`
- **打乱与计数** `shuffled`、`ilen`
- **映射与筛选** `map`、`lmap`、`filter`、`lfilter`、`remove`、`lremove`
- **保留真值与排除指定项** `keep`、`lkeep`、`without`、`lwithout`
- **拼接** `concat`、`lconcat`、`chain`、`cat`、`lcat`
- **递归展平与映射后拼接** `flatten`、`lflatten`、`mapcat`、`lmapcat`
- **交错、插入间隔与去重** `interleave`、`interpose`、`distinct`、`ldistinct`
- **拆分** `split`、`lsplit`、`split_at`、`lsplit_at`、`split_by`、`lsplit_by`
- **分组与频次** `group_by`、`group_by_keys`、`group_values`、`count_by`、`count_reps`
- **定长分块，丢弃不足一块的尾部** `partition`、`lpartition`
- **分块，保留尾部** `chunks`、`lchunks`
- **按连续相同的键分块** `partition_by`、`lpartition_by`
- **相邻元素与配对** `with_prev`、`with_next`、`pairwise`、`lzip`
- **累积结果** `reductions`、`lreductions`、`sums`、`lsums`、`accumulate`

### `colls` · 容器、字典与嵌套数据（41）

- **空容器与遍历** `empty`、`iteritems`、`itervalues`
- **合并与按键聚合** `join`、`merge`、`join_with`、`merge_with`
- **变换** `walk`、`walk_keys`、`walk_values`
- **筛选与拆分** `select`、`select_keys`、`select_values`、`split_keys`、`compact`
- **判断与查找** `is_distinct`、`all`、`any`、`none`、`one`、`some`
- **构造字典与选择键** `zipdict`、`flip`、`project`、`omit`
- **对齐多个字典的公共键** `zip_values`、`zip_dicts`
- **筛选记录与提取字段** `where`、`lwhere`、`pluck`、`lpluck`
- **读取属性与调用方法** `pluck_attr`、`lpluck_attr`、`invoke`、`linvoke`
- **按路径读取与判断** `get_in`、`get_lax`、`has_path`
- **沿路径复制并修改** `set_in`、`update_in`、`del_in`

### `tree` · 深度优先遍历（4）

- **叶节点** `tree_leaves`、`ltree_leaves`
- **全部节点** `tree_nodes`、`ltree_nodes`

### `strings` · 正则表达式与字符串（9）

- **提取匹配结果** `re_iter`、`re_all`、`re_find`、`re_finder`
- **判断是否匹配** `re_test`、`re_tester`
- **拼接与去除前后缀** `str_join`、`cut_prefix`、`cut_suffix`

### `decorators` · 编写装饰器（5）

- **构造、包装与解包** `decorator`、`wraps`、`unwrap`
- **上下文管理器** `ContextDecorator`、`contextmanager`

### `flow` · 控制执行流程（18）

- **异常处理与空上下文** `raiser`、`ignore`、`silent`、`suppress`、`nullcontext`、`reraise`
- **重试与备选方案** `retry`、`fallback`
- **连续失败保护与节流** `limit_error_rate`、`ErrorRateExceeded`、`throttle`
- **结果处理** `post_processing`、`collecting`、`joining`
- **限制重复执行** `once`、`once_per`、`once_per_args`
- **在指定上下文中执行** `wrap_with`

### `calc` · 缓存与查表（4）

- **记忆结果与限时缓存** `memoize`、`cache`
- **首次查询时建表** `make_lookuper`、`silent_lookuper`

### `objects` · 属性与对象（5）

- **缓存与包装属性** `cached_property`、`cached_readonly`、`wrap_prop`
- **动态修改类或模块** `monkey`
- **延迟初始化** `LazyObject`

### `debug` · 调试与计时（13）

- **打印并原样返回** `tap`
- **跟踪完整调用** `log_calls`、`print_calls`
- **跟踪进入与退出** `log_enters`、`print_enters`、`log_exits`、`print_exits`
- **记录异常** `log_errors`、`print_errors`
- **记录耗时** `log_durations`、`print_durations`、`log_iter_durations`、`print_iter_durations`

### `types` · 类型判断（10）

- **生成类型判断函数** `isa`
- **识别容器** `is_mapping`、`is_set`、`is_seq`、`is_list`、`is_tuple`、`is_seqcoll`、`is_seqcont`
- **判断可迭代对象与迭代器** `iterable`、`is_iter`

### `primitives` · 基本运算与判断（6）

- **判断是否为 None** `isnone`、`notnone`
- **加减一与奇偶判断** `inc`、`dec`、`even`、`odd`

## 仅由子模块公开的名称

以下名称在各自的 `__all__` 中声明，需从对应子模块导入，另计于顶层清单之外。

- `funcy.funcmakers` 的 `make_func`、`make_pred` 将简写转换为函数或判断条件。
- `funcy.typing` 的 `DecoReturning` 描述保留参数签名、改变返回类型的装饰器。

## 第 2/17 步 · 基础用法

在项目根目录运行 [ex01_basic.py](examples_local/ex01_basic.py)。

```bash
python3 -I -B -S examples_local/ex01_basic.py
```

`lfilter(even, numbers)` 筛出偶数，`partial(mul, 2)` 定义翻倍函数。
后两行都用 `lmap` 处理同一组偶数，最后一行用 `compose(inc, double)` 让每个数先翻倍再加一。

实际输出

```text
原始列表 [1, 2, 3, 4, 5, 6]
筛选偶数 [2, 4, 6]
偶数翻倍 [4, 8, 12]
翻倍再加一 [5, 9, 13]
```

## 第 3/17 步 · 按水果分组并汇总箱数

在项目根目录运行 [ex02_more.py](examples_local/ex02_more.py)。

```bash
python3 -I -B -S examples_local/ex02_more.py
```

每条到货记录是一个 `(水果名称, 箱数)` 元组。这里用整数下标代替取项函数。

1. `group_by(0, deliveries)` 按水果名称分组，同一种水果的记录即使不相邻也会归入同一组。
2. `partial(lmap, 1)` 把取箱数的下标固定为 `1`。用 `walk_values` 对每组调用它，
   得到各批次的箱数列表。
3. `totals = walk_values(sum, counts)` 按水果生成新的汇总表，`counts` 仍保留各批次的箱数。
   两者都是 `defaultdict`，脚本打印时用 `dict(counts)` 和 `dict(totals)` 显示普通字典。

脚本中检查分组箱数和总数的两条断言均通过。实际输出如下。

```text
到货记录 [('苹果', 3), ('梨', 2), ('苹果', 4), ('梨', 1)]
各批次箱数 {'苹果': [3, 4], '梨': [2, 1]}
总箱数（按水果） {'苹果': 7, '梨': 3}
```

## 第 4/17 步 · 边界情况

在项目根目录运行 [ex03_edge.py](examples_local/ex03_edge.py)。

```bash
python3 -I -B -S examples_local/ex03_edge.py
```

- **空输入**。`first` 对空列表和首项为 `None` 的列表都返回 `None`。
  要区分这两种情况，可以用 `take(1, items)`，再看结果列表是否为空。
- **特殊字符**。`lfilter` 把字符串当作正则表达式。`.py$` 中的点也能匹配字母
  `x`，因此会选中 `demoxpy`。要匹配字面上的 `.py` 后缀，使用 `r"\.py$"`。
- **无效参数**。`lchunks` 要求分块长度和步长均大于零。脚本传入长度 `0`，
  捕获了预期的 `ValueError`。

全部检查通过，实际输出如下。

```text
first([]) = None, take(1, []) = []
first([None]) = None, take(1, [None]) = [None]
模式 .py$ ['demo.py', 'demoxpy']
模式 \.py$ ['demo.py']
分块长度为 0 ValueError n and step must be positive
```

## 第 5/17 步 · 生成文具店补货清单

在项目根目录运行 [ex04_real.py](examples_local/ex04_real.py)。示例使用五种文具的虚构库存数据。

```bash
python3 -I -B -S examples_local/ex04_real.py
```

1. `where(inventory, active=True)` 筛出在售商品，跳过已停售的旧款笔袋。
2. `restock_item` 用目标库存减去现货和在途数量。铅笔需补 `30 - 8 - 5 = 17` 件。
   橡皮到货后刚好达标，直尺已有余量，这两项都返回 `None`。
3. `lkeep(restock_item, active_items)` 只保留需要补货的条目。
   `sum(pluck("quantity", orders))` 提取并汇总各项补货数量。

清单和总件数的断言均通过。实际输出如下。

```text
文具店补货清单
铅笔 补货 17 件
笔记本 补货 9 件
合计 2 种，26 件
```

## 第 9/17 步 · 配合标准库统计 CSV 销量

在项目根目录运行 [ex05_compose.py](examples_local/ex05_compose.py)。

```bash
python3 -I -B -S examples_local/ex05_compose.py
```

1. `io.StringIO` 把虚构的 CSV 文本包装成内存中的文件，`csv.DictReader` 逐行读出字典。
2. `where(rows, status="已完成")` 筛选已完成的订单，排除已取消的 8 件橡皮。
3. `compose(int, itemgetter("quantity"))` 先用 `operator.itemgetter` 取出数量字段，
   再用 `int` 转成整数。两笔铅笔订单的数量分别是 3 件和 5 件，合计 8 件。
4. `collections.Counter` 按商品累加销量，`most_common()` 按销量从高到低排列。

各商品销量的断言通过，实际输出如下。

```text
已完成订单销量排行
铅笔 8 件
笔记本 4 件
橡皮 2 件
合计 14 件
```

## 第 10/17 步 · 用可选参数整理到站记录

在项目根目录运行 [ex06_options.py](examples_local/ex06_options.py)。

```bash
python3 -I -B -S examples_local/ex06_options.py
```

示例按时间顺序处理两批虚构的到站记录，每条记录包含站名和出发后经过的分钟数。

- `lflatten(batches, follow=is_list)` 只展开列表。默认行为还会展开元组，
  指定 `follow` 可以把站名和时间保留在同一条记录中。
- `ldistinct(records, key=0)` 按元组第 0 项（站名）去重。默认按整个元组比较，
  会保留 B 站的两条记录。指定站名后只保留先读到的 `('B', 5)`。
- `stops = lmap(0, first_visits)` 从去重后的记录中取出站名，得到 `['A', 'B', 'C', 'D']`。
- `lpartition(2, stops)` 的默认步长为 2，只得到 A 到 B 和 C 到 D 两段。
  `lpartition(2, step=1, seq=stops)` 每次向前移动一站，因此也包含 B 到 C 这一段。

断言全部通过，实际输出如下。

```text
默认展平 ['A', 0, 'B', 5, 'B', 7, 'C', 12, 'D', 18]
只展开列表 [('A', 0), ('B', 5), ('B', 7), ('C', 12), ('D', 18)]
各站首次到达 [('A', 0), ('B', 5), ('C', 12), ('D', 18)]
默认分组 [['A', 'B'], ['C', 'D']]
相邻站点 [['A', 'B'], ['B', 'C'], ['C', 'D']]
```

## 内部实现

第 12/17 步从前面的示例追踪到源码。读一个操作时，可以先看它何时读取输入，
再看它需要把哪些数据留到下一次调用。

### 函数参数如何变成可调用对象

[`make_func`](funcy/funcmakers.py#L10) 按类型选择处理方式。`make_pred` 复用同一段逻辑，
并传入 `test=True`。两者都直接返回已有的可调用对象。

| 传入的简写 | 用于映射 | 用于筛选 |
| --- | --- | --- |
| `None` | 原样返回元素 | 用 `bool` 判断真值 |
| 字符串或正则表达式 | `re_finder` 提取匹配结果 | `re_tester` 判断能否匹配 |
| 整数或切片 | `itemgetter` 取项 | 判断所取项的真值 |
| 映射 | 调用 `__getitem__` 查表 | 检查查到的值是否为真 |
| 集合 | 调用 `__contains__` 检查成员关系 | 保留集合中的元素 |

例如，[`map`](funcy/seqs.py#L135) 在创建迭代器时就调用 `make_func`，再把结果交给
内置的 `map`。因此，传入不支持的函数简写会立即抛出 `TypeError`。传入普通字典时，
要等到迭代器读到缺失的键，查表才会抛出 `KeyError`。

### ex05 中的函数组合与执行顺序

1. [`where`](funcy/colls.py#L373) 返回一个 `filter` 迭代器。每读取一行，它用
   `all` 检查各个条件，先检查键是否存在，再比较值。遇到第一项不符合就停止检查该行。
2. [`compose`](funcy/funcs.py#L107) 用 `reduce` 两两合并函数。每合并一次就创建
   一个闭包，调用时先执行右侧函数，再把结果传给左侧。最右侧函数接收原始位置参数和
   关键字参数。没有传入函数时，`compose()` 返回 `identity`。
3. 示例在循环前构造好 `quantity`，只有通过筛选的行才会调用 `quantity(row)`。
   示例中取消的是 8 件橡皮。[本地测试](test_local.py) 另加了数量为“无效”的订单，
   验证已取消的行会被跳过，已完成的行则在执行 `int` 转换时抛出 `ValueError`。

同一模块的 [`curry`](funcy/funcs.py#L42) 用 [`EMPTY`](funcy/primitives.py#L8)
区分用户是否提供了参数个数。省略时，它从 [`get_spec`](funcy/_inspect.py#L101)
返回的具名元组 `Spec` 读取 `max_n`。超过两个参数时，每接收一个值就用
`functools.partial` 固定最左侧参数，递归处理剩余参数。二元函数直接用两层闭包实现。

### ex06 中的展平、去重与滑动窗口

- **展平**。[`flatten`](funcy/seqs.py#L187) 逐项调用 `follow`，成立时用
  `yield from` 递归展开，否则直接产出该项。`follow=is_list` 让站名和时间组成的
  元组保持完整。`lflatten` 再把产出的元素收集到列表中。
- **保序去重**。[`distinct`](funcy/seqs.py#L240) 用集合 `seen` 保存已见过的键。
  `key=0` 转换成 `itemgetter(0)`。第一次读到 B 站时记录键 `"B"` 并产出原元组，
  第二次读到 B 站时跳过。保留哪条记录由输入顺序决定，算法不会比较到站时间。
- **分块**。[`_cut`](funcy/seqs.py#L386) 先检查块长和步长均为正数。
  对列表等序列，`_cut_seq` 从下标 `0, step, 2 * step, ...` 开始切片。
  对迭代器，`_cut_iter` 用列表 `pool` 保存当前窗口。步长小于块长时，保留重叠部分
  并读入新元素。ex06 传入的是列表，实际走切片分支，前两个窗口为 `['A', 'B']` 和 `['B', 'C']`。
  `partition` 丢弃不完整的窗口，`chunks` 则保留它们。

树遍历采用另一种深度优先实现。[`tree_nodes`](funcy/tree.py#L26) 把 `deque` 当栈用，
先压入父层尚未读完的迭代器，再压入子节点集合。下次从右端弹出时先处理子树，
等子树遍历完再回到父层。这样无需递归调用自身。

### 惰性操作需要保存多少数据

设输入有 `n` 项，其中有 `k` 个不同的键。下表按键计算和哈希表操作平均耗时为常数估算。

| 操作 | 保存的数据 | 对使用者的影响 |
| --- | --- | --- |
| [`take(m, seq)`](funcy/seqs.py#L51) | 用 `islice` 读取至多 `m` 项并存入列表 | 可截取无限序列 |
| `distinct` | 集合保存 `k` 个键 | 可逐项产出，额外空间为 O(k) |
| [`group_by`](funcy/seqs.py#L314) | `defaultdict(list)` 保存全部分组 | 读完输入才返回，空间为 O(n) |
| [`count_by`](funcy/seqs.py#L342) | `defaultdict(int)` 只保存计数 | 读完输入才返回，空间为 O(k) |

[`split`](funcy/seqs.py#L258) 的两个迭代器共享一个输入和两个双端队列。以
`split(odd, [2, 4, 1])` 为例，先取第一个奇数时，内部先把 2 和 4 放进偶数队列，
再返回 1。之后读取偶数时用 `popleft()` 依次取出 2 和 4。每项只判断一次，但如果
两边读取速度相差很大，尚未取出的元素可能占用 O(n) 空间。

### 容器重建与嵌套更新

[`walk`](funcy/colls.py#L145) 和 `select` 先通过 `iteritems` 取得元素，再把映射或筛选
结果交给 [`_factory`](funcy/colls.py#L32) 选出的构造函数。普通字典用键值对重建，
字符串用空串拼接，迭代器使用 `iter`。`walk_values` 处理带默认工厂的 `defaultdict`
时，还会把映射函数与原有工厂组合起来。这样，ex02 汇总箱数后，新键的默认值也会
经历从空列表到 `sum([])` 的转换，最终得到 0。

[`update_in`](funcy/colls.py#L311) 沿路径递归，每层用列表切片或字典的 `copy()`
做浅拷贝，到路径末端才调用更新函数。比如更新 `["items", 0, "stock"]` 会复制外层
字典、商品列表和第一条商品记录，其他商品记录仍与原数据共享。因此更新函数若直接
修改传入的可变对象，原数据也可能受影响。

### 装饰器与结果缓存

[`make_decorator`](funcy/decorators.py#L47) 把原函数、位置参数元组和关键字参数字典
装进一个 `Call` 对象。装饰器可以决定何时调用它。例如 [`retry`](funcy/flow.py#L91)
在 `range(tries)` 循环中执行 `call()`，成功就返回，最后一次仍失败则重新抛出异常。
所以 `tries=2` 包括首次调用，最多再试一次。

[`memoize` 和 `cache`](funcy/calc.py#L48) 共用一个包装函数。默认用位置参数元组作键，
有关键字参数时再加入专用标记和 `frozenset(kwargs.items())`，因此关键字顺序不影响命中。
键必须可哈希，也可以用 `key_func` 自定义。命中时直接返回，未命中才调用原函数。

[`CacheMemory`](funcy/calc.py#L80) 在字典中保存 `(值, 到期时间)`，用单调时钟计算期限，
另用两个 `deque` 按写入顺序记录键和到期时间。读到过期项时，`bisect` 找到已过期的
时间范围，再从队首逐项清理。删除前核对当前条目的到期时间，避免旧记录误删后来
写入的同名新值。

## 第 13/17 步 · 中文标签与 Unicode 规范化

在项目根目录运行 [ex07_unicode.py](examples_local/ex07_unicode.py)。

```bash
python3 -I -B -S examples_local/ex07_unicode.py
```

`re_all(r"【([^【】]+)】", text)` 用一个捕获组提取中文方头括号内的标签，
保留汉字和表情符号。7 个标签直接用 `ldistinct` 去重后剩下 6 个，只有重复的
“中文”被合并。还有两组标签的 Unicode 码位不同。

- 全角的 `Ｐｙｔｈｏｎ` 和半角的 `Python` 使用不同的字母码位。
- 两个看起来一样的 `Café`，一个以 `é`（U+00E9）结尾，另一个以
  `e`（U+0065）和组合重音符（U+0301）结尾。

示例用 `lmap(partial(normalize, "NFKC"), tags)` 对每个标签应用标准库的
`unicodedata.normalize`，统一这两组写法。再用 `ldistinct` 按首次出现的顺序去重，
最后用 `str_join` 加上顿号。NFKC 也会合并其他兼容字符，适合这里需要统一写法的标签。

断言全部通过，实际输出如下。

```text
提取标签 中文、Ｐｙｔｈｏｎ、Python、Café、Café、中文、阅读📚
直接去重后 6 个标签
先规范化再去重后 4 个标签
最终标签 中文、Python、Café、阅读📚
```

## 常见坑

- **组合顺序写反**。ex01 的 `compose(inc, double)(2)` 先翻倍再加一，结果是 5。
  调换两个函数后结果是 6。希望按书写顺序执行时，可用 `rcompose(double, inc)`。
- **把字符串当成字段名**。ex02 的 `lmap(1, rows)` 按下标取项，但
  `lmap("quantity", rows)` 会把字符串当作正则表达式。要从字典记录中取该字段，
  可用 ex04 的 `pluck("quantity", rows)`，需要列表时用 `lpluck`。
- **重复读取同一个迭代器**。ex03 用的是列表，可以分别调用 `first` 和 `take`。
  换成 `it = iter([1, 2])` 后，`first(it)` 会取走 1，接着 `take(1, it)` 只能得到 `[2]`。
- **把零也过滤掉**。ex04 的 `lkeep` 会丢弃所有假值，包括 `0` 和空字符串。
  如果零库存有意义，只想排除 `None`，用 `lfilter(notnone, [0, None, 3])` 可得到 `[0, 3]`。
- **在文件关闭后读取数据**。ex05 的 `where` 按需读取 CSV。应在 `with` 块内遍历结果。
  如果要在块外复用筛选结果，可在块内用 `lwhere` 收集成列表。
- **把首次出现当成最早到达**。ex06 的 `key=0` 只比较站名。若先读到 `('B', 7)`，
  再读到 `('B', 5)`，仍会保留前者。要取最早时间，先按时间排序再去重。
- **以为规范化会统一大小写**。ex07 的 NFKC 能把 `Ａ` 转成 `A`，仍会区分 `A` 和 `a`。
  如果标签忽略大小写，可对规范化后的列表使用 `ldistinct(normalized, key=str.casefold)`，
  这样会保留每组中首次出现的写法。

## 第 16/17 步 · 本地测试与示例运行汇总

在项目根目录用 Python 3.12.3 离线运行，加载当前目录的 `funcy/`。
**45 项本地测试全部通过，7 个示例全部运行成功。** 本次没有需要修复的失败项。

| 检查范围 | 运行结果 |
| --- | --- |
| `test_local.py` | 45 项通过，0 失败，0 错误，0 跳过 |
| `examples_local/` 下的 ex01 至 ex07 | 7 个脚本退出码均为 0，共 30 行输出与笔记逐行一致 |

测试按 `unittest` 的测试方法计数，涵盖函数 5 项、序列 12 项、集合 8 项、
错误路径 10 项和示例逻辑 10 项。参数化子用例计入所属方法。
ex03 输出的 `ValueError` 是脚本主动捕获的预期异常。

在项目根目录可用以下命令复跑。

```bash
python3 -E -s -B -S -W error -m unittest -v test_local
for script in examples_local/*.py; do
    python3 -I -B -S "$script" || break
done
```

## 第 17/17 步 · 总结与适用场景

Funcy 适合把反复出现的筛选、转换和汇总步骤写成可复用的小函数。选 API 时，
先看结果要怎么用。以文具店为例，统计销量时每笔订单只读一次，用 `where` 逐行筛选即可。
补货清单还要用于求和、逐项打印和统计品种数，用 `lkeep` 收集成列表就能反复读取。

### 按任务选择工具

| 任务 | 选择与理由 | 示例 |
| --- | --- | --- |
| 复用同一套计算规则 | 用 `partial` 固定参数，用 `compose` 组合步骤 | [翻倍加一](examples_local/ex01_basic.py) |
| 按类别汇总 | 用 `group_by` 收集明细，`walk_values` 逐组求和 | [到货箱数](examples_local/ex02_more.py) |
| 区分空输入和缺失值 | 用 `take(1, items)` 区分 `[]` 和 `[None]` | [边界情况](examples_local/ex03_edge.py) |
| 从记录生成清单 | 用 `where` 选记录，`lkeep` 收集有效结果 | [库存补货](examples_local/ex04_real.py) |
| 逐行统计 CSV | 先筛选再转换字段，用 `Counter` 累加数量 | [销量排行](examples_local/ex05_compose.py) |
| 找出相邻记录 | 用 `lpartition(2, step=1, seq=stops)` 生成重叠窗口 | [到站记录](examples_local/ex06_options.py) |
| 清洗文本标签 | 用 `re_all` 提取，按业务规则规范化后用 `ldistinct` 去重 | [标签清洗](examples_local/ex07_unicode.py) |

### 使用前要确认的条件

- **结果需要保留多少数据**。只统计每类出现的次数时，`count_by` 每个键只存一个计数。
  若要计算每类商品的总件数，还需要累加数量字段。销量示例中，两笔铅笔订单共售出 8 件。
- **输入顺序是否可靠**。`distinct` 保留每个键首次出现的记录。
  若要取每个键对应的最早记录，先确认每组最早的记录排在前面。顺序不确定时可先按时间升序排序。
- **哪些值可以丢弃**。如果 `0` 或空字符串也是有效数据，用 `notnone` 明确筛掉
  `None`。若筛选条件涉及多个字段，可以像补货示例的 `restock_item` 一样，
  把判断写进独立函数，分别测试各个分支。

### 最终测试结果

使用 Python 3.12.3 从当前项目导入 `funcy`，复跑了 [test_local.py](test_local.py)
中的全部 **45 项测试，45 项通过，0 失败，0 错误，0 跳过**。
离线环境缺少 `pytest` 和 `whatever`，仓库原有的 `tests/` 测试未能运行，未计入上述总数。
