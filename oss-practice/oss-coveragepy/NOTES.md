# Coverage.py 学习笔记：用途与公开 API

## 解决什么问题

测试全部通过后，哪些 Python 代码还没运行过？[README.rst](README.rst) 介绍了 Coverage.py 的基本做法。它跟踪程序实际执行的行，再分析源码中有哪些可执行语句。两者相减，就能列出漏测的语句。开启 `branch=True` 后，还能找出条件判断中没走过的分支。

### 为什么每一行都执行了，覆盖率却只有 83.3%？

假设 `limits.py` 只有以下四行。

```python
def clamp(x):
    if x < 0:
        x = 0
    return x
```

下面的测试在采集开始后首次导入该模块。示例跳过项目配置，只在内存中保存测量数据。

```python
import coverage

cov = coverage.Coverage(branch=True, config_file=False, data_file=None)
with cov.collect():
    import limits

    assert limits.clamp(-1) == 0

print(cov.analysis2(limits)[3])  # []，没有遗漏的语句
print(cov.branch_stats(limits))  # {2: (2, 1)}，第 2 行的两个出口只走了一个
total = cov.report(morfs=[limits], show_missing=True, precision=1)
```

导入模块时执行了第 1 行，调用函数时依次执行了第 2、3、4 行。语句覆盖率为 100%，但报告的 `Missing` 列仍会显示 `2->4`。这是条件为假时直接跳到 `return` 的路径。在采集块中再加上 `assert limits.clamp(1) == 1` 就能覆盖它。覆盖率能提示在哪里补测试，断言是否充分仍需单独判断。

### 从执行到报告

1. **采集**。[core.py](coverage/core.py) 选择追踪方式，`ctrace` 和 `pytrace` 使用解释器的追踪钩子，`sysmon` 使用 `sys.monitoring`。[inorout.py](coverage/inorout.py) 筛选文件，[collector.py](coverage/collector.py) 按文件汇总执行过的行号，分支模式下记录行号对 `(起点, 终点)`，称为弧（arc）。上下文标签可以区分不同测试的执行记录。
2. **分析**。[bytecode.py](coverage/bytecode.py) 从编译后的行号表找出可执行行。[parser.py](coverage/parser.py) 归并跨行语句，处理文档字符串和排除规则，并用抽象语法树推导可能的跳转。
3. **报告**。[results.py](coverage/results.py) 对照可能与实际的执行情况，计算遗漏。只有存在多个可能出口的行才计入分支统计。开启分支测量时，总覆盖率为 `(已执行语句数 + 已走分支出口数) / (可执行语句数 + 分支出口总数)`。上例为 `(4 + 1) / (4 + 2) ≈ 83.3%`。

## Python 公开 API

清单对应当前源码版本 [`7.19.0a0.dev1`](coverage/version.py)。包级入口见 [coverage/__init__.py](coverage/__init__.py)，支持范围以[本地 API 文档](doc/api.rst)为准。下表按用途列出方法，省略部分参数。上文提到的采集器和解析器属于内部实现。

### `coverage.Coverage` — 控制测量、分析和报告

实现见 [control.py](coverage/control.py)。`collect()` 负责开始和停止采集。若要在下次运行时复用数据，创建实例时保留默认的 `data_file`，采集结束后调用 `cov.save()`，下次用新实例调用 `cov.load()`。

| 用途 | 接口 | 说明 |
| --- | --- | --- |
| 创建实例 | `Coverage(...)` | `branch` 控制分支测量，`context` 设置静态标签。还可指定 `config_file`、`data_file`、`data_suffix`、`concurrency`、`plugins` 等 |
| 选择文件 | `source`、`source_pkgs`、`source_dirs` | `source` 接受目录或包名，也可用 `source_pkgs` 明确指定包、`source_dirs` 明确指定目录。指定源码目录还能发现完全没执行过的可导入文件 |
| 按文件名筛选 | `include`、`omit` | 采集时若已指定源码范围，库会忽略 `include`。两种情况下都可用 `omit` 排除匹配的文件 |
| 启停 | `start()`、`stop()`、`collect()` | 手动配对启停，或用上下文管理器保证退出时停止。要测到模块导入时执行的语句，应先开始采集 |
| 当前状态 | `Coverage.current()`、`switch_context(new_context)` | 前者返回最近启动且仍在测量的实例或 `None`。后者在测量中切换动态上下文，返回之前的上下文 |
| 配置 | `get_option(option_name)`、`set_option(option_name, value)` | 按配置节和选项名读写，如开始采集前调用 `cov.set_option("run:branch", True)` |
| 报告排除规则 | `exclude(regex)`、`get_exclude_list()`、`clear_exclude()` | 添加、查看或清空正则列表。用 `which="exclude"` 处理排除行，`which="partial"` 处理允许缺少分支的行 |
| 数据 | `get_data()`、`load()`、`save()`、`erase()` | 取得 `CoverageData`、读取、保存或清除数据。`erase()` 也会删除数据文件 |
| 并行结果 | `combine(data_paths=None, strict=False, keep=False)` | 合并多份数据。默认删除已合并的输入文件，`keep=True` 可保留 |
| 语句分析 | `analysis2(morf)`、`analysis(morf)` | 输入模块或文件名。前者依次返回文件名、可执行行号、排除行号、未执行行号、格式化的遗漏范围。兼容方法 `analysis()` 省去排除行号 |
| 分支分析 | `branch_stats(morf)` | 返回 `{行号: (出口总数, 已走出口数)}`。只采集语句时返回 `{}` |
| 插件 | `get_plugins()` | 按注册顺序返回插件列表，包含已停用的插件 |
| 汇总报告 | `report()` | `output_format` 可选 `"text"`、`"markdown"` 或 `"total"`。用 `show_missing=True` 显示遗漏位置，`file` 指定输出流 |
| 网页报告 | `html_report()` | `directory` 指定目录，默认从 `htmlcov/index.html` 查看文件、函数和类的覆盖情况 |
| 数据交换 | `xml_report()`、`json_report()`、`lcov_report()` | 分别生成兼容 Cobertura 的 XML、JSON 和 LCOV。用 `outfile` 指定路径，`"-"` 表示标准输出 |
| 源码标注 | `annotate()` | 生成带 `,cover` 后缀的副本，以 `>`、`!`、`-` 标出已执行、未执行、已排除的行，返回 `None` |

报告方法都接受 `morfs` 指定模块或文件列表，默认报告所有已测文件。可用 `contexts` 按正则表达式筛选上下文。除 `annotate()` 外，以上报告方法都返回总覆盖率百分数（`float`）。

### `coverage.CoverageData` — 查询和管理执行记录

实现见 [sqldata.py](coverage/sqldata.py)，经 [data.py](coverage/data.py) 导出。可从 `cov.get_data()` 获取，也可用 `CoverageData(basename=".coverage", read_only=True)` 创建对象后调用 `read()` 读取已有文件。默认文件 `.coverage` 是 SQLite 数据库。`Coverage(data_file=None)` 或 `CoverageData(no_disk=True)` 可将数据保存在内存中。

| 用途 | 接口 | 说明 |
| --- | --- | --- |
| 查询文件 | `measured_files()`、`file_tracer(filename)` | 获取已测文件集合或指定文件使用的追踪插件名 |
| 查询执行记录 | `lines(filename)`、`arcs(filename)`、`has_arcs()` | 查询已执行的行、弧以及是否记录了弧。同一数据文件只存行或弧，分支模式下可从弧推导行号 |
| 查询上下文 | `measured_contexts()`、`contexts_by_lineno(filename)` | 获取所有上下文名称，或各行对应的上下文列表 |
| 筛选查询 | `set_query_context(context)`、`set_query_contexts(contexts)` | 单个名称精确匹配，多个模式按正则匹配。传入 `set_query_contexts(None)` 取消筛选 |
| 写入记录 | `set_context(context)`、`add_lines(line_data)`、`add_arcs(arc_data)`、`add_file_tracers(file_tracers)` | 设置后续写入的上下文。三个添加方法接收以文件名为键的映射，值分别为行号集合、弧集合或插件名 |
| 登记与清理 | `touch_file(filename)`、`touch_files(filenames)`、`purge_files(filenames)`、`erase()` | 登记没有执行记录的文件、清除指定文件的记录或清空全部数据 |
| 合并与序列化 | `update(other_data)`、`dumps()`、`loads(data)` | 合并同一测量模式的数据。序列化字节串仅供相同版本的空对象用 `loads()` 还原 |
| 文件 | `base_filename()`、`data_filename()`、`read()`、`write()` | 查询基础名和实际文件名，读写数据 |
| 连接与诊断 | `keep_db_open()`、`close()`、`CoverageData.sys_info()` | 在代码块中保持连接、关闭连接、查看 SQLite 诊断信息 |

**如何读懂查询结果？** 文件名区分大小写，可直接使用 `data.measured_files()` 返回的路径。

- `data.lines(filename)` 返回 `None` 表示文件未登记，返回 `[]` 表示文件已登记但当前查询没有命中的行。要找出遗漏的可执行语句，用 `cov.analysis2(filename)[3]`。
- `data.arcs(filename)` 返回的弧中，起点为 `-N` 表示进入从第 N 行开始的代码对象，终点为 `-N` 表示退出。行和弧都只记录是否执行过，列表顺序不代表执行顺序。

### 插件接口

[plugin.py](coverage/plugin.py) 定义了四个包级类型。配置文件指定的插件模块通过 `coverage_init(reg, options)` 注册，直接传给 `Coverage(plugins=[...])` 的初始化函数只接收 `reg`。按插件职责调用 `reg.add_file_tracer(plugin)`、`reg.add_configurer(plugin)` 或 `reg.add_dynamic_context(plugin)`。

| 类型 | 职责与接口 |
| --- | --- |
| `coverage.CoveragePlugin` | 插件基类。`file_tracer()`、`file_reporter()`、`find_executable_files()` 支持自定义文件类型，`configure()` 修改配置，`dynamic_context()` 计算上下文，`is_enabled()` 和 `sys_info()` 提供状态与诊断信息 |
| `coverage.FileTracer` | 把运行中的 Python 代码映射回模板等原始文件。`source_filename()`、`has_dynamic_source_filename()`、`dynamic_source_filename()` 确定文件，`line_number_range()` 确定行号范围 |
| `coverage.FileReporter(filename)` | 为分析和报告提供源码信息。子类必须实现 `lines()` 来给出可执行行。其他接口按用途列在下方 |
| `coverage.CodeRegion(kind, name, start, lines)` | 描述函数、类等区域的类型、名称、定位行和行号集合 |

`FileReporter` 的可选方法分为四组。

- 文件与展示用 `relative_filename()`、`source()`、`source_token_lines()`。
- 语句与排除用 `excluded_lines()`、`translate_lines()`。
- 分支用 `arcs()`、`no_branch_lines()`、`translate_arcs()`、`exit_counts()`、`missing_arc_description()`、`arc_description()`。
- 区域统计用 `code_regions()`、`code_region_kinds()`。

### 其他入口

- **自动启动**。Python 启动时调用 `coverage.process_startup()`，可根据 `COVERAGE_PROCESS_START` 或 `COVERAGE_PROCESS_CONFIG` 启动测量，返回本次启动的实例或 `None`。
- **异常和警告**。`coverage.CoverageException` 是库异常的基类。[coverage.exceptions](coverage/exceptions.py) 还提供 `ConfigError`、`DataError`、`NoDataError`、`NoSource`、`NoCode`、`NotPython`、`PluginError`。其中 `NoCode` 继承 `NoSource`。`CoverageWarning` 属于警告类别。
- **版本与兼容性**。`coverage.__version__` 是版本字符串，`coverage.version_info` 是五元组。`coverage.coverage` 是 `coverage.Coverage` 的旧版兼容别名。
- **数据库辅助接口**。[coverage.numbits](coverage/numbits.py) 用 `nums_to_numbits()` 和 `numbits_to_nums()` 编解码压缩的行号集合，提供 `numbits_union()`、`numbits_intersection()`、`numbits_any_intersection()` 和 `num_in_numbits()` 做集合运算。用 `register_sqlite_functions()` 注册 SQLite 函数，聚合类 `NumbitsUnionAgg` 通过 `step()` 和 `finalize()` 求并集。[数据库结构](doc/dbschema.rst)可能随版本变化，普通查询优先使用 `CoverageData`。

## 命令行入口

命令行入口是 `python -m coverage`，由 [cmdline.py](coverage/cmdline.py) 调用上述接口。`run` 负责执行和采集，`combine` 和 `erase` 管理数据，`report`、`html`、`xml`、`json`、`lcov`、`annotate` 输出报告，`debug` 和 `help` 提供诊断与帮助。

## 本地示例 01 · 基本用法

[`ex01_basic.py`](examples_local/ex01_basic.py) 从项目根目录导入 `coverage`，用
`with cov.collect():` 测量一次 `clamp(3)` 调用。示例使用纯 Python 追踪器，
只在内存中记录行号，不生成 `.coverage` 文件。

在项目根目录运行以下命令。

```sh
python3 -B -I -S examples_local/ex01_basic.py
```

Python 3.12.3 的实际输出如下。

```text
clamp(3) = 3
实际执行的行号： [16, 18]
Name                           Stmts   Miss  Cover   Missing
------------------------------------------------------------
examples_local/ex01_basic.py      22     20     9%   3-15, 17, 21-34
------------------------------------------------------------
TOTAL                             22     20     9%
```

第 16 行的条件 `x < 0` 为假，执行直接跳到第 18 行的 `return x`，
因此第 17 行的 `x = 0` 出现在 `Missing` 列。
`get_data().lines()` 列出采集期间执行的行，
`report()` 则以整份脚本的 22 条可执行语句为分母，包括采集前的导入和
采集后的输出。此次记录到 2 条，故报告显示 `2 / 22 ≈ 9%`。

## 本地示例 02 · 行号相同，分支覆盖不同

[`ex02_more.py`](examples_local/ex02_more.py) 复用示例 01 的 `clamp()`。
`include=[ex01_basic.__file__]` 将采集范围限定在该文件，`branch=True` 开启分支测量。
两次 `collect()` 共用同一个 `Coverage` 实例，执行记录在内存中累积。

在项目根目录运行以下命令。

```sh
python3 -B -I -S examples_local/ex02_more.py
```

Python 3.12.3 的实际输出如下。

```text
clamp(-1) = 0
累计执行行号：[16, 17, 18]
第 16 行已走分支：1/2
clamp(3) = 3
累计执行行号：[16, 17, 18]
第 16 行已走分支：2/2
```

`cov.branch_stats(ex01_basic)` 按行号返回 `(出口总数, 已走出口数)`。
示例只显示已执行的分支行，并按「已走出口数 / 出口总数」打印。
第一次调用走了 `16 → 17 → 18`，第 16 行的统计为 `(2, 1)`。
第二次调用走了 `16 → 18`，统计变为 `(2, 2)`。
两次查询的累计行号完全相同，新增的覆盖来自条件为假时的跳转。

## 本地示例 03 · 空输入、特殊文件名与异常写入

[`ex03_edge.py`](examples_local/ex03_edge.py) 使用 `CoverageData(no_disk=True)`
在内存中模拟执行记录。文件名 `示例/计算 [1].py` 包含中文、空格和方括号，
只用作查询和写入的键，无需创建对应文件。

在项目根目录运行以下命令。

```sh
python3 -B -I -S examples_local/ex03_edge.py
```

Python 3.12.3 的实际输出如下。

```text
空映射，文件未登记：None
文件已登记，行号为空：[]
已登记文件：['示例/计算 [1].py']
混写行和弧时捕获 DataError: Can't add branch measurements to existing line data
异常后保留的行号：[2, 4]
```

- `add_lines({})` 没有登记文件，查询该文件的 `lines()` 返回 `None`。
  `add_lines({filename: []})` 登记了文件，查询返回空列表。
  要区分这两种情况，可用 `lines is None` 判断文件是否未登记。
- 写入 `[4, 2, 4]` 后，重复行号只保留一次。`lines()` 不保证顺序，
  示例用 `sorted()` 排序后显示。
- 向已有行记录的对象调用 `add_arcs()` 会引发 `coverage.exceptions.DataError`。
  捕获异常后，原有的第 2 行和第 4 行记录仍可查询。

## 本地示例 04 · 检查网店运费规则

[`ex04_real.py`](examples_local/ex04_real.py) 模拟网店结算。普通配送收费 6 元，
商品满 99 元免运费。加急配送固定收费 15 元，即使达到免运费门槛也要收费。
程序以分为单位，用整数计算运费，并逐笔核对实际运费与预期值。

在项目根目录运行以下命令。

```sh
python3 -B -I -S examples_local/ex04_real.py
```

Python 3.12.3 的实际输出如下。

```text
普通配送，商品 98.99 元，运费 6.00 元
普通配送，商品 99.00 元，运费 0.00 元
shipping_fee 累计覆盖率 77.8%（语句 4/5，分支 3/4）
未覆盖行：[21]
加急配送，商品 99.00 元，运费 15.00 元
shipping_fee 累计覆盖率 100.0%（语句 5/5，分支 4/4）
未覆盖行：[]
```

第一笔普通订单比门槛少 1 分，第二笔刚好达到门槛。两次断言都通过了，
但报告指出第 21 行 `return 1500` 没有执行。第三笔订单保持 99 元的商品金额，
只把配送方式改为加急，验证加急收费优先于普通配送的免运费规则。

这里用 `branch=True` 同时测量语句和分支。程序用 `redirect_stdout` 把
`cov.json_report(outfile="-")` 的输出收进内存，从文件报告的
`functions["shipping_fee"]` 读取 `summary` 和 `missing_lines`。
覆盖率只统计运费函数，因此从 `(4 + 3) / (5 + 4) ≈ 77.8%` 提升到 100%。

## 本地示例 05 · 哪些测试执行了这行代码？

[`ex05_compose.py`](examples_local/ex05_compose.py) 用标准库 `unittest` 为
示例 04 的 `shipping_fee()` 编写了三个测试，分别检查普通配送、免运费和加急配送。
设置 `cov.set_option("run:dynamic_context", "test_function")` 后，
Coverage.py 会自动用测试函数名标记执行记录。

在项目根目录运行以下命令。

```sh
python3 -B -I -S examples_local/ex05_compose.py
```

Python 3.12.3 的实际输出如下。

```text
unittest：3 个测试全部通过
行号  运费代码               执行该行的测试
  20  if express:            test_express, test_free, test_standard
  21  return 1500            test_express
  22  if subtotal >= 9900:   test_free, test_standard
  23  return 0               test_free
  24  return 600             test_standard
```

`cov.get_data().contexts_by_lineno(filename)` 给出每个已执行行对应的上下文。
示例用标准库 `linecache.getline()` 读取该行源码，将它和测试方法名并排显示。
例如，调整第 22 行的免运费门槛时，可优先检查 `test_free` 和 `test_standard`。
`test_express` 在第 21 行就已返回。

## 本地示例 06 · 一次采集，按测试分组出报告

[`ex06_options.py`](examples_local/ex06_options.py) 运行一次示例 05 的三个测试，
再用同一份数据分别查看普通配送、加急配送和全部测试对 `shipping_fee()` 的覆盖情况。

| 选项 | 本例中的作用 |
| --- | --- |
| `json_report(contexts=...)` | 按正则表达式筛选上下文。匹配列表中任意一项即可入选。例如 `r"\.test_free$"` 匹配以 `.test_free` 结尾的测试名。本例传入 `None` 时使用全部记录 |
| `json_report(show_contexts=True)` | 在 JSON 的 `contexts` 字段中列出每个已执行行对应的测试。读取时用字符串形式的行号作为键 |
| `cov.set_option("report:precision", 1)` | 让 `percent_covered_display` 显示一位小数 |

在项目根目录运行以下命令。

```sh
python3 -B -I -S examples_local/ex06_options.py
```

Python 3.12.3 的实际输出如下。

```text
普通配送：覆盖率 77.8%，未覆盖行 [21]
  第 20 行：test_free, test_standard
  第 22 行：test_free, test_standard
  第 23 行：test_free
  第 24 行：test_standard
加急配送：覆盖率 33.3%，未覆盖行 [22, 23, 24]
  第 20 行：test_express
  第 21 行：test_express
全部测试：覆盖率 100.0%，未覆盖行 []
  第 20 行：test_express, test_free, test_standard
  第 21 行：test_express
  第 22 行：test_free, test_standard
  第 23 行：test_free
  第 24 行：test_standard
```

本例开启了分支测量。加急测试执行了 5 条语句中的 2 条，走了 4 个分支出口中的 1 个，
所以覆盖率为 `(2 + 1) / (5 + 4) ≈ 33.3%`。筛选只影响当次报告，全部测试的
执行记录仍然保留，合起来覆盖了所有语句和分支。

## 内部实现

[示例 02](examples_local/ex02_more.py) 的两次调用覆盖了相同的行，为什么第二次能补全分支？
可以沿着 `clamp()` 的执行记录，分别追踪 **实际走过的路径** 和 **源码允许的路径**。
两者在生成报告时汇合。以下实现细节以当前源码为准。

### 1. 采集器如何记录一次调用

[`Coverage.collect()`](coverage/control.py#L713) 调用 `start()`，并在 `finally` 中调用
`stop()`。首次启动时，[控制器](coverage/control.py#L553) 创建 `Core` 和 `Collector`。
[`Core`](coverage/core.py#L72) 根据解释器能力和配置选择追踪方式。
示例中的 `timid=True` 让它选择使用 `sys.settrace` 的 `PyTracer`。

| 结构 | 保存的内容 | 用途 |
| --- | --- | --- |
| [`Collector.should_trace_cache`](coverage/collector.py#L189) | 文件名到追踪决策的映射 | 复用 [`InOrOut`](coverage/inorout.py#L420) 对源码路径、插件和筛选规则的判断 |
| [`PyTracer.data_stack`](coverage/pytracer.py#L205) | 调用者的记录集合、文件名、上一行号及本次调用是否开启了上下文 | 返回时恢复调用者的状态，避免把两个函数中的行连成一条弧 |
| [`Collector.data`](coverage/types.py#L70) | 文件名到集合的映射，集合元素为行号或弧 | 同一位置执行多次只占一个集合元素，循环次数不会累加到覆盖率中 |

[`PyTracer._trace()`](coverage/pytracer.py#L246) 在进入函数时把 `last_line` 设为
`-co_firstlineno`。收到行事件时，语句模式记录当前行号，分支模式记录
`(last_line, 当前行号)`，然后更新 `last_line`。真正返回时再记录退出弧。
追踪器会检查字节码，区分生成器暂停和函数返回。

以 [`ex01_basic.py` 中的 `clamp()`](examples_local/ex01_basic.py#L15) 为例，
`-15` 标记从第 15 行开始的函数。下表按执行顺序列出本地验证过的新增弧。

| 调用 | 相比之前新增的弧 | 累计执行行号 |
| --- | --- | --- |
| `clamp(-1)` | `(-15, 16)`、`(16, 17)`、`(17, 18)`、`(18, -15)` | `{16, 17, 18}` |
| `clamp(3)` | `(16, 18)` | `{16, 17, 18}` |

另外两种追踪方式各有优化。[`CTracer_record_pair`](coverage/ctracer/tracer.c#L180)
用一个整数暂存一条弧，两个行号的绝对值各占 28 位，另用两位表示符号，
减少反复构造元组的开销。[`SysMonitor`](coverage/sysmon.py#L328) 按代码对象订阅事件，
能对已处理的事件位置返回 `DISABLE`。遇到分支事件时，
[`BranchArcResolver`](coverage/bytecode.py#L147) 从目标字节码偏移量开始，
沿无条件跳转查找下一条源码行或函数出口。

### 2. 执行记录怎样进入 SQLite

`stop()` 负责停止追踪。[`get_data()`](coverage/control.py#L923) 会让
[`Collector.flush_data()`](coverage/collector.py#L420) 复制文件字典和各文件的集合，
将快照交给 `CoverageData.add_lines()` 或 `add_arcs()`。写完后，采集器用
`difference_update()` 从原集合中移除快照里的元素。这样，仍在执行的调用帧可以
继续使用原集合，写入期间其他线程新增的不同记录也会保留。

[`CoverageData` 的表结构](coverage/sqldata.py#L61) 用 `file` 和 `context` 两张表
给路径和上下文分配整数 ID。`meta` 中的 `has_arcs` 标记整份数据的存储模式。
`data_file=None` 也使用 SQLite，数据库保存在内存中。

- **行模式**在 `line_bits` 中为每个 `(file_id, context_id)` 保存一份位图。
  [`nums_to_numbits()`](coverage/numbits.py#L27) 将行号 `n` 映射到下标为
  `n // 8` 的字节，从最低位算起将第 `n % 8` 位设为 1（从 0 编号）。
  示例 01 的行号 `{16, 18}` 编码成十六进制字节 `00 00 05`。
  重复写入时按位或即可求并集。位图长度取决于最大行号，哪怕只记录第
  1,000,000 行也需要 125,001 字节。
- **分支模式**在 `arc` 中按 `(file_id, context_id, fromno, tono)` 唯一存储，
  用 `INSERT OR IGNORE` 去重。[`lines()`](coverage/sqldata.py#L1152) 从弧的两端
  取出所有正行号并去重。示例 02 新增的 `(16, 18)` 两端都已出现过，
  因而没有新增行号。

[合并并行数据](coverage/data.py#L169)时，`CoverageData.update()`
[按映射后的路径和上下文名称对齐两边的 ID](coverage/sqldata.py#L850)，
再合并位图或插入弧。行号集合无法还原跳转关系，因此行模式与分支模式混用会引发
`DataError`。

### 3. 静态分析怎样找出没走过的路径

[`PythonFileReporter`](coverage/python.py#L182) 在首次需要源码信息时创建
`PythonParser`。分析过程无需再次运行被测代码。

1. **确定可执行行。** [`ByteParser`](coverage/bytecode.py#L32) 用栈遍历编译后的
   代码对象及其 `co_consts` 里的嵌套代码对象，从 `co_lines()` 提取候选行号。
   因此即使函数从未被调用，分析器也能找到它的函数体。
2. **统一行号。** [`multiline_map`](coverage/parser.py#L32) 由词法单元生成，
   将跨行语句的各个物理行映射到语句首行。[`parse_source()`](coverage/parser.py#L302)
   剔除文档字符串和被排除的行。实际执行记录也要按同一规则归并行号，才能比较。
3. **推导可能的弧。** [`AstArcAnalyzer.process_body()`](coverage/parser.py#L961)
   按顺序处理语句，用 `set[ArcStart]` 保存尚待连接的出口。每遇到下一条可执行语句，
   就把这些出口连到它，再计算新的出口。遇到 `break`、`continue` 或 `return` 时，
   分析器从内向外查找能处理该跳转的代码块。

在 `clamp()` 中，[`_handle__If()`](coverage/parser.py#L1106) 分别处理条件的两种结果。
条件为真时先得到 `16 → 17`，留下第 17 行作为出口。条件为假时没有 `else`，
第 16 行本身就是待连接的出口。遇到第 18 行的 `return` 时，分析器把这两个出口
都连到第 18 行，得到 `17 → 18` 和 `16 → 18`。这就解释了库怎么知道还有一条
从未观测到的路径。

### 4. 从集合差计算报告

[`analysis_from_file_reporter()`](coverage/results.py#L25) 把静态分析结果与执行记录
合成 `Analysis` 对象。语句统计可以简写为两步。

```python
executed = file_reporter.translate_lines(data.lines(filename) or []) & statements
missing = statements - executed
```

分支统计先用 [`exit_counts()`](coverage/parser.py#L391) 跳过起点或终点被排除的弧，
统计每行的可能出口数。[`Analysis`](coverage/results.py#L132) 只把出口数大于 1 的行
计入分支统计，从可能弧中找出未执行的弧，并跳过标有 `no branch` 等豁免规则的起点。
`branch_stats()` 按行返回 `(出口总数, 出口总数 - 遗漏出口数)`。
示例 02 第一次缺少 `16 → 18`，因此第 16 行得到 `(2, 1)`，第二次补齐后得到 `(2, 2)`。

- **跨文件汇总。** [`Numbers.__add__()`](coverage/results.py#L380) 累加各文件的
  语句数、分支出口数和遗漏数，再计算总百分比。比如两份文件分别覆盖 `1/1` 和
  `1/9` 条语句，只测语句时合计为 `2/10 = 20%`。
- **函数与类。** [`RegionFinder`](coverage/regions.py#L66) 生成 `CodeRegion`，
  [`AnalysisNarrower`](coverage/results.py#L228) 按行号建立区域索引，预先把弧和
  出口计数分到各区域，再将语句集合与区域行号取交集。示例 04 的 JSON 报告因此能
  单独统计 `shipping_fee()`，也避免了逐个函数反复扫描整份文件的弧。

### 5. 为什么一次采集能生成多组报告

示例 05 和 06 的 `test_function` 设置让[上下文选择函数](coverage/context.py#L47)
识别测试调用。进入测试时，追踪器以测试的限定名启动动态上下文，嵌套调用沿用该标签，
测试返回时结束。[`Collector.switch_context()`](coverage/collector.py#L369) 在切换标签前
先写出旧记录，所以即使两个测试执行了同一行，也能分别查到各自的记录。

生成报告时，[`set_query_contexts()`](coverage/sqldata.py#L1126) 用正则表达式找出
匹配的上下文 ID，后续查询只合并这些 ID 对应的记录。`contexts_by_lineno()`
再把结果按行号分组，供 JSON 的 `show_contexts` 显示。
[`_reporting_context()`](coverage/control.py#L1086) 在报告结束时恢复原配置和查询条件。
因此示例 06 可以依次查看普通配送、加急配送和全部测试，三次查询共用一次采集的结果。
