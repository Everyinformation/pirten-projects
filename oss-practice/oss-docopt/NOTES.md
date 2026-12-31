# docopt 0.6.2 学习笔记

## 第 1 步 · 概览与公开 API

### 解决什么问题

手写命令行程序时，帮助文本和参数解析代码容易不同步。docopt 直接把帮助文本当作解析规则，检查命令、位置参数和选项的组合是否合法，并将结果放入字典。数值转换、取值范围检查等仍由调用方负责。

### 公开 API

`docopt.py` 的 `__all__` 只列出一个函数，可用 `from docopt import docopt` 导入。用法字符串由该函数解析。

```python
docopt(doc, argv=None, help=True, version=None, options_first=False)
```

| 参数 | 作用 |
| --- | --- |
| `doc` | 必填的帮助字符串，常用模块文档字符串 `__doc__`。 |
| `argv` | 不含程序名的字符串列表。传入 `None` 时读取调用时的 `sys.argv[1:]`。 |
| `help` | 默认为 `True`，当 `-h` 或 `--help` 被解析为帮助选项时打印帮助并退出。设为 `False` 可自行处理。 |
| `version` | 默认为 `None`。传入真值对象（如非空版本字符串）后，解析到 `--version` 选项时打印该对象并退出。 |
| `options_first` | 默认允许选项与位置参数交错。设为 `True` 后，从首个位置参数起，后续内容都按位置参数处理。 |

### 用法字符串如何解析

`Usage:` 段必须恰好有一个，标题不区分大小写。第一个词是程序名，重复写程序名可列出多种候选用法。实际参数必须完整匹配其中一种。

- `add` 等命令按字面匹配。`<file>` 或 `FILE` 表示位置参数，`-v` 和 `--verbose` 表示选项。
- 默认必填，方括号表示可选，圆括号用于分组，`|` 表示择一。例如 `(add | remove)` 必选其一，`[add | remove]` 也可以都不选。
- 后缀 `...` 表示前一项或分组出现一次或多次。`FILE...` 至少一个，`[FILE...]` 可以为零个。
- 可选的 `Options:` 段声明长短别名、选项是否带值及其默认值。选项定义和说明之间至少留两个空格。小写的 `[options]` 允许该段中未在用法里显式列出的选项。
- `[--]` 允许用双横线结束选项解析，其后的内容按位置参数处理。`[-]` 匹配字面命令 `-`，常约定为标准输入。

### 示例与返回值

```python
from docopt import docopt

doc = """Usage: pack add <file>... [options]

Options:
  -v --verbose      显示详情
  -o --output=FILE  输出文件 [default: out.zip]
"""
args = docopt(doc, argv=["add", "a.txt", "b.txt", "-v"])
# {'add': True, '<file>': ['a.txt', 'b.txt'], '--verbose': True, '--output': 'out.zip'}
```

返回字典以用法中的名称为键，选项优先用长名。命令和无值选项通常返回布尔值，允许重复时返回次数。位置参数和带值选项通常返回字符串，缺省时为 `None` 或声明的默认值，允许重复时返回列表。可重复选项的默认值按空白拆分。

缺少或重复 `Usage:` 等用法编写错误会引发 `DocoptLanguageError`。命令行参数不匹配时会引发 `DocoptExit`，它继承自 `SystemExit`，退出信息包含用法提示。

## 第 2 步 · 最基本用法

[`examples_local/ex01_basic.py`](examples_local/ex01_basic.py) 用 `docopt(__doc__)` 读取脚本开头的用法说明，解析命令行参数并打印结果。以下是从项目根目录运行的实际输出。

```console
$ python3 -B examples_local/ex01_basic.py
{'--verbose': False,
 '<file>': None}
$ python3 -B examples_local/ex01_basic.py -v demo.txt
{'--verbose': True,
 '<file>': 'demo.txt'}
```

省略开关和位置参数时，`--verbose` 为 `False`，`<file>` 为 `None`。传入短选项 `-v` 后，结果仍以长名 `--verbose` 为键。`demo.txt` 只作为字符串解析，脚本不会读取文件。

## 第 3 步 · 显式传入 argv，组合重复参数与默认选项值

[`examples_local/ex02_more.py`](examples_local/ex02_more.py) 用 `docopt(__doc__, argv=argv)` 分别解析两组内置参数。`<word>...` 要求至少一个单词，解析结果是按输入顺序排列的列表。脚本先打印解析结果，再用 `--sep` 的值连接单词。

- `["red", "blue"]` 省略了分隔符，使用 `[default: ,]` 指定的逗号。
- `["-s", "/", "red", "green", "blue"]` 用短选项 `-s` 将分隔符改为 `/`。

在项目根目录运行的实际输出如下。

```console
$ python3 -B examples_local/ex02_more.py
{'--sep': ',',
 '<word>': ['red', 'blue']}
red,blue
{'--sep': '/',
 '<word>': ['red', 'green', 'blue']}
red/green/blue
```

## 第 4 步 · 空输入、特殊字符与缺失的选项值

[`examples_local/ex03_edge.py`](examples_local/ex03_edge.py) 依次传入四组 `argv`，捕获 `DocoptExit` 并打印错误信息，让其余示例继续运行。

- `[]` 没有提供必需的 `<word>`，而 `[""]` 提供了一个空字符串，满足“至少一个参数”的要求。
- `--` 结束选项解析，因此 `-v` 被当作普通单词。直接传入列表时，`"中文 & *"` 中的空格和符号原样保留在同一个参数中。
- `--sep` 可以省略，但写出该选项就必须提供值。即使已经给出单词 `red`，末尾单独的 `--sep` 仍会报错。

在项目根目录运行的实际输出如下。

```console
$ python3 -B examples_local/ex03_edge.py
argv = []
DocoptExit: Usage: ex03_edge.py [--sep=TEXT] [--] <word>...
argv = ['']
{'--': False,
 '--sep': None,
 '<word>': ['']}
argv = ['--', '-v', '中文 & *']
{'--': True,
 '--sep': None,
 '<word>': ['-v', '中文 & *']}
argv = ['red', '--sep']
DocoptExit: --sep requires argument
Usage: ex03_edge.py [--sep=TEXT] [--] <word>...
```

## 第 5 步 · 用命令行工具统计文本

[`examples_local/ex04_real.py`](examples_local/ex04_real.py) 可以统计一段文本，也可以通过管道接收构建日志。省略文本时使用内置的两行示例 `Build passed\nTests passed`。这里的用法写的是 `[<text>]`，传入 `-` 时，docopt 返回 `args["<text>"] == "-"`，随后脚本调用 `sys.stdin.read()` 读取标准输入。

`docopt(__doc__)` 负责解析参数。脚本根据选项决定显示哪些统计项，默认全部显示。行数按 `splitlines()` 计算，词数按空白分隔，字符数包含空格和换行。

在项目根目录运行的实际输出如下。第二次用 `-lw` 同时选择行数和词数，第三次用 `--chars` 统计一条中文消息的长度。

```console
$ python3 -B examples_local/ex04_real.py
行数 2
词数 4
字符数 25
$ printf 'Build passed\nTests passed\nDeploy ready\n' | python3 -B examples_local/ex04_real.py -lw -
行数 3
词数 6
$ python3 -B examples_local/ex04_real.py --chars '发布成功！'
字符数 5
```

## 第 9 步 · 组合标准库统计词频并输出 JSON

[`examples_local/ex05_compose.py`](examples_local/ex05_compose.py) 用 `docopt` 解析单词列表和选项。每个位置参数算一个词，省略时使用内置示例。脚本将 `--top` 的值从字符串转换为正整数，默认取前三名。

`collections.Counter` 统计词频，`most_common(n)` 选出出现次数最多的前 n 个词。同频时按首次出现的顺序排列。`json.dumps(..., ensure_ascii=False)` 将结果输出为 JSON，并保留可读的中文。

在项目根目录运行的实际输出如下。第二次用 `-i` 忽略大小写，用 `-n 2` 只显示前两名。`Python` 和 `python` 合并后共出现 3 次。第三次直接传入四个词，只显示第一名。

```console
$ python3 -B examples_local/ex05_compose.py
{"Python": 2, "测试": 2, "python": 1}
$ python3 -B examples_local/ex05_compose.py -i -n 2
{"python": 3, "测试": 2}
$ python3 -B examples_local/ex05_compose.py --top=1 红 蓝 红 绿
{"红": 2}
```

## 第 10 步 · 控制选项解析顺序和自动帮助

[`examples_local/ex06_options.py`](examples_local/ex06_options.py) 用内置的 `argv` 模拟主程序向子命令转发参数，只打印解析结果，不执行子命令。

- 对于 `build --verbose demo.txt`，默认的 `options_first=False` 让主程序识别 `--verbose`。设为 `True` 后，遇到第一个位置参数 `build` 就停止解析选项，后面的 `--verbose` 和 `demo.txt` 一起留给子命令。
- 对于 `-h`，`help=False` 关闭自动打印帮助和退出的行为。脚本读取 `args["--help"]`，打印自定义提示后继续运行。
- 对于 `-v build --help`，启用 `options_first=True` 后，主程序识别前面的 `-v`，后面的 `--help` 留给 `build`。此时即使保留默认的 `help=True`，也不会触发主程序的帮助。

在项目根目录运行的实际输出如下。

```console
$ python3 -B examples_local/ex06_options.py
options_first=False
主程序 --verbose = True
转发给 build ['demo.txt']
options_first=True
主程序 --verbose = False
转发给 build ['--verbose', 'demo.txt']
自定义帮助：请在子命令前指定主程序选项。
主程序 --verbose = True
转发给 build ['--help']
```

## 第 12 步 · 内部实现

从 [`docopt()` 的函数体](docopt.py#L553-L581) 可以看到两条解析路径。帮助文本 `doc` 决定哪些组合合法，解析后得到一棵**模式树**。实际参数 `argv` 则变成一个待匹配的列表。最后，树上的节点依次从列表中取出匹配项，收集它们的值。

### 从帮助文本构建模式树

1. [`parse_section()` 和 `formal_usage()`](docopt.py#L464-L473) 提取用法段，去掉开头的程序名，把再次出现的程序名转换成分支分隔符 `|`。缺少或重复 `Usage:` 段会引发 `DocoptLanguageError`。
2. [`parse_defaults()`](docopt.py#L452-L461) 从 `Options:` 段读取选项定义。`Option.parse()` 记录长短别名、是否带值（`argcount` 为 0 或 1）和默认值。当前版本按真实换行查找选项行，写在 `Options:` 标题同一行的首个定义会被跳过。
3. [`Tokens.from_pattern()`](docopt.py#L282-L298) 把括号、竖线和省略号等切成独立的词元。`current()` 查看队首，`move()` 取出队首。随后 [`parse_pattern()`](docopt.py#L369-L425) 用递归下降法构树。用 `parse_expr()` 处理择一分支，`parse_seq()` 处理连续元素和后缀 `...`，`parse_atom()` 识别单个元素，遇到括号则递归解析内部表达式。

树中有两类节点。`LeafPattern` 表示单个命令、位置参数或选项，提供 `name` 和 `value`。`BranchPattern` 用 `children` 保存子节点，决定如何组合它们。`flat()` 默认收集所有叶节点，也能按类型查找节点，例如 `flat(Option)`。

### 从 argv 得到待匹配列表

[`parse_argv()`](docopt.py#L428-L449) 先把普通词都记为 `Argument(None, 值)`，等匹配时再区分命令和位置参数。`parse_long()` 优先精确匹配长选项，找不到时允许唯一前缀。`parse_shorts()` 逐个拆开短选项，遇到带值选项时将剩余字符或下一个词作为值。

遇到 `--` 时，解析器把它和后面的词都保留为 `Argument`，所以用法里可以用 `[--]` 匹配分隔符。第 10 步的 `-v build --help` 使用了 `options_first=True`。解析器先识别 `-v`，从首个位置参数 `build` 开始把剩余的词都当作位置参数，因此 `--help` 进入 `<arg>` 列表。

主函数随后把 `[options]` 对应的 `OptionsShortcut` 填充为选项说明中已有、用法中尚未显式列出的选项。`extras()` 在匹配前处理自动帮助和版本输出，触发时直接退出。

### 重复项怎样计数或累积

[`pattern.fix()`](docopt.py#L32-L96) 先让相等的叶节点共享同一个对象，再用 `transform()` 展开择一分支。为了判断哪些元素能在同一分支中多次出现，它把 `OneOrMore` 的子项临时复制两份。实际匹配仍使用原树，重复次数没有两次的限制。

可重复的命令和开关以整数 `0` 起计，位置参数和带值选项以列表收集，已有的选项默认值按空白拆成列表。[`LeafPattern.match()`](docopt.py#L112-L130) 找到同名的已收集项时，根据类型增加次数或追加值。

### 匹配规则与返回值

`match()` 返回三元组 `(matched, left, collected)`，分别表示是否成功、尚未匹配的输入和已收集的结果。[`Argument` 和 `Command`](docopt.py#L150-L177) 都检查剩余的第一个位置参数，命令还要求字面值相同。`Option` 在剩余列表中按名称查找，优先用长名。

| [分支节点](docopt.py#L219-L279) | 匹配算法 |
| --- | --- |
| `Required` | 顺序匹配全部子节点。任一失败就返回传入的列表和失败标记。 |
| `Optional` | 逐个尝试子节点，保留成功的匹配，允许其他子节点缺席。 |
| `Either` | 从同一组输入尝试各分支，选剩余输入最少的成功分支。并列时选第一个。 |
| `OneOrMore` | 反复尝试同一个子节点，至少成功一次。匹配失败或剩余列表不再变化时停止，避免空转。 |

以第 1 步的 `pack add a.txt b.txt -v` 为例，下表简写了各节点匹配后的状态。

| 匹配节点 | `left` 中剩余的输入 | 本次收集的结果 |
| --- | --- | --- |
| `Command('add')` | `a.txt b.txt -v` | `add = True` |
| `OneOrMore(Argument('<file>'))` | `-v` | `<file> = ['a.txt', 'b.txt']` |
| `Optional(OptionsShortcut(...))` | 空 | `--verbose = True` |

只有 `matched` 为真且 `left` 为空，解析才成功，否则抛出附带用法提示的 `DocoptExit`。成功时，`Dict` 先从 `pattern.flat()` 取得所有键和默认值，再用 `collected` 中的同名结果覆盖。因此即使没有输入 `-o`，返回值里仍有 `'--output': 'out.zip'`。

## 第 13 步 · Unicode 与中文命令行

[`examples_local/ex07_unicode.py`](examples_local/ex07_unicode.py) 用中文定义命令 `收藏`、位置参数 `<标题>` 和可重复的长选项 `--标签`。脚本只打印解析结果。省略命令行参数时，脚本会传入一组包含中文、重音字母和表情符号的示例数据。

在项目根目录运行的实际输出如下。

```console
$ python3 -B examples_local/ex07_unicode.py
{'--help': False,
 '--标签': ['随笔', '中文 阅读'],
 '<标题>': '月光下的 Café ☕',
 '收藏': True}
$ python3 -B examples_local/ex07_unicode.py 收藏 "星际旅行 🚀" --标签=科幻 --标签="太空 探索"
{'--help': False,
 '--标签': ['科幻', '太空 探索'],
 '<标题>': '星际旅行 🚀',
 '收藏': True}
$ python3 -B examples_local/ex07_unicode.py 收藏 "春日・京都"
{'--help': False,
 '--标签': [],
 '<标题>': '春日・京都',
 '收藏': True}
```

第一组混用了 `--标签` 和短选项 `-t`，两次取值按输入顺序归入同一个列表。第二组用引号让 shell 把含空格的标题和标签值各自保留为一个整体。第三组省略标签，得到空列表。

## 第 15 步 · 常见坑

| 现象 | 原因与处理方法 |
| --- | --- |
| 给脚本追加参数，输出却不变 | `ex02`、`ex03`、`ex06` 显式传入内置的 `argv`。要从终端试不同的输入，可使用 `ex01`、`ex04`、`ex05` 或 `ex07`。 |
| 测试时意外读到外部参数 | `argv=None` 会读取 `sys.argv[1:]`。要模拟无参数，传 `[]`。要传一个空字符串，用 `[""]`。手写列表时省略程序名。 |
| 短选项不生效，或开关被当作需要值的选项 | 像 `ex01` 一样，把选项定义写在 `Options:` 下方的缩进行里。别名之间用一个空格，说明文字前至少留两个空格。 |
| 读取 `args["-t"]` 报 `KeyError` | `ex07` 为 `-t` 声明了长名，应取 `args["--标签"]`。该选项可重复，即使只给一个标签也返回列表。 |
| `--sep` 和 `--sep=` 的结果不同 | 按 `ex03` 的用法，末尾单独的 `--sep` 缺值，会引发 `DocoptExit`。`--sep=` 显式给出空字符串，仍须另外提供至少一个单词。 |
| 以连字符开头的文本被识别为选项 | 在用法中声明 `[--]`，调用时把文本放在 `--` 后。例如给 `ex04` 传入 `-- -v`，就会统计文本 `-v`。 |
| `--top=0` 能被解析，脚本却退出 | docopt 将选项值保留为字符串 `"0"`。`ex05` 用 `int()` 转换后检查范围，要求结果大于零。 |
| `except Exception` 没有捕获参数错误 | `DocoptExit` 继承自 `SystemExit`。要像 `ex03` 一样在出错后继续执行，直接捕获 `DocoptExit`。要自行响应帮助请求，可参考 `ex06` 的 `help=False`。 |

## 第 16 步 · 本地测试与示例运行汇总

在项目根目录使用 Python 3.12.3 离线运行，确认导入的是当前目录的 `docopt.py`（0.6.2）。

| 检查范围 | 运行方式 | 结果 |
| --- | --- | --- |
| [本地单元测试](test_local.py) | `python3 -B -E -S -m unittest -v test_local` | 43/43 通过，失败、错误和跳过均为 0 |
| [本地示例](examples_local/) | 逐条重跑上文的 14 条命令，覆盖 7 个脚本各自的无参数运行及 7 次带参运行 | 7/7 个脚本正常退出，14/14 组标准输出与记录一致，标准错误均为空 |

`ex03_edge.py` 按预期捕获并打印了两次 `DocoptExit`，分别演示缺少必需单词和缺少选项值。本次本地测试与示例均无失败，无需修复。

## 第 17 步 · 总结与适用场景

### 学习总结

docopt 让帮助文本和解析规则共用一份定义。先在 `Usage:` 里写出合法的命令组合，再用 `Options:` 补充别名、取值和默认值。调用 `docopt(__doc__)` 后，程序从返回字典读取结果。修改用法时，值得同时检查字典的键和值类型。例如给 `<file>` 加上 `...` 后，即使只传一个文件名，调用方拿到的也是列表。

### 适用场景

| 场景 | 设计要点 | 参考示例 |
| --- | --- | --- |
| 文本处理或管道工具 | 用可选开关选择统计项，由脚本决定何时读取标准输入。 | [文本统计](examples_local/ex04_real.py) |
| 有默认值和数量限制的命令 | 在帮助文本中声明默认值，解析后再转换类型、检查范围。 | [词频统计](examples_local/ex05_compose.py) |
| 主程序向子命令转发参数 | 用 `options_first=True` 保留子命令自己的选项，按需用 `help=False` 接管帮助。 | [参数转发](examples_local/ex06_options.py) |
| 带中文命令和重复标签的小工具 | 用尖括号标明中文位置参数，用 `...` 收集多个标签。 | [中文收藏命令](examples_local/ex07_unicode.py) |

**如何判断是否适合使用 docopt？** 如果几行用法就能清楚表达必填项、可选项和互斥关系，docopt 很适合这类接口。若有多层子命令和独立帮助页，可逐层解析。文件是否存在、数值是否越界、输入内容是否有效等检查仍由应用负责。
