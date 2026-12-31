<!--
This Source Code Form is subject to the terms of the Mozilla Public
License, v. 2.0. If a copy of the MPL was not distributed with this
file, You can obtain one at http://mozilla.org/MPL/2.0/.
-->

# bidict 学习笔记

## 第 1 步 · 用途与公开 API

### 解决什么问题

普通 `dict` 能按键查值，但多个键可以对应同一个值。
如果要从元素名查回唯一的元素符号，就得遍历字典，或自己维护一份反向索引。

`bidict` 维护一一对应的键值对，键和值都必须可哈希，且各自唯一。
正向和反向映射共享同一对底层字典，两个方向的查找平均都是 O(1)。
对于可变类型，从任一方向写入，另一方向立即可见。

下面沿用 [README 的快速入门示例](README.rst#quick-start)，再像 [基础示例](examples_local/ex01_basic.py) 一样正向添加氦、反向添加锂。

```python
from bidict import bidict

elements = bidict({'H': 'hydrogen'})
assert elements['H'] == 'hydrogen'
assert elements.inverse['hydrogen'] == 'H'

elements['He'] = 'helium'
assert elements.inverse['helium'] == 'He'
elements.inv['lithium'] = 'Li'
assert elements['Li'] == 'lithium'
assert elements.inverse.inverse is elements
```

### 公开 API 清单

以下按用途整理 [`bidict/__init__.py`](bidict/__init__.py) 显式导出的 24 个名称。

#### 常用类型和函数

| 名称 | 用途 |
| --- | --- |
| `bidict` | 可变双向字典，适合日常增删和双向查找。 |
| `frozenbidict` | 不可变且可哈希，可用作字典的键或集合的元素。 |
| `OrderedBidict` | 可变，正反两向共享键值对的插入顺序，支持手动调整顺序。 |
| `inverted` | 接受映射或键值对可迭代对象，返回逐项产出 `(值, 键)` 的迭代器。 |

三种映射都可以像 `dict` 一样用映射、键值对可迭代对象或关键字参数构造。

- **查询与遍历**支持 `b[key]`、`b.get(key)`、`key in b`、`len(b)`、`iter(b)`、`reversed(b)`。
  `b.inverse` 和简写 `b.inv` 都返回反向映射。
- **视图**包括 `keys()`、`values()`、`items()`。
  值唯一，因此 `values()` 也支持集合运算，迭代时与 `keys()` 逐项对应。
- 用 `copy()` **浅复制**，用 `b | other` **合并**生成新映射。
  所有类型的 `==` 都忽略顺序，需要比较顺序时用 `equals_order_sensitive(other)`。
- **可变类型**支持 `b[key] = value`、`del b[key]`、`setdefault()`、`update()`、`|=`、`pop()`、`popitem()` 和 `clear()`。
  另有下表中的四个写入方法。
- **有序类型**提供 `move_to_end(key, last=True)` 移动指定项，`popitem(last=True)` 移除并返回一项。
  两者默认操作末尾，传入 `last=False` 则操作开头。

#### 重复处理策略

重复写入完全相同的键值对时，映射保持不变。
如果新键和新值分别命中两条不同的旧记录，则按值冲突策略处理。

| 写入方式 | 默认策略 | 仅键冲突 | 值冲突 |
| --- | --- | --- | --- |
| 构造、下标赋值、`update()` | `ON_DUP_DEFAULT` | 替换旧值 | 抛出异常 |
| `put()`、`putall()` | `ON_DUP_RAISE` | 抛出异常 | 抛出异常 |
| `forceput()`、`forceupdate()` | `ON_DUP_DROP_OLD` | 覆盖旧项 | 覆盖冲突的旧项 |

`OnDup` 用 `key` 和 `val` 分别指定两种冲突的处理方式。
枚举 `OnDupAction` 的三个成员也可直接导入，分别为 `RAISE`（抛出异常）、`DROP_OLD`（保留新项）和 `DROP_NEW`（保留旧项）。
第 3 步给 `putall()` 传入 `on_dup=OnDup(key=DROP_OLD, val=DROP_NEW)`，仅键冲突时替换旧值，值冲突时忽略新项。
批量更新因冲突抛出异常时，会撤销本次已写入的项。

#### 异常

- `BidictException` 是库的异常基类，`DuplicationError` 是所有重复冲突异常的基类。
- `KeyDuplicationError` 表示键冲突，`ValueDuplicationError` 表示值冲突。
- `KeyAndValueDuplicationError` 表示键和值分别与两条旧记录冲突，同时继承上述两种异常。

#### 扩展与视图类型

| 名称 | 用途 |
| --- | --- |
| `BidirectionalMapping`、`MutableBidirectionalMapping` | 分别定义双向映射和可变双向映射的抽象接口。 |
| `BidictBase`、`MutableBidict`、`OrderedBidictBase` | 分别提供双向映射、可变操作和有序映射的基础实现。 |
| `BidictKeysView` | 同时继承键视图和值视图，体现正向的值也是反向的键。 |
| `GeneratedBidictInverse` | 动态生成的反向映射类的基类。 |

## 第 2 步 · 双向查找与写入

在项目根目录运行 [基础示例](examples_local/ex01_basic.py)。

```sh
python3 -I -B -S examples_local/ex01_basic.py
```

以下是 Python 3.12.3 的实际输出。

```text
正向查询 H → hydrogen
反向查询 hydrogen → H
正向添加后，反查 helium → He
反向添加后，正查 Li → lithium
```

添加氦时写入正向映射，随后就能通过 `elements.inverse` 查到符号。
添加锂时通过 `elements.inv` 写入反向映射，随后就能用 `elements['Li']` 查到名称。

## 第 3 步 · 用 `putall()` 和 `OnDup` 批量更新货位

[第二个示例](examples_local/ex02_more.py) 用货位作键、水果作值，按顺序处理一批记录。

```python
from bidict import DROP_NEW, DROP_OLD, OnDup, bidict

shelves = bidict({'A1': '苹果'})
incoming = [('A1', '梨'), ('B1', '梨'), ('B2', '葡萄')]
shelves.putall(incoming, on_dup=OnDup(key=DROP_OLD, val=DROP_NEW))
assert shelves == {'A1': '梨', 'B2': '葡萄'}
assert shelves.inverse == {'梨': 'A1', '葡萄': 'B2'}
```

1. `key=DROP_OLD` 允许更新已有货位，A1 的苹果被梨替换。
2. `val=DROP_NEW` 保留梨刚登记的货位 A1，跳过第二条记录 `('B1', '梨')`。
3. B2 和葡萄都没有冲突，第三条记录正常写入。

在项目根目录运行以下命令。

```sh
python3 -I -B -S examples_local/ex02_more.py
```

正向和反向映射的断言均通过，以下是 Python 3.12.3 的实际输出。

```text
原有货位 {'A1': '苹果'}
本批记录 [('A1', '梨'), ('B1', '梨'), ('B2', '葡萄')]
按货位查水果 {'A1': '梨', 'B2': '葡萄'}
按水果查货位 {'梨': 'A1', '葡萄': 'B2'}
```

## 第 4 步 · 空输入、特殊字符与批量写入回滚

在项目根目录运行 [边界情况示例](examples_local/ex03_edge.py)。

```sh
python3 -I -B -S examples_local/ex03_edge.py
```

- `bidict([])` 创建空映射，正反两个方向的条目数都是 0。
- 空字符串、换行符和表情符号都可以作为键。
  反查换行符时用 `repr()` 显示 `'\n'`，方便看清返回值。
- `putall([('🍐', '梨'), ('🍏', '苹果')])` 先写入梨，随后发现“苹果”已对应 🍎。
  默认策略会抛出 `ValueDuplicationError`，同时撤销本批已写入的梨。
  脚本用写入前的两份快照核对正反向映射，确认两者都已恢复。

以下是 Python 3.12.3 的实际输出，所有断言均通过。

```text
空输入的条目数 0
特殊字符映射 {'': '空字符串', '\n': '换行符', '🍎': '苹果'}
反查换行符 '\n'
重复值异常 ValueDuplicationError 苹果
回滚后的正向映射 {'': '空字符串', '\n': '换行符', '🍎': '苹果'}
回滚后的反向映射 {'空字符串': '', '换行符': '\n', '苹果': '🍎'}
```

## 第 5 步 · 快递柜入柜与取件

[快递柜示例](examples_local/ex04_real.py) 用两个柜格和三个虚构包裹模拟满柜后再分配的过程。
每个柜格只能存一个包裹，每个包裹也只能占一个柜格，正好适合用 `bidict` 记录。

- 入柜时，`store()` 先检查包裹是否已经入柜，重复扫码会返回原柜号。
  新包裹用 `occupied.put(locker, parcel)` 登记到第一个空柜。
  满柜时 `store()` 返回 `None`，示例在取件后再次调用它为 P03 分配柜格。
- 盘点时用 `occupied['A01']` 查包裹，取件时用 `occupied.inverse['P01']` 查柜号。
- 确认取件后，`occupied.inverse.pop('P01')` 返回柜号并同步删除两个方向的记录。
  这时 P03 就能使用刚腾出的 A01。

在项目根目录运行以下命令。

```sh
python3 -I -B -S examples_local/ex04_real.py
```

以下是 Python 3.12.3 的实际输出，所有断言均通过。

```text
入柜 P01 → A01
入柜 P02 → A02
柜满，P03 等待入柜
盘点 A01 → P01
查询 P01 → A01
P01 已取件，释放 A01
重试入柜 P03 → A01
```

## 第 9 步 · 用 `csv`、`io` 和 `bidict` 转换站点表

[组合示例](examples_local/ex05_compose.py) 从一段虚构的 CSV 文本读取站点编号和站名，按两个方向查询，再导出以站名为首列的反向索引。

1. `io.StringIO` 把内存中的文本作为文件交给 `csv.DictReader`，按列名读取每行数据。
2. `stations.putall()` 接收逐行生成的 `(站点编号, 站名)`，确保编号与站名一一对应。
   如果两个编号共用同一个站名，默认策略会抛出 `ValueDuplicationError`。
3. `writer.writerow(['站名', '站点编号'])` 先写表头，再用 `writer.writerows(stations.inverse.items())` 把反向映射写到标准输出。
   输出中从表头开始的部分才是 CSV 数据。

在项目根目录运行以下命令。

```sh
python3 -I -B -S examples_local/ex05_compose.py
```

以下是 Python 3.12.3 的实际输出，两项查询断言均通过。

```text
按编号查询 S02 → 星河湾
按站名查询 月光桥 → S03
反向索引 CSV
站名,站点编号
云杉路,S01
星河湾,S02
月光桥,S03
```

## 第 10 步 · 用 `last=False` 操作队首

[打印队列示例](examples_local/ex06_options.py) 用 `OrderedBidict` 将任务编号与文档名一一对应。
正反向映射共享任务顺序，因此只知道文档名也能给任务加急。

| 方法 | 默认 `last=True` | `last=False` |
| --- | --- | --- |
| `move_to_end(key)` | 将指定项移到队尾 | 将指定项移到队首 |
| `popitem()` | 移除并返回队尾项 | 移除并返回队首项 |

调用 `jobs.inverse.move_to_end('校样', last=False)` 后，正向队列的第一项变为 J03。
此时 `jobs.popitem(last=False)` 取出加急的校样，随后 `jobs.popitem()` 从队尾撤回目录。

在项目根目录运行以下命令。

```sh
python3 -I -B -S examples_local/ex06_options.py
```

以下是 Python 3.12.3 的实际输出，所有断言均通过。

```text
初始队列 [('J01', '封面'), ('J02', '目录'), ('J03', '校样')]
校样加急后 [('J03', '校样'), ('J01', '封面'), ('J02', '目录')]
从队首取出打印 ('J03', '校样')
默认从队尾撤回 ('J02', '目录')
剩余队列 [('J01', '封面')]
```

## 第 12 步 · 内部实现

### 两张字典怎样支持双向查询

[`BidirectionalMapping`](bidict/_abc.py) 在 `Mapping` 接口上增加了 `inverse` 属性。
[`BidictBase`](bidict/_base.py) 默认用两张 `dict` 保存同一组对应关系。
每次操作完成后，两张表的长度相等，每一项 `_fwdm[k] = v` 都有对应的 `_invm[v] = k`。
值也要充当字典的键，因此必须可哈希且唯一。

以第 5 步的快递柜为例，令 `b` 表示已占用的柜格。

| 底层字典 | 从 `b` 访问 | 从 `b.inverse` 访问 |
| --- | --- | --- |
| `{'A01': 'P01', 'A02': 'P02'}` | `_fwdm` | `_invm` |
| `{'P01': 'A01', 'P02': 'A02'}` | `_invm` | `_fwdm` |

写入时两张表就已同步，首次访问 `inverse` 时，`_make_inverse()` 才创建反向对象并交换两张表的引用。
所以 `b.inverse.pop('P01')` 先从第二张表取出并删除 `P01 → A01`，再从第一张表删除 `A01 → P01`。
若第二次删除失败，[`MutableBidict._pop()`](bidict/_bidict.py) 会尝试恢复 `P01 → A01`，再抛出异常。

原对象通过 `_inv` 强引用反向对象，反向对象通过 `_invweak` 弱引用原对象，避免形成强引用环。
只要 `b` 仍然存活，`b.inverse.inverse is b` 就成立。
如果只留下反向对象，弱引用失效后也能用共享的两张表重新创建另一方向的对象。

反向对象的**类型**在定义子类时就已确定。
`__init_subclass__()` 触发 `_ensure_inv_cls()`，库自带的类型都以自身作为反向类型。
若自定义子类的两种底层映射类型不同，`_make_inv_cls()` 会动态生成交换了这两种类型的子类。
生成时预先把新类的 `_inv_cls` 指回原类，避免再次触发类初始化时无限递归。

### 写入如何维持一一对应

单条赋值通过 `put()` 写入，批量方法通过 `_update()` 处理输入。
两条路径都先调用 [`_dedup()`](bidict/_base.py#L535) 判断冲突，再按需调用 [`_write()`](bidict/_base.py#L585) 修改两张表。

1. 对新项 `(k, v)`，分别查 `_fwdm.get(k, MISSING)` 和 `_invm.get(v, MISSING)`，得到旧值和旧键。
   专用标记 `MISSING` 能区分查找失败和实际存储的 `None`。
2. 两次查找命中同一条记录时直接跳过。
   仅键冲突时看 `on_dup.key`，值冲突或键和值分别命中两条记录时看 `on_dup.val`。
   [`OnDup`](bidict/_dup.py) 指定的动作决定抛出异常、忽略新项或覆盖旧项。
3. 允许写入时，`_write()` 先清除冲突留下的旧关联，再写入 `k → v` 和 `v → k`。
   若传入的键或值与已有对象相等，写入时沿用已存储的对象，让两张表引用同一个对象。

例如，已有 `{'A': 1, 'B': 2}` 时，`forceput('A', 2)` 同时命中两条记录。
算法先从正向表删除键 `'B'`，从反向表删除键 `1`，再把两边剩下的记录改为 `'A' → 2` 和 `2 → 'A'`。
两条记录由此合并为一条。

### 批量更新如何回滚

[`_update()`](bidict/_base.py#L638) 通常通过 [`iteritems()`](bidict/_iter.py) 逐项读取输入，生成器只需遍历一次。
更新已有映射时，`_write()` 每成功修改一次底层字典，就把对应的撤销操作和参数追加到 `unwrites` 列表。
如果迭代、解包、查重或写入抛出异常，`_update()` 会逆序执行这些操作，再重新抛出异常。

第 4 步的 [特殊字符示例](examples_local/ex03_edge.py) 展示了这个过程。

| 阶段 | 正向表 | 反向表 |
| --- | --- | --- |
| 第一项写入成功 | 新增 `🍐 → 梨` | 新增 `梨 → 🍐` |
| 第二项尝试写入 `🍏 → 苹果` | 尚未写入 | 查到 `苹果 → 🍎`，触发 `ValueDuplicationError` |
| 逆序撤销第一项 | 第 2 个撤销操作删除 `🍐 → 梨` | 第 1 个撤销操作删除 `梨 → 🍐` |

还有两种情况值得留意。
调用 `b.update(b.inverse)` 时，输入和目标共享字典，算法会先保存输入项的快照，避免边读边改。
空映射仅从另一个 `BidictBase` 初始化时，`_init_from()` 可直接复制两张表。
若复制后任一张表的条目数与来源不同，就清空结果，重新逐项检查。

### 有序映射怎样共享顺序

普通 `bidict` 覆盖已有键的值后，正向键的位置保持不变，反向表却会删除旧键并把新键插到末尾。
因此 `b.values()` 用反向表做成员检查，遍历时则按正向表的顺序取值，确保 `zip(b.keys(), b.values())` 与 `b.items()` 逐项对应。

[`OrderedBidictBase`](bidict/_orderedbase.py) 额外维护一条循环双向链表，两个方向共用同一条链表。
哨兵 `_sntl` 连接首尾，普通节点只保存前后链接。
内部的另一个 `bidict`（`_node_by_korv`）将原方向的键与节点一一对应，既能按键找节点，也能在遍历时从节点找回键。
`_bykey` 标明该索引使用当前方向的键还是值。

第 10 步执行 [`jobs.inverse.move_to_end('校样', last=False)`](examples_local/ex06_options.py) 时，先由“校样”找到 J03，再定位节点。
[`move_to_end()`](bidict/_orderedbidict.py#L92) 把节点从原位置摘下，接到哨兵之后。
遍历 `jobs` 时首先得到 J03，遍历 `jobs.inverse` 时首先得到“校样”。
哨兵还保存两个方向各自的版本号，迭代器据此检测遍历期间的变化。
移动节点会更新两个版本号，原地更换一个值则只更新反向的版本号，因为只有反向的键发生了变化。

### 时间与空间开销

以下按默认的 `dict` 存储估算，假设哈希和相等比较的成本为常数。
`n` 表示已有条目数，`m` 表示本批输入条目数。

| 操作 | 平均时间 | 原因 |
| --- | --- | --- |
| 正反查询、取得 `inverse`、检查 `v in b.values()` | O(1) | 直接查表或复用底层字典 |
| 单项写入、删除、移动有序节点 | O(1) | 固定次数的字典操作和局部链接调整 |
| 逐项批量更新 | O(m) | 每项查重并按需写入，撤销记录最多占 O(m) 空间 |
| 完整遍历、浅复制 | O(n) | 需要访问全部条目 |
| 计算 [`frozenbidict`](bidict/_frozen.py) 的哈希 | 首次 O(n)，随后 O(1) | 首次按键值对集合计算与顺序无关的哈希，缓存到 `_hash` |

两张字典合计占 O(n) 空间，反向对象只额外保存常数个引用。
`OrderedBidict` 的链表和节点索引另占 O(n) 空间。

## 第 13 步 · 中文站名与 Unicode 规范化

[中文站名示例](examples_local/ex07_unicode.py) 用站名作键、带声调的拼音作值。
“星河站”的拼音末尾有两种看起来相同的写法。

| 写法 | 末尾的 Unicode 码点 | 整个拼音的码点数 |
| --- | --- | --- |
| `'Xīnghé'` | `é`（U+00E9） | 6 |
| `'Xīnghe\u0301'` | `e`（U+0065）和组合重音符（U+0301） | 7 |

`bidict` 沿用 Python 字符串的相等规则，码点序列不同，直接反查就会失败。
示例写入时用标准库的 `unicodedata.normalize('NFC', text)` 统一拼音写法。
第一次用原始输入反查，`stations.inverse.get(query, '未找到')` 返回默认值。
第二次把输入也规范化为 NFC，再反查就能找到“星河站”。
给同音的“星禾站”登记相同拼音时，`put()` 会抛出 `ValueDuplicationError`，原有记录保持不变。
若要收录这两个站名，拼音就无法唯一标识车站，可以改用站点编号作为反查依据。

在项目根目录运行以下命令。

```sh
python3 -I -B -S examples_local/ex07_unicode.py
```

以下是 Python 3.12.3 的实际输出，所有断言均通过。

```text
中文站名查拼音 星河站 → Xīnghé
已存 Xīnghé（6 个码点），输入 Xīnghé（7 个码点）
直接反查 → 未找到
NFC 规范化后反查 → 星河站
添加同音站名 星禾站 → ValueDuplicationError
```

## 第 15 步 · 常见坑

- **把反向映射当作快照。**
  第 5 步的 `occupied.inverse.pop('P01')` 也会释放正向映射中的柜格。
  只想查柜号时用 `occupied.inverse['P01']`，需要保留操作前的记录时用 `dict(occupied.inverse)`。
- **用 `put()` 替换已有键时遇到异常。**
  下标赋值默认允许同一个键改用尚未占用的值，`put()` 和 `putall()` 默认会抛出 `KeyDuplicationError`。
  需要分别控制键和值冲突时，参考第 3 步的 `OnDup` 配置。
- **混淆跳过一项和回滚整批。**
  第 3 步的 `DROP_NEW` 只跳过 B1，随后继续处理 B2。
  第 4 步的 `ValueDuplicationError` 会让同一次 `putall()` 中已写入的梨也被撤销。
- **先把 CSV 行转成 `dict`，再检查重复编号。**
  转换时相同编号的后一个站名会覆盖前一个，冲突信息随之丢失。
  像第 9 步一样把键值对逐行交给 `putall()`，才能检测同一编号对应不同站名的情况。
- **用 `==` 判断队列是否调序。**
  `OrderedBidict` 的相等比较也忽略顺序。
  第 10 步用 `list(jobs)` 和 `list(jobs.inverse)` 检查两个方向的顺序，也可以用 `equals_order_sensitive()` 比较两份映射。
- **把显示相同的拼音当成相同的字符串。**
  像第 13 步一样，在写入和查询时都做 NFC 规范化。
  两个站名确实同音时，应另外选用唯一编号来区分。

## 第 16 步 · 本地测试与示例运行汇总

在项目根目录使用 Python 3.12.3 离线运行，已确认测试和每个示例都从当前目录的 `bidict/__init__.py` 导入本库。

| 检查范围 | 运行结果 |
| --- | --- |
| [`test_local.py`](test_local.py) | 41 个测试方法全部通过，0 失败、0 错误、0 跳过 |
| [`examples_local/`](examples_local/) 中的 ex01 至 ex07 | 7 个脚本全部正常退出，退出码均为 0 |
| 示例输出 | 共 38 行，与各节记录逐字节一致 |

ex03 和 ex07 都按预期捕获了 `ValueDuplicationError`，并验证了冲突后的映射状态。
本次没有发现需要修复的问题。

## 第 17 步 · 总结与适用场景

选用 `bidict` 前，先确认**从任一端出发，都能唯一确定另一端**。
例如，快递柜既要按柜号盘点包裹，也要按包裹编号找到柜格。
取件时从任一方向删除一次记录，两个方向就会同时更新。
维护两张哈希表需要额外内存，换来两个方向平均 O(1) 的查询和写入时的唯一性检查。

### 按需求选用

| 场景 | 建议 | 关键条件 |
| --- | --- | --- |
| [快递柜分配与取件](examples_local/ex04_real.py) | `bidict` | 柜号与包裹编号一一对应，关系经常变化 |
| 固定的元素符号与名称对照表 | `frozenbidict` | 建好后保持不变，整张表还可作为字典的键 |
| [打印任务加急](examples_local/ex06_options.py) | `OrderedBidict` | 任务编号和文档名各自唯一，按任一方向调序都要同步 |
| 临时交换键和值，逐行导出 | `inverted(mapping)` | 只遍历一次反向键值对，无需维护反向索引 |
| 只按编号查询，或一个拼音对应多个站名 | `dict` 或 `dict[str, set[str]]` | 单向查询用普通字典，同音站名可按拼音分组 |

### 写入前确定冲突规则

导入[站点表](examples_local/ex05_compose.py)时，直接把原始键值对交给 `putall()`，可以在编号或站名冲突时撤销整批写入。
更新[货位](examples_local/ex02_more.py)时，如果允许替换旧货物、同时要求保留先登记的货位，就用 `OnDup(key=DROP_OLD, val=DROP_NEW)`。
使用 `forceput()` 前要确认可以移除冲突记录，因为一次写入可能把两条旧记录合并为一条。

对[中文站名与拼音](examples_local/ex07_unicode.py)，NFC 规范化能统一同一字符的不同编码形式。
如果“星河站”和“星禾站”都需要保留，可以用唯一编号和站名建立双向映射，再用拼音索引保存所有匹配的编号。
