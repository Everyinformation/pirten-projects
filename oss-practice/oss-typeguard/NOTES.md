# Typeguard 学习笔记

## 第 1/17 步：Typeguard 解决什么问题

Python 默认不会强制执行类型注解。例如，函数声明参数为 `int`，调用者仍能传入字符串。
Typeguard 在代码运行时把实际值与类型注解进行比对，能发现静态检查器难以预知的问题，
例如 JSON 解析结果中的字段类型与预期不符。它只检查实际执行到的代码路径，可与 mypy 等静态检查器配合使用。

## 公开 API 清单

按 [README](README.rst) 介绍的使用方式分组，范围为 [包入口](src/typeguard/__init__.py) 明确重导出的名称和动态提供的 `config`。

### 常用检查入口

| API | 用法 |
| --- | --- |
| `check_type(value, expected_type)` | 直接检查一个值，支持 `list[int]`、联合类型、`TypedDict` 等。成功时原样返回该值，类型不符时默认抛出 `TypeCheckError`。 |
| `check_argument_types()` | 在函数内部调用，按该函数的参数注解检查实参，成功时返回 `True`。 |
| `check_return_type(retval)` | 在函数内部用 `return check_return_type(result)` 检查返回值，成功时原样返回。 |
| `@typechecked` | 装饰函数或类，为函数或类中带注解的方法自动加入检查。可用关键字参数覆盖配置。 |
| `install_import_hook(packages=None, ignore_packages=())` | 在导入目标包之前安装钩子，自动为后续导入的目标模块加入检查。省略 `packages` 时匹配所有包，可用 `ignore_packages` 排除指定包。 |

两种自动检查方式通常都需要读取源码，改写抽象语法树（AST）后重新编译。检查范围包括参数、返回值和带注解的局部变量赋值。对有相应注解的同步和异步生成器，还会检查 `yield` 产出的值和传回生成器的值，`yield from` 除外。

**集合默认只抽查首项。** 例如，`check_type([1, "2"], list[int])` 默认会通过。要发现第二项的错误，需在这次调用中传入 `collection_check_strategy=CollectionCheckStrategy.ALL_ITEMS`。直接调用 `check_type` 使用独立配置，不读取全局 `config`。

### 类型兼容性与注解

| API | 用途 |
| --- | --- |
| `is_type_compatible(source, target)` | 比较两个已解析的类型注解，判断来源类型的值能否赋给目标类型。 |
| `functions_compatible(producer, consumer)` | 根据签名和注解，判断前者的返回值能否作为后者唯一的位置实参，无需调用这两个函数。 |
| `CheckSignature` | 用作 `Annotated` 元数据，让 `Callable` 检查也核对参数和返回值注解。 |
| `NoBool` | 用作 `Annotated` 元数据，在数值类型检查中排除布尔值，例如 `Annotated[int, NoBool]`。 |

### 配置、检查范围与错误处理

| API | 用途 |
| --- | --- |
| `config`、`TypeCheckConfiguration` | 自动检查使用的全局配置对象及其配置类。可控制前向引用、集合抽查、失败回调、调试输出、跳过检查时的警告和泛型基类解析。 |
| `CollectionCheckStrategy` | 对列表、字典等容器选择检查首项（默认 `FIRST_ITEM`）或全部项（`ALL_ITEMS`）。 |
| `ForwardRefPolicy` | 前向引用无法解析时，选择警告并跳过（默认 `WARN`）、静默跳过（`IGNORE`）或抛出 `NameError`（`ERROR`）。 |
| `Unset` | 表示装饰器选项未显式设置的哨兵类型。 |
| `@typeguard_ignore` | 让导入钩子跳过指定函数，保留静态类型检查。 |
| `suppress_type_checks` | 用作装饰器或 `with suppress_type_checks():` 上下文管理器，临时暂停当前上下文中的检查。 |
| `check_mock_specs()` | 在当前上下文中按模拟对象的 `spec` 检查类型兼容性，可为第三方模拟对象提供提取函数。 |
| `TypeCheckError` | 类型不匹配时默认抛出的异常，消息可包含参数名、容器下标或字典键，便于定位。 |
| `TypeCheckFailCallback`、`warn_on_error` | 前者是接收异常和检查上下文的回调类型。将后者设为 `typecheck_fail_callback` 可在类型不符时发出 `TypeCheckWarning`。 |
| `TypeCheckWarning`、`TypeHintWarning`、`InstrumentationWarning` | 分别表示类型不匹配、类型提示解析问题和自动插入检查代码时的问题。 |

### 导入钩子与自定义检查器

| API | 用途 |
| --- | --- |
| `ImportHookManager` | `install_import_hook()` 返回的管理器。退出 `with` 块或调用 `uninstall()` 即可卸载钩子。 |
| `TypeguardFinder` | 可继承并覆盖 `should_instrument()`，自定义哪些模块需要自动检查。 |
| `TypeCheckMemo` | 保存本次检查的全局和局部命名空间、所属类及配置。 |
| `check_type_internal(value, annotation, memo)` | 供自定义检查器复用当前上下文，递归检查嵌套值。应用代码通常使用 `check_type`。 |
| `TypeCheckLookupCallback`、`TypeCheckerCallable` | 分别描述查找检查器的回调类型和实际执行检查的函数类型。 |
| `checker_lookup_functions` | 有序的查找回调列表，按顺序选用第一个匹配的检查器。 |
| `load_plugins()` | 从 `typeguard.checker_lookup` 入口点加载并注册查找回调。导入包时默认自动执行。 |

## 第 2/17 步：基本用法

[ex01_basic.py](examples_local/ex01_basic.py) 从项目的 `src` 目录导入 Typeguard。
`@typechecked` 根据函数注解自动检查参数和返回值，`check_type` 则直接检查给定的值。
示例捕获 `TypeCheckError`，让两组用例都能运行完。

本次使用 Python 3.12.3，通过 `PYTHONPATH` 临时加载本地缓存的 `typing_extensions` 4.16.0。
在已满足项目依赖的环境中，从项目根目录运行以下命令即可复现。

```bash
TYPEGUARD_DISABLE_PLUGIN_AUTOLOAD=1 python3 -sB examples_local/ex01_basic.py
```

实际输出

```text
double(3) = 6
double("3") -> TypeCheckError: argument "n" (str) is not an instance of int
check_type([1, 2], list[int]) = [1, 2]
check_type(["1", 2], list[int]) -> TypeCheckError: item 0 of list is not an instance of int
```

第一处错误指向参数 `n`，字符串 `"3"` 在进入函数体前就被拒绝。第二处错误中的 `item 0` 指向列表首项 `"1"`。

## 第 3/17 步　用 `check_type` 逐项检查列表

[ex02_more.py](examples_local/ex02_more.py) 用 `list[int]` 检查同一份数据 `quantities = [1, "2", 3]`。两次调用都传入 `argname="quantities"`，第二次加上 `collection_check_strategy=CollectionCheckStrategy.ALL_ITEMS`。

沿用第 2 步的本地依赖环境，从项目根目录运行

```bash
TYPEGUARD_DISABLE_PLUGIN_AUTOLOAD=1 python3 -sB examples_local/ex02_more.py
```

实际输出

```text
FIRST_ITEM（默认）通过，返回 [1, '2', 3]
ALL_ITEMS -> TypeCheckError: item 1 of quantities (list) is not an instance of int
```

默认策略 `FIRST_ITEM` 只检查首项 `1`，因此检查通过，第二项仍是字符串。改用 `ALL_ITEMS` 后，错误信息中的 `item 1 of quantities` 指向 `quantities[1]`。其中 `quantities` 来自 `argname`，下标从 0 开始。

## 第 4/17 步　`check_type` 的边界情况

[ex03_edge.py](examples_local/ex03_edge.py) 比较空列表和 `None`，检查含特殊字符的字符串，并演示如何在整数检查中排除布尔值。沿用第 2 步的本地依赖环境，从项目根目录运行

```bash
TYPEGUARD_DISABLE_PLUGIN_AUTOLOAD=1 python3 -sB examples_local/ex03_edge.py
```

实际输出

```text
check_type([], list[int]) = []
check_type(None, list[int]) -> TypeCheckError: None is not a list
check_type(text, str) = '第一行\n第二行\t✓'
check_type(True, int) = True
check_type(0, Annotated[int, NoBool]) = 0
check_type(True, Annotated[int, NoBool]) -> TypeCheckError: bool is a boolean, which is excluded by NoBool
```

- `list[int]` 没有最小长度要求，空列表可以通过。传入 `None` 会触发 `TypeCheckError`。
- `str` 检查保留了中文、换行符、制表符和 `✓`。示例用 `repr()` 将换行符和制表符显示为 `\n` 和 `\t`。
- Python 的 `bool` 是 `int` 的子类，所以 `True` 能通过 `int` 检查，返回值仍为 `True`。使用 `Annotated[int, NoBool]` 后，整数 `0` 通过，布尔值 `True` 被拒绝。

## 第 5/17 步　校验 JSON 订单并计算总价

[ex04_real.py](examples_local/ex04_real.py) 用三笔模拟订单演示结算流程。`json.loads()` 解析订单后，`check_type` 按 `Order` 和 `OrderItem` 两个 `TypedDict` 检查字段。`ALL_ITEMS` 让检查覆盖每行商品，`Annotated[int, NoBool]` 排除了数量和单价中的布尔值。金额以整数分计算，显示时再换算为元。

沿用第 2 步的本地依赖环境，从项目根目录运行

```bash
TYPEGUARD_DISABLE_PLUGIN_AUTOLOAD=1 python3 -sB examples_local/ex04_real.py
```

实际输出

```text
订单 1 应付 19.99 元
订单 2 未通过校验（TypeCheckError）value of key 'quantity' of item 1 of value of key 'items' of order (dict) is not an instance of int
订单 3 未通过校验（ValueError）PEN 的数量必须大于 0
```

- 订单 1 的两支笔和一本书合计 `2 × 350 + 1299 = 1999` 分。
- 订单 2 的 `order["items"][1]["quantity"]` 是字符串 `"1"`。逐项检查在计算总价前发现了第二行的类型错误。
- 订单 3 的数量 `0` 符合整数注解，但违反了数量必须为正的业务规则，因此由应用抛出 `ValueError`。

## 第 9/17 步　校验并汇总 CSV 任务报告

[ex05_compose.py](examples_local/ex05_compose.py) 用 `io.StringIO` 在内存中模拟 CSV 文件。`csv.DictReader` 按表头把每条记录解析为字典，能正确读取带引号和逗号的任务名 `"lint, docs"`。

`check_type(row, TaskResult)` 逐行校验字段。`Literal["passed", "failed"]` 限定了允许的状态。遇到 `TypeCheckError` 时，程序打印行号和错误，跳过该行，继续用 `collections.Counter` 汇总有效记录。

沿用第 2 步的本地依赖环境，从项目根目录运行

```bash
TYPEGUARD_DISABLE_PLUGIN_AUTOLOAD=1 python3 -sB examples_local/ex05_compose.py
```

实际输出

```text
跳过第 4 行 {'task': 'tests', 'status': 'unknown'}
  TypeCheckError: value of key 'status' of dict is not any of ('passed', 'failed')
有效记录 3 条，通过 2 条，失败 1 条。
```

第 4 行的 `unknown` 未计入失败数。后续的 `package` 仍计入通过数。

## 第 10/17 步　控制前向引用和失败回调的处理方式

[ex06_options.py](examples_local/ex06_options.py) 用两组 `check_type` 调用对比少用的参数。沿用第 2 步的本地依赖环境，从项目根目录运行

```bash
TYPEGUARD_DISABLE_PLUGIN_AUTOLOAD=1 python3 -sB examples_local/ex06_options.py
```

实际输出

```text
ERROR -> NameError: name 'MissingConfig' is not defined
WARN -> 返回 {}，警告 1 条
  TypeHintWarning: Cannot resolve forward reference 'MissingConfig'
IGNORE -> 返回 {}，警告 0 条
输入 '3'，return_callback_result=False
  回调收到 retries (str) is not an instance of int，提供默认值 0
  返回 '3'
输入 '3'，return_callback_result=True
  回调收到 retries (str) is not an instance of int，提供默认值 0
  返回 0
输入 3，return_callback_result=True
  返回 3
```

- `forward_ref_policy` 决定如何处理无法解析的 `ForwardRef("MissingConfig")`。`ERROR` 抛出 `NameError`，默认的 `WARN` 发出 `TypeHintWarning` 并跳过检查，`IGNORE` 静默跳过。后两种策略返回了原字典，但没有验证它是否符合 `MissingConfig`。
- `typecheck_fail_callback` 指定的回调在重试次数类型不符时提供默认值 `0`。`return_callback_result` 默认为 `False`，因此仍返回字符串 `'3'`。设为 `True` 后返回回调提供的整数 `0`。输入整数 `3` 时检查通过，直接返回原值，回调不会执行。

## 内部实现

第 12/17 步沿着两个例子追踪检查过程。[ex01](examples_local/ex01_basic.py) 的 `@typechecked` 自动插入检查代码，[ex04](examples_local/ex04_real.py) 的 `check_type` 直接检查订单。两条路径最终都调用 [`check_type_internal`](src/typeguard/_checkers.py#L1719)，由它根据注解选择检查器。

### 从函数源码到自动检查

`@typechecked` 通常调用 [`instrument()`](src/typeguard/_decorators.py#L239) 读取函数所在模块的源码，用 `ast.parse()` 构造抽象语法树（AST），再按函数的限定名和起始行号定位目标。改写并编译后，`find_target_function()` 从编译结果中取出目标代码对象，`FunctionType` 用它和原函数的全局命名空间、适配后的闭包重建函数。这个过程无需重新执行整个模块。

[`install_import_hook()`](src/typeguard/_importhook.py#L311) 将 `TypeguardFinder` 插到 `sys.meta_path` 首位。后续导入时，查找器优先排除 `ignore_packages`，再匹配目标包及其子模块。对于匹配的 Python 源文件，`TypeguardLoader` 在编译前改写整个模块的 AST。

两种方式共用 [`TypeguardTransformer`](src/typeguard/_transformer.py#L978)。它为模块、类和函数分别创建 [`TransformMemo`](src/typeguard/_transformer.py#L188)，通过 `parent` 串起嵌套作用域。名称集合用来避开重名，`variable_annotations` 字典记录变量名及其注解表达式，供后续赋值时查找。

开启 `config.debug_instrumentation` 后，ex01 的 `double()` 实际生成了以下代码（省略导入语句）。

```python
def double(n: int) -> int:
    memo = TypeCheckMemo(globals(), locals())
    check_argument_types_internal('double', {'n': (n, int)}, memo)
    return check_return_type_internal('double', n * 2, int, memo)
```

入口检查接收一个把参数名映射到 `(实参值, 注解)` 的字典。因此 `double("3")` 在执行乘法前就会报错。转换器还会包装带注解的局部变量赋值，并按生成器注解分别检查 `yield` 产出的值和调用方传回的值。

### 运行时如何选择检查器

进入检查流程前，`check_type()` 和自动插入的检查函数都会判断当前上下文是否暂停了检查。[`suppress_type_checks()`](src/typeguard/_suppression.py#L13) 用 `ContextVar[int]` 记录嵌套深度，进入时加一，退出时在 `finally` 中用令牌恢复原值。即使内层代码抛出异常，外层的暂停状态也能恢复。

1. **建立上下文。** [`TypeCheckMemo`](src/typeguard/_memo.py#L52) 的四个槽位分别保存 `globals`、`locals`、`self_type` 和 `config`，用于解析前向引用、确定方法中的 `Self` 和读取检查策略。自动插入的检查默认使用全局配置，装饰器有覆盖项时用 `dataclasses.replace()` 生成副本。直接调用 [`check_type()`](src/typeguard/_functions.py#L109) 则用本次参数创建独立的 `TypeCheckConfiguration`。
2. **解析注解。** `check_type_internal()` 解析 `ForwardRef`、展开参数化类型别名，并提取 `Annotated` 的元数据。例如对 `list[OrderItem]`，`get_origin()` 得到 `list`，`get_args()` 得到 `(OrderItem,)`。对 `Annotated[int, NoBool]`，查找函数还会收到元数据 `(NoBool,)`。
3. **按顺序查找。** `checker_lookup_functions` 是查找函数列表。每个函数接收原始类型、类型参数和元数据，第一个返回检查器的函数决定本次检查。`load_plugins()` 把插件插到列表前端。[`builtin_checker_lookup()`](src/typeguard/_checkers.py#L1917) 先识别 `NoBool` 等元数据，再查 `origin_type_checkers` 字典，随后识别 `TypedDict`、协议等特殊类型。普通类没有专用检查器时，最终用 `isinstance()` 判断。

### 递归检查与错误定位

以 ex04 的第二笔订单为例，`order["items"][1]["quantity"]` 是字符串 `"1"`。检查从外向内进行。

| 层级 | 检查器的处理 |
| --- | --- |
| `Order`、`OrderItem` | [`check_typed_dict()`](src/typeguard/_checkers.py#L386) 用集合差找出额外键和缺失的必填键，再递归检查存在的字段。用哨兵对象 `_missing` 区分键缺失和键值为 `None`。 |
| `list[OrderItem]` | [`check_list()`](src/typeguard/_checkers.py#L496) 调用 [`iterate_samples()`](src/typeguard/_config.py#L64) 选择元素。默认 `FIRST_ITEM` 只取首项，空列表没有样本。`ALL_ITEMS` 返回原容器供逐项遍历，因此能发现第二行的错误。 |
| `Annotated[int, NoBool]` | [`check_number_without_bool()`](src/typeguard/_checkers.py#L1086) 先排除布尔值，再去掉元数据，递归检查 `int`。字符串 `"1"` 在这一步触发 `TypeCheckError`。 |

异常沿调用栈向外传播时，各层将自己的位置信息追加到 [`TypeCheckError._path`](src/typeguard/_exceptions.py#L26)。下面是这笔订单实际产生的双端队列。

```text
deque(["value of key 'quantity'", 'item 1', "value of key 'items'", 'order (dict)'])
```

`__str__()` 用 `" of "` 串起队列元素，再拼上最内层的失败原因。第 5 步的报错因此从具体字段读到外层订单。若设置了失败回调，`check_type()` 会把补全路径的异常和 `memo` 交给它，第 10 步的 `return_callback_result` 决定是否采用回调返回值。

### 遍历成本与递归终止

- **列表。** 对长度为 `n` 的普通列表，假设单个元素的检查成本固定，`FIRST_ITEM` 的元素检查成本为 O(1)，`ALL_ITEMS` 最坏为 O(n)，遇到首个错误即停止。固定长度元组按位置检查，`TypedDict` 按字段检查，两者都不会因首项策略而只检查第一个位置或字段。
- **联合类型。** [`check_union()`](src/typeguard/_checkers.py#L776) 依次尝试候选类型，任一成功就返回。若全部失败，按类型名汇总各分支的异常。嵌套容器可能在不同分支中被多次遍历。
- **递归协议。** [`check_protocol()`](src/typeguard/_checkers.py#L1346) 用集合记录当前调用链中的 `(id(值), id(协议))`。再次遇到同一对就停止向下递归，退出时在 `finally` 中移除记录，使其他分支仍能独立检查。
