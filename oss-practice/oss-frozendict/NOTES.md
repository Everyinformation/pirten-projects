# frozendict 学习笔记（第 1/17 步）

## 解决什么问题

普通 `dict` 可以被原地修改，也不能用作字典键或集合元素。`frozendict` 保留了字典的查询方式和插入顺序，适合共享只读配置。需要调整配置时，可以保留原对象，用返回的新映射表示变更。只要所有值也可哈希，整个映射就能用作字典键或集合元素。

**构造时只冻结外层映射。** 如果值是列表，仍然可以修改列表内容，此时对映射调用 `hash()` 会抛出 `TypeError`。要递归转换嵌套容器，可以用 `deepfreeze()`。

在项目根目录运行下面的片段即可使用本地源码。后面的示例脚本会根据各自的文件位置找到同一个 `src/` 目录。

```python
import sys
from pathlib import Path

sys.path.insert(0, str(Path.cwd() / "src"))
from frozendict import deepfreeze, frozendict

config = frozendict(timeout=10, retries=2)
updated = config.set("retries", 3)
assert config["retries"] == 2 and updated["retries"] == 3

frozen = deepfreeze({"ports": [80, 443]})
assert frozen == frozendict(ports=(80, 443))
```

## 公开 API

以下按本地版本 `2.5.1` 的包级 `__all__` 整理。包优先加载可选的 C 扩展，加载失败时使用纯 Python 实现。

### `frozendict` 类

下表中 `fd` 是一个 `frozendict` 实例。表中的 `=None` 和 `=0` 标明默认值。为兼容两种实现，调用这些方法时按示例使用位置参数，例如 `fd.get("debug", False)` 和 `fd.item(-1)`。

| 接口 | 行为 |
| --- | --- |
| `frozendict()`、`frozendict(mapping)`、`frozendict(pairs)`、`frozendict(**kwargs)` | 用空映射、已有映射、键值对迭代对象或关键字参数构造。 |
| `frozendict.fromkeys(iterable, value=None)` | 以迭代得到的元素为键，所有键共用同一个值。 |
| `fd[key]`、`fd.get(key, default=None)` | 键不存在时，前者抛出 `KeyError`，后者返回默认值。 |
| `key in fd`、`len(fd)`、`iter(fd)`、`reversed(fd)` | 检查键、获取条目数、按插入顺序或逆序遍历键。 |
| `fd.keys()`、`fd.values()`、`fd.items()` | 分别返回键、值、键值对的视图。 |
| `fd.key(index=0)`、`fd.value(index=0)`、`fd.item(index=0)` | 按插入位置取键、值或 `(键, 值)`。默认取第一项，支持负索引，越界抛出 `IndexError`。 |
| `fd.set(key, value)` | 返回新增或替换该键值对的新映射。 |
| `fd.delete(key)` | 返回去掉该键的新映射。键不存在时抛出 `KeyError`。 |
| `fd.setdefault(key, default=None)` | **返回映射**。键已存在时返回原对象，否则返回补入默认值的新映射。 |
| `fd \| other`、`fd \|= other` | 与 `dict` 或 `frozendict` 合并，同名键取右侧的值。`\|=` 将变量重新绑定到结果，原对象保持不变。 |
| `==`、`!=`、`hash(fd)` | 相等性和哈希都与插入顺序无关。`__hash__()` 成功计算后会缓存结果。 |
| `fd.copy()`、`copy.copy(fd)`、`copy.deepcopy(fd)`、`pickle` | 支持浅拷贝、深拷贝和序列化往返。对非子类实例，浅拷贝返回自身。 |

不支持下标赋值、`del fd[key]`、`update()`、`clear()`、`pop()` 或 `popitem()` 等原地修改操作。

### 递归冻结与转换规则

- `deepfreeze(o, custom_converters=None, custom_inverse_converters=None)` 递归转换嵌套数据。默认将可变映射转为 `frozendict`、可变序列转为 `tuple`、可变集合转为 `frozenset`、`bytearray` 转为 `bytes`。两个可选参数只为本次调用指定转换规则。
- `register(to_convert, converter, *, inverse=False)` 注册类型及其转换函数。传入 `inverse=True` 可先将不可变容器转为可变形式，处理内部元素后再恢复容器类型。覆盖已有规则会发出 `FreezeWarning`。
- `unregister(type, inverse=False)` 移除自定义规则。若该方向没有对应的自定义规则，会抛出 `FreezeError`。
- `getFreezeConversionMap()` 和 `getFreezeConversionInverseMap()` 分别返回当前正向和逆向转换表，包含内置规则与已注册的自定义规则。

对没有匹配规则的对象，`deepfreeze()` 优先递归处理其 `__dict__`。若没有该属性，则原样保留可哈希对象，对不可哈希对象抛出 `TypeError`。可哈希并不保证对象完全不可变。

### 其他导出与兼容接口

- `FrozendictJsonEncoder` 是支持 `frozendict` 的 JSON 编码器。可用于 `json.dumps(fd, cls=FrozendictJsonEncoder)`。
- `FrozenOrderedDict` 是 `frozendict` 的已弃用别名。
- 包级 `__all__` 之外还可显式访问 `__version__`（版本号）、`c_ext`（是否启用 C 扩展）和 `LoudImportWarning`（扩展加载警告）。
- `frozendict.monkeypatch` 子模块单独导出 `patchOrUnpatchJson`、`patchOrUnpatchOrjson`、`patchOrUnpatchMutableMappingSubclasshook`、`patchOrUnpatchAll` 和 `MonkeypatchWarning`。导入包时会按实现自动启用适用的兼容补丁。

# 基本用法（第 2/17 步）

在项目根目录运行 [ex01_basic.py](examples_local/ex01_basic.py)，脚本从本地 `src/` 导入 `frozendict`。

```bash
python3 -I -B -S examples_local/ex01_basic.py
```

实际输出（Python 3.12.3）

```text
超时时间（秒） 10
调试模式 False
timeout = 10
retries = 2
原配置 frozendict.frozendict({'timeout': 10, 'retries': 2})
新配置 frozendict.frozendict({'timeout': 10, 'retries': 3})
```

配置中没有 `debug` 键，因此 `config.get("debug", False)` 返回默认值 `False`，不会插入该键。接着遍历 `config.items()` 时只会看到 `timeout` 和 `retries`。执行 `updated = config.set("retries", 3)` 后，新配置的重试次数为 3，原配置仍为 2。

# 用 `deepfreeze()` 自定义嵌套列表的转换方式（第 3/17 步）

[ex02_more.py](examples_local/ex02_more.py) 比较同一份配置的两种冻结方式。两种方式都把外层字典转为 `frozendict`。

- `deepfreeze(config)` 将列表转为 `tuple`，保留原顺序和重复项。
- `deepfreeze(config, custom_converters={list: frozenset})` 将列表转为无序的 `frozenset`，重复的 `"png"` 只保留一次。输出中的 `frozenset` 是类型名，后面的 `['jpg', 'png']` 是 `sorted(formats)` 为展示而生成的列表。

在项目根目录运行

```bash
python3 -I -B -S examples_local/ex02_more.py
```

实际输出（Python 3.12.3）

```text
原始列表 ['png', 'jpg', 'png']
默认转换 ('png', 'jpg', 'png')
自定义转换 frozenset ['jpg', 'png']
```

脚本中的断言全部通过，确认了两种转换结果、原始列表保持不变，以及后续调用仍使用默认规则。

# 映射的边界情况（第 4/17 步）

在项目根目录运行 [ex03_edge.py](examples_local/ex03_edge.py)

```bash
python3 -I -B -S examples_local/ex03_edge.py
```

实际输出（Python 3.12.3）

```text
空映射查询 未找到
空映射取最后一项 IndexError
空字符串键 空键
非空映射取最后一项 ('第一行\n第二行', '多行键')
读取列表值 [80, 443]
对含列表的映射求哈希 TypeError
```

脚本中的断言全部通过，并捕获了两种预期异常。

- 空映射上调用 `get("missing", "未找到")` 会返回指定的默认值。调用 `item(-1)` 则因没有最后一项而抛出 `IndexError`。
- 空字符串和包含换行符的字符串都能作为键。非空映射的 `item(-1)` 返回最后插入的键值对，打印元组时换行符显示为 `\n`。
- 列表可以作为值正常存入和读取。由于列表不可哈希，调用 `hash(config)` 时会抛出 `TypeError`。

# 用 `frozendict` 缓存库存报表（第 5/17 步）

[ex04_real.py](examples_local/ex04_real.py) 用模拟库存明细统计指定仓库中某种商品的总件数。仓库和商品名都是字符串，因此可以把包含这两个筛选条件的 `frozendict` 直接用作缓存字典的键。

在项目根目录运行

```bash
python3 -I -B -S examples_local/ex04_real.py
```

实际输出（Python 3.12.3）

```text
东仓 笔记本 20 件 按明细汇总
西仓 笔记本 9 件 按明细汇总
东仓 笔记本 20 件 命中缓存
```

东仓的两条笔记本库存合计 20 件（12 + 8）。`east.set("warehouse", "西仓")` 生成西仓的查询条件，保留了原来的东仓条件。第三次查询调换了商品和仓库的传入顺序，但键值对相同，仍能命中东仓的缓存。三次查询只产生两条缓存记录，脚本断言全部通过。

缓存只用于本次报表的库存快照。更换库存数据时应重新建立缓存，以免读到旧数量。

# 组合 `json` 和 `collections.Counter` 统计打印任务（第 9/17 步）

[ex05_compose.py](examples_local/ex05_compose.py) 从一段模拟 JSON 数据读取 3 个打印任务，按纸张和打印模式分组计数。

1. `json.loads(JOBS, object_hook=frozendict)` 将每条记录解析为 `frozendict`。本例的字段值都是字符串，因此记录可直接用作 `Counter` 的键。
2. `Counter(jobs)` 将两条字段顺序不同的 A4 黑白任务归为一组。`most_common()` 按次数从多到少返回各组。
3. `settings.set("count", count)` 生成带次数的新记录，保留原来的计数键。`json.dumps()` 配合 `FrozendictJsonEncoder` 将每组输出为一行 JSON。`ensure_ascii=False` 保留中文，`sort_keys=True` 只控制每行内的字段顺序。

在项目根目录运行

```bash
python3 -I -B -S examples_local/ex05_compose.py
```

实际输出（Python 3.12.3）

```text
{"count": 2, "mode": "黑白", "paper": "A4"}
{"count": 1, "mode": "彩色", "paper": "A4"}
```

# 用 `custom_inverse_converters` 筛选任务批次（第 10/17 步）

[ex06_options.py](examples_local/ex06_options.py) 用元组保存任务批次。`None` 表示该批次已停用，空列表 `[]` 表示已启用但暂时没有任务。

默认情况下，`deepfreeze()` 先把元组临时转为列表，递归冻结其中的元素，再恢复为元组。传入 `custom_inverse_converters={tuple: active_batches}` 后，第一步改由 `active_batches()` 生成列表。它只过滤 `None`，因此空批次会保留并冻结为 `()`。

在项目根目录运行

```bash
python3 -I -B -S examples_local/ex06_options.py
```

实际输出（Python 3.12.3）

```text
原始批次 (['读取', '校验'], None, [], ['导出'])
默认冻结 (('读取', '校验'), None, (), ('导出',))
仅冻结启用的批次 (('读取', '校验'), (), ('导出',))
```

断言验证了两种结果和原始输入。自定义规则只在本次调用及其递归过程中生效，下一次使用默认参数时仍会保留 `None`。

# 内部实现

第 12/17 步，基于本地源码 `2.5.1`。[包入口](src/frozendict/__init__.py#L12) 优先导入 C 扩展 `_frozendict`，捕获 `ImportError` 后加载 `_frozendict_py`。`c_ext` 标记当前实现。两种实现都注册为 `collections.abc.Mapping`，共用 `cool.py` 中的递归冻结逻辑。下文的 C 实现以 `c_src/3_10/` 为例。

## 数据放在哪里，如何保持只读

**纯 Python 版**的 [`frozendict` 类](src/frozendict/_frozendict_py.py#L21) 继承 `dict`，直接使用其哈希表，另用 `__slots__` 保存 `_hash`。`__new__` 调用 `dict.__new__` 和 `dict.__init__` 一次性填好数据，类自己的 `__init__` 留空，因此再次调用它不会重填映射。下标赋值和删除会抛出 `TypeError`，`update`、`pop`、`clear` 等方法则统一指向抛出 `AttributeError` 的 `immutable`。

**C 扩展**定义了独立的 [`PyFrozenDictObject`](src/frozendict/c_src/3_10/Include/cpython/frozendictobject.h#L5)。`ma_used` 记录条目数，`ma_keys` 指向哈希表，`ma_hash` 缓存整个映射的哈希。键和值存放在同一条目中，`ma_values` 为空指针。[类型槽表](src/frozendict/c_src/3_10/frozendictobject.c#L1719) 提供长度和下标读取操作，没有提供下标写入或删除操作。

两种实现都复用空映射。对于类型恰好是 `frozendict` 的实例 `fd`，`frozendict(fd)` 和 `fd.copy()` 也会直接返回 `fd`。源码显式区分了子类，避免跳过子类自己的构造逻辑。

## 按键查找与按位置读取

C 版的[哈希表](src/frozendict/c_src/3_10/cpython_src/Objects/dict-common.h#L22)包含两个数组。`dk_indices` 记录每个已占用的哈希槽对应的条目下标，紧随其后的条目数组按插入顺序保存键的哈希、键和值。这使同一张表既能按键查询，又能按插入顺序遍历。

- **按键查找**时，[`lookdict`](src/frozendict/c_src/3_10/cpython_src/Objects/dictobject.c#L598) 用 `hash(key) & (dk_size - 1)` 选出初始槽。遇到冲突时，用哈希值的更多位计算下一个探测位置，直到找到相同的键或遇到空槽。构造过程中容量不足时，[`frozendict_resize`](src/frozendict/c_src/3_10/frozendictobject.c#L127) 按原顺序复制条目，再重建索引。
- **按位置读取**时，C 版的 [`frozendict_item`](src/frozendict/c_src/3_10/frozendictobject.c#L1301) 把负索引加上长度，检查边界后直接访问条目数组。纯 Python 版的 [`key`、`value` 和 `item`](src/frozendict/_frozendict_py.py#L170) 先把相应视图转成完整序列，再取下标。因此即使只取第一项，纯 Python 版也要遍历整个视图。

## 更新如何保留原对象

以 `updated = fd.set("retries", 3)` 为例，纯 Python 版的 [`_clone()`](src/frozendict/_frozendict_py.py#L71) 先建一个独立的字典并浅拷贝条目，将新对象的哈希缓存重置为 `-1`，随后 `set()` 用 `dict.__setitem__` 写入副本。C 版的 [`frozendict_clone`](src/frozendict/c_src/3_10/frozendictobject.c#L985) 复制表并增加键和值的引用计数。**新旧映射各有自己的表，未替换的值仍指向原对象**，所以嵌套列表仍可能被共享。

- `setdefault()` 先查键，命中就返回原对象，缺失时才复制并插入。合并通常先复制左侧，再用右侧的值覆盖同名键。
- `delete()` 在纯 Python 版中先复制再删除。C 版的 [`frozendict_delete`](src/frozendict/c_src/3_10/frozendictobject.c#L1097) 先定位目标，再依次把其余条目写入新表。这样既保留相对顺序，又能让条目连续排列，支持直接按位置访问。

## 相等性与哈希缓存

纯 Python 版沿用 `dict` 的相等性判断。C 版的 [`frozendict_equal`](src/frozendict/c_src/3_10/frozendictobject.c#L879) 先比较条目数，再用一方的每个键到另一方查找并比较对应的值。两种实现都忽略插入顺序。

[纯 Python 版](src/frozendict/_frozendict_py.py#L85) 和 [C 版](src/frozendict/c_src/3_10/frozendictobject.c#L839) 的首次哈希计算都等价于 `hash(frozenset(fd.items()))`。每个二元组保留键和值的对应关系，外层 `frozenset` 消除顺序影响。这解释了 [ex05](examples_local/ex05_compose.py) 中字段顺序不同的两条打印记录为何能在 `Counter` 中合并计数。

缓存初值 `-1` 表示尚未计算。成功后只保存哈希整数，后续调用直接读取。若值包含列表等不可哈希对象，构建 `frozenset` 时会抛出 `TypeError`，不会缓存失败结果。

## `deepfreeze()` 如何处理嵌套数据

[`cool.py`](src/frozendict/cool.py#L42) 用两张内置 `frozendict` 分别保存正向和逆向转换规则，另用两个普通字典保存 `register()` 注册的规则。[`deepfreeze()`](src/frozendict/cool.py#L229) 在每层递归中按以下步骤工作。

1. **匹配类型。** 先检查本次传入的 `custom_converters` 的键，再检查内置和已注册的类型，取第一个满足 `isinstance` 的类型。没有匹配时，优先递归处理对象的 `__dict__`。没有该属性时，保留可哈希对象，否则抛出 `TypeError`。
2. **准备容器。** 默认规则直接将可变集合转成 `frozenset`、将 `bytearray` 转成 `bytes`。需要遍历的不可变容器先用逆向规则得到可写容器，例如将 `tuple` 转成 `list`。[ex06](examples_local/ex06_options.py) 就在这一步用 `custom_inverse_converters` 过滤掉停用的批次。
3. **递归并重建。** 对容器做浅拷贝，逐个递归转换映射的值或序列的元素，写回副本。映射的键保持原样。最后应用正向转换器，若只有逆向规则，就用输入对象的原类型重新构造结果。

`deepfreeze()` 没有记录已访问对象。对于包含自身的列表等循环引用，递归会持续到触发 `RecursionError`。

## 常见操作的开销

设映射有 `n` 个条目，假设哈希分布均匀，单个键和值的哈希与比较耗时为常数。下表是根据源码推导的通常时间复杂度。

| 操作 | 纯 Python 版 | C 版（3.10） |
| --- | --- | --- |
| 按键查询、`setdefault()` 命中 | O(1) | O(1) |
| `key(i)`、`value(i)`、`item(i)` | O(n) | O(1) |
| `set()`、成功删除一项 | O(n) | O(n) |
| 首次成功计算 `hash(fd)` | O(n) | O(n) |
| 再次读取已缓存的哈希 | O(1) | O(1) |

# 中文与 Unicode 键（第 13/17 步）

[ex07_unicode.py](examples_local/ex07_unicode.py) 用 `frozendict` 保存饮品价格。`乌龙茶` 和 `🍋茶` 都可以直接作为键。查询 `café` 时，即使商品名看起来相同，底层的 Unicode 码位也可能不同。

- 价目表里的 `"café"` 以单个字符 `é`（U+00E9）结尾。
- 查询字符串 `"cafe\u0301"` 以 `e`（U+0065）和组合尖音符（U+0301）结尾。

`frozendict` 沿用 Python 字符串的相等规则，不会自动做 Unicode 规范化。`prices.get(query, "未找到")` 在键不匹配时返回指定的默认值，换成 `prices[query]` 则会抛出 `KeyError`。脚本从 `unicodedata` 导入 `normalize`，执行 `key = normalize("NFC", query)` 后，查询键与价目表中的键相等。`prices.set(key, 16)` 就能在新价目表中替换原价格，条目数保持不变。

在项目根目录运行

```bash
python3 -I -B -S examples_local/ex07_unicode.py
```

实际输出（Python 3.12.3）

```text
乌龙茶 12 元
🍋茶 15 元
直接查询 未找到
NFC 规范化后 café 18 元
café 调价前后 18 元 → 16 元
```

# 示例核对（第 15/17 步）

使用 Python 3.12.3 从本地 `src/` 加载纯 Python 实现，逐一运行 ex01 至 ex07。7 个脚本的断言全部通过，标准输出与上文记录逐字一致。

## 常见坑

| 现象 | 原因与处理 |
| --- | --- |
| 调用 `set()` 后仍读到旧值 | 像 [ex01](examples_local/ex01_basic.py) 一样用 `updated = config.set("retries", 3)` 保存结果。`fd.setdefault(key, value)` 返回的也是映射，要取对应的值可用 `fd.setdefault(key, value)[key]`。 |
| 配置能读取，作为缓存键或计数键却抛出 `TypeError` | [ex03](examples_local/ex03_edge.py) 中的列表仍然可变。对含列表的配置先用 `deepfreeze()` 转换，再用于 [ex04](examples_local/ex04_real.py) 的缓存或 [ex05](examples_local/ex05_compose.py) 的 `Counter`。`json.loads(..., object_hook=frozendict)` 会转换 JSON 对象，数组仍是列表。 |
| 两个映射相等，`item(0)` 却不同 | [ex04](examples_local/ex04_real.py) 中 `east` 和 `east_again` 的首键分别为 `warehouse` 和 `product`。相等性忽略插入顺序，按位置读取会保留顺序。要取仓库名就用 `filters["warehouse"]`。 |
| 冻结后重复项或空批次消失 | [ex02](examples_local/ex02_more.py) 的 `frozenset` 会去重，需要顺序和重复项时用默认的 `tuple`。[ex06](examples_local/ex06_options.py) 用 `batch is not None` 保留空列表，改用 `if batch` 会把它也过滤掉。 |
| 调价后多出一个看似同名的商品 | [ex07](examples_local/ex07_unicode.py) 的原键已是 NFC 形式。若输入来源不同，建表、查询和更新时都应采用相同的规范化规则。 |
