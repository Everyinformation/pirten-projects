# humanfriendly 10.1 学习笔记

## 解决什么问题

命令行程序通常用字节、米、秒做计算，用户更习惯输入 `16G`、`5cm`、`1.5h`。humanfriendly 把这些简写解析成数值，也能把计算结果转换成易读的英文文本。它还提供交互式提问、表格、终端着色和进度提示，让用户能选择操作、查看结果并了解任务耗时。

[README](README.rst) 中的文件大小示例展示了同一份数据的两种显示方式。

```python
from humanfriendly import format_size, parse_size

size = parse_size("16G")        # 16000000000 字节
format_size(size)               # '16 GB'
format_size(size, binary=True)  # '14.9 GiB'
```

默认按 1000 进位，`parse_size("1 KB")` 返回 `1000`。传入 `binary=True` 时，`KB` 按 1024 字节计算。明确写成 `KiB` 时始终按 1024 字节计算。格式化可能舍入，程序应保留原始字节数。

## 顶层 API

清单以各模块的 `__all__` 为准。[humanfriendly/__init__.py](humanfriendly/__init__.py) 导出以下 25 项，可用 `from humanfriendly import ...` 导入。

| 用途 | 函数 | 输入与结果 |
| --- | --- | --- |
| 文件大小 | `format_size(num_bytes, keep_width=False, binary=False)` | 将字节数写成带单位的字符串，支持到 YB 或 YiB。 |
| | `parse_size(size, binary=False)` | 将大小文本转成整数字节数，省略单位时按字节计。无法识别的大小文本会引发 `InvalidSize`。 |
| 长度 | `format_length(num_metres, keep_width=False)` | 将米数换成合适的单位，如 `0.004` 显示为 `4 mm`。 |
| | `parse_length(length)` | 将长度文本换算成米数，支持 nm、mm、cm、m、km。无法识别的长度文本会引发 `InvalidLength`。 |
| 时长 | `format_timespan(num_seconds, detailed=False, max_units=3)` | 接受秒数或 `datetime.timedelta`。默认最多显示三个单位，详细模式可细分到纳秒。 |
| | `parse_timespan(timespan)` | 接受含一个数值和可选单位的字符串，如 `"1.5h"` 得到浮点秒数 `5400.0`。无法识别的时长文本会引发 `InvalidTimespan`。 |
| 日期 | `parse_date(datestring)` | 解析 `YYYY-MM-DD` 或 `YYYY-MM-DD HH:MM:SS`，返回年月日时分秒六元组，缺省时间补零。解析失败抛出 `InvalidDate`。 |
| 路径 | `format_path(pathname)` | 将路径转为绝对路径，并用 `~` 缩写主目录前缀。 |
| | `parse_path(pathname)` | 展开环境变量和开头的 `~`，返回绝对路径。 |
| 数字 | `format_number(number, num_decimals=2)` | 加千位逗号并截取小数位，如 `1234.567` 得到 `'1,234.56'`。 |
| | `round_number(count, keep_width=False)` | 舍入到两位小数并返回字符串。默认去掉末尾零，`keep_width=True` 保留两位。 |
| 类型转换 | `coerce_boolean(value)` | 识别 `yes`、`off` 等布尔文本，无法识别的字符串会引发 `ValueError`。 |
| | `coerce_pattern(value, flags=0)` | 编译正则表达式字符串，已编译的模式直接返回。 |
| | `coerce_seconds(value)` | 将 `datetime.timedelta` 换算成秒，数值直接返回。 |

**时长的输入和显示格式有区别。** `format_timespan(90)` 返回 `'1 minute and 30 seconds'`。要得到对应的秒数，可用 `parse_timespan("1.5m")`。直接解析前面的多单位文本会抛出 `InvalidTimespan`。

其余顶层导出包括计时器、单位定义和版本信息。

- `Timer(start_time=None, resumable=False)` 默认创建时开始计时。`timer.elapsed_time` 给出秒数，`str(timer)` 给出可读时长，`timer.rounded` 给出取整到秒的时长文本。`timer.sleep(seconds)` 只等待扣除已耗时间后的剩余时间。用 `Timer(resumable=True)` 可在多个 `with` 块中累计耗时。
- `SizeUnit(divider, symbol, name)` 描述一个大小单位，`CombinedUnit(decimal, binary)` 配对十进制和二进制单位。`disk_size_units`、`length_size_units`、`time_units` 分别保存大小、长度和时间的换算规则。
- `__version__` 给出库版本。四个解析异常已列在对应函数旁。

## 子模块 API

下表省略共同前缀 `humanfriendly.`。例如，交互输入使用 `from humanfriendly.prompts import prompt_for_input`。旧版顶层别名可能触发 `DeprecationWarning`，表中列出当前导入位置。

### 文本与交互

| 子模块 | 用途 | 公开名称 |
| --- | --- | --- |
| [text](humanfriendly/text.py) | 插值、缩进与空白 | `format`、`compact`、`dedent`、`compact_empty_lines`、`is_empty_line`、`trim_empty_lines`、`join_lines` |
| text | 拆分文本、识别数字与单位 | `split`、`split_paragraphs`、`tokenize` |
| text | 列举、单复数、生成字符串 | `concatenate`、`pluralize`、`pluralize_raw`、`generate_slug`、`random_string` |
| [prompts](humanfriendly/prompts.py) | 自由输入、确认、按编号或唯一子串选择 | `prompt_for_input`、`prompt_for_confirmation`、`prompt_for_choice` |
| prompts | 提示样式、重试与日志 | `prepare_friendly_prompts`、`prepare_prompt_text`、`retry_limit`、`MAX_ATTEMPTS`、`TooManyInvalidReplies`、`logger` |
| [tables](humanfriendly/tables.py) | 带边框表格、逐字段展示、按终端宽度和换行自动选择、输出 reStructuredText | `format_pretty_table`、`format_robust_table`、`format_smart_table`、`format_rst_table` |
| [case](humanfriendly/case.py) | 忽略字符串键的大小写，保留插入顺序 | `CaseInsensitiveDict`、`CaseInsensitiveKey` |

### 终端与命令行

| 子模块 | 用途 | 公开名称 |
| --- | --- | --- |
| [terminal](humanfriendly/terminal/__init__.py) | ANSI 样式、去除样式、计算文本长度 | `ansi_style`、`ansi_wrap`、`ansi_strip`、`ansi_width`、`readline_wrap`、`readline_strip` |
| terminal | 输出、警告、帮助与分页 | `output`、`message`、`warning`、`auto_encode`、`clean_terminal_output`、`usage`、`get_pager_command`、`show_pager` |
| terminal | 检测终端、颜色与尺寸 | `connected_to_terminal`、`terminal_supports_colors`、`enable_ansi_support`、`have_windows_native_ansi_support`、`find_terminal_size`、`find_terminal_size_using_ioctl`、`find_terminal_size_using_stty` |
| terminal | ANSI 控制码与样式表 | `ANSI_CSI`、`ANSI_SGR`、`ANSI_RESET`、`ANSI_ERASE_LINE`、`ANSI_HIDE_CURSOR`、`ANSI_SHOW_CURSOR`、`ANSI_COLOR_CODES`、`ANSI_TEXT_STYLES` |
| terminal | 输出清理规则与默认设置 | `CLEAN_OUTPUT_PATTERN`、`DEFAULT_COLUMNS`、`DEFAULT_LINES`、`DEFAULT_ENCODING`、`HIGHLIGHT_COLOR` |
| [terminal.html](humanfriendly/terminal/html.py) | 将简单 HTML 样式转成 ANSI 文本 | `html_to_ansi`、`HTMLConverter` |
| [terminal.spinners](humanfriendly/terminal/spinners.py) | 手动或自动刷新进度指示符 | `Spinner`、`AutomaticSpinner`、`GLYPHS`、`MINIMUM_INTERVAL` |
| [usage](humanfriendly/usage.py) | 解析、高亮帮助文本，生成或嵌入文档 | `parse_usage`、`find_meta_variables`、`format_usage`、`render_usage`、`inject_usage`、`USAGE_MARKER`、`import_module` |
| [cli](humanfriendly/cli.py) | 命令行入口、外部命令计时与颜色演示 | `main`、`run_command`、`demonstrate_ansi_formatting`、`demonstrate_256_colors` |
| cli | 打印格式化或解析结果 | `print_formatted_size`、`print_formatted_length`、`print_formatted_number`、`print_formatted_timespan`、`print_formatted_table`、`print_parsed_size`、`print_parsed_length` |

命令行入口为 `humanfriendly [OPTIONS]`。例如，`humanfriendly --format-size=1024 --binary` 输出 `1 KiB`。命令行的 `--binary` 仅影响 `--format-size`。解析时可写 `humanfriendly --parse-size="1 KiB"`，用引号保留空格，输出 `1024`。

### 兼容、测试与文档

| 子模块 | 用途 | 公开名称 |
| --- | --- | --- |
| [compat](humanfriendly/compat.py) | 字符串和平台判断 | `coerce_string`、`is_string`、`is_unicode`、`on_macos`、`on_windows` |
| compat | 跨 Python 版本的兼容名称 | `HTMLParser`、`StringIO`、`basestring`、`interactive_prompt`、`monotonic`、`name2codepoint`、`quote`、`unichr`、`unicode`、`which` |
| [decorators](humanfriendly/decorators.py) | 缓存无参函数的结果 | `cached`、`RESULTS_ATTRIBUTE` |
| [deprecation](humanfriendly/deprecation.py) | 兼容旧导入路径与位置参数 | `define_aliases`、`get_aliases`、`DeprecationProxy`、`deprecated_args`、`is_method` |
| [testing](humanfriendly/testing.py) | 测试基类、日志、重试与跳过 | `TestCase`、`ContextManager`、`configure_logging`、`retry`、`CallableTimedOut`、`skip_on_raise` |
| testing | 测试命令行、捕获输出、临时替换对象和文件环境 | `run_cli`、`CaptureOutput`、`CaptureBuffer`、`PatchedAttribute`、`PatchedItem`、`TemporaryDirectory`、`CustomSearchPath`、`MockedProgram`、`make_dirs`、`touch` |
| [sphinx](humanfriendly/sphinx.py) | 注册文档扩展 | `setup`、`enable_deprecation_notes`、`enable_man_role`、`enable_pypi_role`、`enable_special_methods`、`enable_usage_formatting` |
| sphinx | 文档回调、链接角色与日志 | `deprecation_note_callback`、`special_methods_callback`、`usage_message_callback`、`man_role`、`pypi_role`、`logger` |

## 示例 01 基本用法

[ex01_basic.py](examples_local/ex01_basic.py) 先把 `16G` 解析为字节数，分别按十进制和二进制显示，再把 `1.5m` 解析为秒数并显示为分和秒。

在项目根目录运行 `python3 -B examples_local/ex01_basic.py`，实际输出如下。

```text
16G = 16000000000 bytes
十进制显示 16 GB
二进制显示 14.9 GiB
1.5m = 90.0 seconds
时长显示 1 minute and 30 seconds
```

## 示例 02 控制时长的显示精度

[ex02_more.py](examples_local/ex02_more.py) 用 `datetime.timedelta` 表示 1 小时 2 分 3 秒 500 毫秒。用 `coerce_seconds()` 可得到总秒数，也可以直接把这段时长传给 `format_timespan()`。

在项目根目录运行 `python3 -B examples_local/ex02_more.py`，实际输出如下。

```text
总秒数 3723.5
默认显示 1 hour, 2 minutes and 3.5 seconds
max_units=2 1 hour and 2 minutes
detailed=True, max_units=2 1 hour, 2 minutes, 3 seconds and 500 milliseconds
```

验证结果与源码一致。默认模式把毫秒合并到小数秒中，设置 `max_units=2` 后只保留最大的两个非零单位。当前版本中，`detailed=True` 会单独列出毫秒，同时忽略 `max_units` 的限制，因此最后一行显示了四个单位。

## 示例 03 解析边界输入

[ex03_edge.py](examples_local/ex03_edge.py) 逐项解析文件大小和时长，捕获对应的 `InvalidSize` 或 `InvalidTimespan` 后继续处理下一项。输出中的 `\t` 表示制表符。

在项目根目录运行 `python3 -B examples_local/ex03_edge.py`，实际输出如下。

```text
parse_size('') -> InvalidSize
parse_size(' \t ') -> InvalidSize
parse_size('0') -> 0 bytes
parse_size('-1 KB') -> InvalidSize
parse_size('1 XB') -> InvalidSize
parse_size('1\tKiB') -> 1024 bytes
parse_size('1 KiB!') -> 1000 bytes
parse_timespan('1h 30m') -> InvalidTimespan
parse_timespan('1.5h') -> 5400.0 seconds
```

- 空字符串和纯空白都缺少数值，会触发 `InvalidSize`。字符串 `"0"` 可以正常解析。负号和未知单位 `XB` 在本例中也会触发异常。
- 数字与单位之间的制表符会被忽略。`KiB` 按 1024 字节计算，但加上感叹号后，`KiB!` 无法精确匹配二进制单位。[parse_size](humanfriendly/__init__.py) 随后按首字母 `K` 匹配，默认得到 1000 字节。因此解析成功也可能掩盖单位拼写错误。
- `parse_timespan()` 只接受一个数值和可选的单位。要表示一个半小时，可以写 `1.5h`，写成 `1h 30m` 会触发 `InvalidTimespan`。

## 示例 04 备份前检查磁盘空间

[ex04_real.py](examples_local/ex04_real.py) 用模拟数据为三个归档文件选择备份盘。文件大小分别为 `3.5 GiB`、`768 MiB` 和 `256 MiB`，备份后还要保留至少 `512 MiB` 空闲空间。脚本只做容量估算，不读取磁盘信息或复制文件。

在项目根目录运行 `python3 -B examples_local/ex04_real.py`，实际输出如下。

```text
归档总量 4.5 GiB
预留空间 512 MiB
最低空闲空间 5 GiB
备份盘 A（空闲 5 GB）空间不足，还需释放约 351.63 MiB
备份盘 B（空闲 5 GiB）可以备份，备份后剩余 512 MiB
```

**备份盘 B 刚好满足要求。** `check_space()` 从空闲字节数中减去归档总量，再检查剩余空间是否达到预留的 `512 MiB`。A 盘的 `5 GB` 是 5,000,000,000 字节，比所需的 `5 GiB` 少 368,709,120 字节。`format_size(..., binary=True)` 仅用于显示结果，舍入不会影响判断。

## 示例 05 用标准库统计构建耗时

[ex05_compose.py](examples_local/ex05_compose.py) 用 `io.StringIO` 把模拟的 CSV 文本作为文件交给 `csv.DictReader` 逐行读取。`parse_timespan()` 将各步骤的 `500ms`、`24s`、`1.5m` 和 `5.5s` 统一换算成秒。`statistics.mean()` 和 `statistics.median()` 分别计算平均值和中位数，最后用 `format_timespan()` 显示结果。

在项目根目录运行 `python3 -B examples_local/ex05_compose.py`，实际输出如下。

```text
构建总耗时 2 minutes
每步平均耗时 30 seconds
每步耗时中位数 14.75 seconds
最慢步骤 运行测试（1 minute and 30 seconds）
```

脚本读取的是内置的模拟记录。假设四个步骤依次执行，`sum(durations)` 得到总耗时 120 秒。`max(steps, key=lambda step: step[1])` 按秒数找出最慢的步骤“运行测试”，它占总耗时的 75%。

## 示例 06 调整小数位、连接词和标点

[ex06_options.py](examples_local/ex06_options.py) 用同一组三个文件分块大小，逐行增加一个格式化选项。

在项目根目录运行 `python3 -B examples_local/ex06_options.py`，实际输出如下。

```text
默认显示 1 MB, 1.5 MB and 2.25 MB
保留两位小数 1.00 MB, 1.50 MB and 2.25 MB
改用 or 1.00 MB, 1.50 MB or 2.25 MB
在 or 前加逗号 1.00 MB, 1.50 MB, or 2.25 MB
```

- `format_size(..., keep_width=True)` 保留换算后小数末尾的零，让三个 MB 数值都显示两位小数。
- `humanfriendly.text.concatenate(..., conjunction="or")` 将默认的 `and` 换成 `or`，表示三种大小任选其一。
- 再传入 `serial_comma=True`，会在最后一个连接词前加上逗号（牛津逗号）。

## 示例 07 全角输入与中文显示

[ex07_unicode.py](examples_local/ex07_unicode.py) 用 `tokenize()` 和 `parse_size()` 比较全角数字、全角拉丁字母和中文单位，再用 `ansi_wrap()` 给中文提示添加颜色。

在项目根目录运行 `python3 -B examples_local/ex07_unicode.py`，实际输出如下。

```text
３２ MiB -> [32, 'MiB'] -> 33554432 字节
３２　ＭｉＢ -> [32, 'ＭｉＢ'] -> InvalidSize
32 MiB -> [32, 'MiB'] -> 33554432 字节
３２ 兆字节 -> [32, '兆字节'] -> InvalidSize
去除样式后 备份完成
ansi_width() 返回 4
```

前两行的全角数字 `３２` 都能转成整数 `32`，第二行的全角空格也被去掉了。解析失败的原因是全角单位 `ＭｉＢ` 无法匹配单位表。第三行调用从 `unicodedata` 导入的 `normalize("NFKC", full_width)`，把第二行输入转换为 `32 MiB` 后解析成功。第四行的中文单位 `兆字节` 不在单位表中，字符规范化也不会翻译单位。

`ansi_strip()` 去掉颜色控制码后保留了四个汉字。`ansi_width()` 按 Unicode 码点计数，返回 4。这四个汉字在常见等宽终端中通常占 8 列，排版时应留意这个差异。

## 常见坑

| 容易出错的地方 | 如何处理 | 对应示例 |
| --- | --- | --- |
| `format_size(1024, True)` 得到 `1.02 KB` | 第二个位置参数是 `keep_width`。要显示 `1 KiB`，写 `format_size(1024, binary=True)`。 | [01](examples_local/ex01_basic.py)、[06](examples_local/ex06_options.py) |
| 详细时长超过指定的单位数 | 10.1 版在 `detailed=True` 时跳过 `max_units`。只想保留两个单位时，用 `format_timespan(3723.5, max_units=2)`。 | [02](examples_local/ex02_more.py) |
| 空字符串与 `None` 触发不同异常 | `parse_size("")` 抛出 `InvalidSize`，`parse_size(None)` 抛出 `TypeError`。先判断输入是否缺失，再解析文本，保留有效的 `"0"`。 | [03](examples_local/ex03_edge.py) |
| 单位拼错却能解析 | `parse_size("1 KiB!")` 返回 `1000`。需要严格校验时，先检查完整单位是否在允许的列表中。 | [03](examples_local/ex03_edge.py) |
| 显示值舍入后影响容量判断 | `5 GB` 小于 `5 GiB`。比较和求和都用整数字节数，只在输出时格式化。`keep_width=True` 只保留末尾零，无法恢复舍入损失的精度。 | [04](examples_local/ex04_real.py)、[06](examples_local/ex06_options.py) |
| 同一个 `m` 有不同含义 | `parse_timespan("1.5m")` 得到 90 秒，`parse_length("1.5m")` 得到 1.5 米。按数据列的含义选解析器，统计耗时前统一换算成秒。 | [05](examples_local/ex05_compose.py) |
| 中文提示按 `ansi_width()` 补空格后仍然错位 | 该函数统计去除样式后的码点数。需要对齐时按终端显示列宽计算，或用 `format_robust_table()` 逐字段展示。 | [07](examples_local/ex07_unicode.py) |

## 内部实现

### 解析和显示共用三张单位表

[主模块的单位定义](humanfriendly/__init__.py#L56-L88)按单位从小到大排列。`divider` 表示一个单位相当于多少字节、米或秒。解析时乘以这个系数，显示时用它作除数。

| 数据结构 | 每项保存什么 | 顺序的作用 |
| --- | --- | --- |
| `disk_size_units` | 元组中的每个 `CombinedUnit` 配对两个 `SizeUnit` 命名元组。每个单位有 `divider`、`symbol`、`name` 三个字段。 | 同一位置可以选十进制或二进制单位，如 `MB` 和 `MiB`。格式化时从最大单位开始找。 |
| `length_size_units` | 字典组成的元组，保存前缀、换算系数和单复数名称。 | 解析时顺序匹配前缀，`mm` 排在 `m` 前面，因此 `5mm` 会换算成 0.005 米。 |
| `time_units` | 字典组成的元组，保存换算系数、单复数名称和缩写列表。 | 前三项依次是纳秒、微秒、毫秒。普通模式从 `time_units[3:]` 取秒及更大单位，详细模式使用全表。 |

### 从输入文本到数值

[text.tokenize()](humanfriendly/text.py#L425-L434) 用 `re.split(r'(\d+(?:\.\d+)?)', text)` 分词。外层捕获组让数字保留在分割结果里。函数去掉每段两端的空白，丢弃空串，再把整数和小数分别转为 `int` 和 `float`。因此 `"1.5MiB"` 和 `"1.5 MiB"` 都得到 `[1.5, 'MiB']`。

三个数量解析器都接受只含数字的字符串，省略单位时分别按字节、米、秒计算。带单位时，分词结果必须恰好有两项，第一项是数字，第二项是单位字符串。

- [parse_size()](humanfriendly/__init__.py#L232-L259) 把单位转成小写，先处理以 `b` 开头的字节单位，再去掉末尾的 `s`。对于每一对单位，先精确匹配二进制符号或全名，再按十进制单位的首字母等条件匹配。后一种匹配由 `binary` 决定进位方式。这解释了示例 03 中 `KiB!` 为什么会按 `K` 处理。最终用 `int()` 截去不足一字节的部分。
- [parse_length()](humanfriendly/__init__.py#L314-L328) 用 `startswith()` 匹配长度前缀，找到第一项就返回米数。
- [parse_timespan()](humanfriendly/__init__.py#L505-L520) 要求单位与单数名、复数名或某个缩写完全相符。`"1h 30m"` 会拆成 `[1, 'h', 30, 'm']`，超过两项，因此抛出 `InvalidTimespan`。

日期有独立的解析逻辑。[parse_date()](humanfriendly/__init__.py#L580-L591) 按空白、连字符和冒号拆分日期时间，转成整数后补齐缺失字段，再切片组成六元组。它会捕获转换错误并抛出 `InvalidDate`，但不会检查某月是否真有第 31 天。

### 选取显示单位与控制精度

[format_size()](humanfriendly/__init__.py#L188-L195) 和 [format_length()](humanfriendly/__init__.py#L287-L291) 倒序扫描单位表，选取第一个换算系数不超过输入值的单位。没有匹配项时分别用字节和米显示。[pluralize_raw()](humanfriendly/text.py#L326-L328) 在 `float(count) == 1.0` 时选择单数，所以保留末尾零的 `1.00` 仍然搭配单数名称。

以 `1.5 MiB` 为例，解析得到 `1.5 × 1024² = 1,572,864` 字节。默认显示时选中 MB，除以 1,000,000 后得到 1.572864，再舍入为 `1.57 MB`。把显示文本重新解析只得到 1,570,000 字节，比原值少 2,864 字节。这就是示例 04 先用原始字节数判断空间是否足够的原因。

两个数字函数处理小数的算法也不同。[round_number()](humanfriendly/__init__.py#L395-L399) 用 `%.2f` 舍入，再根据 `keep_width` 决定是否去掉末尾零和多余的小数点。[format_number()](humanfriendly/__init__.py#L355-L368) 把浮点数转成字符串，将整数部分从右向左每三位分组，小数部分直接切片。因此输入 `1.567` 时，前者返回 `'1.57'`，后者默认返回 `'1.56'`。

### 时长如何拆成多个单位

[format_timespan()](humanfriendly/__init__.py#L431-L463) 先用 `coerce_seconds()` 统一输入。普通模式下，少于 60 秒的值直接舍入并配上秒的单复数名称。其余情况用 `Decimal(str(num_seconds))` 和十进制换算系数做除法及取余，减少拆分小数秒时的浮点误差。

示例 02 的 3723.5 秒按从大到小的顺序拆分，跳过数量为零的单位。

| 当前单位 | 本轮计算 | 交给下一个单位的余量 |
| --- | --- | --- |
| 小时 | 3723.5 秒取出 1 小时 | 123.5 秒 |
| 分钟 | 123.5 秒取出 2 分钟 | 3.5 秒 |
| 秒 | 普通模式保留 3.5 秒，详细模式取出 3 秒 | 详细模式剩 0.5 秒 |
| 毫秒 | 详细模式取出 500 毫秒 | 0 秒 |

除最小单位外，每一项取整数部分，最小单位调用 `round_number()`。普通模式生成多项结果后才执行 `result[:max_units]`，被省略的部分不会进位。详细模式跳过这次切片。最后，[concatenate()](humanfriendly/text.py#L124-L134) 单独取出末项，前面的项用逗号拼接，再加连接词和末项。示例 06 的 `conjunction` 和 `serial_comma` 就在这里生效。

### 计时状态与终端表格

- [Timer](humanfriendly/__init__.py#L656-L740) 默认用单调时钟记录起点。可恢复模式下，进入 `with` 时设置 `start_time`，退出时将本段耗时加到 `total_time` 并清零起点。读取 `elapsed_time` 时，已累计的时间加上当前正在计时的一段，两个代码块之间的等待时间不计入总数。
- [format_pretty_table()](humanfriendly/tables.py#L155-L191) 先遍历各行，用两个 `defaultdict` 按列记录最大宽度和每个数据项是否匹配数字格式，再遍历一次补空格，纯数字列右对齐。[ansi_width()](humanfriendly/terminal/__init__.py#L263-L274) 去掉 ANSI 样式后用 `len()` 计数，遇到全角字符时可能低估实际显示宽度。[format_smart_table()](humanfriendly/tables.py#L85-L101) 遇到多行单元格或表格超过终端宽度时，改用逐字段展示的 `format_robust_table()`。
