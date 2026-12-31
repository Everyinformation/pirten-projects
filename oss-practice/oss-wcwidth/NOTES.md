# wcwidth 学习笔记

## 解决什么问题

在终端里排表格、折行或移动光标时，需要知道一段文本占多少列。Python 的 `len()` 统计 Unicode 码点数，两者可能相差很大。比如 `"中文"` 和 `"e\u0301"` 都有两个码点，前者通常占 4 列，后者的重音符号附在字母上，合起来只占 1 列。颜色等终端转义序列也会增加字符串长度，却不占显示列。

`wcwidth` 按终端显示列数测量和排版文本。测单个码点用 `wcwidth()`，测普通字符串用 `wcswidth()`，处理带颜色、制表符或光标移动的终端输出用 `width()`。

```python
import wcwidth as w

assert w.wcwidth("中") == 2
assert w.wcswidth("e\u0301") == 1
assert w.wcswidth("A\tB") == -1
assert w.width("A\tB", tabsize=4) == 5
assert w.width("\x1b[31m中文\x1b[0m") == 4

assert "中文".rjust(6, ".") == "....中文"     # 共 8 列
assert w.rjust("中文", 6, ".") == "..中文"   # 共 6 列
assert w.wrap("中文字符", 4) == ["中文", "字符"]
assert w.clip("中文字符", 0, 3, fillchar=".") == "中."
```

## 公开 API 清单

依据 [README.rst](README.rst) 和 [包入口](wcwidth/__init__.py) 的 `__all__`，当前版本 `0.9.6` 共有 18 个公开函数、4 个公开类型。下表只列常用参数。

### 测量宽度

| 函数 | 用途与返回值 |
| --- | --- |
| `wcwidth(wc)` | 测一个码点。NUL 和零宽字符返回 0，普通字符返回 1，宽字符返回 2。除 NUL 外的 C0 控制符、DEL 和 C1 控制符返回 -1。 |
| `wcswidth(pwcs, n=None)` | 测整串或前 `n` 个码点。考虑组合符号、变体选择符、国旗和零宽连接符组成的 emoji 等。遇到上述返回 -1 的控制符时，整段返回 -1。 |
| `wcstwidth(pwcs, n=None, unicode_version='auto', ambiguous_width=1, term_program=True)` | 在字符串测宽时按终端修正结果，默认自动识别终端。`unicode_version` 仅为兼容旧调用而保留。控制符的处理与 `wcswidth()` 相同。 |
| `width(text, *, control_codes='parse', tabsize=8, ambiguous_width=1, term_program=False)` | 从第 0 列起跟踪光标，返回它到过的最右位置。能处理颜色、制表、退格、回车和水平移动。例如 `width("abc\rX")` 返回 3。 |

### 对齐、折行与裁剪

| 函数 | 用途与返回值 |
| --- | --- |
| `ljust(text, dest_width, fillchar=' ')` | 左对齐，在右侧填充到目标列数。 |
| `rjust(text, dest_width, fillchar=' ')` | 右对齐，在左侧填充到目标列数。 |
| `center(text, dest_width, fillchar=' ')` | 居中，在两侧填充到目标列数。 |
| `wrap(text, width=70)` | 按显示列宽折行，返回字符串列表。默认按 Unicode 断行规则选择断点，拆分长词时考虑字素簇边界，并跨行延续样式。 |
| `clip(text, start=0, end=-1)` | 按从 0 开始的显示列区间 `[start, end)` 截取文本，`end=-1` 表示到行尾。保留终端样式，边界切到宽字符时用 `fillchar` 补位。 |

三个对齐函数都返回字符串，原文超过目标宽度时原样返回。需要限制宽度时可先用 `clip()` 裁剪。填充字符应占 1 列。

### 字素、断行与终端序列

字素簇是读者感知为一个字符的一组码点。下面的边界和断行位置使用 Python 字符串索引，`clip()` 使用显示列号。

| 函数 | 用途与返回值 |
| --- | --- |
| `iter_graphemes(unistr, start=0, end=None)` | 按 Unicode UAX #29 规则正向逐个产出字素簇。 |
| `iter_graphemes_reverse(unistr, start=0, end=None)` | 从后向前逐个产出字素簇，保持簇内码点顺序。 |
| `grapheme_boundary_before(unistr, pos)` | 返回 `pos - 1` 处码点所属字素簇的起始索引，适合光标向左移动。 |
| `iter_line_breaks(text, *, hyphens=True)` | 按 Unicode UAX #14 规则逐个产出断行机会，含位置 `index` 和是否强制断行 `mandatory`。 |
| `iter_sequences(text)` | 将普通文本与转义序列分段，逐个产出 `(片段, 是否为转义序列)`。 |
| `strip_sequences(text)` | 移除识别出的终端转义序列，保留可见文本，包括 OSC 66 内的文字。 |
| `propagate_sgr(lines)` | 返回处理后的行列表。若颜色、粗体等 SGR 样式仍生效，在行尾重置并在下一行开头恢复。 |

### 终端协议与查询

| 类型或函数 | 用途与返回值 |
| --- | --- |
| `HyperlinkParams` | 保存 OSC 8 超链接的地址、元数据和终止符，可解析和构造链接开关序列。 |
| `Hyperlink` | 表示完整的 OSC 8 链接，可解析、重建并测量链接文字的宽度。 |
| `TextSizingParams` | 解析和保存 kitty OSC 66 文本尺寸参数，如缩放倍数、指定宽度和对齐方式。 |
| `TextSizing` | 表示完整的 OSC 66 序列，可按缩放倍数和指定或实测的文字宽度计算显示列数。 |
| `list_versions()` | 返回支持的 Unicode 版本元组，当前为 `('18.0.0',)`。 |
| `list_term_programs()` | 返回 `term_program` 可识别的终端名称和别名组成的有序元组。 |

## 影响测量结果的选项

- `ambiguous_width` 控制东亚宽度有歧义的字符，如 `①`。默认按 1 列计算，终端配置为双宽时可传 2。
- `term_program` 可指定终端名，传 `True` 时依次查找 `TERM_PROGRAM` 和 `TERM`。除 `wcstwidth()` 外，支持该选项的函数默认关闭修正。复杂 emoji 的实际宽度仍可能因终端而异。
- `width()` 的 `control_codes` 默认值 `'parse'` 会解析水平移动。`'ignore'` 忽略控制符的作用，包括制表符。`'strict'` 遇到换行、清屏等无法确定水平位置的操作时抛出 `ValueError`。

## 示例 01 · 基本用法

在项目根目录运行 [ex01_basic.py](examples_local/ex01_basic.py)。

```bash
python3 -I -S -B examples_local/ex01_basic.py
```

### 实际输出

```text
wcwidth('A') = 1
wcwidth('中') = 2
'AB'  len = 2  wcswidth = 2
'中文'  len = 2  wcswidth = 4
'é'  len = 2  wcswidth = 1
右对齐到 6 列 ..中文
```

三个字符串都包含 2 个码点。`"AB"` 占 2 列，`"中文"` 占 4 列，`"e\u0301"` 中的重音符号不单独占列，所以整串只占 1 列。将 `"中文"` 右对齐到 6 列时，左侧只需补两个点。

## 示例 02 · 用 `width()` 测量含制表符的文本

在项目根目录运行 [ex02_more.py](examples_local/ex02_more.py)，比较 `control_codes` 和 `tabsize` 对同一段文本的影响。

```bash
python3 -I -S -B examples_local/ex02_more.py
```

### 实际输出

```text
wcswidth('中\tA') = -1
width('中\tA', control_codes='parse', tabsize=4) = 5
width('中\tA', control_codes='parse', tabsize=8) = 9
width('中\tA', control_codes='ignore', tabsize=4) = 3
width('中\tA', control_codes='ignore', tabsize=8) = 3
```

`wcswidth()` 遇到制表符 `\t` 会返回 `-1`。用 `width()` 测量时，结果取决于如何处理制表符。

- `'parse'` 模式下，“中”占 2 列。光标从第 2 列跳到下一个制表位（第 4 或第 8 列），再写入占 1 列的 `A`，总宽度分别为 5 列和 9 列。
- `'ignore'` 模式下，制表符不移动光标，`tabsize` 不影响结果。只计算“中”和 `A`，共 3 列。

## 示例 03 · 空输入、特殊字符与异常

在项目根目录运行 [ex03_edge.py](examples_local/ex03_edge.py)。示例以转义形式显示特殊字符，并捕获两种预期异常。

```bash
python3 -I -S -B examples_local/ex03_edge.py
```

### 实际输出

```text
''  wcswidth = 0  width = 0
'\x00'  wcswidth = 0  width = 0
'\u0301'  wcswidth = 0  width = 0
'e\u0301'  wcswidth = 1  width = 1
'A\nB'  wcswidth = -1  width = 2
wcwidth('e\u0301') -> TypeError: ord() expected a character, but string of length 2 found
width('A\nB', control_codes='strict') -> ValueError: Vertical movement character 0xa at position 1
```

- 空字符串、空字符 NUL（`\x00`）和单独的组合重音符号（`\u0301`）都占 0 列。
- `"e\u0301"` 看起来是一个字母，实际包含两个码点。`wcswidth()` 测得 1 列，传给只接受单个码点的 `wcwidth()` 会触发 `TypeError`。
- 对于 `"A\nB"`，`wcswidth()` 遇到换行符返回 `-1`。`width()` 默认把换行符按零宽处理，继续累计得到 2 列。若要计算最长一行的宽度，应先分行再分别测量。`control_codes='strict'` 会使 `width()` 在换行处抛出 `ValueError`。

## 示例 04 · 终端库存表

在项目根目录运行 [ex04_real.py](examples_local/ex04_real.py)，用虚构商品数据生成库存表。脚本将商品名限制在 16 列内，库存和单价的最小宽度分别为 6 列和 10 列。

```bash
python3 -I -S -B examples_local/ex04_real.py
```

### 实际输出

```text
商品名           |   库存 |   单价(元)
--------------------------------------
USB-C 充电线     |    128 |      19.90
蓝牙耳机         |      7 |     249.00
HDMI 线 2m       |     36 |      35.50
无线机械键盘...  |      3 |    1099.00
```

脚本用 `width()` 判断商品名是否超宽，用 `ljust()` 左对齐商品名，用 `rjust()` 右对齐库存和单价。这组数据的数值都能放进预留的列宽，加上两个各占 3 列的分隔符，每行共占 38 列。

最后一行的“无线机械键盘限量版 Pro”超出 16 列。为 `...` 预留 3 列后，剩下的 13 列能容纳 6 个完整汉字。`clip()` 在第 7 个字被截断处补一个空格，脚本用 `rstrip()` 去掉它，让 `...` 紧跟“键盘”，再补齐整列。

## 示例 05 · 组合 `textwrap` 和 `wcwidth` 排版终端帮助文本

在项目根目录运行 [ex05_compose.py](examples_local/ex05_compose.py)。目标是让每行连同前缀控制在 18 列以内。前缀 `"> "` 占 2 列，因此脚本给两种折行函数都传入 `width=16`，再用标准库 `textwrap.indent()` 加上前缀，用 `wcwidth.width()` 检查实际行宽。

```bash
python3 -I -S -B examples_local/ex05_compose.py
```

### 实际输出

```text
textwrap.wrap（含前缀上限 18 列）
23 列  > 按 Enter 保存，按 Esc
 8 列  > 取消。
wcwidth.wrap（含前缀上限 18 列）
17 列  > 按 Enter 保存，
15 列  > 按 Esc 取消。
```

左侧的数字标注从 `>` 开始的文本宽度。`textwrap.wrap()` 按码点数折行，首行正文有 16 个码点，加上前缀后占 23 列，超出限制 5 列。`wcwidth.wrap()` 按显示列数折行，添加前缀后两行分别占 17 列和 15 列，都在限制内。

## 示例 06 · 歧义字符宽度与终端修正

在项目根目录运行 [ex06_options.py](examples_local/ex06_options.py)。示例把同一组选项传给 `width()` 和 `rjust()`，先测量文本，再用点号将它右对齐到 6 列。

```bash
python3 -I -S -B examples_local/ex06_options.py
```

### 实际输出

```text
'①A'  {'ambiguous_width': 1}  宽度 2 列  右对齐 '....①A'
'①A'  {'ambiguous_width': 2}  宽度 3 列  右对齐 '...①A'
'☰A'  {'term_program': False}  宽度 3 列  右对齐 '...☰A'
'☰A'  {'term_program': 'vte'}  宽度 2 列  右对齐 '....☰A'
```

- `ambiguous_width` 决定如何计算 `①` 这类东亚宽度有歧义的字符。默认值为 1，改为 2 后，`①A` 多占 1 列，左侧就少补一个点。
- `term_program=False` 关闭终端修正，`☰` 按 2 列计算。指定 `term_program="vte"` 时，当前版本的内置修正表将它按 1 列计算。示例直接指定终端名，无需检测本机终端。

## 示例 07 · 中文、组合重音与 emoji

在项目根目录运行 [ex07_unicode.py](examples_local/ex07_unicode.py)。示例用 `len()` 统计码点，用 `iter_graphemes()` 分出字素簇，再用 `wcswidth()` 测量终端列宽。

```bash
python3 -I -S -B examples_local/ex07_unicode.py
```

### 实际输出

```text
原文 程序员é👩‍💻
码点数 8  字素簇数 5  显示列数 9
程  2 列  U+7A0B
序  2 列  U+5E8F
员  2 列  U+5458
é  1 列  U+0065 U+0301
👩‍💻  2 列  U+1F469 U+200D U+1F4BB
退格后 程序员é
```

这段文本有 8 个码点，组成 5 个字素簇，按默认规则占 9 列。三个汉字各占 2 列，`e\u0301` 由字母和组合重音符号组成，占 1 列。末尾的 `👩‍💻` 由零宽连接符（U+200D）连接两个图形，合起来占 2 列。

模拟退格时，`text[:-1]` 只会删除最后的电脑图形，留下零宽连接符。脚本用 `start = w.grapheme_boundary_before(text, len(text))` 找到最后一个字素簇的起始索引，再用 `text[:start]` 删除整个 emoji，保留前面的组合重音。本例中 `start` 为 5。

## 常见坑

| 容易遇到的问题 | 原因和处理方法 | 相关示例 |
| --- | --- | --- |
| 按列截取时多取了字符 | `wcswidth("中A", n=2)` 测量前两个码点，结果是 3 列。要取前两列，用 `clip("中A", 0, 2)`，得到 `"中"`。 | 01、04、07 |
| 制表符占宽与预期不符 | `width("中\tA", tabsize=4)` 得到 5，制表符只前进到下一个制表位。设为 `control_codes='ignore'` 后制表符不占列，结果为 3。 | 02 |
| 多行文本测出的宽度大于最长行 | `width("A\nB")` 得到 2，实际每行仅 1 列。对于普通多行文本，可用 `max((w.width(s) for s in text.splitlines()), default=0)`，空输入也能处理。 | 03 |
| 设置目标宽度后仍超宽 | `rjust("中文", 3)` 仍返回 4 列的原文。`wrap("中文", width=1)` 会保留完整汉字，每行仍占 2 列。需要严格限制列宽时，用 `clip()` 裁剪，并选用占 1 列的填充字符。 | 04、05 |
| 换终端后对齐偏了一列 | 默认调用 `rjust("①A", 6, ".")` 会补 4 个点。若终端将 `①` 显示为双宽，整行就占 7 列。测宽和对齐都传 `ambiguous_width=2` 可得到 6 列。启用终端修正时也应保持 `term_program` 一致。 | 06 |

## 内部实现

[包入口](wcwidth/__init__.py) 在可选的 [C 扩展](wcwidth/_wcwidth_c.c) 可用且接口齐全时，用它加速测宽、对齐和字素遍历等操作。扩展不可用或设置了非空的 `WCWIDTH_PYTHON` 时，包使用 Python 实现。下面沿着 0.9.6 版的 Python 代码，分别看码点、字素簇和终端列如何参与计算。

### 单个码点如何查表

[`_constants.py`](wcwidth/_constants.py) 用 `list_versions()[-1]` 选取当前 Unicode 版本（18.0.0）的宽度表。这些表以版本号为键，每个版本对应一组按起点排序的闭区间 `(起点, 终点)`。例如，[零宽表](wcwidth/table_zero.py) 用一个区间 `U+0300–U+036F` 覆盖一组组合符号，其中就有 `\u0301`。

[`wcwidth()`](wcwidth/_wcwidth.py) 用 `ord()` 取得码点，按以下顺序判断宽度。

1. 可打印 ASCII 直接返回 1。遇到 `U+0001–U+001F` 或 `U+007F–U+009F` 返回 -1。NUL（`U+0000`）由零宽表处理。
2. 命中零宽表返回 0，命中[宽字符表](wcwidth/table_wide.py)时返回 2。
3. 当 `ambiguous_width` 为 2 时，再查询[歧义字符表](wcwidth/table_ambiguous.py)，命中返回 2。其余情况返回 1。

[`bisearch()`](wcwidth/bisearch.py) 先排除整张表范围以外的码点，再比较中间区间的两个端点，每次将查找范围缩小一半。若表中有 `m` 个区间，单次查找最坏需要 `O(log m)` 次比较。`wcwidth()` 还用 `lru_cache(maxsize=1024)` 缓存最近的调用结果，重复的参数组合可以直接复用结果。

### 字符串为什么要暂存宽度

[`wcswidth()`](wcwidth/_wcswidth.py) 在 `n=None` 且全文为可打印 ASCII 时直接返回 `len(pwcs)`。一般情况下，它从左向右扫描码点，用 `total_width` 记录已累计的列数，用 `cluster_width` 暂存当前组合的宽度。这样读到后续的变体选择符时，仍能调整前一个字符的显示宽度。

以 `wcswidth("A♀\ufe0f中")` 为例，`\ufe0f` 是请求 emoji 显示形式的变体选择符 VS16。

| 本次读入 | `total_width` | `cluster_width` | 本步操作 |
| --- | ---: | ---: | --- |
| `A` | 0 | 1 | 暂存字母的宽度 |
| `♀` | 1 | 1 | 累加 `A`，暂存 `♀` 的宽度 |
| `\ufe0f` | 1 | 2 | `♀` 命中 [VS16 转宽表](wcwidth/table_vs16.py)，把当前组合调整为 2 列 |
| `中` | 3 | 2 | 累加前一组，暂存汉字的宽度 |

扫描结束后再加上最后的 2 列，结果为 **5 列**。逐码点相加只会得到 `1 + 1 + 0 + 2 = 4`。扫描时还会用 `ri_unpaired` 跟踪国旗的区域指示符是否已配对，并单独处理零宽连接符（ZWJ）和肤色修饰符。普通码点测得负值时，函数立即返回 -1。

`wcstwidth()` 和启用 `term_program` 的 `width()` 还会查询终端修正表。`resolve_terminal()` 将别名转换为标准终端名，`get_term_overrides()` 把码点修正区间整理为 `TerminalOverrides` 命名元组。完整字素簇的修正则由[按终端加载的字典](wcwidth/table_grapheme_overrides/__init__.py)保存，键是字符串，值是列数。示例 06 中 `☰` 在 VTE 下从 2 列变为 1 列，就来自码点修正。

### 终端输出如何跟踪光标

[`width()`](wcwidth/_width.py) 在解析模式下分别记录当前列 `current_col` 和光标到达过的最右位置 `max_extent`。遇到 ESC 时，[`_SEQUENCE_CLASSIFY`](wcwidth/escape_sequences.py) 用预编译正则表达式的命名组区分样式、水平移动和文本缩放等序列。颜色与粗体等 SGR 样式不推进光标，制表符则使光标前进 `tabsize - current_col % tabsize` 列。

以 `width("中\tA\rX", tabsize=4)` 为例，光标从第 0 列开始。

| 处理完的片段 | 当前列 | 到达过的最右位置 |
| --- | ---: | ---: |
| `中` | 2 | 2 |
| `\t` | 4 | 4 |
| `A` | 5 | 5 |
| `\r` | 0 | 5 |
| `X` | 1 | 5 |

表中记录的是每段输入生效后的光标位置。回车让光标回到行首，之前的 `A` 仍然可见，所以函数返回 **5**。`control_codes='ignore'` 则先通过 `strip_sequences()` 和 `str.translate()` 去掉转义序列和控制符，再调用 `wcswidth()` 或 `wcstwidth()` 测量剩余文本。

### 字素边界与断行位置如何确定

- [`grapheme.py`](wcwidth/grapheme.py) 按 UAX #29 确定哪些码点属于同一个字素簇。`iter_graphemes()` 查询相邻码点的 `GCB` 枚举值，由 `_should_break()` 判断是否切分。遇到 ZWJ 连接的 emoji 时会回查前面的码点，遇到连续区域指示符时按奇偶配对。确定边界后，生成器产出原字符串的切片。
- [`linebreak.py`](wcwidth/linebreak.py) 按 UAX #14 寻找可换行的位置。`_Clusters` 保存断行类别及组合序列的起止索引，`_break_at()` 根据上下文判断能否断行、是否必须断行。`iter_line_breaks()` 将结果包装成 `BreakOpportunity(index, mandatory)`。这里的 `index` 是字符串索引，排版时还要另算显示列数。

### 对齐、折行和裁剪如何使用测宽结果

#### 对齐

[`align.py`](wcwidth/align.py) 中的三个对齐函数都按 `max(0, dest_width - text_width)` 计算填充量。`ljust()` 补在右侧，`rjust()` 补在左侧，`center()` 分到两侧。填充量为奇数时，目标宽度为奇数就把多出的一列放在左侧，否则放在右侧。

#### 折行

[`SequenceTextWrapper`](wcwidth/textwrap.py) 继承标准库的 `textwrap.TextWrapper`。它先在去掉转义序列的文本上找断点，用 `char_end` 列表把位置映射回原文。`_wrap_chunks()` 采用贪心算法，每行先扣除缩进宽度，再依次加入片段，直到下一个片段放不下。需要拆分长词时，`_find_break_position()` 按字素簇累加列宽。

默认情况下，[`propagate_sgr()`](wcwidth/sgr_state.py) 用不可变的 `_SGRState` 保存颜色、粗体等属性，必要时在行尾重置、下一行开头恢复。

#### 裁剪

[`clip()`](wcwidth/_clip.py) 按显示列区间 `[start, end)` 取内容。`_clip_simple()` 顺序追加可见字素簇，边界只覆盖宽字符的一部分时用 `fillchar` 补位。默认情况下，如果检测到回车、退格等可能造成覆盖的操作，`_clip_painter()` 用 `cells` 字典按起始列保存文字、宽度和样式，把零宽序列另存到列表，最后按列重建输出。

用前面跟踪光标时的同一段输入调用 `clip("中\tA\rX", tabsize=4)`，结果为 `"X   A"`。`X` 覆盖了“中”的左半边，右半边补一个空格，再加上制表符展开的两个空格。
