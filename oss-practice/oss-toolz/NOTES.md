# Toolz 学习笔记

## 解决什么问题

处理一批记录时，常常要提取字段、去重、分组、统计，再把结果写进字典。Toolz 把这些常见操作封装成可组合的小函数，减少重复编写的循环和临时变量。它用纯 Python 实现，运行时只依赖标准库。

下面沿用 [README](README.rst) 的词频统计思路，采用[示例 01](examples_local/ex01_basic.py) 的简化写法。先把整段文本转成小写，再按空白拆成单词列表。这个列表可以反复用于计数和分组。README 还会清理单词两端的部分标点，这里保留标点。

```python
from toolz import compose, countby, curry, frequencies, groupby, partitionby

split_words = compose(str.split, str.lower)
words = split_words("Cat ox dog CAT")
by_length = curry(groupby)(len)
groups = by_length(words)

assert frequencies(words) == {"cat": 2, "ox": 1, "dog": 1}
assert groups == {3: ["cat", "dog", "cat"], 2: ["ox"]}
assert countby(len, words) == {3: 3, 2: 1}
assert list(partitionby(len, words)) == [("cat",), ("ox",), ("dog", "cat")]
```

- `curry(groupby)(len)` 先固定分组规则，返回一个等待接收数据的函数。用 `from toolz import curried` 导入后，也可以写成 `curried.groupby(len)`。
- `compose(f, g)(x)` 从右向左执行，结果是 `f(g(x))`。`compose_left(g, f)` 按书写顺序构造同样的函数，`pipe(x, g, f)` 则直接处理给定的值。
- `groupby(key, seq)` 把相同键的所有元素收进同一列表，保留组内顺序，无需预排序。只需每组数量时可用 `countby`，只需每组累计结果时可用 `reduceby`，两者都省去了分组列表。

## 顶层公开 API 清单

按 [包入口](toolz/__init__.py) 和各模块的 `__all__` 整理。以下 71 个可调用名称均可从 `toolz` 直接导入，别名按名称单独计数。

### [functoolz](toolz/functoolz.py) · 函数组合与调用（14）

| API | 用途 |
| --- | --- |
| `curry`, `flip` | 分次传参，或交换二元函数的两个参数 |
| `compose`, `compose_left`, `pipe` | 组合函数或让数据依次通过多个函数 |
| `thread_first`, `thread_last` | 把上一步的结果放在下一次调用的首个或末个参数位置 |
| `identity`, `apply`, `juxt` | 原样返回输入、调用指定函数，或把同一组参数交给多个函数并收集结果元组 |
| `complement`, `do` | 对判断结果取反，或执行副作用后返回原输入 |
| `memoize`, `excepts` | 缓存纯函数的结果，或捕获指定异常并交给处理函数 |

### [itertoolz](toolz/itertoolz.py) · 可迭代对象（36）

| API | 用途 |
| --- | --- |
| `first`, `second`, `nth`, `last` | 按位置取单个元素，`nth` 从 0 开始计数 |
| `take`, `drop`, `tail`, `take_nth` | 取前几项、跳过前几项、取末几项或按步长取样 |
| `peek`, `peekn` | 预览一项或多项，同时返回仍含这些项的迭代器 |
| `get`, `pluck` | 按键或下标取值，分别用于单个对象和一批记录 |
| `remove`, `unique`, `isdistinct`, `isiterable` | 排除满足条件的元素、保留首次出现的元素、判断是否无重复或是否可迭代 |
| `concat`, `concatv`, `mapcat` | 拼接一组可迭代对象、拼接多个参数，或先映射再拼接 |
| `cons`, `interpose`, `interleave` | 在开头添加元素、在相邻项间插入元素或交替取出各序列的元素 |
| `merge_sorted`, `join`, `diff` | 归并已排序的输入、按键连接两组记录或找出对应位置的差异 |
| `groupby`, `reduceby`, `frequencies`, `count` | 按键分组、按键归约、统计每个值的频次或统计总项数 |
| `iterate`, `accumulate` | 从初值反复应用函数生成序列，或逐步输出累计结果 |
| `sliding_window`, `partition`, `partition_all` | 生成重叠窗口或等长分块。末块不足时，`partition` 默认丢弃，也可指定填充值，`partition_all` 保留短块 |
| `topk`, `random_sample` | 取最大的 k 项，或按给定概率独立抽取每一项 |

`take`、`unique` 和 `pluck` 等按需产生结果。处理无限序列时，可先用 `take` 限定范围，再交给需要读完整个输入的 `groupby` 或 `frequencies`。

### [dicttoolz](toolz/dicttoolz.py) · 字典（13）

| API | 用途 |
| --- | --- |
| `merge`, `merge_with` | 合并字典。前者让后面的值覆盖同名键，后者将每个键对应的值列表交给指定函数 |
| `keymap`, `valmap`, `itemmap` | 分别变换键、值或键值对 |
| `keyfilter`, `valfilter`, `itemfilter` | 分别按键、值或键值对筛选条目 |
| `assoc`, `dissoc` | 设置或删除键，返回新字典 |
| `get_in`, `assoc_in`, `update_in` | 沿嵌套路径读取、赋值或用函数更新。写入时复制路径上的字典，其他分支可与原字典共享 |

### [recipes](toolz/recipes.py) · 常用组合（2）

| API | 用途 |
| --- | --- |
| `countby` | 按键计数。开篇的 `countby(len, words)` 得到 `{3: 3, 2: 1}` |
| `partitionby` | 每当键变化就另起一段。开篇的 `partitionby(len, words)` 按词长分出三段，长度为 3 的词分布在首尾两段 |

### 包入口补充的名称（6）

| API | 来源 |
| --- | --- |
| `comp` | `compose` 的别名 |
| `map`, `filter`, `sorted` | Python 内置函数 |
| `partial`, `reduce` | 标准库 `functools` |

## 其他入口

- [`toolz.curried`](toolz/curried/__init__.py) 提供同名接口，支持对常用多参数函数分次传参。例如示例 05 的 `curried.map(float)` 会等待接收温度列。`toolz.curried.operator` 还提供 `add`、`mul` 等运算符的柯里化版本。
- [`toolz.sandbox`](toolz/sandbox/__init__.py) 提供三个实验性接口。`unzip` 将行拆成列迭代器，`fold` 分块归约，`EqualityHashKey` 将原本不可哈希的对象包装成可按相等性比较的哈希键。

## 示例 01 · 基本用法

在项目根目录运行 [ex01_basic.py](examples_local/ex01_basic.py)。

```bash
python3 -B examples_local/ex01_basic.py
```

本次运行的实际输出如下。

```text
单词 ['cat', 'ox', 'dog', 'cat']
按首次出现顺序去重 ['cat', 'ox', 'dog']
词频 {'cat': 2, 'ox': 1, 'dog': 1}
按词长分组 {3: ['cat', 'dog', 'cat'], 2: ['ox']}
各组数量 {3: 3, 2: 1}
```

`unique` 返回迭代器，示例用 `list` 展示去重结果。后续统计仍使用原单词列表，所以 `cat` 计入两次。`valmap(len, groups)` 对每组列表求长度，保留词长作为键。

## 示例 02 · 汇总已付款销量并取前两名

在项目根目录运行 [ex02_more.py](examples_local/ex02_more.py)。

```bash
python3 -B examples_local/ex02_more.py
```

`pipe` 按书写顺序传递数据。`curried.filter` 和 `curried.reduceby` 先接收规则，再接收上一步传来的数据。

1. `curried.filter(lambda order: order["paid"])` 只保留已付款订单。未付款的 8 块橡皮不计入销量。
2. `curried.reduceby("item", add_quantity, init=0)` 按商品名分组，每组从 0 开始累加数量。两笔铅笔订单合计 5 支。
3. `topk(2, totals.items(), key=1)` 按每个 `(商品, 销量)` 元组中索引为 1 的销量降序取前两名。

脚本中核对各商品销量和排名的两条断言均通过，实际输出如下。

```text
已付款销量 {'铅笔': 5, '橡皮': 1, '直尺': 4}
销量前两名 (('铅笔', 5), ('直尺', 4))
```

## 示例 03 · 空输入、特殊字符与缺失字段

在项目根目录运行 [ex03_edge.py](examples_local/ex03_edge.py)。

```bash
python3 -B examples_local/ex03_edge.py
```

脚本捕获并验证了两个预期异常，所有断言均通过。实际输出如下。

```text
空输入提取结果 []
空列表取首项 StopIteration
首条标签 '纸\t笔\n✏'
第二条记录缺键 KeyError '标签'
指定默认值后 ['纸\t笔\n✏', '未标注', '', None]
```

- 空输入时，`pluck` 返回空迭代器，转成列表得到 `[]`。对空列表调用 `first` 会抛出 `StopIteration`。
- `pluck` 保留原字符串。用 `repr` 显示首条标签，可以看清制表符 `\t`、换行符 `\n` 和符号 `✏`。
- `pluck` 按需读取记录。第一次 `next` 成功，第二次才因缺少“标签”键抛出 `KeyError`。指定 `default="未标注"` 后，只有缺键的记录使用默认值，已有的空字符串和 `None` 均原样保留。

## 示例 04 · 文具店补货清单

文具店有三笔待发货订单。示例用虚构数据计算发货前需要补齐的商品和数量，按缺口从大到小排列。库存表中未列出的商品按零库存处理。

在项目根目录运行 [ex04_real.py](examples_local/ex04_real.py)。

```bash
python3 -B examples_local/ex04_real.py
```

实际输出如下。

```text
待发货订单补货清单（按缺口降序）
笔记本 需补 3 件
铅笔 需补 2 件
合计 2 种商品，5 件
```

`merge_with(sum, pending_orders)` 按商品汇总各笔订单的需求量。随后用 `quantity - stock.get(item, 0)` 计算缺口。两笔订单共需 7 支铅笔，库存有 5 支，因此缺 2 支。笔记本未列入库存表，需补齐 3 本。

`valfilter` 只保留大于零的缺口。橡皮刚好够用，直尺有剩余，两者都不会出现在清单中。补货数量和空订单两项断言均通过。

## 示例 05 · 用标准库和 Toolz 统计温室平均温度

在项目根目录运行 [ex05_compose.py](examples_local/ex05_compose.py)。示例使用内存中的模拟 CSV 数据，无需额外文件。

```bash
python3 -B examples_local/ex05_compose.py
```

脚本验证了两个温室的平均值，实际输出如下。

```text
东棚平均温度 21.5 °C
西棚平均温度 20.0 °C
```

1. `io.StringIO` 把文本包装成文件对象，`csv.DictReader` 将每行读成以表头为键的字典。
2. `pipe` 从左向右传递记录。`curried.filter` 先保留状态为 `ok` 的读数，再由 `curried.groupby("zone")` 按温室分组。这样，故障记录中的空字符串就不会传给 `float`。
3. `curried.valmap(average)` 对每组调用同一个函数。读 `compose` 表达式时从右往左看，先用 `curried.pluck("temp_c")` 提取温度列，再用 `curried.map(float)` 转换数值，最后用 `statistics.mean` 求平均值。

## 示例 06 · 用 join 的可选参数核对商品编码

在项目根目录运行 [ex06_options.py](examples_local/ex06_options.py)。

```bash
python3 -B examples_local/ex06_options.py
```

左侧是商品目录，右侧是库存表。两侧都用 `str.casefold` 生成匹配键，因此 `PEN` 和 `pen` 能匹配，结果保留各自的原始写法。

`left_default` 和 `right_default` 指定哪一侧缺少匹配时要填入什么值。显式传入 `None` 会保留对应的未匹配记录。

| 传给 `join` 的可选参数 | 连接方式 | 保留的记录 |
| --- | --- | --- |
| 均省略 | 内连接 | 只保留双方匹配的编码 |
| `right_default=None` | 左外连接 | 保留全部目录编码，库存表缺少的 `RULER` 在右侧补 `None` |
| `left_default=None` | 右外连接 | 保留全部库存编码，目录缺少的 `TAPE` 在左侧补 `None` |
| 两者均设为 `None` | 全外连接 | 同时保留两侧未匹配的编码 |

四组断言均通过，实际输出如下。

```text
内连接（默认） [('PEN', 'pen')]
左外连接（保留全部目录编码） [('PEN', 'pen'), ('RULER', None)]
右外连接（保留全部库存编码） [('PEN', 'pen'), (None, 'TAPE')]
全外连接（保留双方全部编码） [('PEN', 'pen'), (None, 'TAPE'), ('RULER', None)]
```

## 示例 07 · 中文商品标签的 Unicode 去重与计数

在项目根目录运行 [ex07_unicode.py](examples_local/ex07_unicode.py)。

```bash
python3 -B examples_local/ex07_unicode.py
```

示例中的 `tag_key` 先调用 `unicodedata.normalize("NFKC", tag)` 做兼容规范化，再用 `casefold()` 忽略大小写。三组输入展示了这套规则的作用范围。

| 原始标签 | 计数用的键 | 原因 |
| --- | --- | --- |
| `茶具Ａ款`、`茶具A款`、`茶具a款` | `茶具a款` | 全角 `Ａ` 转成半角 `A`，大小写折叠后得到 `a` |
| `Café`、`Cafe\u0301` | `café` | 预组合的 `é` 与 `e` 加组合重音符（U+0301）得到相同的规范化结果 |
| `绿茶`、`綠茶` | `绿茶`、`綠茶` | NFKC 不做简繁转换，这两个标签仍分别计数 |

`unique(tags, key=tag_key)` 保留每组首次出现的原始写法，适合展示。`countby(tag_key, tags)` 用规范化后的键统计全部原始标签。三项断言均通过，实际输出如下。

```text
不同标签数 7 → 4
去重后保留首次写法 ['茶具Ａ款', 'Café', '绿茶', '綠茶']
按规范化后的键计数 {'茶具a款': 3, 'café': 2, '绿茶': 1, '綠茶': 1}
```

## 常见坑

| 示例 | 容易遇到的问题 | 原因与处理方法 |
| --- | --- | --- |
| [01](examples_local/ex01_basic.py) | 同一批单词第二次统计时结果为空 | `unique(words)` 返回的迭代器只能遍历一次。需要保留重复次数时，用原列表 `words` 统计。需要多次使用去重结果时，先保存 `list(unique(words))`。 |
| [02](examples_local/ex02_more.py) | `reduceby` 计算销量时把字典和数字相加 | 省略 `init` 时，每组首条订单会成为初值。示例的 `add_quantity` 需要数字作为累计值，因此要传 `init=0`。 |
| [03](examples_local/ex03_edge.py) | 设置了 `default="未标注"`，仍看到空字符串和 `None` | `pluck` 只在取不到字段时使用默认值。若业务上也把空字符串和 `None` 视为缺失，要单独判断，避免把有效的 `0` 一并替换。 |
| [04](examples_local/ex04_real.py) | 多笔订单合并后，铅笔需求量只有 3 支 | `merge` 会用后值覆盖前值。改用 `merge_with(sum, pending_orders)`，先把 4 和 3 相加，再扣除库存。 |
| [05](examples_local/ex05_compose.py) | 构造组合函数时，`map(float)` 就抛出 `TypeError` | 内置 `map` 和 `toolz.map` 都需要同时传入可迭代对象。用 `curried.map(float)` 先固定转换函数，等 `pluck` 提取温度列后再执行。 |
| [06](examples_local/ex06_options.py) | 想保留全部目录编码，却丢了 `RULER` | 目录在左侧，缺少的是右侧库存记录。传 `right_default=None` 才会保留 `("RULER", None)`。 |
| [07](examples_local/ex07_unicode.py) | 去重后再计数，每个标签的频次都变成 1 | 展示时用 `unique(tags, key=tag_key)`，计数时把原始列表传给 `countby(tag_key, tags)`，这样键 `茶具a款` 对应的三种写法才会合计为 3。 |

## 内部实现

[示例 05](examples_local/ex05_compose.py) 逐行解析 CSV，哪一步需要保留所有有效记录？`pipe` 把过滤后的迭代器交给 `groupby` 时，后者会读完输入，按温室保存所有通过筛选的记录。等分组字典建好，`valmap` 才逐组计算平均值。要判断一段组合代码的内存开销，可以先找出每一步保存了哪些数据。

### 函数如何保存参数和执行顺序

- **分次传参**。[`curried.groupby`](toolz/curried/__init__.py#L70) 由 `toolz.curry(toolz.groupby)` 创建。调用 `curried.groupby("zone")` 后，返回的 [`curry` 对象](toolz/functoolz.py#L197) 用 `functools.partial` 保存原函数、位置参数元组和关键字参数字典。后续绑定会合并参数，新的同名关键字覆盖旧值。
- **判断参数是否齐全**。[`curry.__call__`](toolz/functoolz.py#L303) 先尝试调用，遇到 `TypeError` 才检查签名。对于签名明确、没有 `*args` 的函数，如果 [`bind_partial` 接受当前参数](toolz/functoolz.py#L985)，但 `bind` 检查发现仍缺必填项，就返回新的 `curry` 对象。参数冲突或参数齐全后函数内部抛出的类型错误会继续向外传播。对于接受 `*args` 的函数，只要当前参数能部分绑定，`curry` 就可能把函数内部的类型错误当成缺参。部分内置函数的签名由[导入时建立的注册表](toolz/_signatures.py#L664) 补充。
- **组合与执行**。[`compose(f, g, h)`](toolz/functoolz.py#L652) 构造 [`Compose`](toolz/functoolz.py#L490) 对象，反转函数顺序后保存 `first = h` 和 `funcs = (g, f)`。调用时 `h` 接收原始参数，随后循环把上一步结果作为单个参数传给 `g`、`f`。[`pipe`](toolz/functoolz.py#L699) 则直接按传入顺序循环更新当前值。
- **结果缓存**。[`memoize`](toolz/functoolz.py#L430) 用闭包保存缓存，默认是字典。对简单的一元函数，参数本身就是键。需要纳入关键字参数时，用 `frozenset(kwargs.items())` 消除传参顺序的影响。命中时直接返回，缺键时才计算并写入。默认缓存没有淘汰机制。

### 迭代器何时读取数据

| 操作 | 关键数据结构和算法 | 可观察的行为 |
| --- | --- | --- |
| [`take`](toolz/itertoolz.py#L312) | 用 `itertools.islice` 限定读取范围 | 取前两项后，原迭代器仍能从第三项继续 |
| [`pluck`](toolz/itertoolz.py#L795) | 省略默认值时用 `map` 逐条取值。指定默认值时，生成器调用 [`_get`](toolz/itertoolz.py#L407) 捕获 `KeyError` 和 `IndexError` | 示例 03 到第二次 `next` 才遇到缺键。已有的 `None` 会原样返回 |
| [`unique`](toolz/itertoolz.py#L255) | 用集合 `seen` 记录已见的值或计算出的键，第一次出现时 `yield` 原元素 | 保留首次出现的顺序，集合随不同键的数量增长 |
| [`partition`](toolz/itertoolz.py#L700) | `[iter(seq)] * n` 让 `zip` 的各个参数引用同一个迭代器，每轮连续取出 n 项 | 末块不足时默认丢弃。显式传 `pad=None` 会改用 `zip_longest` 补齐 |
| [`sliding_window`](toolz/itertoolz.py#L675) | `tee` 创建 n 个可独立推进的迭代器，分别预先跳过 0 到 n−1 项，再用 `zip` 同步读取 | 相邻窗口共享 n−1 项。对 `[1, 2, 3]` 取宽度为 2 的窗口，得到 `(1, 2)` 和 `(2, 3)` |

### 分组、计数与归约

[`groupby`](toolz/itertoolz.py#L96) 的关键是 `defaultdict(lambda: [].append)`。每遇到一个新键，工厂都会创建一个新列表，并把绑定到该列表的 `append` 方法存入字典。于是 `d[key(item)](item)` 就能把元素追加到对应组。遍历结束后，源码通过每个绑定方法的 `__self__` 取回列表，装入普通字典。相同键的记录即使不相邻，也会进入同一列表。

假设有 n 条记录、g 个不同的键，取键、哈希和单次聚合的成本均为常数。下列方法都只扫描一次输入，平均耗时为 O(n)，区别在于每组保留的内容。

| 目标 | 实现 | 存储量（含结果） |
| --- | --- | --- |
| 保留组内全部记录 | `groupby` 为每个键保存一个列表 | O(n + g) |
| 只统计每组数量 | [`countby`](toolz/recipes.py#L21) 将 `map(key, seq)` 交给 [`frequencies`](toolz/itertoolz.py#L546)，用 `defaultdict(int)` 累加 | O(g) |
| 只求每组总量 | [`reduceby`](toolz/itertoolz.py#L613) 逐条执行 `d[k] = binop(d[k], item)` | 累计值大小固定时为 O(g) |

示例 02 的 `init=0` 让每个商品从数字 0 开始累计。省略 `init` 时，每组第一条记录本身会成为初值。若累计值需要原地修改，例如向集合添加元素，应传入 `init=set`，让每个新键单独创建集合。传入 `init=set()` 会让各组共用同一个集合。

### join 如何找出未匹配的记录

[`join`](toolz/itertoolz.py#L877) 使用哈希连接。示例 06 中全外连接的输出顺序取决于建立索引和扫描库存的先后顺序。

1. 第一次请求结果时，先用 `groupby` 读完左侧目录，建立索引 `{"pen": ["PEN"], "ruler": ["RULER"]}`。
2. 逐条读取右侧库存。`"pen"` 命中索引，产出 `("PEN", "pen")`。若同一键有多条左侧记录，每条都会配对。`"TAPE"` 未命中，按 `left_default=None` 产出 `(None, "TAPE")`。
3. 指定 `right_default` 时，集合 `seen_keys` 会记录右侧出现过的键。右侧读完后再遍历左侧索引，补出 `("RULER", None)`。这解释了为什么只有目录中出现的商品排在最后。

若左右两侧分别有 L、R 条记录，输出 P 对，按常数时间取键和平均常数时间查表估算，总耗时为 O(L + R + P)。左侧索引需要 O(L) 空间。指定 `right_default` 时还要为右侧每个不同的键留出空间。

### 字典合并与嵌套更新

- [`merge`](toolz/dicttoolz.py#L19) 在新字典上按顺序调用 `update`，因此后值覆盖前值。[`merge_with`](toolz/dicttoolz.py#L58) 复用与 `groupby` 相同的列表收集方式。示例 04 中，两笔铅笔订单先组成 `[4, 3]`，再交给 `sum` 得到 7。此时会暂存所有待合并的值。
- [`get_in`](toolz/dicttoolz.py#L303) 用 `reduce(operator.getitem, keys, coll)` 沿路径逐层取值。遇到缺键、下标越界或类型不匹配时，默认返回 `default`，设置 `no_default=True` 则重新抛出原异常。
- [`update_in`](toolz/dicttoolz.py#L279) 先浅复制根字典，再循环复制路径上的各层字典，缺失的层级用 `factory()` 创建。到达末端后写入 `func(旧值)` 或 `func(default)`。复制成本取决于沿途各层的条目数之和。路径以外的分支仍与原字典共享对象，若回调原地修改可变的旧值，原字典也会看到变化。

## 总结与适用场景

Toolz 适合处理由列表、字典和迭代器组成的数据。选函数时，先确定最终要保留什么。以温室读数为例，过滤故障记录后，要回看每条读数就用 `groupby`，只关心每个温室有多少条有效读数就用 `countby`。如果只需要平均温度，可以用 `reduceby` 分别累计各温室的读数之和与读数条数，最后相除。这样即使读数增加，每个温室也只需保存两个数。

| 适用场景 | 做法 | 对应示例 |
| --- | --- | --- |
| 清洗文本并统计频次 | 先明确哪些写法应视为同一项。用 `unique` 保留展示用的原文，用 `frequencies` 或 `countby` 统计原始输入 | [词频](examples_local/ex01_basic.py)、[中文标签](examples_local/ex07_unicode.py) |
| 按商品计算销量或补货量 | 对逐行到达的订单用 `reduceby` 累加。每笔订单已经是商品到数量的字典时，可用 `merge_with(sum, ...)` 合并 | [销量排名](examples_local/ex02_more.py)、[补货清单](examples_local/ex04_real.py) |
| 从记录中提取字段并校验 | 先过滤无效记录，再用 `pluck` 提取字段。分别处理缺键、空值和格式错误 | [缺失字段](examples_local/ex03_edge.py)、[温室读数](examples_local/ex05_compose.py) |
| 核对两个来源的数据 | 用相同规则生成匹配键，再用 `join` 配对。需要找出双方遗漏时，显式设置两侧的默认值 | [商品编码核对](examples_local/ex06_options.py) |

**复用处理步骤时**，用 `curry` 固定规则，再用 `compose` 或 `compose_left` 组合成可重复调用的函数。**处理当前这批数据时**，用 `pipe` 按执行顺序写出各步。

**处理大输入时**，先检查每一步会在内存中留下什么。`unique` 会记住所有已见的键，`join` 会为整个左侧输入建立索引。对持续到达的数据，可用 `partition_all` 分批统计。若要跨批次去重或计算总量，还需要保留已见的键或合并各批的统计结果。

## 本地测试与示例运行汇总

在项目根目录使用 Python 3.12.3 离线运行，导入当前项目的 `toolz/` 包。测试数按 `unittest` 的测试方法统计，同一方法中的多组 `subTest` 参数计为一项。环境中未安装 `pytest`，库自带的 pytest 测试套件未运行。

| 检查范围 | 运行结果 |
| --- | --- |
| [test_local.py](test_local.py) | 50 项测试全部通过，0 失败、0 错误、0 跳过 |
| [examples_local/](examples_local/) 下的示例 01–07 | 7 个脚本均以状态码 0 退出，标准错误输出为空 |
| 示例输出核对 | 25 行实际输出与各示例章节的记录逐行一致 |

示例 03 打印的 `StopIteration` 和 `KeyError` 均为脚本捕获并验证的预期异常。本次没有需要修复的失败。

在项目根目录可用以下命令重新运行测试和示例。

```bash
python3 -B -E -S -m unittest -v test_local
for script in examples_local/*.py; do
    python3 -I -S -B "$script"
done
```
