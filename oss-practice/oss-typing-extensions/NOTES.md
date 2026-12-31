# typing_extensions 学习笔记

## 解决什么问题

[README](README.md#overview) 列出了两个目标。

1. **让旧版 Python 也能使用新的类型标注。** 例如，Python 3.13 才把 `TypeIs` 加入 `typing`。在本库支持的更早版本中，可以用 `from typing_extensions import TypeIs`。
2. **让开发者提前试用类型系统提案。** 在相关 PEP 获批或进入标准库之前，开发者就可以尝试新写法。例如，当前源码实现了内联字典类型 `TypedDict[{"x": int, "y": int}]`，并将对应的 PEP 764 标为待定。

模块根据 Python 版本和标准库已有的功能选择实现。比如，标准库已有 `Self` 时直接导出 `typing.Self`，否则由本库提供兼容实现。mypy 和 pyright 等静态类型检查器会按与 `typing` 中对应形式相同的规则处理这些标注。

## 三个常用 API

- **`TypedDict` 描述字典的键和值。** 默认每个键都必须出现。`label: NotRequired[str]` 表示可以省略键，`label: Optional[str]` 则表示键仍须出现，但值可以是 `None`。运行时得到的是普通字典，不会自动校验字段。
- **`Protocol` 描述对象需要提供的成员。** 示例 01 的 `HasPosition` 要求对象提供 `position: Point`。只要属性类型兼容，`Cursor` 就能满足协议，无需显式继承它。
- **`Self` 表示调用方法的实例所属的具体类型。** 示例 01 的 `Cursor.move()` 用 `Self` 标注返回类型。如果子类继承这个方法，类型检查器会将子类实例调用 `move()` 的结果推断为该子类。

## 公开 API 清单

以下按用途整理 [源码中 `__all__` 的初始列表](src/typing_extensions.py#L21)，共 119 个名称，包含从标准库重新导出的名称和兼容别名。

| 用途 | 导出名称 |
| --- | --- |
| 字典结构与字段约束 | `TypedDict`、`Required`、`NotRequired`、`ReadOnly`、`NoExtraItems`、`is_typeddict` |
| 结构化协议与成员查询 | `Protocol`、`runtime_checkable`、`runtime`、`is_protocol`、`get_protocol_members` |
| 内置操作对应的协议 | `SupportsAbs`、`SupportsBytes`、`SupportsComplex`、`SupportsFloat`、`SupportsIndex`、`SupportsInt`、`SupportsRound` |
| 类、成员与继承约束 | `Self`、`Type`、`ClassVar`、`Final`、`final`、`override`、`disjoint_base` |
| 具名元组与数据类行为 | `NamedTuple`、`dataclass_transform` |
| 基础类型与类型组合 | `Any`、`Union`、`Optional`、`Literal`、`LiteralString`、`Never`、`NoReturn` |
| 类型别名、独立类型与类型表达式 | `TypeAlias`、`TypeAliasType`、`NewType`、`TypeForm` |
| 泛型、类型参数与解包 | `Generic`、`TypeVar`、`IntVar`、`TypeVarTuple`、`Unpack`、`NoDefault` |
| 可调用对象与参数列表 | `Callable`、`ParamSpec`、`ParamSpecArgs`、`ParamSpecKwargs`、`Concatenate` |
| 函数重载与查询 | `overload`、`get_overloads`、`clear_overloads` |
| 类型收窄与静态检查辅助 | `TypeGuard`、`TypeIs`、`assert_type`、`assert_never`、`reveal_type`、`cast`、`TYPE_CHECKING`、`no_type_check` |
| 标注元数据与弃用提示 | `Annotated`、`Doc`、`deprecated` |
| 读取标注与解析前向引用 | `get_annotations`、`get_type_hints`、`Format`、`ForwardRef`、`evaluate_forward_ref`、`type_repr` |
| 查询泛型来源、参数与原始基类 | `get_origin`、`get_args`、`get_original_bases` |
| 哨兵对象 | `sentinel`、`Sentinel` |
| 容器、序列与集合接口 | `Container`、`Collection`、`Sized`、`Hashable`、`Sequence`、`MutableSequence`、`AbstractSet`、`MutableSet` |
| 映射与视图 | `Mapping`、`MutableMapping`、`MappingView`、`ItemsView`、`KeysView`、`ValuesView` |
| 具体容器类型 | `List`、`Tuple`、`Dict`、`Set`、`FrozenSet`、`Deque`、`DefaultDict`、`OrderedDict`、`Counter`、`ChainMap` |
| 迭代与生成器 | `Iterable`、`Iterator`、`Reversible`、`Generator` |
| 异步操作与异步迭代 | `Awaitable`、`Coroutine`、`AsyncIterable`、`AsyncIterator`、`AsyncGenerator` |
| 上下文管理器 | `ContextManager`、`AsyncContextManager` |
| 文本与正则表达式 | `Text`、`AnyStr`、`Pattern`、`Match` |
| 读写接口与缓冲区 | `IO`、`TextIO`、`BinaryIO`、`Reader`、`Writer`、`Buffer` |

源码还会按运行环境向 `__all__` 追加两个名称。

- [`CapsuleType`](src/typing_extensions.py#L3410) 在能从 `types.CapsuleType` 或 `_socket.CAPI` 取得胶囊对象的类型时导出。
- [`no_type_check_decorator`](src/typing_extensions.py#L3789) 仅在 Python 3.15 之前导出，用于让装饰器具备 `no_type_check` 的效果。

## 示例 01：移动光标

[`ex01_basic.py`](examples_local/ex01_basic.py) 用 `TypedDict` 定义坐标字典 `Point`。`show_position()` 通过 `HasPosition` 协议读取光标的位置。`move()` 更新坐标并返回 `self`，所以 `cursor.move(2, 3).move(1, -1)` 连续移动同一个光标，从 `(0, 0)` 经 `(2, 3)` 到达 `(3, 2)`。脚本只打印起点和终点。

在项目根目录运行 `python3 -I -B -S examples_local/ex01_basic.py`。脚本从本项目的 `src` 目录导入 `typing_extensions`。

### 实际输出（Python 3.12.3）

```text
坐标 (0, 0)
坐标 (3, 2)
```

## 示例 02：画布配置与字段约束

[`ex02_more.py`](examples_local/ex02_more.py) 用 `TypedDict` 定义画布配置。`total=False` 让键默认可省略，`Required[ReadOnly[str]]` 则把 `name` 标为必填且只读。示例提供了宽度 800，省略了高度，因此 `options.get("height", 600)` 取默认值 600。

`get_type_hints(CanvasOptions)` 默认将 `name` 的标注简化为 `str`，传入 `include_extras=True` 会保留 `Required` 和 `ReadOnly`。脚本用断言核对了三组键和两种标注结果。这些字段约束供静态类型检查器使用，运行时的普通字典仍可修改。

在项目根目录运行 `python3 -I -B -S examples_local/ex02_more.py`。

### 实际输出（Python 3.12.3）

```text
草图 800 × 600
必填键 ['name']
可选键 ['height', 'width']
只读键 ['name']
name 的默认标注 <class 'str'>
name 的完整标注 typing.Required[typing_extensions.ReadOnly[str]]
```

## 示例 03：TypedDict 的边界情况

[`ex03_edge.py`](examples_local/ex03_edge.py) 验证了三种情况。

- **空字段**　`TypedDict("Empty", {})` 显式声明零个字段，`Empty()` 和 `get_type_hints(Empty)` 都返回空字典。
- **特殊键名**　`class` 是 Python 关键字，`data-count` 含有连字符。用函数式写法声明字段后，`get_type_hints(Element)` 会保留这两个键的原名和对应类型。
- **参数冲突**　在静态类型检查中，`closed=True` 表示不允许额外键，`extra_items=int` 表示额外键的值必须是整数。示例同时指定了两者，库在定义 `Invalid` 时就抛出 `TypeError`。脚本捕获并核对了这个预期异常。

在项目根目录运行 `python3 -I -B -S examples_local/ex03_edge.py`。

### 实际输出（Python 3.12.3）

```text
空字典 {}
特殊键名 {'class': 'badge', 'data-count': 3}
参数冲突 TypeError Cannot combine closed=True and extra_items
```

## 示例 04：办公用品补货清单

[`ex04_real.py`](examples_local/ex04_real.py) 根据三条模拟库存记录生成补货建议。`StockItem` 用 `TypedDict` 描述商品名称、现有库存和目标库存。`pack_size: NotRequired[int]` 表示可以省略每包件数，省略时按单件采购。`plan_restock()` 用 `NamedTuple` 定义的 `RestockLine` 分别记录商品名称、库存缺口和建议采购量。

签字笔的目标库存为 24 件，现有 5 件，缺 19 件。每包 12 件，需要买 2 包，共 24 件。文件夹按单件补齐 3 件。订书机已达到目标库存，因此清单中只有两种商品。

在项目根目录运行 `python3 -I -B -S examples_local/ex04_real.py`。

### 实际输出（Python 3.12.3）

```text
签字笔 缺 19 件，建议补货 24 件
文件夹 缺 3 件，建议补货 3 件
合计 2 种商品，补货 27 件
```

## 示例 05：从库存 CSV 生成 JSON 补货清单

[`ex05_compose.py`](examples_local/ex05_compose.py) 复用示例 04 的 `StockItem` 和 `plan_restock()`，用标准库完成数据的读写。

1. `io.StringIO` 把模拟的 CSV 文本作为内存文件交给 `csv.DictReader`。脚本用 `StockItem.__required_keys__` 检查表头，手动把数量转为整数。包装规格留空时省略 `pack_size`，按单件采购。
2. `plan_restock()` 算出补货清单。每条 `NamedTuple` 记录通过 `_asdict()` 转成字典，让 JSON 保留字段名。
3. `write_report()` 用 `typing_extensions.Writer[str]` 标注输出目标。脚本把 `sys.stdout` 传给它，`json.dump()` 直接输出中文清单。[`test_local.py`](test_local.py) 使用 `io.StringIO` 接收同一份 JSON，方便断言核对。

在项目根目录运行 `python3 -I -B -S examples_local/ex05_compose.py`。

### 实际输出（Python 3.12.3）

```json
[
  {
    "name": "签字笔",
    "shortage": 19,
    "quantity": 24
  },
  {
    "name": "文件夹",
    "shortage": 3,
    "quantity": 3
  }
]
```

## 示例 06：控制类型标注的读取方式

[`ex06_options.py`](examples_local/ex06_options.py) 用三种方式读取 `total_units(stock: "Stock") -> int` 的标注。`Stock` 只在 `if TYPE_CHECKING:` 中定义，运行时需要另行提供这个名称才能解析它。

- 默认使用 `Format.VALUE`，保留字符串 `"Stock"` 和返回类型 `int`。
- 传入 `format=Format.STRING`，所有标注都以字符串表示，适合展示函数签名。
- 传入 `eval_str=True` 和 `locals={"Stock": dict[str, int]}`，将 `"Stock"` 解析为 `dict[str, int]`。字符串求值只支持 `Format.VALUE`，应仅用于可信标注。

在项目根目录运行 `python3 -I -B -S examples_local/ex06_options.py`。

### 实际输出（Python 3.12.3）

```text
默认读取 {'stock': 'Stock', 'return': <class 'int'>}
字符串格式 {'stock': 'Stock', 'return': 'int'}
解析别名后 {'stock': dict[str, int], 'return': <class 'int'>}
```

## 示例 07：中文键名与 Unicode 规范化

[`ex07_unicode.py`](examples_local/ex07_unicode.py) 用 `TypedDict` 声明饮品库存。`get_type_hints(DrinkStock)` 保留了中文键名 `绿茶` 及其类型 `int`。

两个看起来一样的 `Café` 为什么只有一个能匹配？输入 `"Cafe\u0301"` 以 `e` 和组合重音符（`U+0065 U+0301`）结尾，声明的字段名以单个 `é`（`U+00E9`）结尾。Python 字典按字符串的实际码点序列比较键。用 `unicodedata.normalize("NFC", raw)` 将输入规范化后，就能匹配已采用 NFC 的字段名。

在项目根目录运行 `python3 -I -B -S examples_local/ex07_unicode.py`。

### 实际输出（Python 3.12.3）

```text
绿茶库存 8 杯，字段类型 int
原始输入 Café (U+0043 U+0061 U+0066 U+0065 U+0301)，匹配字段 False
NFC 规范化后 Café (U+0043 U+0061 U+0066 U+00E9)，匹配字段 True
```

## 常见坑

| 示例 | 容易遇到的问题 | 原因和处理方法 |
| --- | --- | --- |
| [01](examples_local/ex01_basic.py) | `isinstance(cursor, HasPosition)` 抛出 `TypeError` | 示例中的协议仅用于静态标注。[测试中的同名协议](test_local.py#L85) 加了 `@runtime_checkable` 才能这样检查。运行时只检查成员是否存在，不核对 `position` 的值类型。 |
| [02](examples_local/ex02_more.py) | 省略 `height` 和传入 `None` 的结果不同 | 示例省略了键，`options.get("height", 600)` 返回 600。若键存在且值为 `None`，则返回 `None`。要同时允许省略和空值，可在 `total=False` 下写 `height: Optional[int]`，并单独处理空值。 |
| [02](examples_local/ex02_more.py) | 读取标注时只看到 `str`，或写入只读字段仍然成功 | 用 `get_type_hints(CanvasOptions, include_extras=True)` 查看完整限定符。`ReadOnly` 供静态检查器使用，运行时字典仍可写。 |
| [03](examples_local/ex03_edge.py) | 改成 `closed=False` 后仍与 `extra_items=int` 冲突 | 当前实现会检查是否显式传入了布尔值。要指定额外键的值类型，省略 `closed` 参数即可。 |
| [04](examples_local/ex04_real.py) / [05](examples_local/ex05_compose.py) | CSV 里把每包件数填成 `0` 导致报错 | `pack_size` 列缺失或单元格为空字符串时，按单件采购。字符串 `"0"` 会转成整数 0。商品需要补货时，`plan_restock()` 会拒绝非正数并抛出 `ValueError`。 |
| [06](examples_local/ex06_options.py) | 解析 `"Stock"` 时抛出 `NameError` | `TYPE_CHECKING` 在运行时为假。使用 `eval_str=True` 时，通过 `locals` 提供别名。只需显示标注时，单独用 `format=Format.STRING`。同时开启两项会抛出 `ValueError`。 |
| [07](examples_local/ex07_unicode.py) | 规范化后键名仍然不匹配 | NFC 可以把 `"Cafe\u0301"` 合成为 `"Café"`，但不会消除大小写差异或尾随空格。`"café"` 和 `"绿茶 "` 仍然找不到对应字段。 |

## 内部实现

以下沿着前面示例的执行过程阅读 [`src/typing_extensions.py`](src/typing_extensions.py)。运行时行为以本地 Python 3.12.3 为例。下划线开头的辅助函数和元类属于实现细节，可能随版本变化。

### 导入时如何选择实现

模块对每个功能分别检查标准库属性或 Python 版本。例如，[自引用类型 `Self`](src/typing_extensions.py#L1949) 在当前环境直接指向 `typing.Self`。在缺少它的版本中，[`_SpecialForm`](src/typing_extensions.py#L321) 保存名称、文档和处理下标的函数。`Self` 对应的函数会拒绝 `Self[int]` 这样的写法。

允许带参数的 [`ReadOnly`](src/typing_extensions.py#L2042) 在本地走另一条路径。`ReadOnly[str]` 先用 `typing._type_check` 检查参数，再用 `typing._GenericAlias` 封装标注。因此 `get_origin(ReadOnly[str])` 得到 `ReadOnly`，`get_args(ReadOnly[str])` 得到单元素元组 `(str,)`。下面的字段分类就用到了这种分解方式。

### TypedDict 如何记录字段约束

类定义通过 [`__mro_entries__`](src/typing_extensions.py#L1427) 引入带有元类的内部基类。函数式和内联写法通过 [`_create_typeddict`](src/typing_extensions.py#L1317) 把字段整理成标注字典。三种入口最终都由 [`_TypedDictMeta.__new__`](src/typing_extensions.py#L1143) 创建类型。

1. 检查基类和参数组合。示例 03 同时指定 `closed=True` 和 `extra_items=int` 时，创建类型的过程在这里抛出 `TypeError`。
2. 合并基类的标注和字段集合，再处理当前类的字段。[`_get_typeddict_qualifiers`](src/typing_extensions.py#L1120) 从外到内逐层读取标注，遇到 `Annotated` 就继续检查它包裹的类型，遇到字段限定符就依次产出。
3. [字段分类循环](src/typing_extensions.py#L1240) 先看 `Required` 或 `NotRequired`，都没有才采用当前类的 `total`。再独立判断是否有 `ReadOnly`。每次将键加入一侧集合时，也从另一侧移除。
4. [将四个集合保存为 `frozenset`](src/typing_extensions.py#L1298)。示例 02 的 `CanvasOptions` 虽然设置了 `total=False`，但 `name` 带有 `Required[ReadOnly[str]]`，所以同时出现在必填和只读集合中。

| 判断维度 | 类属性 | `CanvasOptions` 中的键 |
| --- | --- | --- |
| 必填 | `__required_keys__` | `name` |
| 可省略 | `__optional_keys__` | `width`、`height` |
| 只读 | `__readonly_keys__` | `name` |
| 可写 | `__mutable_keys__` | `width`、`height` |

元类把 `__call__` 设为 `dict`，因此调用已定义的类型会得到普通字典。示例 05 需要主动校验 CSV 表头，用 `StockItem.__required_keys__.difference(reader.fieldnames or ())` 求出缺失的必填列，再用 `int()` 转换数值。

### Protocol 如何检查对象

在本地的 [`_ProtocolMeta`](src/typing_extensions.py#L725) 实现中，创建协议时会调用 [`_get_protocol_attrs`](src/typing_extensions.py#L675)。它按方法解析顺序（MRO）遍历类，从类字典和标注字典中收集名称，过滤内部属性，用集合 `__protocol_attrs__` 去重。这样，只有标注、没有初始值的 `position` 也会成为协议成员。

[`@runtime_checkable`](src/typing_extensions.py#L876) 启用运行时检查，并把非方法成员记入 `__non_callable_proto_members__`。[实例检查](src/typing_extensions.py#L779) 先尝试 `ABCMeta` 的判断，未通过时再用 `inspect.getattr_static` 逐项查找成员。缺少成员或方法被设为 `None` 时，检查提前结束。这个过程不会核对方法签名。

在 [`test_local.py`](test_local.py) 中，`Cursor` 在初始化时才设置 `position`。因此 `isinstance(Cursor(), HasPosition)` 能找到它，而 [`issubclass(Cursor, HasPosition)`](src/typing_extensions.py#L753) 会因协议含有数据成员而抛出 `TypeError`。Python 3.14 起，本库直接导出 `typing.Protocol`。

### 泛型参数如何收集和补默认值

本地版本的 [`_collect_parameters`](src/typing_extensions.py#L2818) 按首次出现的顺序把类型参数加入列表，遇到嵌套元组就递归处理，最后返回去重后的元组。它还检查 `Generic` 和 `Protocol` 的参数顺序，例如带默认值的普通类型参数后面不能再跟必填参数。

[`_set_default`](src/typing_extensions.py#L1664) 用哨兵对象 `NoDefault` 区分未指定默认值和显式指定 `default=None`。以 `Pair(Generic[T, U])` 为例，若 `U = TypeVar("U", default=int)`，传入 `Pair[str]` 时，[`__typing_prepare_subst__`](src/typing_extensions.py#L1716) 发现已给实参数量正好等于 `U` 的位置索引，就追加默认值。此时 `get_args(Pair[str])` 返回 `(str, int)`。

为了让标准库泛型也识别这些规则，当前环境导入本库时会替换 `typing` 模块内的 [`_check_generic`](src/typing_extensions.py#L2727) 和 [`_collect_parameters`](src/typing_extensions.py#L2874)。这两处替换受 [PEP 696 版本判断](src/typing_extensions.py#L158) 控制。

### 读取标注时如何处理嵌套和前向引用

| 入口 | 本地兼容实现的处理过程 |
| --- | --- |
| [`get_type_hints`](src/typing_extensions.py#L1588) | 先让标准库用 `include_extras=True` 解析类型。调用方要求保留限定符时直接返回，否则由 [`_strip_extras`](src/typing_extensions.py#L1533) 递归剥除 `Annotated`、`Required`、`NotRequired` 和 `ReadOnly`。泛型或联合类型的参数没有变化时复用原对象。 |
| [`get_annotations`](src/typing_extensions.py#L3428) | 每次返回新的标注字典。默认保留原值，`Format.STRING` 将非字符串标注转成文本。示例 06 开启 `eval_str=True` 后，函数用指定的命名空间对字符串求值，因而能在 `locals` 中找到 `Stock`。 |
| [`evaluate_forward_ref`](src/typing_extensions.py#L3669) | 对简单名称依次查找局部、全局和内置命名空间。找不到名称时，默认抛出 `NameError`，在 `Format.FORWARDREF` 模式下返回原引用。递归解析嵌套类型时用 `_recursive_guard` 记录正在处理的引用。 |

同一个 `Format.FORWARDREF` 在不同入口的效果值得区分。在 Python 3.12.3 上，`get_annotations(total_units, format=Format.FORWARDREF)` 和默认读取一样，保留字符串 `"Stock"`。上表最后一行处理的是已构造的 `ForwardRef` 对象。Python 3.14 起，[标注读取与格式枚举](src/typing_extensions.py#L3415) 由标准库 `annotationlib` 提供。

## 总结与适用场景

选择导入来源时，先看项目支持的最低 Python 版本。若该版本的 `typing` 已提供所需的 API 和行为，直接从标准库导入即可。若项目仍支持 Python 3.12，又想用 Python 3.13 引入的 `TypeIs`，可以统一从 `typing_extensions` 导入。库能补充类型标注工具，代码中的语法仍须由目标解释器支持。

| 开发场景 | 选择与用法 | 对应示例 |
| --- | --- | --- |
| 让不同类共用一个函数 | 用 `Protocol` 声明函数实际需要的属性或方法。例如，显示坐标只需要对象提供 `position`。 | [移动光标](examples_local/ex01_basic.py) |
| 设计可连续调用的方法 | 方法返回当前实例时，用 `Self` 保留调用者的具体类型，子类也能沿用这个标注。 | [移动光标](examples_local/ex01_basic.py) |
| 描述配置或导入记录 | 用 `TypedDict` 按键声明值类型，用 `Required` 和 `NotRequired` 表达键能否省略，用 `ReadOnly` 标记只读字段。 | [画布配置](examples_local/ex02_more.py) |
| 返回字段固定的计算结果 | 用 `NamedTuple` 为结果字段命名。补货清单用 `shortage` 表示实际缺口，用 `quantity` 表示按整包取整后的采购量。 | [补货计算](examples_local/ex04_real.py) |
| 生成接口文档或提取字段信息 | 展示标注文本用 `get_annotations(..., format=Format.STRING)`。解析类型并保留限定符用 `get_type_hints(..., include_extras=True)`。 | [读取标注](examples_local/ex06_options.py) |

**类型标注和运行时校验各有分工。** 以 [CSV 补货清单](examples_local/ex05_compose.py) 为例，`StockItem` 让静态检查器知道哪些键必填、哪些值应为整数。读取文件时，`read_stock()` 仍须检查表头并用 `int()` 转换文本。计算补货量时，`plan_restock()` 还要检查每包件数是否大于零。即使输入符合 `int` 标注，数值也可能违反业务规则。

## 本地测试与示例运行汇总

本次使用 Python 3.12.3 离线运行，加载本项目的 [`src/typing_extensions.py`](src/typing_extensions.py)。

| 测试范围 | 总数 | 通过 | 跳过 | 失败 | 错误 |
| --- | ---: | ---: | ---: | ---: | ---: |
| [本地测试](test_local.py) | 39 | 39 | 0 | 0 | 0 |
| [原库测试](src/test_typing_extensions.py) | 579 | 567 | 12 | 0 | 0 |
| 合计 | 618 | 606 | 12 | 0 | 0 |

原库的 12 个测试按 Python 版本条件跳过，涉及延迟求值、前向引用和部分 API 的版本差异。表中按 `unittest` 的测试方法计数，Unicode 字段匹配的 7 个子用例计为 1 个测试。

[`examples_local`](examples_local/) 下的 7 个示例（01 至 07）全部正常退出，标准输出与各节记录逐字一致。示例 03 按预期捕获了参数冲突引发的 `TypeError`。本次没有需要修复的失败项。
