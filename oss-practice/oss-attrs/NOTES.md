# attrs 学习笔记

## 第 1 步 · attrs 解决什么问题

给普通 Python 类加一个字段，往往要同步修改构造方法、打印输出和相等比较。漏改一处，就可能出现两个对象的字段值不同、比较结果却相等的情况。attrs 让这些方法共用一份字段声明。用 `@define` 装饰类后，attrs 默认生成 `__init__`、`__repr__`、`__eq__` 和 `__ne__`，业务方法仍可直接写在类里。

字段可以用类型注解声明，也可以全部用 `field()` 声明。**类型注解本身不会触发运行时检查。** 需要规范输入时用 `converter`，需要拒绝不合格的值时用 `validator`。

下面的片段从项目根目录运行。后面的独立示例会根据脚本位置自动找到本项目的 `src/`。

```python
import sys
from pathlib import Path

sys.path.insert(0, str(Path.cwd() / "src"))

from attrs import asdict, define, field, validators


@define
class Batch:
    count: int = field(converter=int, validator=validators.gt(0))
    labels: list[str] = field(factory=list)


batch = Batch("3")
assert batch == Batch(3)
assert asdict(batch) == {"count": 3, "labels": []}
assert batch.labels is not Batch(3).labels
```

初始化时，`int` 先把 `"3"` 转成整数，字段赋值完成后，`gt(0)` 再检查数量是否为正。每次省略 `labels` 都会创建独立的列表。可变类用 `@define` 时，重新赋值默认也会先转换再校验，所以 `batch.count = "0"` 会抛出 `ValueError`，原值仍为 `3`。

## 公开 API 清单

以下按用途整理 [`attrs.__all__`](src/attrs/__init__.py) 声明的公开名称，五个子模块的成员另列在下方。

### 定义类和字段

| API | 用途 |
| --- | --- |
| `define`、`mutable` | 装饰类，默认可变、启用 `slots`。需要排序比较时传 `order=True`。`mutable` 是 `define` 的别名。 |
| `frozen` | 冻结实例，阻止初始化后的字段赋值和删除。字段引用的列表等对象仍可原地修改。 |
| `field` | 配置单个字段的默认值、转换、校验、构造参数、显示和比较行为。 |
| `Factory` | 按需生成默认值。`field(factory=list)` 等价于 `field(default=Factory(list))`。 |
| `Converter` | 包装转换函数，通过 `takes_self`、`takes_field` 让它额外接收实例或字段描述。 |
| `NOTHING`、`NothingType` | `NOTHING` 表示没有提供默认值，能与显式的 `None` 区分。`NothingType` 用于标注这个特殊值。 |
| `KW_ONLY` | 用 `_: KW_ONLY` 标记分界线，后续字段默认只能用关键字传参。 |
| `cmp_using` | 将自定义比较函数包装成类，供字段的 `eq` 或 `order` 参数使用。 |
| `make_class` | 根据字段名列表或字段定义字典动态建类。沿用 `attr.s` 的默认设置，重新赋值时默认不运行转换和校验。 |

### 操作实例和查询定义

| API | 用途 |
| --- | --- |
| `asdict`、`astuple` | 按字段名导出字典，或按字段顺序导出元组。默认递归处理嵌套的 attrs 实例，都支持 `filter`。 |
| `evolve` | 用指定改动和原实例中 `init=True` 字段的当前值拼出构造参数，再调用构造方法创建新实例。 |
| `assoc` | 浅拷贝后直接替换字段，已弃用。通常使用 `evolve`。 |
| `validate` | 手动运行实例上各字段已配置的校验器，不重新转换值。 |
| `has`、`AttrsInstance` | `has(cls)` 判断类是否具有 attrs 字段。`AttrsInstance` 是用于静态类型标注的实例协议。 |
| `fields`、`fields_dict`、`Attribute` | `fields(Batch)` 返回由只读字段描述组成的元组。`fields(Batch).count` 和 `fields_dict(Batch)["count"]` 指向同一个 `Attribute`。 |
| `resolve_types` | 解析字符串注解和前向引用，更新字段描述的 `type`。 |
| `inspect`、`ClassProps` | `inspect(cls)` 返回生效的类配置 `ClassProps`，可查看是否冻结、生成了哪些方法等。两者均为实验性 API。 |
| `__version__`、`__version_info__` | 从发行包元数据读取版本字符串和结构化版本信息。仅加载本项目的 `src/` 时缺少这份元数据，访问这两个属性会抛出 `importlib.metadata.PackageNotFoundError`。 |

### 五个公开子模块

**`validators`** 提供可传给 `field(validator=...)` 的校验器。自定义校验器接收实例、`Attribute` 和字段值，校验失败时应抛出异常，返回 `False` 不会阻止赋值。

| 用途 | `attrs.validators` 成员 |
| --- | --- |
| 检查类型、可调用性、允许值或正则匹配 | `instance_of`、`is_callable`、`in_`、`matches_re` |
| 比较大小、排除指定值、限制长度 | `lt`、`le`、`gt`、`ge`、`ne`、`min_len`、`max_len` |
| 允许 `None`、组合条件或取反 | `optional`、`and_`、`or_`、`not_` |
| 检查可迭代对象的元素或映射的键和值 | `deep_iterable`、`deep_mapping` |
| 查询、设置或临时关闭全局校验，切换时不保证线程安全 | `get_disabled`、`set_disabled`、`disabled` |

- **`converters`** 提供 `pipe` 串联转换器，`optional` 保留 `None`，`default_if_none` 替换 `None`，`to_bool` 将 `"yes"`、`"off"` 等常见输入转为布尔值。
- **`setters`** 用于配置 `on_setattr`。`convert` 和 `validate` 在赋值时执行转换和校验，`pipe` 串联多个钩子，`frozen` 冻结单个字段，`NO_OP` 可让字段跳过类级赋值钩子。
- **`filters`** 的 `include`、`exclude` 按字段名、`Attribute` 或值的类型筛选导出内容。例如 `asdict(batch, filter=filters.exclude("labels"))` 只保留数量。
- **`exceptions`** 包括冻结错误 `FrozenError` 及其子类 `FrozenInstanceError`、`FrozenAttributeError`，类与字段错误 `NotAnAttrsClassError`、`AttrsAttributeNotFoundError`、`IllegalFieldNameError`、`DefaultAlreadySetError`、`UnannotatedAttributeError`，以及 `NotCallableError`、`PythonTooOldError`。

## 源码阅读入口

[`README.md`](README.md) 用 `SomeClass` 展示了字段声明、默认值工厂和对象比较，也说明经典接口 `@attr.s`、`attr.ib` 会继续保留。现代接口从 [`src/attrs/`](src/attrs/) 导出，主要实现位于 [`src/attr/`](src/attr/)。从 [`_next_gen.py`](src/attr/_next_gen.py) 可查 `define` 和 `field` 的默认行为，[`_make.py`](src/attr/_make.py) 负责收集字段、生成方法，[`_funcs.py`](src/attr/_funcs.py) 实现导出和类型解析等操作。

## 第 2 步 · 基本用法

[`examples_local/ex01_basic.py`](examples_local/ex01_basic.py) 用 `@define` 定义二维坐标点 `Point`。`x` 是必填字段，`y` 用 `field(default=0)` 设置默认值。

在项目根目录运行以下命令，脚本会从本项目的 `src/` 导入库。

```bash
python3 -I -B -S examples_local/ex01_basic.py
```

实际输出

```text
Point(x=3, y=0)
True
False
{'x': 3, 'y': 0}
```

`Point(3)` 省略了 `y`，因此与 `Point(3, 0)` 相等，与 `Point(3, 4)` 不相等。最后一行是 `asdict(point)` 按字段名导出的字典。

## 第 3 步 · 用 `evolve()` 更新冻结记录

[`examples_local/ex02_more.py`](examples_local/ex02_more.py) 用 `@frozen` 定义商品明细 `LineItem`。`LineItem("pencil", "3")` 把字符串数量转成整数 `3`。直接给 `item.quantity` 赋值会抛出 `FrozenInstanceError`。`evolve(item, quantity="5")` 会保留商品名，创建一条数量为 5 的新记录，原记录的数量仍为 3。

在项目根目录运行

```bash
python3 -I -B -S examples_local/ex02_more.py
```

实际输出

```text
直接赋值失败 FrozenInstanceError
原记录 LineItem(product='pencil', quantity=3)
新记录 LineItem(product='pencil', quantity=5)
数量校验失败 'quantity' must be > 0: 0
```

`evolve()` 创建新实例时会再次执行字段的转换和校验。`converter=int` 先把 `"0"` 转为整数 `0`，随后 `validator=validators.gt(0)` 因数量不大于零而抛出 `ValueError`。示例捕获了这两次预期的异常。

## 第 4 步 · 字符串的类型和长度边界

[`examples_local/ex03_edge.py`](examples_local/ex03_edge.py) 给 `Tag.text` 配置了三个按顺序执行的校验器。`instance_of(str)` 先检查类型，`min_len(1)` 和 `max_len(3)` 再检查字符串长度，允许的范围是 1 到 3，包含两端。

在项目根目录运行

```bash
python3 -I -B -S examples_local/ex03_edge.py
```

实际输出

```text
'' -> ValueError: Length of 'text' must be >= 1: 0
' \t ' -> Tag(text=' \t ')
'雪' -> Tag(text='雪')
'雪\n★' -> Tag(text='雪\n★')
'abcd' -> ValueError: Length of 'text' must be <= 3: 4
None -> TypeError: 'text' must be <class 'str'> (got None that is a <class 'NoneType'>).
42 -> TypeError: 'text' must be <class 'str'> (got 42 that is a <class 'int'>).
```

- 空字符串和 `"abcd"` 分别低于下限、超过上限，都会触发 `ValueError`。
- `"雪"` 和 `"雪\n★"` 的长度分别为 1 和 3，恰好落在两个边界上。输出用 `repr` 显示换行符和制表符。
- **纯空白也能通过长度校验。** `" \t "` 包含两个空格和一个制表符，`len()` 的结果是 3。若要拒绝纯空白输入，还需检查 `text.strip()` 是否为空。
- `None` 和 `42` 在类型检查时就触发了 `TypeError`，后续长度校验不会执行。

## 第 5 步 · 文具店整包补货

[`examples_local/ex04_real.py`](examples_local/ex04_real.py) 读取脚本内虚构的 CSV 盘点表，为库存不足的商品计算采购包数。每行包含商品名、现有库存、目标库存和每包件数。

这份 CSV 的四列都由 `csv.DictReader` 读作字符串。`StockItem(**row)` 通过 `field` 的转换器去掉商品名两端的空白，并将三个数量转为整数。校验器要求商品名非空、库存和目标非负、每包件数大于零。`@frozen` 让盘点记录在计算过程中保持不变。

在项目根目录运行

```bash
python3 -I -B -S examples_local/ex04_real.py
```

实际输出

```text
文具店补货清单
铅笔 订 3 包，每包 10 件，共 30 件
橡皮 订 4 包，每包 5 件，共 20 件
合计采购 50 件
```

铅笔还差 23 件，每包 10 件，向上取整后需订 3 包。橡皮还差 20 件，正好订 4 包。信封已达到目标库存，便签本超过目标，两者都不列入清单。因此库存缺口合计 43 件，整包采购合计 50 件。

## 第 9 步 · 用 attrs、json 和 datetime 生成逾期报告

[`examples_local/ex05_compose.py`](examples_local/ex05_compose.py) 用四条虚构任务演示如何从 JSON 清单生成报告。统计日期固定为 2026 年 4 月 10 日，只有未完成且截止日期早于当天的任务才算逾期。

1. `json.loads()` 读取清单。`Task(**row)` 去掉标题两端的空白，拒绝空标题，并用 `date.fromisoformat` 把日期字符串转为 `datetime.date` 对象。`done` 必须是布尔值，省略时默认为 `False`。
2. 筛选任务后，用 `(as_of - task.due).days` 计算逾期天数。
3. `asdict()` 配合 `filters.exclude("done")` 省略完成标记。字典中的日期仍是 `date` 对象，`json.dumps()` 通过 `default=date.isoformat` 把它编码为日期字符串。

在项目根目录运行

```bash
python3 -I -B -S examples_local/ex05_compose.py
```

实际输出

```json
[
  {
    "title": "盘点库存",
    "due": "2026-04-07",
    "days_overdue": 3
  },
  {
    "title": "补充包装袋",
    "due": "2026-04-09",
    "days_overdue": 1
  }
]
```

“核对订单”已完成，“更新价签”当天到期，因此这两项都未列入报告。

## 第 10 步 · 用字段选项定制商品标签

[`examples_local/ex06_options.py`](examples_local/ex06_options.py) 用 `ProductTag` 表示商品标签。两张标签只要编号相同就视为相等，比较时忽略大小写。编号固定，货架备注可以随时改写。

| 字段 | `field()` 选项 | 效果 |
| --- | --- | --- |
| `code` | `alias="sku"` | 构造时写 `ProductTag(sku="PEN-01")`，读取时用 `tag.code`。 |
| `code` | `eq=str.casefold` | 用 `casefold()` 的结果比较编号，保留原始大小写。 |
| `code` | `on_setattr=setters.frozen` | 只禁止给编号重新赋值。尝试改写时抛出 `FrozenAttributeError`。 |
| `note` | `kw_only=True` | 构造时传备注必须指定参数名。脚本省略了这个参数，先使用默认值 `""`，随后执行 `tag.note = "放在二号货架"`。 |
| `note` | `eq=False`、`repr=False` | 备注不参与相等比较，也不出现在实例的 `repr` 中。 |

在项目根目录运行

```bash
python3 -I -B -S examples_local/ex06_options.py
```

实际输出

```text
编号大小写不同，标签相等 True
添加备注后仍相等 True
标签显示 ProductTag(code='PEN-01')
字典导出 {'code': 'PEN-01', 'note': '放在二号货架'}
改写编号失败 FrozenAttributeError
```

对照“标签显示”和“字典导出”两行可以看到，`asdict()` 使用字段名 `code`，也会导出设置了 `repr=False` 的 `note`。若要在导出时省略备注，可用 `asdict(tag, filter=filters.exclude("note"))`，其中 `filters` 从 `attrs` 导入。

## 第 12 步 · 内部实现

为什么第 10 步的 `ProductTag` 能用 `sku` 构造、用 `code` 读取，却不能再给 `code` 赋值？关键在于 **attrs 在装饰类时收集字段并生成方法，创建实例时直接运行这些方法**。从 [`attrs` 的公开入口](src/attrs/__init__.py) 跟进，[`define()`](src/attr/_next_gen.py#L335) 负责选择默认行为，再把类交给 [`_make.py` 中的 `attrs()`](src/attr/_make.py#L1593) 构建。

### 字段声明如何保存

| 数据结构 | 保存的内容和用途 |
| --- | --- |
| [`_CountingAttr`](src/attr/_make.py#L2858) | 类体中调用 `field()` 时，底层的 [`attrib()`](src/attr/_make.py#L115) 先整理选项，例如把 `factory=list` 包装为 `Factory(list)`。它返回的临时对象用递增的 `counter` 记录创建顺序。 |
| [`Attribute`](src/attr/_make.py#L2597) | 收集字段时，`Attribute.from_counting_attr()` 把字段名、类型注解和暂存选项合成只读描述。对 `ProductTag.code`，`name` 是 `"code"`，`alias` 是 `"sku"`，`eq_key` 是 `str.casefold`。 |
| [`_Attributes`](src/attr/_make.py#L306) | 构建时使用的具名元组，分别保存全部字段、继承的字段，以及从字段名到来源基类的映射。构建器据此判断哪些存储槽可以复用。 |
| [`ClassProps`](src/attr/_make.py#L3029) | 记录类是否冻结、是否使用 `__slots__`、要生成哪些方法等决定。类上的 `__attrs_props__` 保存这份配置，`attrs.inspect(cls)` 可读取它。 |

### 收集字段与处理继承

1. [`_transform_attrs()`](src/attr/_make.py#L435) 默认按注解顺序收集字段，跳过 `ClassVar`。若有显式 `field()` 缺少注解，默认的 `@define` 会捕获 `UnannotatedAttributeError`，改为只收集显式字段，按 `counter` 排序。此时仅写了注解的字段也会被略过。
2. [`_collect_base_attrs()`](src/attr/_make.py#L353) 逆序遍历基类的方法解析顺序（MRO），跳过基类中继承来的字段和当前类已重写的名字。再从后往前用 `seen` 集合去重，让 MRO 中优先级高的同名定义生效。最后把当前类的字段接在继承字段之后。
3. 若提供了 `field_transformer`，先让它调整字段，再检查字段名、构造参数别名和参数顺序。例如，允许按位置传入的必填参数不能排在带默认值的参数后面。

最终的字段描述保存在类的 `__attrs_attrs__` 中。[`_make_attr_tuple_class()`](src/attr/_make.py#L283) 给元组子类的每个字段名添加一个按下标取值的属性。因此 `attrs.fields(ProductTag).code` 和 `attrs.fields(ProductTag)[0]` 指向同一个 `Attribute`。[`fields_dict()`](src/attr/_make.py#L2110) 则每次遍历这个元组，构造一份以字段名为键的新字典。

### 方法在哪里生成

[`_ClassBuilder`](src/attr/_make.py#L739) 按 `ClassProps` 收集 `__init__`、`__eq__`、`__repr__` 等方法的源码片段。[`_eval_snippets()`](src/attr/_make.py#L874) 合并这些片段和所需的全局变量，统一编译、执行，再把函数装进类字典。生成的源码同时写入 `linecache`，调试器和标准库 `inspect` 都能读取。默认的 `slots=True` 会创建带 `__slots__` 的新类，`slots=False` 则直接更新原类。

用标准库 `inspect.getsource(ProductTag.__init__)` 在本地读到的代码如下。

```python
def __init__(self, sku, *, note=attr_dict['note'].default):
    _setattr = _cached_setattr_get(self)
    _setattr('code', sku)
    self.note = note
```

`sku` 来自字段别名，`*` 后面的 `note` 只能用关键字传入。`_setattr` 是绑定到实例的 `object.__setattr__`，初始化时可以直接写入 `code`。之后执行 `tag.code = ...` 会走 [`add_setattr()` 安装的赋值方法](src/attr/_make.py#L1268)，它按字段名查找钩子，调用 `setters.frozen` 并抛出 `FrozenAttributeError`。

### 转换和校验何时执行

- **初始化**时，[`_attrs_to_init_script()`](src/attr/_make.py#L2322) 生成的代码先调用可选的 `__attrs_pre_init__`，再逐字段取值、转换并写入。带工厂的参数用 `NOTHING` 标记缺省，省略时才调用工厂，因此第 1 步的每个 `Batch` 都能获得独立的默认列表。字段写完后统一校验，最后调用可选的 `__attrs_post_init__`。这样校验器就能读取其他已初始化的字段。
- **重新赋值**时，`@define` 创建的可变类默认用 [`setters.pipe`](src/attr/setters.py#L12) 依次执行 `convert`、`validate`，都成功才写入新值。第 1 步的 `batch.count = "0"` 在写入前就抛出异常，所以旧值保留。直接调用 `batch.labels.append(...)` 只改变列表内容，不触发字段赋值钩子。

### 同一份字段描述如何用于比较、导出和更新

- [`_make_eq_script()`](src/attr/_make.py#L1857) 生成的 `__eq__` 先判断两边的类是否相同，类不同就返回 `NotImplemented`。同类实例只比较启用了 `eq` 的字段，用 `and` 短路求值。对 `ProductTag`，实际只需比较两边 `code.casefold()` 的结果。
- [`asdict()`](src/attr/_funcs.py#L54) 按字段名读取值，先应用 `filter`，再应用可选的 `value_serializer`，最后按类型递归处理嵌套实例和容器。因此它也能导出没有实例 `__dict__` 的槽类，且不会自动跳过 `repr=False` 的字段。
- [`evolve()`](src/attr/_make.py#L726) 遍历 `init=True` 的字段。对调用者未提供的参数，它用 `name` 从原实例取值，以 `alias` 为键补入参数字典，最后调用 `cls(**changes)`。因此可以用 `attrs.evolve(tag, sku="PEN-02")` 创建新标签，原标签的编号保持不变。

**未改动的字段也会再次经过转换器。** 第 9 步中，实例的 `task.due` 已经是 `date` 对象。`attrs.evolve(task, done=True)` 会再把它传给只接受字符串的 `date.fromisoformat`，触发 `TypeError`。这个例子中，用 `attrs.evolve(task, done=True, due=task.due.isoformat())` 就能完成更新。

## 第 13 步 · 中文字段与 Unicode 规范化

[`examples_local/ex07_unicode.py`](examples_local/ex07_unicode.py) 用中文字段 `品名` 定义商品。`Product(品名=...)` 接收中文关键字参数，`asdict()` 导出时保留中文键名。

字段的 `converter=normalize_name` 先用标准库 `unicodedata.normalize("NFKC", text)` 统一兼容字符，再用 `strip()` 去掉两端空白。随后 `validators.min_len(1)` 检查处理后的品名是否为空。

在项目根目录运行

```bash
python3 -I -B -S examples_local/ex07_unicode.py
```

实际输出

```text
原始输入 '\u3000Ａ４笔记本📘\u3000'
规范化后 {'品名': 'A4笔记本📘'}
与半角写法相等 True
两种重音写法相等 True
纯全角空格校验失败 ValueError
```

- `repr()` 将全角空格显示为 `\u3000`。规范化后，全角 `Ａ４` 变成 `A4`，中文和 📘 保留。只输入全角空格时，转换结果为空字符串，校验失败。
- `Cafe\u0301` 的最后两个码位是 `e` 和组合尖音符，`Café` 的最后一个码位是预组字符 `é`。转换器把两种写法统一，attrs 生成的 `__eq__` 比较保存后的字段值，因此两个商品相等。

这里选择 NFKC 是为了合并商品名的不同写法。它也会把 `①` 转成 `1`，需要保留这类区别时应避免使用这种规范化方式。

## 第 15 步 · 常见坑

| 遇到的情况 | 原因与处理办法 |
| --- | --- |
| [ex01](examples_local/ex01_basic.py) 的 `Point("3").x` 仍是字符串 | `x: int` 只提供类型信息。想接受数字字符串并转换为整数，可用 `field(converter=int)`。想拒绝字符串，可用 `field(validator=validators.instance_of(int))`。 |
| [ex02](examples_local/ex02_more.py) 的 `"3.5"` 和 `"0"` 都引发 `ValueError` | 前者在 `int("3.5")` 这一步失败，后者能转为整数，却没通过 `gt(0)`。排查时先看转换器，再看校验器。 |
| [ex03](examples_local/ex03_edge.py) 接受纯空白，[ex07](examples_local/ex07_unicode.py) 却拒绝 | `Tag` 直接检查长度，空格也计入长度。`Product` 先规范化并去掉两端空白，再检查长度。若只需拒绝空白名称，可像 [ex04](examples_local/ex04_real.py) 那样搭配 `converter=str.strip` 和 `validator=validators.min_len(1)`。 |
| [ex05](examples_local/ex05_compose.py) 的 JSON 中写了 `"done": "false"`，创建任务时报 `TypeError` | 带引号的 `"false"` 会解码为字符串。应传 JSON 布尔值 `false`，也可以省略 `done` 使用默认值。 |
| [ex06](examples_local/ex06_options.py) 的 `ProductTag(**asdict(tag))` 报 `TypeError` | 字典导出的是 `code`，构造方法接受的是 `sku`。从字典重建时用 `ProductTag(sku=data["code"], note=data["note"])`，其中 `data = asdict(tag)`。 |
| 对第 1 步的 `Batch` 调用 `evolve(batch, count=5)` 后，新旧批次共享标签列表 | `factory=list` 只在缺省时创建列表。`evolve()` 会传入原列表。需要独立列表时用 `evolve(batch, count=5, labels=batch.labels.copy())`。 |

## 第 16 步 · 本地测试与示例运行汇总

使用 Python 3.12.3 离线运行。已逐个确认测试和示例从本项目的 `src/attrs/` 和 `src/attr/` 加载代码。

| 检查范围 | 运行结果 |
| --- | --- |
| [`test_local.py`](test_local.py) | 45 个测试全部通过，0 失败、0 错误、0 跳过。 |
| [`examples_local/`](examples_local/) 中的 `ex01` 至 `ex07` | 7 个脚本均以退出码 0 结束，标准错误输出为空，标准输出与前文记录逐字一致。 |

`ex02`、`ex03`、`ex06` 和 `ex07` 展示的异常均由脚本按预期捕获。本次没有需要修复的失败。

在项目根目录复跑全部本地测试和示例

```bash
python3 -I -B -S test_local.py -v
for script in examples_local/*.py; do
    python3 -I -B -S "$script"
done
```
