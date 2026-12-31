# Click 学习笔记

## Click 解决什么问题

Click（Command Line Interface Creation Kit）让 Python 函数可以直接用作命令行工具。开发者用装饰器声明命令和参数，Click 负责解析命令行、转换和校验输入、生成 `--help` 帮助页，并在用法有误时给出提示。函数只需处理转换后的值。

以 [README 的问候示例](README.md#a-simple-example) 为例，运行 `python hello.py --count=3` 时，Click 根据默认值 `1` 推断出 `count` 是整数。因为没有传 `--name`，Click 会按 `prompt` 的设置询问名字。输入 `Click` 后，函数用 `click.echo` 输出三次 `Hello, Click!`。

如果把声明 `--name` 的那行装饰器换成 `@click.argument("name")`，调用方式就变成 `python hello.py --count=3 Click`。此时 `Click` 是按位置传入的必填参数，函数体无需改动。

对于包含多个子命令的工具，命令组可以任意层级嵌套。通过自定义 `Group.list_commands()` 和 `Group.get_command()`，还可以在运行时按需加载子命令。

## 公开 API 清单

以下按用途列出 [src/click/__init__.py](src/click/__init__.py) 显式导出的 65 个名称，均可用 `click.名称` 访问。表中省略 `click.` 前缀。

### 定义命令与参数

| API | 用途 |
| --- | --- |
| `command` | 把函数包装成命令，默认用函数的文档字符串作为帮助文本。 |
| `group` | 创建命令组。若组名为 `cli`，可用 `@cli.command()` 和 `@cli.group()` 注册子命令和子组。 |
| `option` | 声明带名称的选项，如 `-c`、`--count`。支持默认值、开关、重复传入和交互提示。 |
| `argument` | 声明位置参数。单值参数通常必填，`nargs=-1` 可接收不定数量的值。 |
| `help_option`、`version_option`、`custom_version_option` | 显示帮助、版本号或由回调生成的版本信息，然后退出。 |
| `confirmation_option`、`password_option` | 添加操作确认选项或隐藏输入并要求再次确认的密码选项。 |
| `Command`、`Group`、`CommandCollection` | 前两者表示单个命令和命令组。后者将多个组的子命令汇集到同一层。 |
| `Parameter`、`Option`、`Argument` | 参数基类及其两种实现，分别对应命名选项和位置参数。 |

### 参数类型与调用上下文

| API | 用途 |
| --- | --- |
| `STRING`、`INT`、`FLOAT`、`BOOL`、`UUID`、`UNPROCESSED` | 内置类型实例，用于转换文本、整数、浮点数、布尔值、UUID，或保留原值。 |
| `Choice`、`IntRange`、`FloatRange` | 限定可选值、整数范围或浮点数范围。 |
| `DateTime`、`Tuple` | 按格式解析日期时间，或按位置分别转换一组固定数量的值。 |
| `Path`、`File` | `Path` 校验并返回路径，`File` 提供可读写的文件对象。 |
| `ParamType` | 自定义参数类型的基类，可实现 `convert()` 进行转换和校验。 |
| `Context`、`get_current_context` | 每层命令调用都有上下文，保存解析结果、父上下文和共享对象。后者获取当前上下文。 |
| `ParameterSource` | 标记参数值来自命令行、交互输入、环境变量、默认值映射或参数默认值。可用 `ctx.get_parameter_source(name)` 查询。 |
| `pass_context`、`pass_obj`、`make_pass_decorator` | 向回调传入当前上下文、`ctx.obj`，或创建按类型查找并传入对象的装饰器。 |

### 终端交互、文件与帮助

| API | 用途 |
| --- | --- |
| `echo` | 输出文本或字节，默认写入标准输出并换行。用 `err=True` 写入标准错误，用 `nl=False` 省略换行。 |
| `style`、`unstyle`、`secho` | 返回带 ANSI 样式的字符串、移除样式、直接输出带样式的消息。 |
| `prompt`、`confirm` | 提示输入并转换值，或询问是否确认。 |
| `getchar`、`pause`、`clear`、`progressbar` | 读取按键、等待按键、清屏或显示进度条。 |
| `echo_via_pager`、`get_pager_file` | 分页显示长文本，或在 `with` 块中取得可写入分页器的文本流。 |
| `edit`、`launch` | 调用编辑器，或用系统默认程序打开文件或网址。 |
| `open_file`、`format_filename`、`get_app_dir` | 打开文件（`-` 表示标准输入或输出）、格式化文件名、获取应用配置目录。 |
| `HelpFormatter`、`wrap_text` | 排版帮助页、按宽度折行。 |
| `split_arg_string` | 将命令行字符串拆成参数列表，可处理补全时尚未闭合的引号。 |

### 异常与中止

| API | 用途 |
| --- | --- |
| `ClickException`、`UsageError` | 可向用户展示的错误及其用法错误子类，默认退出码分别为 `1` 和 `2`。 |
| `BadParameter`、`MissingParameter` | 参数值无效或缺少必填参数。 |
| `NoSuchCommand`、`NoSuchOption` | 找不到子命令或选项。 |
| `BadOptionUsage`、`BadArgumentUsage` | 选项或位置参数用法错误，例如传入的值数量不对。 |
| `FileError`、`Abort` | 文件打开失败，或发出中止执行的信号。 |

### 从子模块导入的公开接口

[API 参考](docs/api.md) 还列出了以下接口，需从对应子模块导入。

| 子模块 | API 与用途 |
| --- | --- |
| [`click.decorators`](src/click/decorators.py) | `pass_meta_key` 将 `ctx.meta` 中指定键的值传给回调。 |
| [`click.shell_completion`](src/click/shell_completion.py) | `CompletionItem` 表示补全候选项。继承 `ShellComplete` 并用 `add_completion_class` 注册，可支持新的 Shell。 |
| [`click.testing`](src/click/testing.py) | `CliRunner.invoke()` 模拟命令调用，返回的 `Result` 记录输出、退出码和异常。 |

## 示例 01：基本用法

[`ex01_basic.py`](examples_local/ex01_basic.py) 用 `@click.command()` 定义问候命令，用 `click.echo()` 逐行输出。位置参数 `name` 的默认值是 `World`，选项 `--count` 的默认值是整数 `1`。帮助页中，`[NAME]` 的方括号表示可以省略名字。

在项目根目录运行，已确认导入的是本仓库的 `src/click/__init__.py`。以下为实际输出。

```console
$ python3 -B examples_local/ex01_basic.py
Hello, World!

$ python3 -B examples_local/ex01_basic.py --count 2 Click
Hello, Click!
Hello, Click!

$ python3 -B examples_local/ex01_basic.py --help
Usage: ex01_basic.py [OPTIONS] [NAME]

  向 NAME 问好。

Options:
  --count INTEGER  问候次数。  [default: 1]
  --help           Show this message and exit.
```

## 示例 02：命令组与可变数量的位置参数

[`ex02_more.py`](examples_local/ex02_more.py) 用 `@click.group()` 创建命令组，再用 `@cli.command()` 注册 `join` 和 `count`。两个子命令都用 `@click.argument("words", nargs=-1, required=True)` 接收至少一个单词。Click 将这些单词按输入顺序打包成元组传给函数。

- `join` 的 `-s` 或 `--sep` 需要一个分隔符，省略该选项时默认用逗号。
- `count` 的 `-u` 或 `--unique` 是布尔开关（`is_flag=True`），无需附加值。开启后，重复的单词只计一次。

以下为在项目根目录使用本地 Click 运行的实际输出。前五次调用的退出码均为 `0`。最后一次故意省略单词，Click 将用法和错误提示写入标准错误，退出码为 `2`。

```console
$ python3 -B examples_local/ex02_more.py --help
Usage: ex02_more.py [OPTIONS] COMMAND [ARGS]...

  拼接或统计命令行传入的单词。

Options:
  --help  Show this message and exit.

Commands:
  count  统计单词数量。
  join   用分隔符拼接单词。

$ python3 -B examples_local/ex02_more.py join red blue red
red,blue,red

$ python3 -B examples_local/ex02_more.py join --sep / red blue red
red/blue/red

$ python3 -B examples_local/ex02_more.py count red blue red
3

$ python3 -B examples_local/ex02_more.py count --unique red blue red
2

$ python3 -B examples_local/ex02_more.py join
Usage: ex02_more.py join [OPTIONS] WORDS...
Try 'ex02_more.py join --help' for help.

Error: Missing argument 'WORDS...'.
```

## 示例 03：空字符串、特殊字符与无效输入

[`ex03_edge.py`](examples_local/ex03_edge.py) 接收必填位置参数 `TEXT`，用 `repr(text)` 显示收到的字符串，让空字符串和首尾空格清晰可见。`--count` 默认是 `1`，用 `click.IntRange(1, 3)` 限制输出次数。

- 省略 `TEXT` 会报错。写成 `''` 时，Shell 会传入一个长度为零的字符串，满足必填要求。
- 单引号让 Shell 把空格、中文和 `&` 等字符作为同一个参数传入。单独的 `--` 则让 Click 停止解析选项，后面的 `--demo` 会作为文本传入。
- 次数可以取上限 `3`。`0` 能转成整数但超出范围，`abc` 在转换为整数时就会失败。

以下为使用本地 Click 运行的实际输出。三次成功调用的退出码为 `0`，四次以 `Error:` 报错的调用均写入标准错误并以 `2` 退出。

```console
$ python3 -B examples_local/ex03_edge.py
Usage: ex03_edge.py [OPTIONS] TEXT
Try 'ex03_edge.py --help' for help.

Error: Missing argument 'TEXT'.

$ python3 -B examples_local/ex03_edge.py ''
''

$ python3 -B examples_local/ex03_edge.py --count 3 ' 你好 & Click! '
' 你好 & Click! '
' 你好 & Click! '
' 你好 & Click! '

$ python3 -B examples_local/ex03_edge.py --demo
Usage: ex03_edge.py [OPTIONS] TEXT
Try 'ex03_edge.py --help' for help.

Error: No such option '--demo'.

$ python3 -B examples_local/ex03_edge.py -- --demo
'--demo'

$ python3 -B examples_local/ex03_edge.py --count 0 ok
Usage: ex03_edge.py [OPTIONS] TEXT
Try 'ex03_edge.py --help' for help.

Error: Invalid value for '--count': 0 is not in the range 1<=x<=3.

$ python3 -B examples_local/ex03_edge.py --count abc ok
Usage: ex03_edge.py [OPTIONS] TEXT
Try 'ex03_edge.py --help' for help.

Error: Invalid value for '--count': 'abc' is not a valid integer range.
```

## 示例 04：从库存 CSV 生成补货清单

[`ex04_real.py`](examples_local/ex04_real.py) 帮文具店在盘点后计算补货量。每种商品占一行，库存低于最低值时，补货量等于最低值减去现有库存。库存达到最低值的商品不列入清单。

位置参数 `inventory` 使用 `click.File` 读取 UTF-8 文件，传入 `-` 时读取标准输入。`--min-stock` 默认为 `5`，用 `click.IntRange(min=0)` 限制为非负整数。

第一次运行使用以下虚构数据。测试用的 `inventory.csv` 存放在临时目录，运行后已清理。后面的管道示例可在项目根目录直接运行。

```csv
name,stock
铅笔,2
橡皮,5
笔记本,0
尺子,8
```

以下为本地运行的实际输出。前三次退出码为 `0`。最后一次输入了负库存，程序通过 `click.ClickException` 将错误行号写入标准错误，以 `1` 退出。程序在读完整份数据后才输出清单，因此出错时不会留下部分补货结果。

```console
$ python3 -B examples_local/ex04_real.py inventory.csv
铅笔  现有 2 件，需补 3 件
笔记本  现有 0 件，需补 5 件
共需补货 2 种，合计 8 件。

$ printf 'name,stock\n铅笔,2\n橡皮,5\n笔记本,0\n尺子,8\n' | python3 -B examples_local/ex04_real.py --min-stock 2 -
笔记本  现有 0 件，需补 2 件
共需补货 1 种，合计 2 件。

$ printf 'name,stock\n橡皮,5\n' | python3 -B examples_local/ex04_real.py -
库存充足，无需补货。

$ printf 'name,stock\n铅笔,2\n橡皮,-1\n' | python3 -B examples_local/ex04_real.py -
Error: 第 3 行的库存应为非负整数。
```

## 示例 05：用 Click、json 和 Counter 汇总日志

[`ex05_compose.py`](examples_local/ex05_compose.py) 统计各日志级别的出现次数。输入采用 JSON Lines 格式，每行一个 JSON 对象。

1. `click.File` 打开 UTF-8 文件，传入 `-` 时读取标准输入。
2. `json.loads` 逐行解析，跳过空白行。程序去掉 `level` 两端的空白并转成大写，因此 `"info"` 和 `" INFO "` 都计入 `INFO`。
3. `collections.Counter` 累计次数。`click.Choice` 将 `--format` 限定为 `text` 或 `json`。默认用 `most_common()` 按次数从高到低输出。选择 `json` 时，用 `json.dumps` 按键名排序输出，便于其他程序读取。

以下是在项目根目录用虚构日志运行的实际输出。前三次退出码为 `0`。最后两次分别遇到无效 JSON 和空值 `null`，程序将出错行号写入标准错误，退出码均为 `1`。

```console
$ printf '%s\n' '{"level":"error"}' '{"level":"info"}' '{"level":" INFO "}' | python3 -B examples_local/ex05_compose.py -
INFO  2
ERROR  1

$ printf '%s\n' '{"level":"error"}' '{"level":"info"}' '{"level":" INFO "}' | python3 -B examples_local/ex05_compose.py --format json -
{"ERROR": 1, "INFO": 2}

$ printf '%s\n' '' | python3 -B examples_local/ex05_compose.py -
没有日志记录。

$ printf '%s\n' '{"level":"error"}' oops | python3 -B examples_local/ex05_compose.py -
Error: 第 2 行不是有效的 JSON。

$ printf '%s\n' '{"level":null}' | python3 -B examples_local/ex05_compose.py -
Error: 第 1 行的 level 必须是非空字符串。
```

## 示例 06：可重复的多值选项、计数与成对开关

[`ex06_options.py`](examples_local/ex06_options.py) 汇总学习计划。每项任务有名称和时长，可以按耗时排序，也可以保留计划中的先后顺序。

- `--task NAME MINUTES` 使用 `type=(str, click.IntRange(min=1))`，Click 自动推断每次需要两个值，并将分钟数转为正整数。`multiple=True` 允许重复指定。传入 `--task 复习 10 --task 编程 25` 时，函数收到的 `tasks` 是 `(("复习", 10), ("编程", 25))`。只有省略所有 `--task` 时才使用默认计划。
- `-v` 使用 `count=True`，回调收到的是出现次数。省略时只显示汇总，`-v` 显示每项耗时，`-vv` 等同于 `-v -v`，还会显示累计时间。
- `--sort/--no-sort` 控制同一个布尔值。默认按耗时降序排列。对比下面两次 `-vv` 调用，关闭排序后第一项从编程变为复习，总时长仍为 35 分钟。

以下为在项目根目录使用本地 Click 运行的实际输出。前四次退出码为 `0`。最后两次分别传入零分钟和漏填分钟数，Click 将错误写入标准错误，退出码均为 `2`。

```console
$ python3 -B examples_local/ex06_options.py
共 2 项，合计 45 分钟。

$ python3 -B examples_local/ex06_options.py -v
练习  30 分钟
阅读  15 分钟
共 2 项，合计 45 分钟。

$ python3 -B examples_local/ex06_options.py -vv --sort --task 复习 10 --task 编程 25
编程  25 分钟（累计 25 分钟）
复习  10 分钟（累计 35 分钟）
共 2 项，合计 35 分钟。

$ python3 -B examples_local/ex06_options.py -vv --no-sort --task 复习 10 --task 编程 25
复习  10 分钟（累计 10 分钟）
编程  25 分钟（累计 35 分钟）
共 2 项，合计 35 分钟。

$ python3 -B examples_local/ex06_options.py --task 复习 0
Usage: ex06_options.py [OPTIONS]
Try 'ex06_options.py --help' for help.

Error: Invalid value for '--task': 0 is not in the range x>=1.

$ python3 -B examples_local/ex06_options.py --task 阅读
Usage: ex06_options.py [OPTIONS]
Try 'ex06_options.py --help' for help.

Error: Option '--task' requires 2 values but 1 was given.
```

## 示例 07：中文选项与 Unicode 规范化

[`ex07_unicode.py`](examples_local/ex07_unicode.py) 用中文选项 `--形式` 和 `--码点` 分别给回调参数 `form` 和 `show_points` 赋值。`click.Choice` 校验形式名称，标准库 `unicodedata.normalize()` 按需规范化文本，`click.echo()` 输出结果。

在 UTF-8 环境的 Bash 中，单引号能把含空格的文本作为一个参数传入。`$'e\u0301'` 则让 Bash 把字母 `e` 和组合用尖音符一起传给 Click。对比第三、四次输出，两行文本看起来相同，NFC 却把两个码点合成了一个。这里 `len(text)` 统计码点数，`len(text.encode('utf-8'))` 统计字节数。第五次调用还展示了 NFKC 如何将全角字母和逗号转换成半角形式。

以下为项目根目录下的实际输出。前五次退出码为 `0`。最后一次传入无效的形式名称，Click 将可选值列在标准错误中，退出码为 `2`。

```console
$ python3 -B examples_local/ex07_unicode.py '中文 Click 🌏'
中文 Click 🌏
10 个码点，UTF-8 编码占 17 字节

$ python3 -B examples_local/ex07_unicode.py --码点 '你好🌏'
你好🌏
3 个码点，UTF-8 编码占 10 字节
U+4F60 U+597D U+1F30F

$ python3 -B examples_local/ex07_unicode.py --码点 $'e\u0301'
é
2 个码点，UTF-8 编码占 3 字节
U+0065 U+0301

$ python3 -B examples_local/ex07_unicode.py --形式 NFC --码点 $'e\u0301'
é
1 个码点，UTF-8 编码占 2 字节
U+00E9

$ python3 -B examples_local/ex07_unicode.py --形式 NFKC 'ＡＢＣ，中文'
ABC,中文
6 个码点，UTF-8 编码占 10 字节

$ python3 -B examples_local/ex07_unicode.py --形式 未知 中文
Usage: ex07_unicode.py [OPTIONS] 文本
Try 'ex07_unicode.py --help' for help.

Error: Invalid value for '--形式': '未知' is not one of '原样', 'NFC', 'NFKC'.
```

## 内部实现

读 Click 时，先区分两份数据。`Command.params` 是命令定义时建立的参数列表，描述“接受哪些输入”。`Context.params` 是每次调用新建的字典，保存“这次实际传给函数的值”。下面跟踪[示例 06](examples_local/ex06_options.py) 的一次调用，看前者如何决定后者。

```console
$ python3 -B examples_local/ex06_options.py -vv --no-sort --task 复习 10 --task 编程 25
```

### 装饰器如何建立命令

Python 从下往上应用装饰器。[装饰器模块](src/click/decorators.py#L310)中的 `option()` 和 `argument()` 分别创建 `Option` 和 `Argument`，两者都继承 `Parameter`。`_param_memo()` 把它们暂存在函数的 `__click_params__` 列表中。如果装饰的对象已经是 `Command`，就直接追加到它的 `params`。

最外层的 [`command()`](src/click/decorators.py#L164) 取出临时列表，反转后恢复源码中的声明顺序，再把原函数保存为 `callback`。因此示例中的 `plan` 已经是可调用的 `Command` 对象，三个参数依次为 `tasks`、`sort`、`verbose`。其中 `--task` 是用户输入的选项名，`tasks` 是装饰器显式指定的 Python 参数名。

### 从命令行到原始值

调用 `plan()` 时，`Command.__call__()` 转给 `main()`。未指定参数列表时，输入来自 `sys.argv[1:]`。[`make_context()`](src/click/core.py#L1345) 创建 `Context`，再通过 `parse_args()` 进入 `_parse_args()`。解析分三步。

1. **建表。** [`_build_opt_tables()`](src/click/core.py#L1449) 将声明整理成 [`_OptTables`](src/click/core.py#L972)。`short_opts` 和 `long_opts` 是从选项名到 `Option` 的字典，`-v` 和 `--verbose` 指向同一对象。`secondary_opts` 识别 `--no-sort` 这类反向开关。`opt_prefixes` 集合用于判断一个词是否像选项，`arg_params` 列表保留位置参数的声明顺序。
2. **扫描选项。** [`_scan_tokens()`](src/click/core.py#L1550) 将输入反转成列表，用 `pop()` 从左到右读取。它在三种状态间切换，分别处理普通输入、必需的选项值和可省略的选项值。例如遇到 `--task` 后必须取两个值。处理普通输入时遇到单独的 `--`，就把余下内容全部放入 `rest`，所以示例 03 可以把 `--demo` 当作文本。
3. **分配位置参数。** [`_assign_args()`](src/click/core.py#L1775) 按声明顺序从 `rest` 取值。遇到 `nargs=-1` 时，先为后面定长的位置参数预留足够的值，再把前面的部分打包成元组。剩余输入在允许额外参数时保存在 `ctx.args`，普通命令默认会对多余输入报错。

### 同一批输入在各阶段的值

扫描器用 `defaultdict(list)` 按参数名收集每一次取值。随后 `_parse_args()` 构造 `opts`，为 `multiple=True` 的选项保留完整列表，其他参数取最后一项。下表是本地跟踪上述命令时得到的值。

| 参数名 | 扫描后的 `values` | 合并后的 `opts` | 转换后的 `ctx.params` |
| --- | --- | --- | --- |
| `verbose` | `[1, 2]` | `2` | `2` |
| `sort` | `[False]` | `False` | `False` |
| `tasks` | `[('复习', '10'), ('编程', '25')]` | `[('复习', '10'), ('编程', '25')]` | `(('复习', 10), ('编程', 25))` |

`-vv` 被逐字符拆成两个 `-v`。由于 `count=True`，每次记录的是当前累计次数，取最后一项就得到 `2`。对于 `--task`，[`convert_type()`](src/click/types.py#L1327) 在声明时把类型元组转为 `click.Tuple`，其 `arity` 决定每次读取两个值。运行时 [`Tuple.convert()`](src/click/types.py#L1260) 按位置分别转换名称和分钟数，[`type_cast_value()`](src/click/core.py#L3133) 再把多组转换结果组合为元组。

### 参数处理顺序、来源与校验

- **处理顺序。** 扫描选项和分配位置参数时，Click 把参数对象依次记入 `param_order`。[`iter_params_for_processing()`](src/click/core.py#L173) 对声明列表做稳定排序，先处理 `is_eager=True` 的参数，再按各参数在 `param_order` 中首次出现的位置排序。找不到的参数在同一优先级内排到末尾，保留声明顺序。示例中 `--task` 出现两次，Click 只对这个选项调用一次 [`handle_parse_result()`](src/click/core.py#L3330)，同时处理两组值。
- **值的来源。** [`Parameter._consume_value()`](src/click/core.py#L3084) 依次查找命令行输入、环境变量、`ctx.default_map`、参数自身的默认值。配置了交互提示时，[`Option._consume_value()`](src/click/core.py#L4213) 还会根据取值来源和提示设置决定是否询问。上下文用 `ParameterSource` 记录来源，因而能区分“省略参数”和“显式传入与默认值相同的值”。
- **缺失与校验。** [`UNSET`](src/click/_utils.py) 标记尚未取到的值，使解析器能区分缺失、`None` 和空字符串。[`process_value()`](src/click/core.py#L3207) 转换类型、检查必填项，再运行参数回调。例如，省略没有默认值的普通文本选项时，命令回调收到 `None`。若该选项设置了 `multiple=True`，则收到空元组 `()`。显式传入的 `''` 能满足必填字符串参数，这解释了示例 03 的结果。

### 回调、子命令与资源清理

[`Command.invoke()`](src/click/core.py#L1847) 通过 `ctx.invoke(self.callback, **ctx.params)` 调用原函数。示例 06 中的任务排序和累计时长都在此时计算。

[`Group`](src/click/core.py#L2103) 继承 `Command`，用 `commands` 字典把名称映射到子命令。[示例 02](examples_local/ex02_more.py) 执行 `join --sep / red blue` 时，组默认在遇到第一个非选项 `join` 时停止扫描，把它和后续输入保存在 `ctx.args`。[`Group.invoke()`](src/click/core.py#L2438) 通过 `resolve_command()` 查到 `join`，执行组回调，再创建以组上下文为 `parent` 的子上下文。子命令解析出 `sep='/'` 和 `words=('red', 'blue')`，所以 `--sep` 归 `join` 处理。

上下文有两种栈结构，各有用途。

- [`globals.py`](src/click/globals.py#L20) 通过 `threading.local()` 为每个线程保存活动上下文栈。`get_current_context()` 取栈顶，`@pass_context` 和 `@pass_obj` 分别将该上下文和它的 `obj` 传给回调。
- 每个 [`Context`](src/click/core.py#L564) 用 `ExitStack` 管理资源，按注册的逆序清理。`make_context()` 在 `scope(cleanup=False)` 中解析，避免解析结束就关闭文件。例如示例 05 读取普通文件时，[`File.convert()`](src/click/types.py#L955) 用 `ctx.call_on_close()` 登记关闭操作，回调执行期间仍可读取文件。

### 帮助与错误如何结束执行

默认的 [`--help`](src/click/decorators.py#L597) 是一个设置了 `is_eager=True` 和 `expose_value=False` 的选项。它的回调先取帮助文本，用 `echo()` 输出，再调用 `ctx.exit()`。因此可以在缺少必填参数时查看帮助，业务函数也无需接收 `help` 参数。[`HelpFormatter.write_dl()`](src/click/formatting.py#L238) 通过测量首列宽度、限制列宽和折行来对齐选项名与说明。

示例 06 的两次失败发生在不同阶段。`--task 阅读` 在扫描时凑不齐两个值，抛出 `BadOptionUsage`。`--task 复习 0` 能完成扫描，但在 `IntRange` 校验时抛出 `BadParameter`。两者都继承 [`UsageError`](src/click/exceptions.py#L68)，默认由 [`Command.main()`](src/click/core.py#L1930) 打印用法和错误提示，以 `2` 退出。示例 05 主动抛出的 `ClickException` 默认退出码为 `1`。设置 `standalone_mode=False` 时，这些异常会传给 Python 调用者，因此本地测试可以直接断言异常类型。
