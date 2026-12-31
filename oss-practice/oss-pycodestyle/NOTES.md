# pycodestyle 学习笔记

## 第 1/17 步 · 用途与公开 API

依据本目录的 `README.rst` 和 `pycodestyle.py`（版本 `2.15.0`）。

### 解决什么问题

pycodestyle（原名 pep8）静态检查 Python 源码是否符合 PEP 8 的部分风格约定。
它只依赖标准库，能定位问题、按规则统计出现次数，方便编辑器跳转和项目批量检查。
它只报告问题，不会自动修改代码。

例如，`example.py` 第 1 行写成 `import os, sys` 时，默认输出为：

```text
example.py:1:10: E401 multiple imports on one line
```

行号和列号从 1 开始。这里的第 10 列是逗号，`E401` 提示应分两行导入。

### 公开 API 清单

#### 检查入口

| 接口 | 用途与返回值 |
| --- | --- |
| `Checker(filename=None, lines=None, options=None, report=None, **kwargs)` | 检查单份源码。可传文件名、保留换行符的源码行列表，或用 `filename='-'` 读取标准输入。 |
| `Checker.check_all(expected=None, line_offset=0)` | 返回当前文件计入报告的问题数，包含错误和警告，排除被忽略或列入 `expected` 的诊断码。 |
| `StyleGuide(*args, **kwargs)` | 统一管理选项、检查规则和报告。常用选项有 `select`、`ignore`、`max_line_length`、`quiet`。 |
| `StyleGuide.check_files(paths=None)` | 批量检查文件和目录，返回报告对象。省略参数时使用实例的 `paths`。 |
| `StyleGuide.input_file(filename, lines=None, expected=None, line_offset=0)` | 按当前配置检查单个文件，返回该文件的 `check_all()` 结果。 |
| `StyleGuide.input_dir(dirname)` | 递归检查目录，按文件名模式和排除规则筛选，结果汇入当前报告。 |
| `StyleGuide.excluded(filename, parent=None)`、`StyleGuide.ignore_code(code)` | 分别判断路径是否被排除、诊断码是否被忽略。 |
| `StyleGuide.get_checks(argument_name)` | 按 `physical_line`、`logical_line` 或 `tree` 查询已启用的检查。 |
| `StyleGuide.init_report(reporter=None)` | 创建并返回新报告。多次调用 `check_files()` 默认累积结果，需重新计数时调用此方法。 |

#### 报告与扩展

- `BaseReport` 收集结果。用 `file_errors` 和 `total_errors` 查看当前文件和累计问题数。
  `get_count(prefix='')` 按前缀计数，`get_statistics(prefix='')` 返回分项统计列表，
  `print_statistics()` 和 `print_benchmark()` 分别打印统计和性能数据。
- `StandardReport` 按位置输出明细，`FileReport` 只打印有问题的文件名，
  `DiffReport` 只报告统一差异文件（unified diff）指定行范围内的问题。
- `register_check(check, codes=None)` 可用作装饰器。首参为 `physical_line` 的函数检查原始行，
  首参为 `logical_line` 的函数检查由词法单元拼合的逻辑行。也可注册构造方法接收
  `(self, tree, filename)` 并实现 `run()` 的类。应在创建 `StyleGuide` 前注册。
- `get_parser()` 创建命令行解析器，`read_config(options, args, arglist, parser)` 读取配置，
  `process_options()` 返回选项和路径列表。
  项目配置可写在 `setup.cfg` 或 `tox.ini` 的 `[pycodestyle]` 节中。

### 错误码与警告码

`E` 表示错误，`W` 表示警告，后接三位数字。下表按当前源码中的检查分组。

| 分组 | 检查内容与示例 |
| --- | --- |
| `E1xx` / `W1xx` | 缩进与续行对齐。默认每级 4 个空格。混用制表符和空格报 `E101`，缩进含制表符报 `W191`。 |
| `E2xx` / `W2xx` | 括号、运算符、标点、关键字和注释周围的空白。如 `x=1` 报 `E225`。行尾空白为 `W291`，文件末尾缺换行符为 `W292`，空白行含空格或制表符为 `W293`。 |
| `E3xx` / `W3xx` | 空行。类中方法间通常留 1 行（`E301`），顶层定义间通常留 2 行（`E302`）。文件末尾多余空行为 `W391`。 |
| `E4xx` | 导入。`E401` 表示同一条 `import` 导入多个模块，`E402` 表示模块级导入位置过晚。 |
| `E5xx` / `W5xx` | 行长与换行。`E501` 表示超过行长限制（默认 79 字符），`E502` 表示括号内有多余的续行反斜杠。`W503`、`W504` 分别检查二元运算符前、后的换行。`W505` 仅在设置 `max_doc_length` 后检查注释和文档字符串行长。 |
| `W6xx` | 已弃用的写法。本版本的 `W605` 检查字符串中的无效转义序列。 |
| `E7xx` | 语句、比较和命名。如一行用分号写多条语句（`E702`）、用 `==` 比较 `None`（`E711`）、裸 `except:`（`E722`）、易混淆的变量名（`E741`）。 |
| `E9xx` | 检查过程中遇到的异常。`E901` 表示分词或构建语法树时出错，`E902` 表示读取源文件时发生 I/O 错误。 |

`select` 和 `ignore` 支持完整诊断码或前缀。例如 `StyleGuide(select=['E4'])` 只报告导入问题。
在项目根目录用标准输入复现上面的 `E401`，无需创建 `example.py`：

```bash
printf 'import os, sys\n' | python3 -B pycodestyle.py --select=E4 -
```

此时输出为 `stdin:1:10: E401 multiple imports on one line`。命令行工具发现问题后以状态码 `1` 退出。

未指定筛选条件时，默认忽略 `E121,E123,E126,E226,E24,E704,W503,W504`，其中 `E24` 同时匹配 `E241` 和 `E242`。

## 第 2/17 步 · 用 Checker 检查一行代码

在项目根目录运行 [ex01_basic.py](examples_local/ex01_basic.py)：

```bash
python3 -B examples_local/ex01_basic.py
```

示例通过 `lines=["x=1\n"]` 直接传入源码，`example.py` 只是报告中显示的文件名。
实际输出如下：

```text
example.py:1:2: E225 missing whitespace around operator
问题总数：1
```

`check_all()` 在第 1 行第 2 列的 `=` 处报告 `E225`，建议写成 `x = 1`。
第二行是示例打印的返回值，表示共发现 1 个问题。

## 第 3/17 步 · 用 StyleGuide 选择规则并限制行长

在项目根目录运行 [ex02_more.py](examples_local/ex02_more.py)：

```bash
python3 -B examples_local/ex02_more.py
```

示例用 `StyleGuide(select=["E501", "W291"], max_line_length=20)` 只报告行长和行尾空白问题，
再调用 `guide.input_file("example.py", lines=lines)` 检查内存中的两行代码。实际输出如下：

```text
example.py:1:4: W291 trailing whitespace
example.py:2:21: E501 line too long (25 > 20 characters)
问题总数：2
```

- 第 1 行的 `x=1` 后有两个空格，从第 4 列开始，触发 `W291`。上一步的 `E225` 未被选中，因此本次不计入结果。
- 第 2 行有 25 个字符，在默认的 79 字符上限内。上限改为 20 后，从第 21 列起超长，触发 `E501`。

## 第 4/17 步 · 检查边界输入

在项目根目录运行 [ex03_edge.py](examples_local/ex03_edge.py)：

```bash
python3 -B examples_local/ex03_edge.py
```

示例用 `source.splitlines(keepends=True)` 保留原始换行符，再把每组输入单独交给
`Checker`。文件名只用于标记内存中的示例。以下是 Python 3.12.3 下的实际输出：

```text
empty.py 问题数：0
blank.py:1:1: W391 blank line at end of file
blank.py 问题数：1
unicode.py 问题数：0
no_newline.py:1:10: W292 no newline at end of file
no_newline.py 问题数：1
unclosed.py:1:1: E901 TokenError: unexpected EOF in multi-line statement
unclosed.py 问题数：1
```

- **空文件与空行**：空字符串拆分后是 `[]`，没有问题。仅含 `"\n"` 的文件有一个空行，触发 `W391`。
- **中文与末尾换行**：`问候 = "你好"` 保留末尾换行时通过检查。去掉换行后出现 `W292`，报告位置在 9 个字符之后的第 10 列。
- **未闭合的括号**：`total = (1 + 2` 到文件末尾仍缺右括号。分词器抛出的 `TokenError` 被记录为 `E901`，`check_all()` 正常返回 1。

## 第 5/17 步 · 模拟提交前的项目检查

[ex04_real.py](examples_local/ex04_real.py) 在临时目录中创建购物车和计价两个模块，
模拟开发者在提交前检查整个 `shop` 目录、修正问题并复查。示例用到了 Python 3.11
新增的 `contextlib.chdir`。在项目根目录运行：

```bash
python3 -B examples_local/ex04_real.py
```

实际输出如下：

```text
提交前检查
shop/cart.py:4:6: E225 missing whitespace around operator
shop/cart.py:4:22: W291 trailing whitespace
shop/pricing.py:1:19: E231 missing whitespace after ','
检查了 2 个文件，发现 2 个错误、1 个警告。
修正后复查
检查了 2 个文件，发现 0 个错误、0 个警告。
```

首次检查时，`cart.py` 的赋值符两侧缺空格（`E225`），行尾有多余空格（`W291`），
`pricing.py` 的参数逗号后缺空格（`E231`）。示例脚本只改写临时文件，退出时自动清理。

`check_project()` 每次先用 `guide.init_report()` 创建新报告，再用 `guide.check_files([directory])`
批量检查，示例传入的 `directory` 为 `"shop"`。报告的 `get_count("E")` 和 `get_count("W")` 分别统计错误和警告。
只要 `total_errors` 非零，函数就返回 `1`。本次首次检查返回 `1`，复查返回 `0`，
脚本以复查结果 `0` 退出。

## 第 9/17 步 · 检查 ZIP 包中的源码并输出 JSON

在项目根目录运行 [ex05_compose.py](examples_local/ex05_compose.py)：

```bash
python3 -B examples_local/ex05_compose.py
```

示例用 `io.BytesIO` 和 `zipfile.ZipFile` 在内存中创建并读取 ZIP 包，无需解压到磁盘。
它只读取 `.py` 文件，按 UTF-8 解码后用 `splitlines(keepends=True)` 保留换行符。
`StyleGuide(quiet=True)` 关闭逐条提示，让标准输出只包含 `json.dumps()` 生成的报告。

实际输出如下：

```json
{
  "by_code": {
    "E225": 2,
    "W291": 1
  },
  "by_file": {
    "shop/__init__.py": 0,
    "shop/cart.py": 2,
    "shop/rates.py": 1
  },
  "total": 3
}
```

`by_file` 记录每次调用 `input_file()` 返回的问题数，`by_code` 汇总所有文件的诊断码计数。
`cart.py` 和 `rates.py` 的等号两侧都缺少空格（`E225`），`cart.py` 还含有行尾空格（`W291`）。
按文件或按诊断码分别求和，结果都是 3，与 `total` 一致。空的 `__init__.py` 计为 0，`README.txt` 被跳过。

## 第 10/17 步 · 对比三个不常用的参数

在项目根目录运行 [ex06_options.py](examples_local/ex06_options.py)：

```bash
python3 -B examples_local/ex06_options.py
```

示例对同一段内存中的订单代码检查四次。每次都新建 `StyleGuide`，单独统计问题数。
实际输出如下：

```text
默认设置
问题总数：0
hang_closing=True
orders.py:5:1: E133 closing bracket is missing indentation
问题总数：1
max_doc_length=24
orders.py:1:25: W505 doc line too long (31 > 24 characters)
问题总数：1
同时启用两项检查，line_offset=40
orders.py:41:25: W505 doc line too long (31 > 24 characters)
orders.py:45:1: E133 closing bracket is missing indentation
问题总数：2
```

- `StyleGuide(hang_closing=True)` 要求示例中的右方括号 `]` 与列表元素一样缩进 4 个空格。它在第 5 行顶格书写，因此触发 `E133`。
- `StyleGuide(max_doc_length=24)` 为注释和文档字符串单独设置行长上限。第 1 行注释长 31 个字符，从第 25 列起超限，触发 `W505`。默认不启用这项检查。
- `guide.input_file(..., line_offset=40)` 将片段的第 1、5 行映射到原文件的第 41、45 行。它只调整报告显示的行号，列号和问题数保持不变。

## 第 12/17 步 · 内部实现

从 [StyleGuide.check_files()](pycodestyle.py#L2390) 读起。它遍历路径，遇到目录就交给
`input_dir()` 递归筛选文件。默认情况下，`input_file()` 为每个文件新建一个 `Checker`，
调用 `check_all()` 并返回该文件的问题数。各个 `Checker` 共用同一份配置和报告，
因此 `check_files()` 最后能返回整个批次的统计结果。

### 规则如何注册和执行

模块导入时，[`@register_check`](pycodestyle.py#L172) 把规则写入两层字典
`_checks[类别][检查函数或类] = (诊断码列表, 参数名列表或 None)`。本地 2.15.0 版内置
5 个物理行检查函数、25 个逻辑行检查函数，未内置语法树检查类。一个函数可以报告多个诊断码。

| 类别 | 注册时如何识别 | 执行时如何返回问题 |
| --- | --- | --- |
| `physical_line` | 函数首参名为 `physical_line` | 每次检查一个原始行，返回 `None` 或一对 `(列偏移, 消息)` |
| `logical_line` | 函数首参名为 `logical_line` | 可逐个产出多个 `(位置, 消息)`，位置可以是逻辑行偏移或源码行列对 |
| `tree` | 类的构造方法以 `self, tree` 开头 | 用语法树和文件名实例化，遍历 `run()` 产生的 `(行号, 列偏移, 消息, 检查对象)` |

注册函数时，`inspect.signature()` 提取参数名。若未显式提供诊断码，注册器会从函数文档字符串中提取。
[`StyleGuide.get_checks()`](pycodestyle.py#L2468) 按启用的诊断码筛选规则，保留未声明代码的规则，
再按名称排序。执行时，[`Checker.run_check()`](pycodestyle.py#L1958) 按参数名从自身取值，
例如把 `tokens` 和 `indent_level` 传给需要它们的规则。报告阶段还会按实际诊断码再过滤一次，
这样同一个函数产生的 `E221` 和 `E222` 就能分别控制。

### 物理行如何合成逻辑行

1. [`Checker`](pycodestyle.py#L1885) 将源码保存在 `self.lines` 中。[`check_all()`](pycodestyle.py#L2136)
   先初始化当前文件的报告。只有启用了 `tree` 检查才调用 `compile(..., PyCF_ONLY_AST)` 构建抽象语法树。
2. [`generate_tokens()`](pycodestyle.py#L2065) 用标准库 `tokenize.generate_tokens(self.readline)`
   逐个读取词法单元。它在行尾触发物理行检查，保留行尾空格、换行符等信息，供 `W291`、`W292` 等规则使用。
   读取文件遇到的 `OSError` 记为 `E902`，分词时捕获的 `SyntaxError` 或 `TokenError` 记为 `E901`。
3. `check_all()` 将词法单元追加到 `self.tokens`，用整数 `parens` 跟踪圆括号、方括号和花括号的总嵌套深度。
   括号内换行时继续收集，回到深度 0 并遇到 `NEWLINE` 时调用 `check_logical()`。单独的空行累计到 `blank_lines`。
4. [`build_tokens_line()`](pycodestyle.py#L1980) 跳过缩进和换行标记，单独收集注释供 `noqa` 判断。
   `mute_string()` 将普通字符串的内容替换为等长的 `x`，避免把引号内的符号当作运算符。
   同行词法单元间保留原有空白，跨行拼接时根据相邻标点决定是否补一个空格。

### 逻辑行偏移如何还原为源码位置

以下是用本地源码跟踪的 `demo.py` 片段。第 3 行的 `2` 和 `+` 之间有两个空格。

```python
values = [
    "a+b",
    2  + 3,
]
```

这 4 个物理行合成 1 个逻辑行 `values = ["xxx", 2  + 3, ]`。
拼接时，`mapping` 按顺序记录起点和各词法单元的终点，格式为 `(逻辑行累计长度, (源码行号, 列偏移))`。
源码行号从 1 开始，列偏移从 0 开始。

- [`whitespace_around_operator()`](pycodestyle.py#L807) 用正则找到多余空格，返回逻辑行偏移 `18` 和 `E221`。
- [`check_logical()`](pycodestyle.py#L2018) 用 `bisect_left` 二分查找首个累计长度不小于目标偏移的记录。
  若命中 `(k, (row, col))`，源码位置就是 `(row, col + 目标偏移 - k)`。规则直接给出行列对时可跳过查找。
- 本例命中 `(18, (3, 5))`，显示时列偏移加 1，得到 `demo.py:3:6: E221 multiple spaces before operator`。

### 规则如何记住上下文

- `Checker._checker_states` 按规则名保存**跨行状态**，供声明了 `checker_state` 参数的规则使用。
  例如 [模块导入检查](pycodestyle.py#L1174) 在遇到普通顶层赋值后设置 `seen_non_imports`，
  后续模块级导入就会触发 `E402`。新文件有自己的 `Checker`，状态随之重新建立。
- 检查**续行缩进**时，[`continued_indentation()`](pycodestyle.py#L556) 用 `rel_indent` 记录各行的相对缩进，
  用 `open_rows`、`hangs` 和 `indent` 按括号深度记录起始行、悬挂缩进和视觉对齐列。
  第 10 步的列表中，右方括号与起始行缩进相同，差值为 0。启用 `hang_closing` 后，该分支就会报告 `E133`。

### 报告如何计数和输出

[`BaseReport.error()`](pycodestyle.py#L2218) 取消息前 4 个字符作为诊断码。通过过滤后，
`counters` 按码累计次数，`messages` 保存每个码首次出现的说明。第 9 步的 ZIP 报告遍历 `messages` 的键，
就能从 `counters` 里只取诊断码计数，跳过文件数和行数等统计项。

若诊断码列在 `expected` 中，计数到此结束。其余问题继续累加到当前文件的 `file_errors` 和整批的
`total_errors`。例如 `x=1` 后有两个空格和换行符时会产生 `E225`、`W291`。
指定 `expected=["E225"]` 后，`get_count()` 仍为 2，`check_all()` 返回 1。

[`StandardReport`](pycodestyle.py#L2278) 将待打印的明细暂存在 `_deferred_print` 列表中，
每个文件检查结束后按行号、列偏移等排序输出。此时才给行号加上 `line_offset`，所以第 10 步的行号偏移不会改变检查结果。

## 第 13/17 步 · 中文源码的行长与列号

在项目根目录运行 [ex07_unicode.py](examples_local/ex07_unicode.py)：

```bash
python3 -B examples_local/ex07_unicode.py
```

示例先用 `text = line.rstrip()` 去掉行尾空白（含换行符），再用 `len(text)` 计算 Unicode 码点数，
用 `len(text.encode("utf-8"))` 计算 UTF-8 字节数。交给检查器的 `lines` 仍保留换行符。
为便于比较，设置 `max_line_length=9`。实际输出如下：

```text
第 1 行：问候 = "你好"（9 个码点，17 字节）
第 2 行：问候 = "你好！"（10 个码点，20 字节）
第 3 行：数量=12（5 个码点，9 字节）
行长上限：9 个码点
unicode_demo.py:2:10: E501 line too long (10 > 9 characters)
unicode_demo.py:3:3: E225 missing whitespace around operator
问题总数：2
```

- [行长检查](pycodestyle.py#L269) 用 `len(physical_line.rstrip())` 计算去掉行尾空白后的码点数。
  第 1 行虽然占 17 字节，长度恰好为 9，检查通过。第 2 行多了一个全角叹号 `！`，
  增加 1 个码点、3 个字节，末尾的右引号落在第 10 列，触发 `E501`。
- 第 3 行的 `数量` 占 2 个码点、6 个 UTF-8 字节。因此 `=` 位于第 3 列，
  `E225` 提示应写成 `数量 = 12`。编辑器中汉字的显示宽度不会改变这里的列号。

## 第 15/17 步 · 常见坑

| 现象 | 原因与处理 |
| --- | --- |
| 照抄 ex01 的文件名却得到 `E902` | `example.py` 是内存示例的标签。传入普通文件名时，`lines=None` 会读磁盘，`lines=[]` 表示空源码。 |
| ex02 里明明有 `x=1`，却没报 `E225` | `select` 只保留指定的诊断码或前缀。Python API 用 `select=["E501", "W291"]`，命令行用 `--select=E501,W291`。直接给 Python API 传逗号分隔的字符串会把它拆成单个字符。 |
| 检查字符串时意外出现 `W292` | `splitlines()` 默认丢弃换行符。像 ex03 一样用 `splitlines(keepends=True)`，保留文件末尾是否有换行的信息。 |
| ex04 复查时仍计入上次的问题 | 同一 `StyleGuide` 默认累积统计。复查前调用 `guide.init_report()`，再读取新报告的 `total_errors`。旧报告对象仍保留原来的统计。 |
| ex05 的输出无法用 `json.loads()` 解析 | 默认的逐条诊断会混入标准输出。保留 `StyleGuide(quiet=True)`，从报告对象取数，只打印 JSON。 |
| ex06 调低行长限制后得到 `E501`，却没有 `W505` | `max_line_length` 控制一般行长。要启用注释和文档字符串的独立检查，需设置 `max_doc_length`。 |
| ex07 的中文列号与编辑器中的视觉位置不同 | 示例按 Unicode 码点计算列号，从 1 开始。汉字可能占两个显示格，UTF-8 编码也可能占多个字节。 |
