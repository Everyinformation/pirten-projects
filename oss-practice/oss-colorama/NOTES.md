# Colorama 学习笔记

## 解决什么问题

许多终端用 ANSI 转义序列控制文字颜色、亮度和光标位置。旧版 Windows 控制台可能直接显示这些控制字符。Colorama 让同一段 Python 代码也能在 Windows 上输出彩色文字。它优先启用控制台原生的 ANSI 支持，必要时拦截输出，把支持的序列转换为 Win32 控制台调用。

如果只需要 Windows 兼容性，[README](README.rst) 推荐使用 `just_fix_windows_console()`（0.4.6 起提供）。它也适用于程序自己或其他库生成的 ANSI 序列。

```python
from colorama import Fore, Style, just_fix_windows_console

just_fix_windows_console()
print(Fore.GREEN + Style.BRIGHT + "完成" + Style.RESET_ALL + "，已恢复默认样式")
```

## 公开 API 清单

以下按 [colorama/__init__.py](colorama/__init__.py) 的显式导出整理。版本号可通过 `colorama.__version__` 查看。

### 颜色、亮度与光标

[ansi.py](colorama/ansi.py) 中，`Fore`、`Back` 和 `Style` 实例上的常量都是字符串，可以直接与文本拼接。光标方法也返回字符串，输出后才生效。

| 对象 | 用法 |
| --- | --- |
| `Fore` | 设置文字前景色，如 `Fore.RED`。`Fore.RESET` 只恢复默认前景色。 |
| `Back` | 设置背景色，如 `Back.BLUE`。`Back.RESET` 只恢复默认背景色。 |
| `Style` | `BRIGHT`、`DIM`、`NORMAL` 调节亮度。`RESET_ALL` 同时恢复前景色、背景色和亮度。旧式 Win32 转换下，`DIM` 与 `NORMAL` 效果相同。 |
| `Cursor` | `UP(n=1)`、`DOWN(n=1)`、`FORWARD(n=1)`、`BACK(n=1)` 分别向上、下、右、左移动。`POS(x=1, y=1)` 定位到第 x 列、第 y 行，坐标从 1 开始。 |

`Fore` 和 `Back` 共享八种基本色名：`BLACK`、`RED`、`GREEN`、`YELLOW`、`BLUE`、`MAGENTA`、`CYAN`、`WHITE`。每种颜色都有对应的亮色扩展，命名为 `LIGHT<色名>_EX`，如 `Fore.LIGHTRED_EX`。

### 初始化与输出流

| 接口 | 作用 |
| --- | --- |
| `just_fix_windows_console()` | 分别处理连接到 Windows 控制台的标准输出和标准错误。可重复调用，对其他平台和重定向到文件的流无影响。 |
| `init(autoreset=False, convert=None, strip=None, wrap=True)` | 按需包装 `sys.stdout` 和 `sys.stderr`，并注册退出时的样式重置。重复调用可能造成多层包装。 |
| `deinit()` | 恢复最近一次调用 `init()` 前的标准输出和标准错误流。 |
| `reinit()` | 重新使用上次 `init()` 保存的输出流，无需再次包装。 |
| `colorama_text(*args, **kwargs)` | 上下文管理器。进入 `with` 块时调用 `init()`，退出时调用 `deinit()`，发生异常也会恢复输出流。 |
| `AnsiToWin32(wrapped, convert=None, strip=None, autoreset=False)` | 单独处理指定的输出流。可将 `AnsiToWin32(sys.stderr).stream` 传给 `print` 的 `file` 参数。 |

需要控制输出行为时，可使用 [init()](colorama/initialise.py) 的四个参数。默认判断逻辑见 [ansitowin32.py](colorama/ansitowin32.py)。

- `autoreset=True` 在每次 `write()` 后重置样式。
- `convert=None` 自动判断是否将 ANSI 序列转换为 Win32 调用。默认仅在输出连接到终端、Win32 可用且缺少原生 ANSI 支持时转换。
- `strip=None` 自动判断是否移除识别出的 ANSI 序列。默认在需要 Win32 转换或输出未连接到终端时移除，因此重定向到文件时也会生效，包括非 Windows 平台。
- `wrap=False` 禁用标准流包装。若同时将其他任一参数设为 `True`，会抛出 `ValueError`。

## 示例 01：彩色输出与样式重置

以下七个示例均从项目根目录运行，已确认导入本地 `colorama/__init__.py`。笔记中的标准输出通过管道捕获，终端着色效果另用伪终端核对。

[ex01_basic.py](examples_local/ex01_basic.py) 调用 `just_fix_windows_console()`，分别演示绿色前景和蓝底亮白字。这个初始化函数保留重定向输出中的颜色码。

```bash
python3 -I -B -S examples_local/ex01_basic.py
```

去掉 ANSI 序列后的可见文字：

```text
绿色文字
蓝底亮白字
已恢复默认样式
```

捕获的标准输出用 Python 的 `repr()` 表示如下，其中 `\x1b` 是转义字符，`\n` 是换行符。

```text
'\x1b[32m绿色文字\x1b[0m\n\x1b[44m\x1b[37m\x1b[1m蓝底亮白字\x1b[0m\n已恢复默认样式\n'
```

前两行末尾的 `\x1b[0m` 来自 `Style.RESET_ALL`，因此第三行使用默认样式。

## 示例 02：用 `init()` 自动重置样式

[ex02_more.py](examples_local/ex02_more.py) 用两次 `write()` 输出同一行，让黄色只作用于 `[提示]` 标签。

```bash
python3 -I -B -S examples_local/ex02_more.py
```

去掉 ANSI 序列后的可见文字：

```text
[提示] 请保存进度。
```

本次通过管道捕获的标准输出（`repr()`）：

```text
'\x1b[33m[提示]\x1b[0m 请保存进度。\n\x1b[0m'
```

`init(autoreset=True, strip=False)` 让每次 `write()` 结束后都自动重置样式，并在输出到管道时保留 ANSI 序列。第一次重置出现在标签后、正文前，第二次出现在换行符后。示例在 `finally` 中调用 `deinit()`，已验证标准输出和标准错误流均恢复原状。

## 示例 03：空输入与不完整的 ANSI 序列

[ex03_edge.py](examples_local/ex03_edge.py) 用 `AnsiToWin32(buffer, strip=True, convert=False).stream` 将文本写入 `StringIO`，移除识别出的 ANSI 序列并关闭 Win32 转换。用 `repr()` 显示结果，可以看清空字符串、制表符、换行符和残留的转义字符。

```bash
python3 -I -B -S examples_local/ex03_edge.py
```

实际输出：

```text
空字符串 ''
仅样式码 ''
带颜色的文本 '你好，世界！\t✓\n'
缺少结束字母 '\x1b[31'
分两次写入 '\x1b[31m你好，世界！\t✓\n'
```

空字符串和只有样式码的输入都得到空字符串。完整的颜色码会被移除，中文、符号、制表符和换行符都保留。

第三行和第五行的输入拼接后完全相同，区别在于写入次数。Colorama 逐次处理 `write()`，不会暂存缺少末尾 `m` 的 `\x1b[31`。即使下一次写入以 `m` 开头，颜色码也会留在结果中。需要去掉颜色码时，应把每个完整序列放在同一次写入中。

## 示例 04：构建产物体积检查

[ex04_real.py](examples_local/ex04_real.py) 用四条内置模拟数据生成构建报告。每条记录显示状态、文件名和“实际大小/上限”。大小低于上限的 90% 时标为绿色“正常”，达到 90% 且未超限时标为黄色“预警”，超过上限时标为红色“超限”。

```bash
python3 -I -B -S examples_local/ex04_real.py
```

通过管道捕获的实际输出：

```text
构建产物体积检查（模拟数据）
[正常] app.js  156/200 KiB
[预警] theme.css  46/50 KiB
[超限] banner.png  328/300 KiB
[正常] logo.svg  8/20 KiB
汇总：正常 2 项，预警 1 项，超限 1 项
```

报告用 `with colorama_text():` 临时管理输出流。已在伪终端验证三种标签颜色，标签后的 `Style.RESET_ALL` 让文件名和大小保持默认样式。输出到管道时，Colorama 自动移除 ANSI 序列，日志中仍能看到文字标签。按这份报告，`banner.png` 至少需要缩小 28 KiB 才能满足上限。

## 示例 05：用 json、logging 和 Colorama 检查库存

[ex05_compose.py](examples_local/ex05_compose.py) 用标准库 `json` 逐行解析五条模拟库存记录，再用 `logging` 按级别记录检查结果。第 3 行缺少 JSON 值，第 4 行的库存是负数。两行分别报错后，程序继续处理第 5 行。

```bash
python3 -I -B -S examples_local/ex05_compose.py
```

通过管道捕获的实际输出：

```text
[INFO] 第 1 行库存 12 件
[WARNING] 第 2 行库存不足，需补货
[ERROR] 第 3 行 JSON 格式错误
[ERROR] 第 4 行库存必须是非负整数
[INFO] 第 5 行库存 5 件
```

自定义的 `LevelFormatter` 只给级别标签着色，随后用 `Style.RESET_ALL` 恢复正文样式。已在伪终端验证 `INFO` 为绿色、`WARNING` 为黄色、`ERROR` 为红色。把 `AnsiToWin32(sys.stdout).stream` 传给 `logging.StreamHandler`，就能在输出到管道时自动去掉颜色码，同时保持全局 `sys.stdout` 不变。

## 示例 06：关闭全局包装，按输出流设置选项

[ex06_options.py](examples_local/ex06_options.py) 用 `init(wrap=False)` 保留原来的标准输出和标准错误流，再用 `AnsiToWin32` 分别包装两个 `StringIO`，将同一条带青色前景的消息写入两者。

```bash
python3 -I -B -S examples_local/ex06_options.py
```

实际输出（最后两行用 f 字符串的 `!r` 显示内存流内容，效果等同于 `repr()`）：

```text
stdout 保持原样 True
stderr 保持原样 True
strip=False -> '\x1b[36m同步完成\x1b[0m'
strip=True -> '同步完成'
```

两个流都设置了 `convert=False` 和 `autoreset=True`，关闭 Win32 转换并在每次写入后自动重置。只有 `strip` 的取值不同。

- `strip=False` 保留青色码 `\x1b[36m`，并在末尾自动追加重置码 `\x1b[0m`。
- `strip=True` 移除青色码，也不会写入重置码，适合保存纯文本日志。

## 示例 07：中文、组合字符与表情符号

运行 [ex07_unicode.py](examples_local/ex07_unicode.py) 时，命令行参数 `-X utf8` 启用 Python 的 UTF-8 模式。每段文本着色后分两路处理。

- **比较原文**时，`strip_ansi()` 通过 `AnsiToWin32(buffer, strip=True, convert=False).stream` 把去色后的文本写入内存流。程序用返回的 `plain` 计算码位数并与原文比较。
- **打印结果**时，程序把带颜色的 `colored` 和比较结果写入 `AnsiToWin32(sys.stdout).stream`。本次伪终端捕获的四个样本依次带有青、绿、黄、品红色的前景色码。通过管道捕获时，代理流自动移除颜色码。

```bash
python3 -I -B -S -X utf8 examples_local/ex07_unicode.py
```

通过管道捕获的实际输出：

```text
你好，Colorama！  码位数=12  与原文相同=True
Café  码位数=4  与原文相同=True
Café  码位数=5  与原文相同=True
👩‍💻  码位数=3  与原文相同=True
```

第二行和第三行看起来都是 `Café`。第二行的 `é` 是一个码位（U+00E9），第三行的 `e` 和组合重音符占两个码位（U+0065、U+0301）。第四行的表情由两个符号和中间的零宽连接符（U+200D）组成。四组结果都保留了原始码位序列。`len()` 统计的是码位数，终端显示宽度还取决于字体和渲染方式。

## 常见坑

| 现象 | 原因和处理方法 | 相关示例 |
| --- | --- | --- |
| 多次初始化后，调用 `deinit()` 仍有包装 | `init()` 只保存最近一组流引用。需要自动重置等选项时，在入口初始化一次。只需 Windows 兼容性时，可重复调用 `just_fix_windows_console()`。 | 01、02 |
| 开启自动重置后，标签没变色 | 重置发生在每次 `write()` 之后。把颜色码和标签拼成一个字符串再写入，避免单独写入颜色码后立即重置。 | 02 |
| 重定向后日志带有颜色码，或颜色码消失 | 示例 01 保留原始序列，示例 02 显式设置了 `strip=False`。需要纯文本日志时，可像示例 05 一样把 `AnsiToWin32(sys.stdout).stream` 交给日志处理器。 | 01、02、05 |
| 设置了 `strip=True` 仍有残留 | 拆到两次写入中的转义序列无法被完整识别。先拼好序列再写入。示例 03 和 06 中看到的字面量 `\x1b` 是转义字符的可读表示。 | 03、06 |
| `init(wrap=False, autoreset=True)` 抛出 `ValueError` | 关闭全局包装时，不能同时在 `init()` 中启用 `autoreset`、`strip` 或 `convert`。可以为指定流单独配置 `AnsiToWin32`。 | 06 |
| 按原文的 `len()` 补空格后，列仍然错位 | 去掉颜色码后，中文、组合字符和表情的码位数仍可能与终端列宽不同。对齐时应按显示宽度计算。 | 07 |

**退出时多出重置码。** `deinit()` 会恢复标准流，但不会注销 `init()` 注册的退出回调。本次运行示例 02、04、06 时，退出回调都向伪终端写入了一个 `\x1b[0m`，向管道输出时则没有追加。示例 02 的最后一次写入也会自动重置，所以伪终端捕获的换行符后有两个连续的重置码。

## 内部实现

以 `Fore.RED + "错误" + Style.RESET_ALL` 为例，Python 拼接出的字符串是 `'\x1b[31m错误\x1b[0m'`。同一段文字经 `init()` 的默认配置输出时，处理方式取决于目标流。

| 输出目标 | `strip` | `convert` | 实际处理 |
| --- | --- | --- | --- |
| 原生支持 ANSI 的终端 | `False` | `False` | 原样写入，由终端解释颜色码 |
| 需要 Win32 转换的旧式控制台 | `True` | `True` | 调用控制台接口设置红色，写入“错误”，再恢复默认属性 |
| 重定向到文件或管道 | `True` | `False` | 只写入“错误”两个字 |

### 颜色码如何同时表示为整数和字符串

[ansi.py](colorama/ansi.py) 把数字保存在类属性中，例如 `AnsiFore.RED = 31`。导入模块时，`Fore = AnsiFore()` 触发 `AnsiCodes.__init__()`。它遍历公开属性，用 `code_to_chars()` 将数字拼成 `CSI + str(code) + 'm'`，其中 `CSI` 是前缀 `'\x1b['`。拼好的字符串写入实例的同名属性，因此 `Fore.RED` 可以和文本拼接，`AnsiFore.RED` 仍是整数，可直接用作转换字典的键。

### 如何决定包装哪条流

[initialise.py](colorama/initialise.py) 的 `init()` 分别处理 `sys.stdout` 和 `sys.stderr`。默认启用包装时，`wrap_stream()` 为每条非空流构造一个 [AnsiToWin32](colorama/ansitowin32.py) 对象。它检查流是否打开且连接到终端（`have_tty`），并在 Windows 上尝试启用原生 ANSI 支持。只有 Win32 接口可用且原生支持未启用时，才需要转换（`need_conversion`）。

```python
# 对应参数为 None 时，分别按以下条件计算默认值
strip = need_conversion or not have_tty
convert = need_conversion and have_tty
```

`should_wrap()` 在 `strip`、`convert`、`autoreset` 至少一项为真时才让 `init()` 换上代理流。相比之下，`just_fix_windows_console()` 只在 `convert` 为真时替换流，所以重定向时会保留原始输出。

模块用 `orig_stdout`、`orig_stderr` 保存原始流，用 `wrapped_stdout`、`wrapped_stderr` 保存处理后的流。`deinit()` 和 `reinit()` 分别恢复这两组引用。每次 `init()` 都会覆盖上一次的记录，因此重复初始化可能把已有代理当成原始流。

### 一次写入如何拆分正文和控制序列

[ansitowin32.py](colorama/ansitowin32.py) 中的 `StreamWrapper` 持有原始流和转换器的引用。它通过 `__getattr__` 把大部分属性访问转给原始流，把 `write()` 交给转换器。若 `strip` 和 `convert` 都为假，转换器直接写入并刷新。否则，`write_and_convert()` 按以下顺序处理。

1. `convert_osc()` 先用 `ANSI_OSC_RE` 识别以 `\x1b]` 开头、以响铃符 `BEL` 结束的序列，处理设置窗口标题的命令。
2. `ANSI_CSI_RE.finditer()` 依次查找以 `\x1b[` 开头、以字母结尾的控制序列，中间可以有数字和分号。每次匹配时，`write_plain_text()` 先写出从局部变量 `cursor` 到匹配起点之间的正文。
3. 若开启 `convert`，`extract_params()` 将本次匹配的参数解析成整数元组，交给 `call_win32()`。例如 `\x1b[1;31m` 得到 `(1, 31)`，依次设置高亮和红色。省略参数时，样式命令 `m` 默认重置，移动命令 `A` 至 `D` 默认移动一格。
4. 无论是否执行转换，`cursor` 都移到匹配末尾，使控制序列从输出文本中消失。遍历结束后，程序写出从 `cursor` 到字符串结尾的正文。

扫描位置只在本次 `write()` 内有效，所以示例 03 中分两次写入的颜色码会原样保留。启用 `autoreset` 后，转换器在每次写入结束时调用 `reset_all()`。转换模式下它执行 Win32 重置，保留 ANSI 时追加重置码，纯文本模式下不追加字符，这解释了示例 06 的两种结果。

### Win32 如何保存并更新颜色和光标

启用转换且存在 `WinTerm` 实例时，`get_win32_calls()` 建立字典 `win32_calls`。键是样式命令 `m` 的整数参数，值是由绑定方法和调用参数组成的元组。例如 `31` 对应 `(winterm.fore, WinColor.RED)`，`0` 对应 `(winterm.reset_all,)`。转换器按参数顺序查表，跳过未知编号。

[winterm.py](colorama/winterm.py) 的 `WinTerm` 保存控制台初始属性 `_default`，并分别跟踪前景色 `_fore`、背景色 `_back`、亮度样式 `_style` 和扩展亮色标志 `_light`。背景色占第 4 至 6 位（从第 0 位算起）。`get_attrs()` 用 `_fore + _back * 16 + (_style | _light)` 合成属性值。分开记录两种亮度来源，可以在切换普通前景色时保留 `Style.BRIGHT` 的效果。

[win32.py](colorama/win32.py) 用 `ctypes` 调用 Windows 控制台接口。`CONSOLE_SCREEN_BUFFER_INFO` 结构保存缓冲区尺寸、光标位置、当前属性和可见窗口范围。例如 `Cursor.POS(x=7, y=3)` 生成 `\x1b[3;7H`，解析得到从 1 开始的“行、列”坐标 `(3, 7)`。`SetConsoleCursorPosition()` 交换顺序并各减 1，得到从 0 开始的 `(x, y) = (6, 2)`，再加上可见窗口左上角的偏移量。

## 第 16 步：测试与示例运行汇总

在 Linux 伪终端中使用 Python 3.12.3 从项目根目录离线运行，已确认测试和示例均导入本地 `colorama/__init__.py`（0.4.7dev1）。

| 测试范围 | 总数 | 通过 | 跳过 | 失败或错误 |
| --- | ---: | ---: | ---: | ---: |
| 本地测试 `test_local.py` | 37 | 37 | 0 | 0 |
| 库自带测试 `colorama/tests/` | 52 | 48 | 4 | 0 |
| 合计 | 89 | 85 | 4 | 0 |

按 `unittest` 的测试方法计数。全量测试已包含本地测试。跳过的 4 项均来自 `WinTermTest`，分别为 `testBack`、`testFore`、`testGetAttrs` 和 `testStyle`，需要 Windows 控制台环境。

```bash
python3 -I -B -S test_local.py
python3 -B -E -S -m unittest discover -s . -p '*test*.py' -v
```

`examples_local/` 下的 7 个示例均按各节命令运行成功，退出码均为 0。管道输出与笔记记录一致，伪终端中的文字和颜色码也符合预期。示例 04 的“超限”和示例 05 的 `[ERROR]` 来自内置模拟数据。本次没有需要修复的失败项。

## 总结与适用场景

Colorama 适合给跨平台命令行工具添加颜色、亮度和简单的光标控制。`Fore`、`Back`、`Style` 和 `Cursor` 负责生成 ANSI 序列。输出时，Colorama 可以让终端直接解释序列、将支持的指令转换为 Win32 调用，或移除识别出的序列。

**选择 API 时，先看输出要送到哪里。** 例如，同一份构建报告在终端里可以用红色突出超限项，写进日志后仍要靠“超限”标签表达含义。保留文字标签还能让无法区分颜色的读者看懂结果。

| 使用场景 | 建议做法 | 示例 |
| --- | --- | --- |
| 已有彩色输出，只需兼容 Windows 控制台 | 在程序入口调用 `just_fix_windows_console()`。重定向时它会保留原始颜色码。 | [01 基本用法](examples_local/ex01_basic.py) |
| 连续输出多条提示，希望每次写入后自动恢复样式 | 调用一次 `init(autoreset=True)`，把颜色码和对应文字放在同一次写入中。示例还用 `strip=False` 保留管道中的颜色码。 | [02 自动重置](examples_local/ex02_more.py) |
| 临时打印构建报告，终端用彩色，管道用纯文本 | 用 `with colorama_text():` 限定包装标准流的时间。只给状态标签着色，标签后加 `Style.RESET_ALL`。 | [04 构建报告](examples_local/ex04_real.py) |
| 只处理日志或某个指定的输出流 | 把 `AnsiToWin32(stream).stream` 交给日志处理器。多个目标需要不同格式时，分别设置各自的 `strip` 和 `convert`。 | [05 分级日志](examples_local/ex05_compose.py)、[06 独立配置](examples_local/ex06_options.py) |

**使用边界。** 若下游程序要解析 JSON 或 CSV，直接输出无样式的数据，把彩色提示写到 `sys.stderr`。如[示例 03](examples_local/ex03_edge.py) 所示，跨多次写入的转义序列可能残留。排版中文和表情符号时，还需单独考虑终端列宽。[示例 07](examples_local/ex07_unicode.py) 中两个看起来相同的词就有不同的码位数。
