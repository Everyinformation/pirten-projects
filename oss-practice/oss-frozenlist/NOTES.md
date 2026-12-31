# frozenlist 学习笔记

## 解决的问题

`frozenlist` 提供一个类似内置 `list` 的可变序列，用于先收集和修改元素，再把序列冻结为只读、可哈希的值。`FrozenList` 实现了 `collections.abc.MutableSequence` 的序列接口。调用 `freeze()` 后，任何修改操作都会抛出 `RuntimeError`，此时对象可以作为字典键或集合元素使用。冻结是单向的，源码没有提供解冻操作。

包同时提供两条实现路径：

- `frozenlist._frozenlist` 中的 Cython 实现是可用时优先使用的加速实现。
- `frozenlist.__init__` 中的 Python 实现是兼容实现，也以 `PyFrozenList` 的名字保留。设置 `FROZENLIST_NO_EXTENSIONS`，或无法导入扩展时，`FrozenList` 使用这条路径。

## 公开 API

### 模块名称

- `frozenlist.FrozenList`：默认的 `FrozenList` 类。可用时指向 Cython 实现，否则指向 Python 实现。支持泛型写法，例如 `FrozenList[int]`。
- `frozenlist.PyFrozenList`：Python 实现的类名，与 Python 版本的 `FrozenList` 为同一对象。
- `frozenlist.__version__`：包版本字符串。

`__all__` 明确导出 `FrozenList` 和 `PyFrozenList`。源码中可能出现的 `CFrozenList` 是加载 Cython 扩展时使用的内部别名，不在 `__all__` 中。

### `FrozenList` 构造与状态

- `FrozenList(items=None)`：从可迭代对象复制元素创建序列；省略参数时创建空序列。
- `frozen`：只读布尔属性，表示对象是否已经冻结。
- `freeze()`：将对象设为冻结状态，返回 `None`，不能解冻。

### 序列操作

- `obj[index]` 和 `obj[start:stop:step]`：读取元素或切片。
- `obj[index] = value`、`obj[start:stop] = values`：冻结前替换元素或切片。
- `del obj[index]`、`del obj[start:stop]`：冻结前删除元素或切片。
- `len(obj)`、迭代、反向迭代、`value in obj`：读取序列内容。
- `obj[index]`、`obj <= other` 等比较操作：按列表元素顺序进行比较。
- `repr(obj)`：显示冻结状态和元素，例如 `<FrozenList(frozen=False, [1, 2])>`。

### 修改与查询方法

冻结前可使用以下列表式操作：

- `append(item)`、`extend(items)`、`insert(pos, item)`
- `remove(item)`、`pop(index=-1)`、`clear()`、`reverse()`
- `obj += items`
- `index(item)`、`count(item)`

冻结后上述修改操作以及索引赋值、切片赋值和删除都会抛出 `RuntimeError`，错误信息为 `Cannot modify frozen list.`。

### 哈希与复制

- `hash(obj)`：只允许对冻结对象计算哈希，哈希值基于元素元组。未冻结时抛出 `RuntimeError`，错误信息为 `Cannot hash unfrozen list.`。
- `copy.copy(obj)`：创建包含同样元素的新 `FrozenList`，并保留原对象的冻结状态。
- Cython 实现还提供 `copy.deepcopy(obj, memo)`，会深复制元素并保留冻结状态。

## 基础示例运行记录

示例文件为 `examples_local/ex01_basic.py`。在仓库根目录运行以下命令，`PYTHONPATH=.` 确保导入当前目录中的源码包：

```bash
PYTHONPATH=. python3 examples_local/ex01_basic.py
```

本次实际输出为：

```text
created: <FrozenList(frozen=False, [1, 2])>, frozen=False
after append: <FrozenList(frozen=False, [1, 2, 3])>
after freeze: <FrozenList(frozen=True, [1, 2, 3])>, frozen=True
hashable: True
append after freeze: RuntimeError: Cannot modify frozen list.
```

## 第二个示例运行记录

`examples_local/ex02_more.py` 使用 `PyFrozenList` 从生成器创建序列，演示索引赋值、切片读取以及 `copy.copy()` 产生独立副本。运行命令如下：

```bash
PYTHONPATH=. python3 examples_local/ex02_more.py
```

本次实际输出为：

```text
from iterable: <FrozenList(frozen=False, ['red', 'green', 'blue'])>
after index assignment: <FrozenList(frozen=False, ['red', 'lime', 'blue'])>
slice: ['red', 'lime']
original: <FrozenList(frozen=False, ['red', 'lime', 'blue'])>
copy after append: <FrozenList(frozen=False, ['red', 'lime', 'blue', 'yellow'])>
frozen states: original=True, copy=False
```

## 边界示例运行记录

`examples_local/ex03_edge.py` 演示空输入、特殊字符以及异常输入。异常输入包括把整数作为构造参数，以及访问空序列的索引 `0`。运行命令如下：

```bash
PYTHONPATH=. python3 examples_local/ex03_edge.py
```

本次实际输出为：

```text
empty: <FrozenList(frozen=False, [])>, length=0, frozen=False
empty after freeze: <FrozenList(frozen=True, [])>, hashable=True
special characters: <FrozenList(frozen=False, ['line\nbreak', '雪', 'quote: \' \" \\ '])>
non-iterable constructor: TypeError: 'int' object is not iterable
empty index: IndexError: list index out of range
```

## 真实场景示例运行记录

`examples_local/ex04_real.py` 模拟 HTTP 请求缓存。请求方法、路径和排序后的查询参数被组装成 `FrozenList`，冻结后作为字典键。另一个参数顺序不同但内容相同的请求可以命中缓存，之后的修改尝试会失败。运行命令如下：

```bash
PYTHONPATH=. python3 examples_local/ex04_real.py
```

本次实际输出为：

```text
request key: <FrozenList(frozen=True, ['GET', '/users', 'lang=zh', 'page=1'])>
cache hit: {'status': 200, 'body': 'cached users'}
same key: True
same hash: True
attempted key mutation: RuntimeError: Cannot modify frozen list.
```

## 标准库组合示例运行记录

`examples_local/ex05_compose.py` 使用标准库 `itertools.chain` 组合流水线步骤，并使用 `functools.lru_cache` 缓存冻结后的流水线编译结果。内容相同的第二个冻结序列可以复用缓存。运行命令如下：

```bash
PYTHONPATH=. python3 examples_local/ex05_compose.py
```

本次实际输出为：

```text
pipeline: <FrozenList(frozen=True, ['authenticate', 'rate_limit', 'handler'])>
compiled: authenticate -> rate_limit -> handler
equivalent result: authenticate -> rate_limit -> handler
cache: CacheInfo(hits=1, misses=1, maxsize=2, currsize=1)
```
