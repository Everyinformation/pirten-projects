# annotated-types 学习笔记

## 解决什么问题

`int` 能说明值是整数，却无法单独表达“这个整数必须大于 4 且不超过 10”。annotated-types 为 Python 的 `typing.Annotated`（PEP 593）提供一组通用的元数据，让不同工具能从同一条类型注解中读出取值范围、长度等约束。

```python
from typing import Annotated
from annotated_types import Interval

Count = Annotated[int, Interval(gt=4, le=10)]
```

这里的 `Interval` 可展开为 `Gt(4)` 和 `Le(10)`。符合约束的整数是 5 到 10，示例 02 会检查两个端点。**单写注解不会自动校验赋值**。下游工具可以读取元数据来校验数据、生成 Schema 或构造测试样例。忽略这些元数据的工具仍按 `int` 处理。

## 公开 API 清单

以下按用途列出 [包入口](annotated_types/__init__.py) 中 `__all__` 声明的全部 25 个名称。表中 `v` 表示被约束的值。

| API | 含义 |
| --- | --- |
| `Gt(x)`、`Ge(x)` | 下界，分别要求 `v > x`、`v >= x`。适用于支持相应比较运算的类型。 |
| `Lt(x)`、`Le(x)` | 上界，分别要求 `v < x`、`v <= x`。 |
| `Interval(*, gt=None, ge=None, lt=None, le=None)` | 只接受关键字参数。迭代时将每个非 `None` 的边界展开为对应的单项约束。 |
| `MultipleOf(x)` | 要求 `v` 是 `x` 的倍数。下游可按余数为零或商为整数来判断，两种方法在浮点运算中可能有差异。 |
| `MinLen(n)`、`MaxLen(n)` | 分别要求 `len(v) >= n`、`len(v) <= n`，适用于字符串、列表等支持 `len()` 的对象。 |
| `Len(min_length=0, max_length=None)` | 组合长度上下界，含两端。默认无上限，`Len(3, 3)` 表示长度恰好为 3。 |
| `Timezone(tz)` | 限定 `datetime` 或 `time` 的时区。`None` 要求无时区，`...` 允许任意有时区的值，字符串或 `tzinfo` 对象指定具体时区。 |
| `Predicate(func)` | 自定义判定条件，要求 `func(v)` 的结果为真。如何处理函数抛出的异常由下游决定。 |
| `LowerCase`、`UpperCase`、`IsDigits` | 字符串类型别名，分别封装 `str.islower`、`str.isupper`、`str.isdigit`。 |
| `IsFinite`、`IsNotFinite` | 有限数及其反面。非有限数包括 NaN 和正负无穷。 |
| `IsNan`、`IsNotNan` | 判断值是否为 NaN，后者取反。 |
| `IsInfinite`、`IsNotInfinite` | 判断值是否为正负无穷，后者取反。NaN 满足 `IsNotInfinite`。 |
| `BaseMetadata` | 单项元数据的基类，方便下游用 `isinstance` 识别。 |
| `GroupedMetadata` | 可在运行时识别的协议。`Interval` 和 `Len` 继承该协议并实现 `__iter__`。下游应逐项展开并忽略不认识的项。 |
| `doc(text)`、`DocInfo` | 兼容旧代码的文档接口。`doc(text)` 生成文档元数据，可通过 `.documentation` 读取说明文字。两者都是 `Doc` 的别名。 |
| `__version__` | 当前源码版本为 `0.9.0`。 |

字符串和数值的预定义别名都基于 `Annotated` 和 `Predicate`。例如，`IsFinite[float]` 等价于 `Annotated[float, Predicate(math.isfinite)]`。

## 显式导入时可用的补充名称

[README](README.md) 和 [示例用例](annotated_types/test_cases.py) 还涉及以下名称。它们在包入口有定义，可以显式导入，但未列入 `__all__`。

- `Unit("m/s")` 标明数值的物理单位。单位字符串由下游解析。
- `Not(func)` 将判定结果取反，可配合 `Predicate` 使用。
- `IsDigit` 是 README 使用的单数名称，`IsDigits` 是为兼容旧代码保留的同一别名。`IsAscii` 封装 `str.isascii`，空字符串也符合条件。
- `Doc` 是 `doc` 与 `DocInfo` 指向的文档元数据类。README 建议新代码使用 `annotated-doc`。

## 内部实现

[包入口](annotated_types/__init__.py) 定义了两类约束对象。单项约束保存参数，组合约束可以迭代展开。下游工具读取这些对象后，决定如何检查具体的值。

### 单项约束如何存储

[`BaseMetadata`](annotated_types/__init__.py#L78) 用 `__slots__ = ()` 定义了一个没有实例字段的基类。下游用 `isinstance(item, BaseMetadata)` 识别单项约束，再根据具体类型读取字段。例如，`Gt(4)` 把下界保存在 `.gt`，`MultipleOf(12)` 把倍数保存在 `.multiple_of`。

这些单项约束使用 `@dataclass(frozen=True, slots=True)`。数据类自动生成构造方法和相等比较，所以 `Gt(4) == Gt(4)`，而 `Gt(4) != Ge(4)`。`frozen=True` 阻止常规字段重赋值，`slots=True` 为字段预留固定位置，实例无需维护 `__dict__`。

字段注解描述参数应具备的能力。例如 [`SupportsGt`](annotated_types/__init__.py#L54) 用 `Protocol` 声明 `__gt__` 方法，[`MinLen.min_length`](annotated_types/__init__.py#L227) 则用 `Annotated[int, Ge(0)]` 表达非负整数。数据类的构造方法只保存传入的值，不会按这些注解执行校验。

### 组合约束如何展开

[`GroupedMetadata`](annotated_types/__init__.py#L132) 是带有 `@runtime_checkable` 的协议。它声明了标记属性 `__is_annotated_types_grouped_metadata__` 和迭代方法 `__iter__`，便于下游区分元数据组和普通可迭代对象。显式继承该协议时，`__init_subclass__` 会检查子类是否仍沿用协议的占位迭代方法。如果是，定义子类时就会抛出 `TypeError`。

内置的两种元数据组都用生成器实现 `__iter__`。每次迭代到一个满足条件的字段，才创建并 `yield` 对应的单项约束。

| 元数据组 | 展开顺序与条件 | 容易忽略的情况 |
| --- | --- | --- |
| [`Interval`](annotated_types/__init__.py#L188) | 依次检查 `gt`、`ge`、`lt`、`le`，每个非 `None` 字段分别生成 `Gt`、`Ge`、`Lt`、`Le`。 | `Interval(le=0, gt=-2)` 先生成 `Gt(-2)`，再生成 `Le(0)`。传参顺序不影响输出，零也会保留。 |
| [`Len`](annotated_types/__init__.py#L247) | 若 `min_length > 0`，生成 `MinLen`。随后若 `max_length is not None`，生成 `MaxLen`。 | `Len()` 不产生约束，`Len(0, 0)` 只产生 `MaxLen(0)`，因此只允许长度为零的值。 |

各字段独立处理。即使传入 `Interval(ge=10, le=2)`，迭代也会如实产出两个边界，是否存在满足条件的值由下游判断。`Interval` 最多生成 4 项，`Len` 最多生成 2 项，迭代器无需预先构建列表。

### 谓词和类型别名如何组合

[`Predicate`](annotated_types/__init__.py#L306) 将可调用对象保存在 `.func` 中。下游通过 `predicate.func(value)` 求值。`Not` 的 `__call__` 执行 `not self.func(value)`，同时保留对原函数的引用。例如 `IsNotFinite[float]` 中的谓词是 `Predicate(Not(math.isfinite))`，工具仍能通过 `predicate.func.func` 识别原函数。若原函数抛出异常，`Not` 会让异常继续传给调用方。

### 从注解到一次判断

以示例 05 的湿度注解为例，Python 会把嵌套的 `Annotated` 元数据按从内到外的顺序放在一起。`get_args` 取出的 `Interval` 仍是一个完整对象，调用方迭代它时才展开两个边界。

```python
import math
from typing import Annotated, get_args
from annotated_types import Ge, Interval, IsFinite, Le

Humidity = Annotated[IsFinite[float], Interval(ge=0, le=100)]
base, finite, bounds = get_args(Humidity)
assert base is float and finite.func is math.isfinite
assert list(bounds) == [Ge(0), Le(100)]
```

仓库用 [`Case` 命名元组](annotated_types/test_cases.py#L10) 将注解、有效样本和无效样本放在一起。[测试代码](tests/test_main.py#L83) 演示了下游如何执行校验。

1. `get_constraints()` 跳过基础类型，逐项读取元数据。遇到单项约束就用 `yield` 产出该项，遇到分组就用 `yield from` 展开。
2. `is_valid()` 用 `VALIDATORS` 字典按约束类型查找检查函数。遇到第一项失败就返回 `False`，全部通过才返回 `True`。

按这个流程检查湿度时，`NaN` 在有限数检查处就会被拒绝，`105.0` 则会通过有限数和下界检查，最后因超过上界而失败。这两个函数都属于测试代码，包本身不提供自动校验器。

## 示例 01：用 `Gt(0)` 描述正整数

[ex01_basic.py](examples_local/ex01_basic.py) 用 `PositiveInt = Annotated[int, Gt(0)]` 声明正整数，再用 `get_args(PositiveInt)` 取出基础类型和约束。

### 运行命令（项目根目录）

```bash
python3 -B examples_local/ex01_basic.py
```

### 实际输出

```text
基础类型：int
约束元数据：Gt(gt=0)
赋值后 count = 0
手动检查 0 > 0：False
手动检查 1 > 0：True
```

`count` 可以被赋值为 0，因为 Python 不会自动执行注解中的约束。示例显式比较 `value > bound.gt`，可见 0 恰好在下界上，不满足严格大于的要求，而 1 满足。

## 示例 02：用 `Interval` 组合左开右闭区间

[ex02_more.py](examples_local/ex02_more.py) 用 `Annotated[int, Interval(gt=4, le=10)]` 描述满足 `4 < v <= 10` 的整数。`get_args` 取出的是基础类型和一个 `Interval` 对象。再用 `lower, upper = interval` 将这个对象展开为 `Gt(4)` 和 `Le(10)`。

### 运行命令（项目根目录）

```bash
python3 -B examples_local/ex02_more.py
```

### 实际输出

```text
展开后的约束：Gt(gt=4) 和 Le(le=10)
4 < 4 <= 10：False
4 < 5 <= 10：True
4 < 10 <= 10：True
4 < 11 <= 10：False
```

示例用 `lower.gt < value <= upper.le` 手动检查各个值，并用断言核对结果。下界 `gt=4` 排除 4，上界 `le=10` 包含 10，因此允许的整数是 5 到 10。

## 示例 03：空字符串、Unicode 数字与错误类型

[ex03_edge.py](examples_local/ex03_edge.py) 用 `Annotated[str, Len(0, 3), Predicate(str.isdigit)]` 描述长度不超过 3 的数字字符串。示例分别检查长度和数字条件，两项都为真才通过。

### 运行命令（项目根目录）

```bash
python3 -B examples_local/ex03_edge.py
```

### 实际输出

```text
''  长度=True  数字=False  通过=False
'123'  长度=True  数字=True  通过=True
'１２３'  长度=True  数字=True  通过=True
'²'  长度=True  数字=True  通过=True
'1 2'  长度=True  数字=False  通过=False
'1234'  长度=False  数字=True  通过=False
整数 123 调用 str.isdigit 时触发 TypeError
```

- 空字符串满足 `Len(0, 3)`，但 `str.isdigit` 要求至少有一个字符，且每个字符都是数字。中间有空格的 `'1 2'` 也未通过。
- 全角数字 `'１２３'` 和上标 `'²'` 都通过了 `str.isdigit`，可见它接受的字符范围比 ASCII 的 `0` 到 `9` 更广。
- 长度上限包含 3，因此 `'123'` 通过，`'1234'` 超长。
- 最后一项直接把整数传给 `Predicate` 保存的 `str.isdigit` 函数。该函数抛出 `TypeError`，示例显式捕获它。库本身未规定下游应如何处理谓词异常。

## 示例 04：批量检查饮料补货单

[ex04_real.py](examples_local/ex04_real.py) 模拟仓库处理 6 张虚构的补货单。每单限 12 至 120 瓶，每箱 12 瓶，只接受整箱订购。

```python
from typing import Annotated
from annotated_types import Interval, MultipleOf

OrderQuantity = Annotated[int, Interval(ge=12, le=120), MultipleOf(12)]
```

`boxes_for()` 用 `get_args` 读取订货范围和每箱瓶数。它先检查瓶数是否为整数且在范围内，再用 `divmod` 同时算出整箱数和余数。余数非零时退回该单。主循环打印退回原因，继续处理下一单，只汇总通过的订单。

### 运行命令（项目根目录）

```bash
python3 -B examples_local/ex04_real.py
```

### 实际输出

```text
第 1 单（24 瓶）通过，备货 2 箱
第 2 单（18 瓶）退回：每箱 12 瓶，请按整箱订购
第 3 单（0 瓶）退回：每单限 12 至 120 瓶
第 4 单（132 瓶）退回：每单限 12 至 120 瓶
第 5 单（120 瓶）通过，备货 10 箱
第 6 单（12 瓶）通过，备货 1 箱
通过 3 单，退回 3 单，共备货 13 箱（156 瓶）
```

18 瓶在订货范围内，却无法装成整箱。132 瓶刚好能装 11 箱，却超过了单笔上限。两项约束都满足的订单才会计入备货总量。

## 示例 05：读取 CSV 并计算平均相对湿度

[ex05_compose.py](examples_local/ex05_compose.py) 用 `io.StringIO` 把 6 条模拟读数作为内存中的文本流交给 `csv.DictReader`。脚本逐行检查读数，最后用 `statistics.fmean` 计算有效样本的平均值。

```python
from typing import Annotated
from annotated_types import Interval, IsFinite

Humidity = Annotated[IsFinite[float], Interval(ge=0, le=100)]
```

`IsFinite[float]` 本身就是一个 `Annotated` 类型。嵌套注解展开后，`get_args(Humidity)` 依次返回 `float`、有限数谓词和区间约束。空字符串无法转换为浮点数，而 `float("NaN")` 能转换成功，所以 `parse_humidity()` 还会显式调用谓词，再检查读数是否落在 0% 到 100% 之间（含两端）。

### 运行命令（项目根目录）

```bash
python3 -B examples_local/ex05_compose.py
```

### 实际输出

```text
跳过样本 B（'NaN'），读数必须是有限数
跳过样本 C（'105'），读数超出 0% 至 100% 的范围
跳过样本 D（''），读数为空或格式错误
有效样本 3 个，平均相对湿度 53.0%
```

参与计算的是样本 A、E、F，读数分别为 41.5%、55% 和 62.5%。

## 示例 06：`Timezone` 的四种参数

[ex06_options.py](examples_local/ex06_options.py) 给同一个钟面时间分别设置无时区、UTC 和两个名称不同的东九区固定偏移。脚本依次从四种 `Annotated[datetime, Timezone(tz)]` 注解中读取元数据，由 `matches()` 执行匹配。后三种规则都要求 `value.utcoffset() is not None`。

| 参数 | 本例的匹配规则 |
| --- | --- |
| `None` | 只接受无时区的时间，即 `value.utcoffset() is None`。 |
| `...` | 接受任何带时区的时间。这里的三个点是 Python 的 `Ellipsis` 字面量。 |
| `"JST"` | 要求 `value.tzname()` 与字符串完全相同。 |
| `PLUS_NINE` | 要求 `value.tzinfo` 与 `timezone(timedelta(hours=9))` 相等。 |

### 运行命令（项目根目录）

```bash
python3 -B examples_local/ex06_options.py
```

### 实际输出

```text
Timezone(None) 匹配 无时区
Timezone(...) 匹配 UTC、JST、UTC+09:00
Timezone("JST") 匹配 JST
Timezone(PLUS_NINE) 匹配 JST、UTC+09:00
```

最后两行的差别来自比较方式。两个 `datetime.timezone` 对象虽然名称不同，但固定偏移都是 UTC+09:00，因此按对象比较时相等。按名称比较时，只有显式命名为 `JST` 的样本匹配。其他 `tzinfo` 实现可能采用不同的相等规则。

## 示例 07：汉字、拼音声调与全角数字

[ex07_unicode.py](examples_local/ex07_unicode.py) 用 `Len(2, 2)` 检查汉字和拼音的长度，再用 `IsDigit[str]` 与 `IsAscii[str]` 比较三种数字写法。

### 运行命令（项目根目录）

```bash
python3 -B examples_local/ex07_unicode.py
```

### 实际输出

```text
'中文'（U+4E2D U+6587）长度=2，满足 Len(2, 2)=True
'mā'（U+006D U+0061 U+0304）长度=3，满足 Len(2, 2)=False
'mā'（U+006D U+0101）长度=2，满足 Len(2, 2)=True
'一二'  IsDigit=False，IsAscii=False
'１２'  IsDigit=True，IsAscii=False
'12'  IsDigit=True，IsAscii=True
```

**为什么两行拼音看起来相同，长度却不同？** 当 `text` 是字符串时，Python 的 `len(text)` 统计 Unicode 码点。`"ma\u0304"` 中的 `a` 和组合长音符各占一个码点，加上 `m` 共三个。示例从 `unicodedata` 导入 `normalize`，调用 `normalize("NFC", decomposed)` 将 `a` 和长音符合成一个 `ā`（U+0101），整串长度变为 2。`Len` 本身不会做规范化。

**怎样限定为 ASCII 数字？** `IsDigit` 使用 `str.isdigit`，接受全角数字 `１２`，但不接受汉字数词 `一二`。若只允许由 `0` 到 `9` 组成的非空字符串，调用方可以要求两个谓词同时为真。

## 常见坑

- **读注解时丢失约束。** 用 `get_type_hints(obj, include_extras=True)` 保留 `Annotated` 元数据，再用 `get_args` 拆解。示例 01 直接读取类型别名，省去了第一步。读取约束后仍需显式检查输入。
- **假定每个分组都能解包成两项。** 示例 02 的 `lower, upper = interval` 依赖恰好给出了两个边界。`Interval(gt=4)` 和 `Len(0, 3)` 都只生成一项。处理任意分组时，应迭代并按约束类型判断。
- **把数字字符直接交给 `int()`。** 示例 03 的 `"²"` 能通过 `str.isdigit`，但 `int("²")` 会抛出 `ValueError`。若输入只允许 ASCII 数字，可像示例 07 那样同时检查 `IsDigit` 和 `IsAscii`。
- **只检查转换是否成功。** 示例 05 中的 `float("NaN")` 能成功返回。`IsNotInfinite` 也会接受 NaN。要同时排除 NaN 和正负无穷，应使用 `IsFinite`。
- **把示例数据的断言当作通用规则。** 示例 04 和 05 的 `assert` 核对的是内置样本的预期结果。更换订单或 CSV 后需同步调整预期。计算平均值前还要处理没有有效读数的情况。
- **混用时区名称和固定偏移。** 示例 06 中 `Timezone("JST")` 按名称匹配，`Timezone(PLUS_NINE)` 按固定偏移匹配。若希望接受所有带时区的时间，传入字面量 `...`，写作 `Timezone(...)`。

## 本地测试与示例运行汇总

使用 Python 3.12.3 离线运行，已确认测试与示例均从当前项目的 `annotated_types/__init__.py` 导入 0.9.0 版。运行仓库测试所需的 pytest 9.2.0 及其依赖来自本地缓存。

| 检查范围 | 运行结果 |
| --- | --- |
| `python3 -B -m unittest test_local` | 42 项本地测试全部通过。 |
| pytest 合并运行 `test_local.py` 和 `tests/` | 共 298 项通过，包含上述 42 项和仓库原有的 256 项。另有 64 个子测试全部通过。 |
| 逐个运行 `examples_local/` 下的示例 01 至 07 | 7 个脚本均正常退出，标准错误输出为空。共 38 行标准输出，与各示例的记录逐行一致。 |

本次没有失败项，无需修复。

## 总结与适用场景

**当多个地方需要共享同一条字段规则时，可以把它写成 `Annotated` 类型别名。** 例如，`OrderQuantity` 将订货范围和整箱要求写在一起。仓库程序可以读取它计算箱数，测试也可以据此选取边界样本。只识别基础类型的工具仍能把它当作 `int` 使用。

| 场景 | 适合写进注解的规则 | 应用还要做什么 |
| --- | --- | --- |
| [批量订货](examples_local/ex04_real.py) | `Interval(ge=12, le=120)` 限定数量，`MultipleOf(12)` 表示整箱订购。 | 检查输入类型，计算箱数，向调用方说明退回原因。 |
| [导入传感器读数](examples_local/ex05_compose.py) | `IsFinite[float]` 排除非有限数，`Interval(ge=0, le=100)` 限定湿度范围。 | 解析 CSV 文本，决定如何处理缺失值和无效行。 |
| [接收时间戳](examples_local/ex06_options.py) | `Timezone(...)` 要求时间带有时区。 | 明确是否接受任意时区，以及保存前是否统一转换为 UTC。 |
| [校验多语言文本](examples_local/ex07_unicode.py) | `Len` 表达长度限制，`IsDigit` 与 `IsAscii` 可组合限制字符范围。 | 确定是否先做 Unicode 规范化，以及业务需要统计码点还是用户看到的字符。 |

若还要生成 Schema 或测试数据，优先使用工具能直接读取的边界、长度和倍数约束。常用约束表达不了的单值规则可以用 `Predicate`，但下游工具未必能把任意 Python 函数转换为 Schema。

**接入前先确认谁执行校验。** 可以传入一个已知越界的值，验证目标框架或自己的检查函数能否拒绝它。像“结束时间必须晚于开始时间”这样依赖多个字段的规则，适合在取得完整记录后由应用统一检查。
