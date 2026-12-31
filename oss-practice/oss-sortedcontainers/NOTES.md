# sortedcontainers 学习笔记

## 解决什么问题

当数据频繁增删，又需要随时按顺序遍历、取第几个元素或查询某个区间时，反复调用 `sorted()` 会重复排序。`sortedcontainers` 提供纯 Python 容器，在更新时自动维护顺序，无需编译 C 扩展。

`SortedList` 把数据分成多个有序子列表，先用二分查找定位子列表，再在其中查找或插入。`SortedDict` 用 `dict` 存键值对，另用有序列表维护键的顺序。`SortedSet` 用 `set` 去重和判断成员关系，用有序列表支持按位置访问。

## 公开 API

根据 [README.rst](README.rst) 和 [包入口的 `__all__`](src/sortedcontainers/__init__.py)，可从 `sortedcontainers` 直接导入以下 8 个名称。

| 名称 | 用途 |
| --- | --- |
| `SortedList` | 有序列表，保留重复值 |
| `SortedKeyList` | `SortedList` 的子类，按排序函数的返回值排列原始元素 |
| `SortedListWithKey` | `SortedKeyList` 的兼容别名 |
| `SortedDict` | 按字典键排序的映射，同一个键只保留最后写入的值 |
| `SortedKeysView` | `d.keys()` 返回的键视图 |
| `SortedItemsView` | `d.items()` 返回的键值对视图 |
| `SortedValuesView` | `d.values()` 返回的值视图，顺序由对应的字典键决定 |
| `SortedSet` | 有序集合，元素唯一，支持索引和切片 |

### 通用操作与有序查询

列表、字典和集合都支持 `len()`、`in`、`iter()`、`reversed()`、`copy()` 和 `clear()`。以下查询对列表和集合操作元素，对字典操作键。

- `index(value, start=None, stop=None)` 查找指定范围内第一次出现的位置，找不到时抛出 `ValueError`。
- `bisect_left(value)` 和 `bisect_right(value)` 分别返回相同排序值左侧和右侧的插入位置。`bisect` 是 `bisect_right` 的别名。
- `islice(start=None, stop=None, reverse=False)` 按位置返回迭代器，包含起点，不含终点。
- `irange(minimum=None, maximum=None, inclusive=(True, True), reverse=False)` 按值域返回迭代器，默认包含两端。`None` 表示该端不限。

只读属性 `key` 表示排序函数，值为 `None` 时直接比较元素或字典键。使用排序函数时，还可用 `bisect_key_left`、`bisect_key_right`（别名 `bisect_key`）和 `irange_key` 直接传入排序函数的结果。例如，`SortedList(["bbb", "a", "cc"], key=len).irange_key(1, 2)` 依次产出 `"a"` 和 `"cc"`。

参与排序的值必须可比较，存放期间排序关系应保持稳定。字典键和集合元素还须可哈希，且哈希值保持不变。

### [SortedList 与 SortedKeyList](src/sortedcontainers/sortedlist.py)

- `SortedList(iterable=None, key=None)` 传入排序函数时会创建 `SortedKeyList`。也可直接用 `SortedKeyList(iterable=None, key=identity)`，默认函数返回元素本身。
- `add(value)` 插入一个元素，`update(iterable)` 批量加入，`count(value)` 统计出现次数。
- `discard(value)` 和 `remove(value)` 每次删除一个匹配项。元素不存在时，前者忽略，后者抛出 `ValueError`。`pop(index=-1)` 按位置删除并返回元素。
- 支持索引、切片、按位置或切片删除、`+`、`+=`、`*`、`*=` 和序列的字典序比较。切片返回普通列表。
- 按位置赋值、`append`、`extend`、`insert` 和原地 `reverse` 会抛出 `NotImplementedError`。替换元素可先删除再用 `add` 插入。

### [SortedDict 与三种视图](src/sortedcontainers/sorteddict.py)

- `SortedDict` 接受映射、键值对序列或关键字参数。排序函数必须放在第一个位置参数，如 `SortedDict(len, {"bbb": 1, "a": 2})`。`key=...` 会写入名为 `"key"` 的字典项。
- 按键读写用 `d[k]`、`d[k] = v`、`del d[k]`、`get`、`setdefault`、`update`、`pop`。另有 `fromkeys`、合并运算 `|`、`|=`，以及映射比较 `==`、`!=`。
- `peekitem(index=-1)` 按排序位置查看 `(键, 值)`，`popitem(index=-1)` 同时删除该项。默认取末项，传入 `0` 取首项。
- `keys()`、`items()`、`values()` 返回随字典变化的动态视图，支持索引、切片、`index` 和 `count`。对视图执行 `del view[i]` 或切片删除会同步删除原字典中的条目。键视图和键值对视图还支持集合运算。已弃用的 `iloc` 可用 `keys()` 替代。

### [SortedSet](src/sortedcontainers/sortedset.py)

- `SortedSet(iterable=None, key=None)` 按元素去重。支持 `add`、`discard`、`remove`、`pop(index=-1)`、索引、切片及按位置或切片删除。`count` 返回 0 或 1，`remove` 在元素不存在时抛出 `KeyError`。
- `isdisjoint`、`issubset`、`issuperset` 分别判断是否不相交、是否为子集、是否为超集。大小比较也按集合包含关系判断。
- `union`、`intersection`、`difference`、`symmetric_difference` 分别求并集、交集、差集、对称差集，对应 `|`、`&`、`-`、`^`。
- 对应的原地操作为 `update`、`intersection_update`、`difference_update`、`symmetric_difference_update`，也可写作 `|=`、`&=`、`-=`、`^=`。

## 示例 01 · 基本用法

[ex01_basic.py](examples_local/ex01_basic.py) 将同一组数字分别放入列表和集合，再加入 `2`。两者都会自动排序，列表保留两个 `1`，集合只保留一个。字典按键排列，因此第一项是键为 `'a'` 的条目。

在项目根目录运行 `python3 -I -B -S examples_local/ex01_basic.py`，脚本从本地 `src/` 导入库。实际输出如下。

```text
SortedList([1, 1, 2, 3, 4])
1 出现的次数为 2
SortedDict({'a': 30, 'b': 20, 'c': 10})
按键排序的第一项为 ('a', 30)
SortedSet([1, 2, 3, 4])
集合中的最大值为 4
```

## 示例 02 · 按长度排序和范围查询

[ex02_more.py](examples_local/ex02_more.py) 用 `SortedList(..., key=len)` 创建 `SortedKeyList`。`irange_key` 接收长度作为查询边界，返回的迭代器依次产出原始单词。

- `irange_key(2, 4)` 默认包含两端，因此会选中长度为 4 的 `tree`。
- `irange_key(2, 4, inclusive=(True, False), reverse=True)` 保留长度为 2 的 `go`，排除长度为 4 的 `tree`，并逆序遍历结果。长度相同的 `sun` 和 `sky` 也会交换先后顺序。

在项目根目录运行 `python3 -I -B -S examples_local/ex02_more.py`，两条查询结果的断言均通过。实际输出如下。

```text
按长度排序 ['a', 'go', 'sun', 'sky', 'tree', 'cloud']
长度在 [2, 4] 内 ['go', 'sun', 'sky', 'tree']
长度在 [2, 4) 内，逆序 ['sky', 'sun', 'go']
```

## 示例 03 · 边界情况

[ex03_edge.py](examples_local/ex03_edge.py) 验证了以下行为。

- 空列表的 `irange(1, 3)` 返回空迭代器，`pop()` 抛出 `IndexError`。对空字典调用 `peekitem()` 和 `popitem()` 分别抛出 `IndexError` 和 `KeyError`。
- 对排好序的 `[1, 2, 2, 2, 3]`，`bisect_left(2)` 和 `bisect_right(2)` 分别返回 1 和 4。切片 `[1:4]` 恰好取出全部三个 `2`。
- 删除不存在的 `9` 时，集合的 `discard` 保持集合不变。使用 `remove` 时，集合抛出 `KeyError`，列表抛出 `ValueError`。
- 在默认排序方式下，字符串 `'2'` 无法与整数比较，向整数列表中添加它会抛出 `TypeError`。

在项目根目录运行 `python3 -I -B -S examples_local/ex03_edge.py`，所有断言和预期异常检查均通过。实际输出如下。

```text
空列表的范围查询结果 []
空列表 pop() IndexError
空字典 peekitem() IndexError
空字典 popitem() KeyError
索引区间 [1, 4) 内的元素 [2, 2, 2]
集合 discard(9) 后 [1, 2, 3]
集合 remove(9) KeyError
列表 remove(9) ValueError
整数列表加入字符串 TypeError
```

## 示例 04 · 仓库发货队列

[ex04_real.py](examples_local/ex04_real.py) 用四笔模拟订单安排当天发货。`SortedDict` 按发货截止时间排列批次，`queue.setdefault(deadline, []).append(order_id)` 让同批订单保留接单顺序。

每轮发货时，`peekitem(0)` 查看最早一批的截止时间。若该批已到期，`popitem(0)` 就取出并移除整批订单。到 10:00 时，最后加入的加急订单 D04 最先发货，恰好在 10:00 到期的 B02 和 A01 随后按接单顺序发货。11:30 到期的 C03 留在队列中。

在项目根目录运行 `python3 -I -B -S examples_local/ex04_real.py`，发货顺序、剩余订单和同一时刻重复取单的断言均通过。实际输出如下。

```text
初始发货队列
  10:00  B02、A01
  11:30  C03
加入加急订单 D04 后
  09:45  D04
  10:00  B02、A01
  11:30  C03
10:00 本轮发货顺序 D04、B02、A01
剩余发货队列
  11:30  C03
```

## 示例 05 · 滑动窗口中位数

[ex05_compose.py](examples_local/ex05_compose.py) 用 9 个模拟响应耗时计算滑动窗口中位数。第 5 次读数到达后首次输出结果。从第 6 次起，每次先用 `window.popleft()` 取出最早的读数，再加入新读数。`collections.deque` 保存到达顺序，`SortedList` 通过 `remove()` 和 `add()` 维护大小顺序。每次输出的列表按到达顺序排列，中位数取自有序列表的 `ordered[2]`。

第 6 次读数到达时，窗口里原有两个 `20`。移除最早的一个并加入 `23` 后，另一个 `20` 仍在窗口中，中位数从 21 ms 变为 22 ms。

在项目根目录运行 `python3 -I -B -S examples_local/ex05_compose.py`，5 个窗口的结果均与标准库 `statistics.median()` 一致。实际输出如下。

```text
第 5 次  最近 5 次 [20, 22, 20, 80, 21]  中位数 21 ms
第 6 次  最近 5 次 [22, 20, 80, 21, 23]  中位数 22 ms
第 7 次  最近 5 次 [20, 80, 21, 23, 24]  中位数 23 ms
第 8 次  最近 5 次 [80, 21, 23, 24, 22]  中位数 23 ms
第 9 次  最近 5 次 [21, 23, 24, 22, 19]  中位数 22 ms
```

## 示例 06 · SortedDict 的排序函数与负索引

[ex06_options.py](examples_local/ex06_options.py) 用字符串批次号作键、库存数量作值，演示如何指定排序函数、逆序查询和按位置移除批次。

- `SortedDict(int, ...)` 把排序函数放在第一个位置。批次号按数值排序，所以 `'2'` 排在 `'10'` 前面，原键仍是字符串。
- `islice(start=-3, reverse=True)` 先选取末尾三个键，再逆序遍历，得到批次号最大的三批。
- `popitem(index=-2)` 按字典原有的升序移除倒数第二项。上一步的逆序遍历不改变字典顺序。

在项目根目录运行 `python3 -I -B -S examples_local/ex06_options.py`，4 项断言均通过。实际输出如下。

```text
按批次号数值排序 ['1', '2', '3', '10', '12']
批次号最大的三批 ['12', '10', '3']
移出的批次及数量 ('10', 40)
剩余批次 ['1', '2', '3', '12']
```

## 示例 07 · 中文排序与 Unicode 规范化

[ex07_unicode.py](examples_local/ex07_unicode.py) 用茶名演示 `SortedList` 的默认顺序。Python 逐个比较 Unicode 码点，所以“乌龙茶”排在“白茶”前面。查询 `irange('红茶', '绿茶', inclusive=(True, False))` 时，起点“红茶”包含在内，终点“绿茶”排除在外。

两种写法的 `Café` 看起来相同，末尾却分别是单个码点 `U+00E9` 和两个码点 `U+0065 U+0301`。`SortedSet(names, key=nfc)` 用规范化结果排序，仍按原字符串判断是否重复。先对每个名称调用 `unicodedata.normalize('NFC', name)` 再放入集合，两种写法就会合并为一项。

在项目根目录运行 `python3 -I -B -S examples_local/ex07_unicode.py`，4 项断言均通过。实际输出如下。

```text
茶名默认顺序 ['乌龙茶', '白茶', '红茶', '红茶拿铁', '绿茶']
从红茶到绿茶（不含绿茶） ['红茶', '红茶拿铁']
Café U+0043 U+0061 U+0066 U+00E9
Café U+0043 U+0061 U+0066 U+0065 U+0301
仅用 NFC 排序时的条目数 2
先做 NFC 规范化再去重 ['Café']
```

## 常见坑

| 对应示例 | 容易出错的地方 | 如何处理 |
| --- | --- | --- |
| 01 | 给 `SortedList` 调用 `append()` 或按下标赋值会抛出 `NotImplementedError` | 单个元素用 `add()`，批量添加用 `update()`。替换时先删除旧值，再加入新值 |
| 02 | 同样传入 `2, 4`，按位置和按长度查询会得到不同结果 | `words.islice(2, 4)` 取下标 2、3 的 `sun`、`sky`。`words.irange_key(2, 4)` 按长度查询，默认还包含两端的 `go` 和 `tree`。用 `irange()` 时应传原始单词，如 `words.irange('go', 'tree')` |
| 03 | 删除缺失元素时，`SortedList.remove()` 抛出 `ValueError`，`SortedSet.remove()` 抛出 `KeyError` | 允许元素缺失时，两种容器都可用 `discard()` |
| 04 | 空字典上调用 `peekitem(0)` 会抛出 `IndexError`，调用 `popitem(0)` 会抛出 `KeyError` | 像 `take_due()` 一样，先用 `while queue and ...` 检查队列是否有订单 |
| 05 | 用 `ordered.pop(0)` 会移除最小值。第 7 次读数到达前，最小值是 `20`，最早的读数却是 `22` | 用 `window.popleft()` 确定过期值，再用 `ordered.remove(oldest)` 只删除一份 |
| 06 | `SortedDict(key=int)` 会创建名为 `'key'` 的字典项。用 `int` 排序也不会把原键转成整数 | 用 `SortedDict(int, ...)` 指定排序函数。移除前用 `stock['10']` 查库存，用 `stock.peekitem(-2)` 按位置查看批次 |
| 07 | 仅传入 `key=nfc` 时，两个写法不同但规范等价的字符串仍会各占一项 | 需要合并时，先规范化再去重，例如 `SortedSet(nfc(name) for name in names)` |

## 内部实现

### SortedList 如何存放数据

[`SortedList`](src/sortedcontainers/sortedlist.py#L87) 把元素存入一组有序的 Python 列表。每个子列表称为一块，前一块的末值小于或等于后一块的首值。因此，按顺序遍历所有块就能得到完整的有序序列。单次插入通常只需移动一个块内的元素。

| 内部字段 | 保存的内容 | 用途 |
| --- | --- | --- |
| `_lists` | 各块中的元素 | 存储和遍历数据 |
| `_maxes` | 每块的最大值 | 按值查找时先定位块 |
| `_len`、`_load` | 元素总数、每块的目标长度 | 直接返回长度，控制分块规模 |
| `_index`、`_offset` | 各块长度及其分组总和、叶节点起始下标 | 在全局下标与块内位置之间换算 |

`_load` 默认为 1000。为便于观察，下面用内部方法 [`sl._reset(4)`](src/sortedcontainers/sortedlist.py#L156) 将示例列表 `sl` 的目标块长调为 4。块号和下标都从 0 开始。注意三个 `4` 分布在两个块里。

```text
块号       0             1             2              3
_lists    [1, 2, 3, 4]  [4, 4, 5, 6]  [7, 8, 9, 10]  [11, 12]
_maxes     4             6             10             12
块长       4             4             4              2
```

### 按值查找与按位置查找

**按值查找**时，先在 `_maxes` 上二分，再在选中的块内二分。上例中，[`bisect_left(4)`](src/sortedcontainers/sortedlist.py#L1085) 找到第 0 块内的下标 3，返回全局下标 3。`bisect_right(4)` 跳过最大值等于 4 的第 0 块，找到第 1 块内的下标 2，返回全局下标 `4 + 2 = 6`。所以切片 `sl[3:6]` 正好取出全部三个 `4`。

**按位置查找**需要知道前面各块共有多少元素。[`_build_index()`](src/sortedcontainers/sortedlist.py#L626) 从块长开始，逐层将相邻节点两两求和，再把树按层存入一个列表。上例的树形结构如下。

```text
           14           全部元素数
         /    \
        8      6        相邻两块的长度之和
       / \    / \
      4   4  4   2      各块长度

_index = [14, 8, 6, 4, 4, 4, 2]
_offset = 3
```

- [`_pos(9)`](src/sortedcontainers/sortedlist.py#L533) 从根向下找。左半部分有 8 个元素，向右走并减去 8，余下的下标 1 落在第 2 块。于是 `sl[9]` 就是 `_lists[2][1]`，值为 `8`。
- [`_loc(2, 1)`](src/sortedcontainers/sortedlist.py#L454) 从叶节点向上走。每次从右子树回到父节点时，加上左子树的元素数，最终得到全局下标 `1 + 8 = 9`。

位置索引按需构建。直接读取 `sl[0]` 或 `sl[-1]` 可以跳过建树。[`irange()`](src/sortedcontainers/sortedlist.py#L994) 用二分查找确定两个端点的块号和块内下标，`islice()` 则按位置确定端点。两者都交给 [`_islice()`](src/sortedcontainers/sortedlist.py#L931) 逐块产出元素。例如 `irange(4, 6, inclusive=(True, False))` 依次产出 `4, 4, 4, 5`，整个查询无需构建 `_index`。

### 增删时如何维护分块

- **插入**时，[`add()`](src/sortedcontainers/sortedlist.py#L193) 用 `bisect_right` 选块，再用 `insort` 把新值插到相等值右侧。新值大于或等于全局最大值时，直接追加到末块。块长超过 `2 * _load` 时，`_expand()` 在 `_load` 处拆分。对上例连续调用五次 `sl.add(4)`，第 1 块就会从 4 个元素增至 9 个，随即拆成长度为 4 和 5 的两块。
- **删除**时，[`_delete()`](src/sortedcontainers/sortedlist.py#L400) 移除指定位置的元素。若还有其他块，且当前块长度降到 `_load // 2` 或以下，就与前一块合并。首块与后一块合并。合并后再次调用 `_expand()`，检查是否需要拆分。
- **维护索引**时，增删操作会同步更新 `_len` 和 `_maxes`。若没有拆分或合并，已建好的位置索引只需沿叶节点到根的路径更新计数。拆分或合并会清空 `_index`，下次需要时再重建。
- **批量更新**时，[`update()`](src/sortedcontainers/sortedlist.py#L261) 先排序新数据。对非空列表，若新元素数至少是原长度的四分之一，就合并新旧数据、排序并重新分块。较小的批次逐个调用 `add()`。

二分查找减少了比较次数，块内插入仍需移动元素，拆分和合并还会移动外层列表中的引用。因此源码将单次增删的 `O(log n)` 标为近似复杂度。

### SortedKeyList 如何处理相同的排序键

传入排序函数时，`SortedList.__new__` 创建 [`SortedKeyList`](src/sortedcontainers/sortedlist.py#L1594)。它在 `_lists` 中保存原始元素，在一一对应的 `_keys` 中缓存排序键，`_maxes` 保存每块最大的排序键。插入、删除、拆分和合并都会同步调整这两组列表。

例如用 `key=len` 排列 `['sun', 'sky']` 时，两者的排序键都是 3。查询 `'sea' in words` 时，[`__contains__`](src/sortedcontainers/sortedlist.py#L1801) 先二分定位键 3 的左边界，再逐个比较同键的原始字符串，必要时跨块继续查找。本例返回 `False`。如果大量元素的排序键相同，这一步可能需要线性扫描。

### SortedDict 和 SortedSet 如何复用有序列表

| 容器 | 哈希表的职责 | 有序列表 `_list` 的职责 |
| --- | --- | --- |
| [`SortedDict`](src/sortedcontainers/sorteddict.py#L97) | 继承 `dict` 存储键值对，按键取值 | 只排列字典键，支持按位置取键、按键范围遍历 |
| [`SortedSet`](src/sortedcontainers/sortedset.py#L97) | 用 `_set` 去重、判断成员关系和计算集合运算 | 排列唯一元素，支持索引、切片和范围遍历 |

两者都把 `bisect_left`、`irange`、`islice` 等方法绑定到内部有序列表。示例 06 的 [`popitem(index=-2)`](src/sortedcontainers/sorteddict.py#L392) 先从 `_list` 弹出键 `'10'`，再从字典取出并删除对应的值 `40`。覆盖已有键的值时，键的位置不变。字典的三个动态视图也按同一份键列表定位，所以值视图始终跟随键的顺序。

[`SortedSet.add()`](src/sortedcontainers/sortedset.py#L320) 先查询 `_set`，只有新元素才写入两处。按位置 `pop()` 时先从 `_list` 取出元素，再从 `_set` 移除它。两类容器的内部 `_check()` 都会检查有序列表本身、两处的长度以及成员是否一致。
