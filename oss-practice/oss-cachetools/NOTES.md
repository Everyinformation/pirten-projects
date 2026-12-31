# cachetools 学习笔记

## 项目用途与 Python 版本

根据 [README.rst](README.rst)，cachetools 提供有容量上限的可变映射和记忆化装饰器。
缓存可以按不同策略淘汰条目。装饰器让函数和方法复用相同缓存键对应的结果，减少重复计算或网络请求。
例如，README 用 `@cached(cache={})` 保存斐波那契数列的中间结果，用 `TTLCache` 将天气数据缓存 10 分钟。

[pyproject.toml](pyproject.toml) 声明 `requires-python = ">= 3.11"`，即最低要求为 **Python 3.11**。
项目采用 `src/` 布局，包目录是 `src/cachetools/`。

## 公开 API

以下按 8.0.5 版三个公开模块的 `__all__` 列出全部 19 个导出名称。

### `cachetools`（10 个）

| 名称 | 用途 |
| --- | --- |
| `Cache` | 缓存基类，默认按条目数计算容量，可用 `getsizeof` 自定义大小计算方式。 |
| `FIFOCache` | 先进先出，优先淘汰最早插入的条目。 |
| `LFUCache` | 优先淘汰使用次数最少的条目，次数相同时淘汰最久未使用的条目。 |
| `LRUCache` | 优先淘汰最久未使用的条目。 |
| `RRCache` | 随机选择要淘汰的条目。 |
| `TTLCache` | 为每个条目设置相同的存活时长，清理过期条目后若仍需空间，按 LRU 淘汰。 |
| `TLRUCache` | 用 `ttu(key, value, now)` 逐条计算过期时间，空间不足时也按 LRU 淘汰。 |
| `cached` | 缓存函数调用结果。 |
| `cachedmethod` | 缓存方法调用结果，可根据实例选择缓存。 |
| `CacheInfo` | `cache_info()` 返回的统计信息，包含 `hits`、`misses`、`maxsize` 和 `currsize`。 |

### `cachetools.func`（5 个）

这些函数装饰器的用法与标准库的 `functools.lru_cache` 相近。

| 名称 | 缓存策略 |
| --- | --- |
| `fifo_cache` | 先进先出 |
| `lfu_cache` | 最少使用次数优先淘汰 |
| `lru_cache` | 最久未使用优先淘汰 |
| `rr_cache` | 随机淘汰 |
| `ttl_cache` | 存活时长限制与 LRU 淘汰 |

### `cachetools.keys`（4 个）

| 名称 | 缓存键生成方式 |
| --- | --- |
| `hashkey` | 根据位置参数和关键字参数生成键。 |
| `methodkey` | 与 `hashkey` 相同，但忽略方法的首个参数 `self`。 |
| `typedkey` | 在 `hashkey` 的基础上加入参数类型。 |
| `typedmethodkey` | 忽略 `self`，并加入其余参数的类型。 |

## 本地导入验证

在仓库根目录运行以下命令。`PYTHONPATH=src` 将源码目录加入模块搜索路径，`-B` 禁止写入字节码文件。

```bash
PYTHONPATH=src python3 -B - <<'PY'
import platform
from pathlib import Path

import cachetools
from cachetools import func, keys

source = Path(cachetools.__file__).resolve()
assert source == Path("src/cachetools/__init__.py").resolve()
print("Python", platform.python_version())
print("cachetools", cachetools.__version__, source.relative_to(Path.cwd()))
for module in (cachetools, func, keys):
    for name in module.__all__:
        getattr(module, name)
    print(module.__name__, len(module.__all__))
PY
```

实际输出如下。

```text
Python 3.12.3
cachetools 8.0.5 src/cachetools/__init__.py
cachetools 10
cachetools.func 5
cachetools.keys 4
```

验证通过，退出码为 0。路径断言确认导入的是本仓库源码，三个模块声明的 19 个导出名称均可访问。

## Cache 基类的容量与缺失键

[`Cache` 的实现](src/cachetools/__init__.py) 继承自 `MutableMapping`，支持用 `cache[key] = value` 写入、`cache[key]` 读取和 `del cache[key]` 删除条目。

### 容量如何计算

- `maxsize` 是容量上限，构造时传入负数会触发 `ValueError`。恰好达到上限时仍可保留所有条目。
- `currsize` 是当前所有值占用的容量之和。默认每个值占 1 个单位，因此 `currsize == len(cache)`，覆盖已有键不会增加容量。
- `getsizeof(value)` 决定一个值占多少容量。默认实现返回 1，基类在这种情况下直接计数，跳过函数调用。传入 `getsizeof=len` 后，字符串按字符数计量。缓存只在写入时计算并记录大小，原地修改可变值可能使记录失准。

写入时，如果单个值的大小超过 `maxsize` 或小于 0，缓存会在淘汰任何条目之前抛出 `ValueError`。
如果只是总容量将超限，缓存会反复调用 `popitem()` 腾出空间。基类不保证淘汰顺序。
例如，容量上限为 5 时，两个长度为 2 的字符串共占 4 个单位。再写入长度为 4 的新值时，移除一个旧值后仍需 6 个单位，因此两个旧值都会被淘汰。

### 缺失键如何处理

读取不存在的 `cache[key]` 时，`__getitem__` 会调用 `__missing__(key)`，默认抛出 `KeyError(key)`。
子类可以重写 `__missing__` 来计算并返回结果。若希望下次命中，还需显式执行 `self[key] = value`。
`cache.get(key, default)` 会先检查键是否存在，缺失时直接返回默认值，跳过 `__missing__`。

### 运行示例

在仓库根目录运行 [ex01_basic_cache.py](examples_local/ex01_basic_cache.py)。

```bash
PYTHONPATH=src python3 -B examples_local/ex01_basic_cache.py
```

本次运行的断言全部通过。示例通过比较写入前后的键来确定淘汰了哪一项，本次输出如下。

```text
读取 a = 1
更新后 a = 10，容量 2/2
写入 c 前的键 ['a', 'b']，写入后 ['b', 'c']，淘汰 ['a']
读取已淘汰的键触发 KeyError('a')
用 get 读取同一个键，返回“未命中”
按字符数计量，2 条，容量 4/5
写入 wxyz 后的键 ['z']，容量 4/5
```

## FIFOCache 的淘汰顺序

在仓库根目录运行 [ex02_fifo.py](examples_local/ex02_fifo.py)。

```bash
PYTHONPATH=src python3 -B examples_local/ex02_fifo.py
```

两轮都用 `FIFOCache(maxsize=3)`，依次写入 `a`、`b`、`c` 填满缓存。
第一轮直接写入新键，第二轮在每次写入前先读取最早插入的键。
示例比较每次写入前后的键，得到以下结果。

| 新写入的键 | 第一轮淘汰 | 第二轮写入前读取 | 第二轮淘汰 | 两轮写入后剩余的键 |
| --- | --- | --- | --- | --- |
| `d` | `a` | `a = 1` | `a` | `b, c, d` |
| `e` | `b` | `b = 2` | `b` | `c, d, e` |
| `f` | `c` | `c = 3` | `c` | `d, e, f` |

两轮的淘汰顺序均为 **a → b → c**，所有断言通过。第二轮刚读过 `a`，写入 `d` 时仍然先淘汰了 `a`。
这说明 `FIFOCache` 遵循先进先出规则，读取不会改变淘汰顺序。
根据 [FIFOCache 的实现](src/cachetools/__init__.py)，给已有键重新赋值会将它移到淘汰队列末尾。

## LRUCache 与 FIFOCache 的区别

在仓库根目录运行 [ex03_lru.py](examples_local/ex03_lru.py)。

```bash
PYTHONPATH=src python3 -B examples_local/ex03_lru.py
```

两种缓存的容量都是 3。依次写入 `a`、`b`、`c` 后，只读取一次 `a`，再连续写入 `d`、`e`、`f`。本次运行的断言全部通过。

| 写入的键 | LRU 淘汰 | LRU 剩余键 | FIFO 淘汰 | FIFO 剩余键 |
| --- | --- | --- | --- | --- |
| `d` | `b` | `a, c, d` | `a` | `b, c, d` |
| `e` | `c` | `a, d, e` | `b` | `c, d, e` |
| `f` | `a` | `d, e, f` | `c` | `d, e, f` |

**LRU 按最近使用时间淘汰。** 读取 `a` 后，`a` 成为最近使用的键，`b` 成为最久未使用的键。
因此写入 `d` 时，`b` 被淘汰，`a` 得以保留。此后没有再读取 `a`，直到写入 `f` 时它才被淘汰。实测淘汰顺序为 **b → c → a**。

**FIFO 按插入顺序淘汰。** 读取 `a` 不会改变它的位置，写入 `d` 时就会淘汰 `a`。实测淘汰顺序为 **a → b → c**。

示例用 `list(cache)` 查看剩余的键。表中键的排列反映插入顺序，实际淘汰顺序通过比较每次写入前后的键得到。
遍历 `cache.items()` 或 `cache.values()` 会读取每个值，进而改变 LRU 的使用顺序。

## LFUCache 按使用次数淘汰

在仓库根目录运行 [ex04_lfu.py](examples_local/ex04_lfu.py)。

```bash
PYTHONPATH=src python3 -B examples_local/ex04_lfu.py
```

先向 `LFUCache(maxsize=3)` 写入 `a`、`b`、`c`，再依次读取它们 20 次、5 次和 1 次。
根据 [LFUCache 的实现](src/cachetools/__init__.py)，首次写入计为 1 次使用，每次读取命中再加 1。
因此写入 `d` 前，三个键的累计使用次数分别为 21、6 和 2。虽然最后读到的是 `c`，它的使用次数仍然最少，预计会被淘汰。

实际输出如下。

```text
a 读取 20 次，含首次写入共使用 21 次
b 读取 5 次，含首次写入共使用 6 次
c 读取 1 次，含首次写入共使用 2 次
最后读取的是 c，预计写入 d 时淘汰 c
实际淘汰 ['c']，剩余键 ['a', 'b', 'd']
```

**结果符合预期。** 写入 `d` 时淘汰了刚读过的 `c`，保留了使用更频繁的 `a` 和 `b`，两项断言均通过。
只有多个键并列最低频时，`LFUCache` 才会从中淘汰最久未使用的键。

## RRCache 的随机淘汰分布

在仓库根目录运行 [ex05_rr.py](examples_local/ex05_rr.py)。

```bash
PYTHONPATH=src python3 -B examples_local/ex05_rr.py
```

每轮新建一个 `RRCache(maxsize=3)`，依次写入 `a`、`b`、`c` 填满缓存，再写入 `d`。
[`RRCache.popitem()`](src/cachetools/__init__.py) 默认用 `random.choice` 从三个旧键中随机选出一个淘汰，每个键被选中的概率都是 1/3。
示例每轮都检查是否恰好淘汰一个旧键、保留新键 `d`，且缓存中仍有 3 个键。

每次启动脚本时，在 3000 轮实验开始前调用一次 `random.seed(42)`。这样各轮会依次使用同一随机序列。
如果在每轮开始时都重设相同种子，面对相同的候选键就会反复选中同一个键。

在 Python 3.12.3 下连续运行脚本 3 次，所有断言通过，三次输出完全一致。以下是单次运行的结果。

```text
随机种子 42，共 3000 轮
前 10 轮淘汰的键 c a a c b a a a c a
a 被淘汰 959 次，占 31.97%
b 被淘汰 1017 次，占 33.90%
c 被淘汰 1024 次，占 34.13%
```

三个键的淘汰次数合计 3000 次，各自占比都接近 1/3，符合随机选择的预期。
固定种子让这组结果可以在相同环境下复现，三次运行重复了同一组样本。

## TTLCache 到期即失效，条目按需清理

在仓库根目录运行 [ex06_ttl.py](examples_local/ex06_ttl.py)。

```bash
PYTHONPATH=src python3 -B examples_local/ex06_ttl.py
```

示例用 `now = [0]` 和 `TTLCache(maxsize=2, ttl=5, timer=lambda: now[0])` 设置假时钟。
直接修改 `now[0]` 就能推进时间，无需调用 `sleep()`。实际输出如下。

```text
t=0 写入 a
t=2 写入 b
t=4 读取 a = 1
t=5 读取 a 触发 KeyError，仍能读取 b = 2
t=5 expire() 移除 [('a', 1)]
t=7 len(cache) = 0，随后 expire() 返回 []
```

- **到期即失效。** `a` 在 `t=0` 写入，`t=4` 读取成功，读取没有延长它的有效期。到了 `t=5`，`"a" in cache` 已为假，直接读取也会触发 `KeyError`。晚两步写入的 `b` 仍可读取。
- **过期条目采用惰性清理。** `a` 已经无法读取，但随后调用 `expire()` 仍能移除并返回 `[('a', 1)]`。这说明时间推进和读取失败都没有删除该条目。
- **查询长度会触发清理。** `t=7` 时 `b` 也到期了。此时先调用 `len(cache)` 得到 0，再调用 `expire()` 就返回空列表。

所有断言均通过。查看 [源码](src/cachetools/__init__.py) 可知，写入条目、调用 `popitem()`、读取 `currsize` 或调用 `repr(cache)` 也会触发过期清理。

## TLRUCache 与 TTLCache 的有效期

在仓库根目录运行 [ex07_tlru.py](examples_local/ex07_tlru.py)。

```bash
PYTHONPATH=src python3 -B examples_local/ex07_tlru.py
```

两种缓存共用一个假时钟，在 `t=10` 同时写入商品名称、库存和价格。
`TTLCache(ttl=5)` 给每个键相同的存活时长，因此三个键都在 `t=15` 到期。
`TLRUCache` 每次写入时调用 `ttu(key, value, now)`，可根据键、值和当前时间确定每个条目的**到期时刻**。
本例按键选择存活时长，让变化较快的库存更早失效。

```python
LIFETIMES = {"name": 8, "stock": 2, "price": 5}


def ttu(key, value, now):
    return now + LIFETIMES[key]
```

例如，库存的存活时长是 2，`ttu` 返回的到期时刻是 `10 + 2 = 12`。各时刻实测仍可用的键如下。

| 假时钟 | TLRUCache | TTLCache |
| --- | --- | --- |
| `t=11` | `name`、`stock`、`price` | `name`、`stock`、`price` |
| `t=12` | `name`、`price` | `name`、`stock`、`price` |
| `t=15` | `name` | 无 |
| `t=18` | 无 | 无 |

四个时间点的断言均通过。`TLRUCache` 中的库存、价格和名称分别在 `t=12`、`t=15` 和 `t=18` 到期。
两种缓存都采用惰性清理，清理过期条目后若仍需腾出空间，都会按 LRU 淘汰最久未使用的条目。

## hashkey、typedkey 和 methodkey 如何区分参数

在仓库根目录运行 [ex08_keys.py](examples_local/ex08_keys.py)。

```bash
PYTHONPATH=src python3 -B examples_local/ex08_keys.py
```

示例先分别传入 `1`、`1.0` 和 `True`，用 `dict.fromkeys()` 统计生成的键在字典中占几项。
调用 `methodkey` 时额外传入同一个实例作为 `self`。随后固定参数为 `1`，用两个不同的 `object()` 实例比较 `make_key(first, 1)` 和 `make_key(second, 1)`。

| 函数 | 依次传入三个值时生成的键 | 字典条目数 | 更换实例后键是否相等 |
| --- | --- | --- | --- |
| `hashkey` | `(1,)`、`(1.0,)`、`(True,)` | 1 | 否 |
| `typedkey` | `(1, int)`、`(1.0, float)`、`(True, bool)` | 3 | 否 |
| `methodkey` | `(1,)`、`(1.0,)`、`(True,)` | 1 | 是 |

所有断言通过。表中的差异来自 [keys.py](src/cachetools/keys.py) 对参数值、类型和实例的处理方式。

- `hashkey` 在没有关键字参数时直接返回位置参数元组。Python 中 `1 == 1.0 == True`，三个单元素元组也相等，因此共用一个缓存条目。
- `typedkey` 将参数的类型对象加入键。表中的 `int`、`float` 和 `bool` 是三个不同的类型，因此三个值可以分别缓存。关键字参数也区分类型，示例验证了 `typedkey(x=1) != typedkey(x=True)`。
- `methodkey` 忽略第一个位置参数 `self`，其余参数按 `hashkey` 的规则处理。如果多个实例共用一个缓存，且结果依赖实例状态，就要注意相同参数会命中同一个条目。

三个函数都会先按名称排序关键字参数。示例也验证了 `hashkey(x=1, y=2) == hashkey(y=2, x=1)`。

## 用 @cached 验证缓存命中和清空

在仓库根目录运行 [ex09_cached.py](examples_local/ex09_cached.py)。

```bash
PYTHONPATH=src python3 -B examples_local/ex09_cached.py
```

示例用 `@cached(cache=LRUCache(maxsize=2), info=True)` 装饰 `square(n)`，并在函数体内将计数器 `calls` 加 1。
命中时装饰器直接返回缓存结果，只有实际执行平方计算时，`calls` 才会增加。

当前版本支持 `info=True`。启用后，`square.cache_info()` 返回 `CacheInfo`，记录命中次数 `hits`、未命中次数 `misses`、容量上限 `maxsize` 和当前占用 `currsize`。
本次运行中 `maxsize` 始终为 2，其余数据如下。

| 操作 | 返回值 | 底层累计执行次数 | hits | misses | currsize |
| --- | --- | --- | --- | --- | --- |
| `square(3)` | 9 | 1 | 0 | 1 | 1 |
| `square(3)` | 9 | 1 | 1 | 1 | 1 |
| `square(4)` | 16 | 2 | 1 | 2 | 2 |
| `square(3)` | 9 | 2 | 2 | 2 | 2 |
| `square.cache_clear()` | `None` | 2 | 0 | 0 | 0 |
| `square(3)` | 9 | 3 | 0 | 1 | 1 |

**前 4 次调用只执行了 2 次计算。** 第 2 次和第 4 次调用都命中了 `square(3)` 的缓存，返回 9，底层计数保持不变。
`square.cache_clear()` 清空了条目并重置命中和未命中统计，独立的 `calls` 计数器仍为 2。
清空后再次调用 `square(3)` 发生未命中，底层累计执行次数增至 3。所有断言通过。

## 用 @cachedmethod 为每个实例独立缓存

在仓库根目录运行 [ex10_cachedmethod.py](examples_local/ex10_cachedmethod.py)。

```bash
PYTHONPATH=src python3 -B examples_local/ex10_cachedmethod.py
```

cachetools 8.0.5 的 `@cachedmethod` 用于实例方法，不支持与 `@classmethod` 叠加。
示例在 `Product.__init__` 中为每个商品创建一个 `self.cache = LRUCache(maxsize=2)`，
再用 `@cachedmethod(lambda self: self.cache, info=True)` 装饰实例方法 `total(self, quantity)`。

商品 A 的单价为 2，商品 B 的单价为 5。两者调用 `total(3)` 时，默认的 `methodkey` 忽略 `self`，生成的键都是 `(3,)`。
由于 `lambda self: self.cache` 取出各自的缓存，同一个键可以在 A 中保存总价 6，在 B 中保存总价 15。

| 操作 | 实例 | 总价 | 方法体累计执行次数 | hits | misses |
| --- | --- | --- | --- | --- | --- |
| 首次调用 | A | 6 | 1 | 0 | 1 |
| 首次调用 | B | 15 | 1 | 0 | 1 |
| 重复调用 | A | 6 | 1 | 1 | 1 |
| 重复调用 | B | 15 | 1 | 1 | 1 |
| 只清空 A 后再次调用 | A | 6 | 2 | 0 | 1 |
| 只清空 A 后再次调用 | B | 15 | 1 | 2 | 1 |

**两个实例的缓存和统计相互独立。** 执行 `a.total.cache_clear()` 后，只有 A 的缓存和命中统计被清空。
再次调用时，A 重新计算，B 继续命中，B 的方法体累计只执行了 1 次。所有断言通过。

## 用 getsizeof 按字符串长度计算容量

在仓库根目录运行 [ex11_getsizeof.py](examples_local/ex11_getsizeof.py)。

```bash
PYTHONPATH=src python3 -B examples_local/ex11_getsizeof.py
```

示例使用 `FIFOCache(maxsize=10, getsizeof=len)`。每个值占用的容量为 `len(value)`，键的长度不计入容量。
`len(cache)` 表示条目数，`currsize` 表示所有字符串值的总字符数，上限为 10。选用 FIFO 方便核对超限时淘汰了哪些键。

| 操作 | 剩余键 | len(cache) | currsize | 容量变化 |
| --- | --- | --- | --- | --- |
| 初始状态 | 无 | 0 | 0 | 空缓存 |
| 写入 `a="cat"` | `a` | 1 | 3 | 0 + 3 |
| 写入 `b="hi"` | `a, b` | 2 | 5 | 3 + 2 |
| 覆盖 `b="bird"` | `a, b` | 2 | 7 | 5 − 2 + 4 |
| 写入 `c="dog"` | `a, b, c` | 3 | 10 | 7 + 3，恰好满载 |
| 写入 `d="orange"` | `c, d` | 2 | 9 | 10 − 3 − 4 + 6 |
| 尝试写入 `e="x" * 11` | `c, d` | 2 | 9 | 抛出 `ValueError`，容量不变 |
| 覆盖 `d="ox"` | `c, d` | 2 | 5 | 9 − 6 + 2 |
| 删除 `c` | `d` | 1 | 2 | 5 − 3 |

**总容量将超限时，可能需要淘汰多个条目。** 写入长度为 6 的 `"orange"` 时，先淘汰 `a` 只能腾出 3 个单位，再淘汰 `b` 才能放下新值。最终保留 `"dog"` 和 `"orange"`，共占 9 个单位。

**单个值超过上限时，缓存直接拒绝写入。** 长度为 11 的值触发了 `ValueError("value too large")`，原有两个键和 `currsize` 均保持不变。所有断言通过。

## 缓存边界行为

[tests_local.py](tests_local.py) 对 `Cache`、`FIFOCache`、`LFUCache`、`LRUCache`、`RRCache`、`TLRUCache` 和 `TTLCache` 复用同一组边界测试。两种带过期时间的缓存都使用假时钟。

| 场景 | 实测行为 |
| --- | --- |
| `maxsize=0`，按默认大小计量 | 可以创建缓存。每个值占 1 个单位，写入时抛出 `ValueError`，缓存仍为空。 |
| `maxsize=0, getsizeof=len`，写入空字符串 | 写入成功，`len(cache) == 1`，`currsize == 0`。 |
| `maxsize=3, getsizeof=len`，写入 `"abcd"` | 新增键和覆盖已有键都会抛出 `ValueError`。原有的 `a="ab"`、`b="c"` 均保留，`currsize` 仍为 3。 |
| 访问不存在的键 | `cache[key]`、`del cache[key]` 和不带默认值的 `cache.pop(key)` 都抛出 `KeyError`。`cache.get(key, 42)` 返回 42，缓存保持为空。 |
| 在空缓存上调用 `popitem()` | 抛出 `KeyError`，条目数和 `currsize` 仍为 0。 |

在仓库根目录运行本地测试和完整的 `unittest` 测试集。

```bash
PYTHONPATH=src python3 -B -m unittest -v tests_local
PYTHONPATH=src python3 -B -m unittest discover -q
```

本次新增 35 个边界测试，7 种缓存各 5 个。本地 58 个测试全部通过，包含本地测试在内的完整测试集共 558 个，也全部通过。

## 用 timeit 对比两种 LRU 函数缓存

[bench.py](examples_local/bench.py) 用两种方式缓存同一个 `square(n)` 函数。两边的容量都是 64，采用相同的整数输入序列。

- cachetools 一侧用 `cached(cache=LRUCache(maxsize=64), info=True)` 包装函数。
- 标准库一侧用 `functools.lru_cache(maxsize=64)` 包装函数。

本次在 Linux KVM 虚拟机中运行，使用 CPython 3.12.3 和仓库源码中的 cachetools 8.0.5。以下命令把进程固定到虚拟 CPU 3。

```bash
PYTHONPATH=src taskset -c 3 python3 -B examples_local/bench.py
```

脚本先逐次核对返回值，再用 `timeit.repeat` 对每种组合计时 7 轮。每轮从空缓存开始，完成 16,384 次调用，表中记录各自最短一轮的总耗时。生成输入、清空缓存和核对结果都在计时之外。两边的命中次数、未命中次数和最终容量占用均一致。

| 每轮输入 | 命中次数 | 未命中次数 | `@cached` + `LRUCache` | `functools.lru_cache` |
| --- | ---: | ---: | ---: | ---: |
| 循环访问 0 到 63，共 256 遍 | 16,320 | 64 | 8.175 ms | 0.783 ms |
| 从 0 到 4095，每个键连续访问 4 次 | 12,288 | 4,096 | 16.011 ms | 1.313 ms |

第一组只有首轮填充时发生未命中。第二组每个新键首次访问都要计算，缓存填满后还会持续淘汰旧键。

**这些数字只描述本次练习，不能据此判断哪种缓存在实际应用中更快。**

- 计时包含 Python 循环、函数调用、键生成、命中统计和未命中时的计算。CPython 的 `functools.lru_cache` 使用 C 实现，`@cached` 和 `LRUCache` 由 Python 实现，包装和同步机制也不同。结果无法单独衡量 LRU 淘汰算法的开销。
- 本例只测了单线程、单个整数参数和很便宜的平方计算。实际业务的键类型、命中率、容量、计算成本和并发程度都可能改变耗时。
- 固定虚拟 CPU 仍会受到宿主机调度和负载影响。7 轮最短值也没有反映波动和典型延迟。仓库正式的版本性能对比要求在物理机上进行。
