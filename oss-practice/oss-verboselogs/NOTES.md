# verboselogs 学习笔记（1.7）

## 解决什么问题

Python 标准库 `logging` 的预定义级别有时不够细。例如，命令行工具的用户可能想查看比 `INFO` 更详细的运行过程，又不需要 `DEBUG` 中的内部调试信息。`verboselogs` 在两者之间提供了 `VERBOSE`，并补充了另外三个级别。项目可以沿用标准库的日志过滤和输出机制，无需各自编写级别注册代码。

## 公开 API

### 级别常量与实例方法

| `verboselogs` 常量 | 数值 | 位于标准级别之间 | `VerboseLogger` 方法 | 典型用途 |
| --- | ---: | --- | --- | --- |
| `SPAM` | 5 | `NOTSET` 与 `DEBUG` | `spam()` | 记录比常规调试更细的跟踪信息 |
| `VERBOSE` | 15 | `DEBUG` 与 `INFO` | `verbose()` | 向熟悉软件的用户展示运行细节 |
| `NOTICE` | 25 | `INFO` 与 `WARNING` | `notice()` | 记录需要审计或可能需要撤销的操作 |
| `SUCCESS` | 35 | `WARNING` 与 `ERROR` | `success()` | 明确确认操作成功 |

四个方法都接受 `(msg, *args, **kw)`，用法与 `Logger.debug()` 相同。它们先用 `isEnabledFor()` 检查对应级别是否启用。由于 `SUCCESS` 的数值高于 `WARNING`，当记录器的阈值为 `WARNING` 时，成功消息也能通过该级别检查。

### 类与函数

- `verboselogs.VerboseLogger(name, level=logging.NOTSET)` 继承自 `logging.Logger`，提供上表中的四个方法。直接实例化时，根记录器是它的父记录器。
- `verboselogs.add_log_level(value, name)` 用 `logging.addLevelName()` 注册数值与名称的对应关系，并在 `logging` 模块上设置同名常量。它不会自动生成同名日志方法。
- `verboselogs.install()` 通过 `logging.setLoggerClass()` 将 `VerboseLogger` 设为默认类。此后 `logging.getLogger(name)` 新建的具名记录器会使用该类，已有记录器和根记录器保持不变。

导入 `verboselogs` 时，模块会自动调用 `add_log_level()` 注册上述四个级别，因此 `logging.VERBOSE` 和 `verboselogs.VERBOSE` 都可用。只有需要更改默认记录器类时才需调用 `install()`。

### 可选的 Pylint 插件

`verboselogs.pylint` 可通过 `pylint --load-plugins verboselogs.pylint` 加载，帮助 Pylint 识别新增的常量和方法，减少 `no-member` 误报。

## 内部实现

核心代码在 [`verboselogs/__init__.py`](verboselogs/__init__.py)。本库定义级别常量和四个日志方法，标准库 `logging` 负责维护记录器层级、判断阈值和分发日志。下文涉及的标准库私有字段以本地 CPython 3.12.3 为准。

### 导入时如何注册级别

模块顶层对四个级别分别调用 `add_log_level(value, name)`。以 `NOTICE` 为例，两行代码完成了三处写入。

| 调用 | 写入的位置 | 用途 |
| --- | --- | --- |
| `logging.addLevelName(25, "NOTICE")` | `logging._levelToName[25] = "NOTICE"` | 让日志中的 `levelname` 显示为 `NOTICE` |
| 同一次调用 | `logging._nameToLevel["NOTICE"] = 25` | 让 `setLevel("NOTICE")` 能解析出数值 25 |
| `setattr(logging, "NOTICE", 25)` | `logging.NOTICE = 25` | 让调用者能直接引用整数常量 |

这些写入对当前进程中使用 `logging` 的代码都可见。四个小写方法在 `VerboseLogger` 类中逐个定义，因此单独注册新级别不会生成对应的方法。

### 记录器如何建立父子关系

- **直接构造**时，`VerboseLogger.__init__()` 先调用 `logging.Logger.__init__()` 初始化名称、级别和处理器列表，再执行 `self.parent = logging.getLogger()`，让实例可以继承根记录器的阈值并向上传递日志。直接构造的实例不会自动进入标准库的具名记录器缓存。
- **通过名称获取**时，`install()` 先用 `logging.setLoggerClass(VerboseLogger)` 设置默认类。随后 `logging.getLogger("demo.report")` 让管理器查询字典 `loggerDict`。已有实例会被复用，新建实例则按点分名称连接到最近的已有父记录器。例如，若 `demo` 已存在，它就会成为 `demo.report` 的父记录器，否则先连接到根记录器。管理器用占位对象记录尚未创建的上级，待其创建后再调整父子关系。

### 一条消息从调用到输出

四个日志方法的控制流程相同。以 `logger.notice("结果为 %d", 6)` 为例。

1. **判断是否启用。** `notice()` 调用 `self.isEnabledFor(NOTICE)`。标准库会检查记录器是否被禁用，并按级别缓存判断结果。需要重新计算时，先检查全局禁用阈值，再比较 `25 >= 有效级别`。若自身级别为 `NOTSET`，就沿 `parent` 向上查找第一个非零级别。检查未通过时，方法直接返回 `None`，不会创建日志记录。
2. **创建记录。** 通过检查后，方法调用 `self._log(NOTICE, msg, args, **kw)`。标准库把模板 `"结果为 %d"` 和参数元组 `(6,)` 分开保存在 `LogRecord` 中。`stacklevel` 决定从哪一层调用栈获取来源信息，`extra` 中的字段会写入记录，覆盖保留字段会触发 `KeyError`。
3. **分发与格式化。** 记录通过当前记录器的过滤器后，标准库遍历它的 `handlers`，并在 `propagate` 为真时继续访问父记录器的处理器。沿途会检查各处理器的阈值和过滤器，无需重新比较父记录器的级别。格式化时，`LogRecord.getMessage()` 才将模板和参数合并成“结果为 6”。

这也解释了示例 01 中为何能输出 `SPAM`。示例给子记录器显式设置了阈值 5，根记录器的默认级别 `WARNING` 不会再次拦截已向上传递的记录，且 `basicConfig()` 创建的处理器默认接受所有级别。

### Pylint 如何识别新增成员

[`verboselogs/pylint.py`](verboselogs/pylint.py) 在加载时通过 `MANAGER.register_transform()` 注册两个 Astroid 语法树转换函数。一个向 `RootLogger` 类节点的 `locals` 字典添加四个方法名，另一个向 `logging` 模块节点的 `locals` 字典添加四个常量名。它们只影响静态分析，运行时的根记录器仍保持原来的类。

## 示例 01：基本用法

[`ex01_basic.py`](examples_local/ex01_basic.py) 直接创建 `VerboseLogger`，将日志阈值设为 `SPAM`（5），让四个自定义级别的消息都能输出。

在项目根目录运行 `python3 -B examples_local/ex01_basic.py`，实际输出如下。

```text
SPAM: 输入数据为 [1, 2, 3]
VERBOSE: 正在对 3 个数求和
NOTICE: 计算结果为 6
SUCCESS: 计算完成
```

## 示例 02：用 install() 和 setLevel() 比较日志阈值

[`ex02_more.py`](examples_local/ex02_more.py) 先调用 `verboselogs.install()`，再用 `logging.getLogger("demo.report")` 创建 `VerboseLogger`。示例对同一组消息分别设置 `logging.VERBOSE`（15）和 `logging.WARNING`（30）两个阈值。

在项目根目录运行 `python3 -B examples_local/ex02_more.py`，实际输出如下。

```text
阈值为 VERBOSE
VERBOSE: 正在检查 3 条记录
INFO: 检查完成
NOTICE: 已跳过 1 条重复记录
SUCCESS: 已生成汇总报告
阈值为 WARNING
SUCCESS: 已生成汇总报告
```

两行“阈值为…”由 `print()` 直接输出，不参与日志过滤。阈值为 `VERBOSE` 时，四条日志都能通过。调高到 `WARNING` 后，只有 `SUCCESS`（35）达到阈值。标准级别和自定义级别都按数值过滤。

## 示例 03：空消息、特殊字符与无效级别

在项目根目录运行 [`python3 -B examples_local/ex03_edge.py`](examples_local/ex03_edge.py)，实际输出如下。

```text
VERBOSE: []
NOTICE: [进度 100% ✓]
ValueError: Unknown level: 'verbose'
VERBOSE: [当前阈值为 VERBOSE]
```

- `logger.verbose("")` 仍会生成日志。方括号由输出格式添加，`[]` 表示消息内容为空。
- `logger.notice("进度 %d%% %s", 100, "✓")` 使用参数格式化时，`%%` 输出一个百分号，`✓` 原样显示。
- 级别名称区分大小写。`setLevel("VERBOSE")` 成功，`setLevel("verbose")` 抛出 `ValueError`。示例用 `print()` 打印捕获到的异常，再通过 `logger.level` 确认阈值仍为 `VERBOSE`。

## 示例 04：汇总已付款订单

[`ex04_real.py`](examples_local/ex04_real.py) 从 4 条模拟订单记录中筛选已付款订单，按订单号去重，再用 `Decimal` 累加实收金额。重复的 A001 只计一次，待付款的 A002 不计入，最终 A001 和 A003 合计 19.90 + 35.50 = 55.40 元。

在项目根目录运行 `python3 -B examples_local/ex04_real.py`，默认阈值为 `INFO`，实际输出如下。

```text
NOTICE: 跳过重复订单 A001
SUCCESS: 共计入 2 笔订单，实收 55.40 元
```

运行 `python3 -B examples_local/ex04_real.py -v` 将阈值降至 `VERBOSE`，可以看到每笔订单的处理过程。

```text
VERBOSE: 计入订单 A001，金额 19.90 元
VERBOSE: 跳过订单 A002（待付款）
NOTICE: 跳过重复订单 A001
VERBOSE: 计入订单 A003，金额 35.50 元
SUCCESS: 共计入 2 笔订单，实收 55.40 元
```

两种模式都用 `NOTICE` 提醒有重复订单，用 `SUCCESS` 报告汇总结果。`-v` 和 `--verbose` 是同一个开关，只改变日志的详细程度，汇总结果相同。

## 示例 05：用 csv 和 io 盘点库存

[`ex05_compose.py`](examples_local/ex05_compose.py) 用 `io.StringIO` 把模拟库存文本作为内存文件交给 `csv.DictReader`，按列名读取商品和库存。记录器用 `VERBOSE` 展示有效库存，用 `NOTICE` 提醒库存低于 5 件的商品需要补货。遇到无效数量时，程序用标准级别 `WARNING` 报告行号并继续盘点，最后用 `SUCCESS` 汇总结果。

在项目根目录运行 `python3 -B examples_local/ex05_compose.py`，实际输出如下。

```text
VERBOSE: 铅笔库存 12 件
VERBOSE: 橡皮库存 3 件
NOTICE: 橡皮需要补货
WARNING: 第 4 行：直尺的库存无效，已跳过
VERBOSE: 笔记本库存 0 件
NOTICE: 笔记本需要补货
SUCCESS: 盘点完成，有效库存共 15 件，跳过 1 行
```

`check_inventory()` 接受非负整数，跳过空值、无法转换成整数的值和负数。直尺的库存为“待核实”，因此跳过。笔记本的库存为 0，数量有效且需要补货。函数返回的 `(15, 1)` 分别表示有效库存总件数和跳过的行数，`main()` 再用 `success()` 输出汇总。

## 示例 06：用 extra 和 stacklevel 标记批次与调用位置

[`ex06_options.py`](examples_local/ex06_options.py) 用 `extra={"batch": batch}` 给每条日志添加批次号，格式串中的 `%(batch)s` 负责显示它。对同一批次，示例分别设置三个 `stacklevel` 值，观察日志中的文件名和函数名如何变化。

在项目根目录用 Python 3.12.3 运行 `python3 -B examples_local/ex06_options.py`，实际输出如下。

```text
NOTICE [批次 B01] __init__.py / notice：开始处理（stacklevel=1）
NOTICE [批次 B01] ex06_options.py / log_progress：开始处理（stacklevel=2）
NOTICE [批次 B01] ex06_options.py / main：开始处理（stacklevel=3）
```

本库的 `VerboseLogger.notice()` 自身占一层调用栈。因此在这个示例中，默认值 `1` 指向库内的 `notice()`，`2` 指向辅助函数 `log_progress()`，`3` 指向调用辅助函数的 `main()`。

## 示例 07：中文与 UTF-8 日志

[`ex07_unicode.py`](examples_local/ex07_unicode.py) 使用中文记录器名称“多语言”，通过 `verbose()` 的 `%s` 参数记录含中文、重音字符和表情符号的文本。`StreamHandler` 将日志写入 `TextIOWrapper`，由它按 UTF-8 编码到内存中的 `BytesIO`。示例再用 `decode("utf-8")` 读回日志并打印。

在项目根目录运行 `python3 -B examples_local/ex07_unicode.py`，实际输出如下。

```text
VERBOSE [多语言] 原文：中文 Café 🌍
NOTICE [多语言] 原文有 9 个码点，UTF-8 编码占 17 字节
```

`len(text)` 统计原文的 Unicode 码点数，`len(text.encode("utf-8"))` 统计编码后的字节数。原文中两个汉字各占 3 字节，`Caf` 和两个空格共占 5 字节，`é` 占 2 字节，`🌍` 占 4 字节，合计 17 字节。`log_text()` 返回两条完整日志的字节串，其中还包含级别、记录器名称、说明文字和换行符。

## 常见坑

- **调用 `verbose()` 报 `AttributeError`（示例 02）。** 导入库会注册级别，已有的普通记录器和根记录器仍保留原来的类。使用 `getLogger(name)` 时，先调用 `verboselogs.install()`，再首次获取该名称的记录器。
- **调高阈值后仍看到旧级别的消息（示例 01、02）。** 在本机 CPython 3.12.3 上，给直接构造的 `VerboseLogger` 设置 `VERBOSE` 阈值并调用 `logger.isEnabledFor(logging.VERBOSE)`，再改为 `WARNING`，同一检查仍返回 `True`。直接构造的实例未进入 `loggerDict`，标准库清理级别缓存时会漏掉它。需要动态切换阈值时，采用示例 02 的 `install()` 和 `logging.getLogger(name)`，同一检查会返回 `False`。
- **看不到低级别日志（示例 01、04）。** 非根记录器的 `NOTSET` 表示继承。先用 `logger.getEffectiveLevel()` 查看实际阈值，再检查输出处理器的 `level`。要显示 `VERBOSE`，两处阈值都应允许数值 15 通过。
- **格式串要求的字段缺失（示例 06）。** 使用 `%(batch)s` 时，经过该格式器的每条记录都要有 `batch` 字段。若其他模块共用根处理器，可给需要批次号的记录器单独配置处理器。用 `extra` 覆盖 `levelname` 等保留字段还会触发 `KeyError`。
- **同一条日志输出两次（示例 07）。** 如果当前记录器和根记录器都装有处理器，默认向上传播可能让两者各输出一次。示例 07 设置 `logger.propagate = False`，让日志只写入自己的内存流。

## 总结与适用场景

`verboselogs` 适合需要分层展示运行细节，或希望在普通进度、重要事件和成功结果之间做区分的 Python 应用。四个新增级别沿用 `logging` 的数值过滤规则，现有的格式器、处理器和输出配置都可以继续使用。

| 场景 | 级别选择 | 示例 |
| --- | --- | --- |
| 命令行工具 | 默认用 `INFO` 阈值显示进度和结果，传入 `-v` 时降到 `VERBOSE`，便于逐条检查处理过程 | [订单汇总](examples_local/ex04_real.py) |
| 批量导入与盘点 | 用 `NOTICE` 标记需要跟进的正常事件，用 `WARNING` 提示无效数据，用 `SUCCESS` 报告处理总数和跳过数 | [库存盘点](examples_local/ex05_compose.py) |
| 排查偶发问题 | 把频繁出现的逐项跟踪信息放在 `SPAM`，常规 `DEBUG` 阈值会过滤它们，需要时再把阈值降到 5 | [基本用法](examples_local/ex01_basic.py) |

**接入方式。** 单个脚本只需固定阈值时，可直接创建 `VerboseLogger`。多模块应用需要复用具名记录器或动态切换阈值时，可在应用入口先调用 `install()`，再由各模块调用 `logging.getLogger(__name__)`。由于 `install()` 会更改整个进程的默认记录器类，可复用的库宜将这个决定留给应用。

**告警配置。** `SUCCESS` 的数值是 35，高于 `WARNING` 的 30。如果告警处理器接收所有达到 `WARNING` 的记录，成功消息也会触发告警。要保留警告和错误并排除成功消息，可给该处理器添加过滤器，排除 `record.levelno == verboselogs.SUCCESS` 的记录。

## 测试与示例运行汇总

在项目根目录使用 CPython 3.12.3 运行，已确认测试和示例都从当前项目的 `verboselogs/__init__.py` 导入版本 1.7。

| 检查范围 | 运行方式 | 结果 |
| --- | --- | --- |
| [本地单元测试](test_local.py) | `python3 -B -m unittest -v test_local` | 26 项全部通过，0 失败、0 错误、0 跳过 |
| [仓库原有测试](verboselogs/tests.py) | 用 `unittest` 发现并运行，临时用标准库 `unittest.mock` 兼容缺失的 `mock` 包 | 6 项中 5 项通过，1 项报错 |
| [全部 7 个示例](examples_local/) | 按示例 01 至 07 的命令分别运行，示例 04 分别验证默认模式和 `-v` 模式 | 8 次运行均正常退出，标准错误为空，标准输出与上文记录逐字节一致 |

**最终测试共 32 项，31 项通过，0 项断言失败，1 项报错，0 项跳过。** 本机缺少 `pylint`，原有的 `test_pylint_plugin` 在导入时触发 `ModuleNotFoundError`，因此未能验证插件功能。

示例运行次数单独统计。示例 03 打印的 `ValueError` 是已捕获的异常，示例 05 的 `WARNING` 是对无效库存的预期提示。
