# Pygments 学习笔记

## 第 1/17 步 · Pygments 解决什么问题

[README](README.rst) 将 Pygments 定位为通用语法高亮库，支持 500 多种语言和文本格式。代码托管平台、论坛和 Wiki 可以用它区分关键字、函数名、字符串等，让同一段源码在网页、终端或文档中都易于阅读。高亮结果不能用来判断代码的语法是否正确。

词法分析器（lexer）把源码拆成带类型的文本片段（token），可选的过滤器（filter）按顺序处理这些片段。格式化器（formatter）将它们转换成 HTML、ANSI 终端文本、LaTeX、RTF、SVG 或图片等输出。支持主题的格式化器从样式（style）取得颜色、粗体等设置。切换输出格式时可以复用同一套语言规则。

## 从 Python 源码到 HTML

```python
from pygments import highlight, lex, format
from pygments.lexers import get_lexer_by_name
from pygments.formatters import HtmlFormatter

code = "def answer():\n    return 42\n"
lexer = get_lexer_by_name("python")
formatter = HtmlFormatter(style="default")
html = highlight(code, lexer, formatter)
css = formatter.get_style_defs(".highlight")

assert html == format(lex(code, lexer), formatter)
```

[PythonLexer](pygments/lexers/python.py) 将 `answer` 标为 `Name.Function`，[HtmlFormatter](pygments/formatters/html.py) 将它输出为 `<span class="nf">answer</span>`。把 `html` 放进网页正文，并把 `css` 加到页面样式表中，`.highlight .nf` 规则就会给函数名上色。若要直接生成带样式的完整页面，可用 `HtmlFormatter(full=True)`。

## 公开 API 清单

以下按当前源码列出顶层和组件查询函数。内置清单见 [621 个词法分析器](pygments/lexers/_mapping.py)、[18 个格式化器](pygments/formatters/_mapping.py)、[60 个样式](pygments/styles/_mapping.py) 和 [8 个过滤器](pygments/filters/__init__.py)。各模块的枚举函数默认也会列出已安装的[插件](pygments/plugin.py)。

### [`pygments`](pygments/__init__.py) 顶层入口

| 调用 | 行为 |
| --- | --- |
| `highlight(code, lexer, formatter, outfile=None)` | 先调用 `lex`，再调用 `format`。传入词法分析器和格式化器的实例。 |
| `lex(code, lexer)` | 调用 `lexer.get_tokens(code)`，返回可迭代的 `(token 类型, 文本)` 序列。 |
| `format(tokens, formatter, outfile=None)` | 消费 token 序列，用格式化器生成输出。 |

`highlight` 和 `format` 省略 `outfile` 时通常返回 `str`，格式化器指定输出编码或生成图片时返回 `bytes`。传入可写流时，结果写入该流并返回 `None`，流应与文本或二进制输出匹配。

### [`pygments.lexers`](pygments/lexers/__init__.py) 选择输入语言

| 调用 | 用途与返回值 |
| --- | --- |
| `get_lexer_by_name(_alias, **options)` | 按别名（如 `"py"`）创建实例。 |
| `get_lexer_for_mimetype(_mime, **options)` | 按 MIME 类型（如 `"text/x-python"`）创建实例。 |
| `get_lexer_for_filename(_fn, code=None, **options)` | 按文件名匹配，多个候选可用非空源码辅助选择，返回实例。 |
| `guess_lexer(_text, **options)` | 先查 Vim 文件类型标记，再按 `analyse_text()` 评分推断语言，返回实例。 |
| `guess_lexer_for_filename(_fn, _text, **options)` | 同时考虑主文件名模式与别名模式，用文本在候选中择优，返回实例。 |
| `find_lexer_class(name)` | 按显示名（如 `"Python"`）查找类，未找到返回 `None`。 |
| `find_lexer_class_by_name(_alias)` | 按别名查找类，未找到抛出 `ClassNotFound`。 |
| `find_lexer_class_for_filename(_fn, code=None)` | 按文件名查找类，未找到返回 `None`。 |
| `get_all_lexers(plugins=True)` | 逐项生成 `(名称, 别名, 文件名模式, MIME 类型)`。传 `False` 只列内置项。 |
| `load_lexer_from_file(filename, lexername="CustomLexer", **options)` | 从 Python 文件加载类并创建实例。 |

### 输出格式、主题和过滤器

| 模块 | 公开函数 | 返回值 |
| --- | --- | --- |
| [`pygments.formatters`](pygments/formatters/__init__.py) | `get_formatter_by_name(_alias, **options)`、`get_formatter_for_filename(fn, **options)` | 按别名或**输出**文件名创建格式化器实例。 |
| `pygments.formatters` | `find_formatter_class(alias)`、`get_all_formatters()` | 前者返回类或 `None`，后者逐个生成类。 |
| `pygments.formatters` | `load_formatter_from_file(filename, formattername="CustomFormatter", **options)` | 自定义格式化器实例。 |
| [`pygments.styles`](pygments/styles/__init__.py) | `get_style_by_name(name)`、`get_all_styles()` | 前者返回样式类，后者逐个生成主题名。 |
| `pygments.styles` | `load_style_from_file(filename, stylename="CustomStyle")` | 自定义样式类。 |
| [`pygments.filters`](pygments/filters/__init__.py) | `get_filter_by_name(filtername, **options)`、`find_filter_class(filtername)` | 前者返回实例，后者返回类或 `None`。 |
| `pygments.filters` | `get_all_filters()`、`load_filter_from_file(filename, filtername="CustomFilter", **options)` | 前者逐个生成过滤器名，后者返回自定义过滤器实例。 |

`**options` 会传给相应的构造函数。组件查询中的 `get_*` 和 `guess_*` 找不到匹配项时会抛出 [`pygments.util.ClassNotFound`](pygments/util.py)。所有 `load_*_from_file` 都会执行指定文件中的 Python 代码，只应加载可信文件。

### 处理 token 与扩展组件

- [`pygments.token`](pygments/token.py) 用 `Token` 表示类型树的根。常见类型有 `Text`、`Keyword`、`Name`、`String`、`Number`、`Operator`、`Punctuation`、`Comment` 和 `Error`。可用 `Name.Function in Name` 判断包含关系，用 `string_to_tokentype("Name.Function")` 从名称取得类型。
- [`pygments.lexer`](pygments/lexer.py) 的 `Lexer.get_tokens_unprocessed(text)` 产生带起始位置的 `(index, type, value)`。默认的 `get_tokens(text, unfiltered=False)` 会先预处理输入，分词后去掉位置并应用过滤器。默认会规范换行并补齐末尾换行。扩展时可选 `RegexLexer`、`ExtendedRegexLexer` 或 `DelegatingLexer`。
- [`pygments.filter`](pygments/filter.py) 提供 `Filter.filter(lexer, stream)`、`simplefilter` 装饰器和 `apply_filters(stream, filters, lexer=None)`。例如 `lexer.add_filter("codetagify")` 可标出注释中的 `TODO` 等标记。
- [`pygments.formatter`](pygments/formatter.py) 的 `Formatter.format(tokensource, outfile)` 写入流，`get_style_defs()` 返回目标格式的样式定义。[`pygments.style`](pygments/style.py) 的 `Style` 子类用 `styles` 映射定义外观，可用 `token_style(token)`、`iter_styles()` 和 `global_colors()` 查询。
- [`pygments.util`](pygments/util.py) 提供 `get_bool_opt`、`get_int_opt`、`get_list_opt`、`get_choice_opt` 解析选项，无效选项可能触发 `OptionError`。

命令行入口 `pygmentize` 和 `python3 -m pygments` 都调用 [`pygments.cmdline.main`](pygments/cmdline.py)。在项目根目录运行 `python3 -B -m pygments -L` 可列出组件，`python3 -B -m pygments -l python -f html pygments/__init__.py` 可将示例源码高亮后输出到标准输出。

## 第 2/17 步 · 基本用法

[`ex01_basic.py`](examples_local/ex01_basic.py) 的输入是 `"print(42)\n"`。它调用 `highlight(code, PythonLexer(), HtmlFormatter())` 生成 HTML 片段，用 `print(html, end="")` 输出，避免再添加一个换行符。

在项目根目录运行

```sh
python3 -B -I -S examples_local/ex01_basic.py
```

实际标准输出

```html
<div class="highlight"><pre><span></span><span class="nb">print</span><span class="p">(</span><span class="mi">42</span><span class="p">)</span>
</pre></div>
```

其中 `nb` 表示内置名称 `print`，`mi` 表示整数 `42`，`p` 表示两侧的括号。

## 第 3/17 步 · 一次分词，两种输出

[`ex02_more.py`](examples_local/ex02_more.py) 用 `get_lexer_by_name("sql")` 处理 `"select 'from' as demo;\n"`。调用 `lexer.add_filter("keywordcase", case="upper")` 后，只有关键字会转成大写。

`lex()` 返回的迭代器会被第一次格式化耗尽。示例用 `list(lex(code, lexer))` 保存这段短文本的 token，再用 `format()` 分别生成纯文本和 HTML。`get_formatter_by_name("html", nowrap=True)` 省去外层的 `<div>` 和 `<pre>`。

在项目根目录运行

```sh
python3 -B -I -S examples_local/ex02_more.py
```

实际标准输出

```text
SELECT 'from' AS demo;
<span class="k">SELECT</span><span class="w"> </span><span class="s1">'from'</span><span class="w"> </span><span class="k">AS</span><span class="w"> </span><span class="n">demo</span><span class="p">;</span>
```

两行中的 `SELECT` 和 `AS` 都变成了大写。引号里的 `'from'` 被识别为字符串（`s1`），所以保留小写。去掉 HTML 标签后，第二行的文本与第一行完全一致。

## 第 4/17 步 · 边界情况

在项目根目录运行 [`ex03_edge.py`](examples_local/ex03_edge.py)，观察空输入、HTML 转义和未知语言别名的处理结果。

```sh
python3 -B -I -S examples_local/ex03_edge.py
```

实际标准输出

```text
空输入（默认） [(Token.Text.Whitespace, '\n')]
空输入（ensurenl=False） []
HTML 转义 中文 &lt;tag&gt; &amp; "ok"
ClassNotFound no lexer for alias 'missing-demo-lexer' found
```

- **空输入**。默认的 `PythonLexer()` 会给空字符串补一个换行符，因此得到一个空白 token。设置 `ensurenl=False` 后，token 列表为空。
- **特殊字符**。`TextLexer()` 把整行当作纯文本，`HtmlFormatter(nowrap=True)` 将 `<`、`>` 和 `&` 转义。这里的中文和双引号保持原样，`<tag>` 在网页中会显示为文字。
- **未知别名**。`get_lexer_by_name("missing-demo-lexer")` 抛出 `pygments.util.ClassNotFound`。示例捕获该异常、打印消息后正常退出。

## 第 5/17 步 · 离线源码预览

[`ex04_real.py`](examples_local/ex04_real.py) 读取 [`ex01_basic.py`](examples_local/ex01_basic.py) 的源码，生成[带行号的 HTML 预览页](examples_local/ex04_preview.html)。审阅代码时，点击行号就能在页面内定位。例如，[第 16 行](examples_local/ex04_preview.html#L-16) 是调用 `highlight()` 的位置。

在项目根目录运行

```sh
python3 -B -I -S examples_local/ex04_real.py
```

实际标准输出

```text
已生成 ex04_preview.html，点击行号可定位到 ex01_basic.py 的对应行。
```

`get_lexer_for_filename(source.name, code, stripnl=False)` 根据文件名和源码选择词法分析器，并保留首尾空行。格式化器用 `full=True` 将样式嵌入页面，用 `linenos="inline"`、`lineanchors="L"` 和 `anchorlinenos=True` 生成可点击的行号。

脚本将提示信息写到标准输出。页面内容由 `render_preview()` 返回，因格式化器设置了 `encoding="utf-8"`，脚本用 `write_bytes()` 写入 `examples_local/ex04_preview.html`。再次运行会覆盖这份预览。

已核对全部 17 个行号及其链接。去掉行号和 HTML 标记后，预览中的代码与原文件逐行一致。

## 第 9/17 步 · 用标准库生成关键字统计报告

[`ex05_compose.py`](examples_local/ex05_compose.py) 用 `pathlib.Path` 读取 [`ex02_more.py`](examples_local/ex02_more.py)，用 `lex()` 和 `PythonLexer()` 分词。`token_type in Keyword` 会选中关键字及其子类型，`collections.Counter` 统计各词的出现次数，`json.dumps()` 将结果按键名排序后输出。

在项目根目录运行

```sh
python3 -B -I -S examples_local/ex05_compose.py
```

实际标准输出

```json
{
  "file": "ex02_more.py",
  "keywords": {
    "True": 1,
    "from": 4,
    "if": 1,
    "import": 5
  },
  "total": 11
}
```

按 `PythonLexer` 的分类，这份源码中有 4 种关键字，共出现 11 次。4 条 `from … import …` 语句和 1 条 `import sys` 合计贡献 5 个 `import`。SQL 示例里的 `'from'` 属于 Python 字符串，因此没有计入。

## 第 10/17 步 · 给代码摘录标行号和 token 类型

[`ex06_options.py`](examples_local/ex06_options.py) 模拟从源文件中摘录第 41、42 行，使用 `HtmlFormatter` 标出调用 `print(x)` 的那一行。

| 选项 | 输出效果 |
| --- | --- |
| `linenos="inline"`、`linenostart=41` | 行号显示在代码旁，从 41 开始。 |
| `hl_lines=[2]` | 按片段内的位置从 1 计数，因此第 42 行带有高亮标记。 |
| `classprefix="src-"` | 给 token、行号和高亮行的 CSS 类名加前缀，减少与网页已有样式的冲突。 |
| `debug_token_types=True` | 给 token 标签添加 `title` 属性，例如悬停在 `print` 上可查看 `Name.Builtin`。 |

在项目根目录运行

```sh
python3 -B -I -S examples_local/ex06_options.py
```

实际标准输出

```html
<div class="highlight"><pre><span></span><span class="src-linenos">41</span><span class="src-n" title="Name">x</span> <span class="src-o" title="Operator">=</span> <span class="src-mi" title="Literal.Number.Integer">42</span>
<span class="src-hll"><span class="src-linenos">42</span><span class="src-nb" title="Name.Builtin">print</span><span class="src-p" title="Punctuation">(</span><span class="src-n" title="Name">x</span><span class="src-p" title="Punctuation">)</span>
</span></pre></div>
```

只有第二行被 `src-hll` 包裹。将片段嵌入网页时，可用同一个格式化器的 `formatter.get_style_defs(".highlight")` 生成带 `src-` 前缀的配套 CSS。

## 第 12/17 步 · 内部实现

沿用第一步的 `"def answer():\n    return 42\n"`。在 [`pygments/__init__.py`](pygments/__init__.py) 中，`highlight()` 的函数体只有一行 `return format(lex(code, lexer), formatter, outfile)`。追踪 `answer` 这个词，就能看到语言规则、token 类型和显示样式如何配合。

### 1. 从语言名找到规则表

[`LEXERS`](pygments/lexers/_mapping.py) 是以类名为键的字典，值为 `(模块路径, 显示名, 别名, 文件名模式, MIME 类型)`。[`get_lexer_by_name("python")`](pygments/lexers/__init__.py) 遍历内置条目的别名，命中后按需导入对应模块。`_lexer_cache` 用显示名 `"Python"` 缓存类，每次查询仍按传入选项创建实例。

按文件名选择时，`_filename_pattern_index()` 将内置模式按最后一个点后的字面后缀分组。查找 `demo.py` 时先取 `py` 组和后缀含通配符的备用组，再匹配完整文件名。候选有非空源码可供参考时按 `analyse_text()` 评分，否则按 `priority` 排序。两种情况下，不含 `*` 的模式都加 0.5 分。

### 2. 编译规则，按首字符缩小范围

[`RegexLexerMeta`](pygments/lexer.py#L487) 在普通正则词法分析器首次实例化时准备规则。它合并父类定义，展开 `include` 引用，把每条规则编译成 `(match 方法, token 类型或回调, 状态转换)`。`_tokens` 是按状态名索引有序规则列表的 `TokenDefs` 字典，同类实例共享它。每次扫描的当前位置和状态栈则单独保存。

这里有两种减少匹配工作的做法。

- **合并词表**。[`words()`](pygments/lexer.py#L465) 调用 [`regex_opt()`](pygments/regexopt.py)，先去重、排序，再递归提取公共前缀或后缀，把多个单字符选项合成字符集。这样一条规则就能识别一组关键字。
- **按首字符筛选**。[`TokenDefs.dispatch`](pygments/_firstchar.py#L316) 在首次访问某个状态时建立 `字符 → 候选规则列表`。内置规则优先使用预生成的首字符数据，缺失时分析正则表达式。无法确定首字符或可能匹配空串的规则会保留在候选中。筛选保持声明顺序，仍由第一条匹配成功的规则决定结果。

本地检查 `PythonLexer` 时，`root` 有 60 条展开后的规则。读到 `def` 的首字符 `d` 时，候选列表只有 7 条，一旦匹配成功就停止尝试。这里的数字是当前源码的观测值。

### 3. 状态栈如何识别函数名

[`Lexer.get_tokens()`](pygments/lexer.py#L234) 先按需解码，移除开头的 BOM，统一换行符，再按选项处理首尾空白、制表符和末尾换行。随后 [`RegexLexer.get_tokens_unprocessed()`](pygments/lexer.py#L753) 用 `pos` 记录字符位置，用列表 `statestack` 保存状态，初始栈为 `["root"]`。

下表按 [`PythonLexer.tokens`](pygments/lexers/python.py#L119) 跟踪第一行。偏移量从 0 开始，相对于预处理后的文本。

| 起始偏移 | 匹配内容 | 产出的类型 | 匹配后的状态栈 |
| --- | --- | --- | --- |
| 0 | `"def "` | `bygroups` 将同一次匹配拆成偏移 0 的 `Keyword` 和偏移 3 的 `Whitespace` | `["root", "funcname"]` |
| 4 | `"answer"` | `funcname` 中的标识符规则产出 `Name.Function`，再执行 `#pop` | `["root"]` |
| 10、11、12 | `"("`、`")"`、`":"` | 分三次产出 `Punctuation` | `["root"]` |
| 13 | `"\n"` | `Whitespace` | `["root"]` |

扫描器在当前位置调用 `match(text, pos)`，成功后把 `pos` 更新到匹配末尾并处理状态转换。若所有规则都失败，普通字符会产生 `Error` 并前进一位，未匹配的换行符会产生 `Whitespace` 并将栈重置为 `["root"]`。这也解释了错误路径测试中 `$` 默认会成为错误 token，加上 `raiseonerror` 过滤器后才抛出异常。

### 4. 从 token 流到 HTML

1. **去掉位置并应用过滤器。** 底层产出 `(4, Name.Function, "answer")`，`get_tokens()` 的生成器向下游传递 `(Name.Function, "answer")`。[`apply_filters()`](pygments/filter.py) 按添加顺序把生成器串起来。格式化器迭代时才逐步取值，因此第 3 步用 `list()` 保存 token 供两个格式化器复用。
2. **按类型层级查样式。** [`_TokenType`](pygments/token.py#L12) 继承自元组，`Name.Function` 的路径是 `("Name", "Function")`。子类型通过属性按需创建并缓存，`parent` 指向父类型。`in` 检查路径前缀，所以第 9 步的 `token_type in Keyword` 也能统计 `Keyword.Namespace`。[`StyleMeta`](pygments/style.py#L126) 从父到子合并样式，子类型可覆盖继承的颜色和字形。
3. **生成标签和 CSS。** `STANDARD_TYPES` 把 `Name.Function` 映射为 `nf`。[`HtmlFormatter`](pygments/formatters/html.py#L494) 建立类型到类名、类名到样式的映射。`_format_lines()` 缓存起始标签、转义文本并按行拼接。函数名变成 `<span class="nf">answer</span>`，同一行中相邻的三个标点共用一个 `<span class="p">():</span>`。
4. **包装行并写出。** [`format_unencoded()`](pygments/formatters/html.py#L1042) 用 `(1, 文本)` 标记源码行，用 `(0, 文本)` 标记外围标签。第 10 步先加入从 41 开始的行号，再按输入顺序高亮第 2 行，所以 42 也在高亮标签内。行内行号需要先收集各行来计算宽度。省略 `outfile` 时，顶层 `format()` 还会用 `StringIO` 或 `BytesIO` 保存完整输出。

## 第 13/17 步 · 中文标识符与 UTF-8

[`ex07_unicode.py`](examples_local/ex07_unicode.py) 把下面两行 Python 源码编码成 UTF-8 字节，交给 `PythonLexer(encoding="utf-8")` 分词。

```python
def 提示(消息):
    return "💡 建议：" + 消息  # 添加前缀
```

在项目根目录运行

```sh
python3 -B -I -S examples_local/ex07_unicode.py
```

实际标准输出

```text
44 个码点，73 个 UTF-8 字节
Token.Name.Function '提示'
Token.Name '消息'
Token.Literal.String.Double '💡 建议：'
Token.Name '消息'
Token.Comment.Single '# 添加前缀'
<span class="k">def</span><span class="w"> </span><span class="nf">提示</span><span class="p">(</span><span class="n">消息</span><span class="p">):</span>
    <span class="k">return</span> <span class="s2">"💡 建议："</span> <span class="o">+</span> <span class="n">消息</span>  <span class="c1"># 添加前缀</span>
```

源码含两个换行符，共 44 个 Unicode 码点，编码后占 73 个字节。其中 `提` 占 3 个 UTF-8 字节，`💡` 占 4 个。分词器将 `提示` 识别为函数名，将参数和表达式中的 `消息` 都识别为普通名称。

示例用 `not value.isascii()` 筛选要打印的 token，再用 `format(tokens, HtmlFormatter(nowrap=True))` 将完整列表转为 HTML。从 HTML 片段提取的文本与输入源码完全一致。

## 第 15/17 步 · 示例核对

从项目根目录运行 `ex01` 至 `ex07` 时，示例会把项目根目录放到 `sys.path` 首位，优先导入本地的 `pygments/`。7 个示例的标准输出均与上文记录一致，`ex04` 生成的页面也与现有预览逐字节一致。

### 常见坑

| 现象 | 原因与处理方法 |
| --- | --- |
| `highlight()` 提示需要实例 | 像 `ex01` 一样传入 `PythonLexer()` 和 `HtmlFormatter()`。直接传类名会触发 `TypeError`。 |
| 同一批 token 第二次格式化时没有代码 | `ex02` 中的 `lex()` 返回一次性迭代器。短片段可以先用 `list()` 保存，长文本可在需要时重新分词。 |
| 空输入多出换行，或预览行号与源码错位 | `ex03` 用 `ensurenl=False` 关闭末尾补换行。`ex04` 用 `stripnl=False` 保留首尾空行。两项分别控制不同的行为。 |
| 统计结果漏掉 `import` 或 `True` | `ex05` 中它们分别属于 `Keyword.Namespace` 和 `Keyword.Constant`。用 `token_type in Keyword` 才能同时匹配父类型和子类型。 |
| HTML 有标签，网页却没有颜色 | `ex01` 和 `ex06` 输出的片段需要配套 CSS。用同一个格式化器调用 `get_style_defs(".highlight")`，这样 `ex06` 的 `src-` 前缀也会匹配。 |
| `hl_lines=[42]` 没有标出显示为 42 的那一行 | `ex06` 的 `linenostart=41` 只改变显示编号。`hl_lines` 从片段第 1 行计数，所以应传 `[2]`。 |
| 写文件时遇到 `str` 与 `bytes` 类型错误 | `ex07` 在词法分析器上设编码，负责解码输入，HTML 仍是 `str`。若像 `ex04` 一样在格式化器上设输出编码，得到的 `bytes` 要写入二进制流。 |

## 第 16/17 步 · 本地测试与示例运行汇总

在项目根目录使用 Python 3.12.3 和本地 `pygments/` 离线运行。**44 个测试和 7 个示例全部通过，无需修复。**

| 检查范围 | 结果 |
| --- | --- |
| [`test_local.py`](test_local.py) | 44 个测试方法全部通过，失败、错误和跳过均为 0。参数化子用例计入所属方法。 |
| [`examples_local/`](examples_local/) 下的 `ex01` 至 `ex07` | 7 个脚本的退出码均为 0，标准错误为空，标准输出与上文记录逐字节一致。 |
| [`ex04_preview.html`](examples_local/ex04_preview.html) | 重新生成的文件与原文件逐字节一致。已核对源码文本、17 个行号及对应链接。 |

在项目根目录可用以下命令复跑。运行 `ex04` 会重新生成预览文件。

```sh
python3 -B -E -S -m unittest -v test_local
for script in examples_local/*.py; do
    python3 -B -I -S "$script"
done
```

## 第 17/17 步 · 总结与适用场景

**选择 API 的关键是看你需要成品还是中间的 token。** 只想展示代码时，用 `highlight()` 一次生成结果。需要统计、筛选或重复使用分词结果时，先用 `lex()` 取得带类型的文本片段，再按需调用 `format()`。例如，`ex02` 中 SQL 关键字 `select` 变成了 `SELECT`，而字符串里的 `'from'` 保持原样。词法分析提供的类型让我们能只处理目标文本。

### 按任务选择用法

| 场景 | 实现要点 | 参考示例 |
| --- | --- | --- |
| 在博客或文档中嵌入代码 | 用 `HtmlFormatter()` 输出片段，同一主题的多个片段可共用一份 CSS。 | [基本高亮](examples_local/ex01_basic.py) |
| 生成可离线审阅的源码页面 | 用 `full=True` 内嵌样式，用行号链接定位代码。展示摘录时可用 `linenostart` 保留原行号。 | [离线预览](examples_local/ex04_real.py)、[标记重点行](examples_local/ex06_options.py) |
| 同时输出纯文本和 HTML | 对短片段分词一次，保存 token 列表，分别交给两个格式化器。 | [SQL 双格式输出](examples_local/ex02_more.py) |
| 统计代码中的关键字 | 按 `token_type in Keyword` 筛选，排除字符串和注释，再用 `Counter` 汇总。 | [JSON 统计报告](examples_local/ex05_compose.py) |
| 展示含中文或 emoji 的源码 | 输入是字节时指定源文件编码。生成 HTML 后可提取正文，核对字符是否完整。 | [Unicode 分词](examples_local/ex07_unicode.py) |

### 使用边界

语言已知时直接指定词法分析器。有文件名时可用 `get_lexer_for_filename()`，只有文本时可用 `guess_lexer()`。自动推断可能选错语言。若查找抛出 `ClassNotFound`，且目标是保留可读内容，可回退到 [`TextLexer()`](examples_local/ex03_edge.py)。

语法高亮允许处理不完整的代码。即使页面显示正常，也不能据此判断程序能否执行。需要验证语法或分析变量作用域时，应使用对应语言的解析器或编译器。
