# pyparsing 学习笔记

## 解决什么问题

pyparsing 把有语法的文本解析成 Python 程序能直接使用的数据。比如读配置项时，先识别键名、等号和值，再把值转成整数。用 Python 对象和运算符就能组合这些规则，无需另写语法文件。规则还可以复用，逐步扩展到带引号的字符串、嵌套括号或有优先级的算术表达式。

多数规则默认跳过前面的空格、制表符和换行。注释需要显式指定，例如用 `expr.ignore(pp.python_style_comment)` 跳过 `#` 注释。

## 从一条配置项看核心 API

```python
import pyparsing as pp

key = pp.Word(pp.alphas)
digits = pp.Word(pp.nums)
entry = key("key") + pp.Suppress("=") + digits("value")

result = entry.parse_string("size = 007", parse_all=True)
assert result.as_list() == ["size", "007"]
assert result.as_dict() == {"key": "size", "value": "007"}
assert result[1] == result["value"] == result.value == "007"
```

- `alphas` 和 `nums` 都是字符串，分别包含 ASCII 大小写字母和数字 `0` 到 `9`。`Word` 默认连续匹配一个或多个允许的字符。`Word("ab")` 也能匹配 `"baab"`，固定文本用 `Literal("ab")`。
- `+` 表示按顺序匹配。`Suppress("=")` 要求等号出现，但不把它放进结果。`digits("value")` 为结果命名。若希望得到整数 `7`，可把 `digits("value")` 换成 `pp.common.integer("value")`。
- `parse_string` 是表达式从 `ParserElement` 继承的方法。默认从开头匹配，允许剩余文本。因此 `digits.parse_string("12px")[0]` 得到 `"12"`，加上 `parse_all=True` 后会在 `p` 处抛出 `ParseException`。

## 公开 API 清单

顶层名称按 [包入口的 `__all__`](pyparsing/__init__.py) 整理，省略 `pp.` 前缀。另列常用对象方法，`expr` 表示解析表达式，`result` 表示解析结果。

### 构造匹配规则

| API | 用法 |
| --- | --- |
| `Word(init_chars, body_chars)`、`Char` | 分别匹配一串字符、单个字符。省略 `body_chars` 时首字符和后续字符使用同一集合。用 `min`、`max` 或 `exact` 限制 `Word` 长度。 |
| `alphas`、`nums`、`alphanums`、`hexnums`、`printables` | ASCII 字母、数字、字母与数字、十六进制数字、可打印的非空白字符。 |
| `identchars`、`identbodychars`、`alphas8bit`、`punc8bit`、`srange` | 标识符首字符与后续字符、扩展字母与标点。`srange("[a-f]")` 展开为 `"abcdef"`。 |
| `Literal`、`Keyword`、`CaselessLiteral`、`CaselessKeyword` | 固定文本或关键字。`Keyword("for")` 会检查边界，不能匹配 `"format"` 的开头。后两者忽略大小写。 |
| `Regex`、`CharsNotIn`、`White`、`CloseMatch`、`one_of` | 分别按正则、排除字符集、空白、允许的字符差异数或一组候选文本匹配。 |
| `QuotedString`、`quoted_string`、`sgl_quoted_string`、`dbl_quoted_string`、`unicode_string` | 自定义引号规则或使用现成表达式。`QuotedString` 默认去掉外层引号，`quoted_string` 保留引号。 |
| `StringStart`、`StringEnd`、`LineStart`、`LineEnd`、`WordStart`、`WordEnd` | 匹配文本、行或单词边界。前四者有现成实例 `string_start`、`string_end`、`line_start`、`line_end`。 |
| `AtStringStart`、`AtLineStart`、`GoToColumn`、`rest_of_line` | 要求规则从文本或行的起点开始、移到指定列、取本行剩余文本。 |
| `Empty`、`empty`、`NoMatch`、`Tag` | 空匹配及其实例、始终失败的规则、无需消耗输入即可添加的命名标记。 |

### 组合规则与组织结果

- `a + b`（`And`）依次匹配，表达式旁的普通字符串默认转为 `Literal`。`a - b` 在 `a` 成功后禁止回溯，`b` 失败会触发 `ParseSyntaxException`。
- `a | b`（`MatchFirst`）选第一个成功的分支，`a ^ b`（`Or`）选匹配最长的分支，`a & b`（`Each`）允许各项以任意顺序出现。
- `Opt`（别名 `Optional`）表示可选。`ZeroOrMore`、`OneOrMore` 可写成 `expr[...]`、`expr[1, ...]`。`expr[n]` 重复 n 次，`expr[m, n]` 重复 m 到 n 次。
- `DelimitedList(expr)` 默认用逗号分隔并丢弃分隔符。`counted_array` 从输入读取元素个数。`match_previous_literal` 和 `match_previous_expr` 用于匹配先前读到的内容。
- `FollowedBy(expr)` 检查后文能否匹配，`PrecededBy(expr)` 检查前文，`NotAny(expr)`（`~expr`）要求后文无法匹配。这三种检查都不消耗匹配内容。`SkipTo` 读取目标之前的文本。
- `Forward` 配合 `<<=` 定义递归规则。`nested_expr` 处理成对嵌套分隔符，`IndentedBlock` 处理缩进块，`infix_notation` 配合 `OpAssoc.LEFT` 或 `OpAssoc.RIGHT` 指定运算符优先级和结合方向。
- `Group` 保留子组，`ungroup` 取出单项，`Combine` 拼接文本，`Suppress` 或 `expr.suppress()` 丢弃匹配结果。`Dict`、`dict_of` 用于按键取值。`Located` 记录起止位置和结果，`original_text_for` 提取匹配的原文。

### 执行解析与读取结果

| 表达式方法 | 返回值与用途 |
| --- | --- |
| `expr.parse_string(text, parse_all=False)` | 从头解析，成功返回 `ParseResults`。校验整段输入时指定 `parse_all=True`。 |
| `expr.parse_file(file_or_filename, encoding="utf-8", parse_all=False)` | 读取路径或文件对象中的内容，再按字符串解析。 |
| `expr.matches(text, parse_all=True)` | 返回布尔值，默认检查整串。 |
| `expr.search_string(text)` | 在任意位置查找，把各次匹配汇总到一个 `ParseResults` 中。 |
| `expr.scan_string(text)` | 逐个产生 `(tokens, start, end)`，位置对应左闭右开区间。制表符默认展开，可用 `parse_with_tabs()` 保留。 |
| `expr.transform_string(text)`、`expr.split(text)` | 前者用解析结果替换匹配片段并返回新字符串，后者按匹配处分割并逐段产生字符串。 |

`expr("name")` 是 `expr.set_results_name("name")` 的简写，返回带结果名的副本。同名结果默认取最后一次，`expr("name*")` 收集所有匹配。`expr.set_name("名称")` 设置的是调试和错误消息中显示的规则名。

`ParseResults` 支持下标、切片和迭代。用 `"name" in result` 检查字段是否存在，用 `get()`、`keys()`、`values()`、`items()` 读取命名字段。`as_list()` 按顺序导出，`as_dict()` 只导出命名字段，`dump()` 同时显示两种视图。

### 转换、辅助规则与诊断

| 类别 | API |
| --- | --- |
| 解析动作 | `expr.set_parse_action()` 替换动作，`add_parse_action()` 追加动作，`add_condition()` 增加校验。可配合 `token_map`、`replace_with`、`remove_quotes`、`OnlyOnce`、`match_only_at_col`、`condition_as_parse_action`。 |
| 空白和注释 | `leave_whitespace()`、`ignore_whitespace()`、`set_whitespace_chars()` 控制空白处理。`ignore()` 可接收 `python_style_comment`、`c_style_comment`、`cpp_style_comment`、`java_style_comment`、`dbl_slash_comment`、`html_comment`。 |
| HTML 和 XML | `make_html_tags`、`make_xml_tags` 生成起止标签规则。`any_open_tag`、`any_close_tag` 匹配通用标签，`with_attribute`、`with_class` 筛选属性，`common_html_entity`、`replace_html_entity` 识别和替换实体。 |
| 预定义规则 | `common`（`pyparsing_common`）提供 `integer`、`signed_integer`、`real`、`number`、`identifier`、`iso8601_date` 等。`unicode`（`pyparsing_unicode`）按文字系统提供字符集，如 `pp.unicode.Chinese.alphas`，基类为 `unicode_set`。 |
| 异常与位置 | `ParseBaseException` 是 `ParseException` 和 `ParseFatalException` 的基类，`ParseSyntaxException` 属于后者。可查看异常的 `loc`、`lineno`、`col`、`explain()`。辅助函数有 `line`、`lineno`、`col`。旧式语法检查还定义了 `RecursiveGrammarException`。 |
| 测试与调试 | `expr.run_tests()`、`expr.set_debug()`、`expr.create_diagram()`（需可选依赖）、`testing`（`pyparsing_test`）、`autoname_elements`、`trace_parse_action`、`null_debug_action`、`show_best_practices`。 |
| 基类与配置 | `ParserElement`、`Token`、`PositionToken`、`ParseExpression`、`ParseElementEnhance`、`TokenConverter`。`ParserElement.enable_packrat()` 和 `ParserElement.enable_left_recursion()` 不能同时启用。 |
| 警告与包信息 | `PyparsingWarning`、`PyparsingDiagnosticWarning`、`PyparsingDeprecationWarning`、`__diag__`、`__compat__`、`__version__`、`__version_time__`、`__author__`。 |

<details>
<summary>旧版兼容名称</summary>

新代码优先使用上面的名称，例如用 `parse_string` 代替 `parseString`，用 `DelimitedList` 代替 `delimited_list` 或 `delimitedList`。包入口还保留以下旧名。

- `anyCloseTag`、`anyOpenTag`、`commonHTMLEntity`、`makeHTMLTags`、`makeXMLTags`、`replaceHTMLEntity`、`withAttribute`、`withClass`
- `cStyleComment`、`cppStyleComment`、`dblSlashComment`、`htmlComment`、`javaStyleComment`、`pythonStyleComment`
- `dblQuotedString`、`quotedString`、`sglQuotedString`、`unicodeString`、`lineEnd`、`lineStart`、`restOfLine`、`stringEnd`、`stringStart`
- `countedArray`、`dictOf`、`indentedBlock`、`infixNotation`、`locatedExpr`、`matchPreviousExpr`、`matchPreviousLiteral`、`nestedExpr`、`oneOf`、`opAssoc`、`originalTextFor`
- `conditionAsParseAction`、`matchOnlyAtCol`、`nullDebugAction`、`removeQuotes`、`replaceWith`、`tokenMap`、`traceParseAction`、`__versionTime__`

</details>

## 源码阅读入口

[README](README.rst) 用问候语演示基本流程。[core.py](pyparsing/core.py) 定义表达式和解析方法，[results.py](pyparsing/results.py) 实现结果访问。[helpers.py](pyparsing/helpers.py)、[actions.py](pyparsing/actions.py) 和 [common.py](pyparsing/common.py) 分别提供组合规则、解析动作和预定义表达式。[exceptions.py](pyparsing/exceptions.py) 定义解析错误及定位信息。

## 内部实现

### 规则如何组合成表达式

回到开头的 `entry = key("key") + pp.Suppress("=") + digits("value")`。构造规则时，[`ParserElement.__add__`](pyparsing/core.py#L1641) 把两个操作数放进一个 `And`。连续两个 `+` 先构造出嵌套的 `And`，解析输入时才按顺序调用各个子表达式。

- [ParserElement](pyparsing/core.py#L502) 保存每条规则的结果名 `resultsName`、解析动作列表 `parseAction`、空白字符集 `whiteChars` 和要忽略的表达式列表 `ignoreExprs`。调用 `digits("value")` 会[复制规则并给副本命名](pyparsing/core.py#L666)，原来的 `digits` 仍能复用。
- [ParseExpression](pyparsing/core.py#L4322) 用 `exprs` 列表保存多个子表达式，`And`、`MatchFirst` 和 `Or` 都继承它。[ParseElementEnhance](pyparsing/core.py#L5192) 用 `expr` 包装一个子表达式，`Suppress` 和 `Group` 通过这个结构改变输出。
- 首次解析时，[streamline()](pyparsing/core.py#L4411) 会把符合条件的同类嵌套节点合并。本例中，外层 `And` 的两个子节点变为三个并列节点。若内层 `And` 有自己的结果名、解析动作或调试设置，就会保留这一层。

### 一次匹配如何推进

[parse_string()](pyparsing/core.py#L1353) 先清空解析缓存，按需整理表达式，默认展开制表符，然后调用 `self._parse(instring, 0)`。各层通过整数 `loc` 传递当前字符位置。成功时，内部调用返回 `(下一位置, ParseResults)`，外部的 `parse_string()` 只返回结果。

默认的 [`_parseNoCache()`](pyparsing/core.py#L927) 按以下顺序处理一个节点。

1. 按需调用 `preParse()`，跳过指定的注释等内容及可忽略的空白，记下实际匹配起点。
2. 调用具体规则的 `parseImpl()`。例如 [Word](pyparsing/core.py#L3285) 会尝试把字符集和长度限制编译成正则，`Word(nums)` 得到 `[0-9]+`，从当前位置匹配。无法使用这条路径时，就逐字符检查首字符集和后续字符集。
3. 调用 `postParse()` 整理结果，再构造 `ParseResults`。允许执行动作时，依次调用注册的解析动作。动作返回新值会更新结果，返回 `None` 则保留当前结果。示例 05 的日期字符串就在这里转成了 `date` 对象。

用 `entry` 解析 `"size = 007"` 时，[And.parseImpl()](pyparsing/core.py#L4646) 把上一项的结束位置交给下一项，并用 `+=` 合并结果。下表的字符区间从 0 开始，右端不包含在内。

| 子表达式 | 传入的 `loc` | 跳过空白后的匹配区间 | 返回的下一位置 | 新增结果 |
| --- | --- | --- | --- | --- |
| `key("key")` | 0 | `[0, 4)` | 4 | `"size"` |
| `pp.Suppress("=")` | 4 | `[5, 6)` | 6 | 无 |
| `digits("value")` | 6 | `[7, 10)` | 10 | `"007"` |

[Suppress.postParse()](pyparsing/core.py#L6790) 返回空列表，已推进的位置仍然有效。若指定 `parse_all=True`，根表达式成功后还会跳过允许忽略的内容，再用 `StringEnd` 检查是否到达末尾。

### ParseResults 如何同时支持下标和字段名

[ParseResults](pyparsing/results.py#L82) 用列表、字典和集合支持不同的访问方式。注意区分**原文位置**和**结果下标**。上例的 `007` 从字符位置 7 开始，在结果列表中排第 2 个，下标为 1。

| 内部字段 | 结构和用途 |
| --- | --- |
| `_toklist` | 顺序列表，本例为 `["size", "007"]`。整数下标、切片和迭代从这里取值。 |
| `_tokdict` | 从字段名映射到一组 `_ParseResultsWithOffset(result, offset)` 记录。合并结果时，[`__iadd__`](pyparsing/results.py#L548) 根据已有列表长度调整偏移量，本例的 `value` 记录为 `("007", 1)`。 |
| `_all_names` | 需要收集全部匹配的字段名集合。[按名称读取](pyparsing/results.py#L248)时，普通字段取最后一次，集合中的字段返回包含历次结果的 `ParseResults`。 |

例如用 `pp.OneOrMore(digits("n"))` 解析 `"1 2"`，`result["n"]` 得到 `"2"`。改用 `digits("n*")` 后，`result["n"].as_list()` 得到 `["1", "2"]`。两种写法的顺序列表相同。

### 分支选择、回溯和扫描

- [MatchFirst](pyparsing/core.py#L4913)（`a | b`）从同一位置按顺序尝试，首个分支成功就返回。遇到 `ParseException` 就换下一支，若各分支都抛出该异常，则报告失败位置最靠后的那一个。
- [Or](pyparsing/core.py#L4750)（`a ^ b`）先用 `try_parse()` 试探各分支，通常跳过解析动作。它把成功的候选按结束位置从远到近排序，再正式匹配，允许校验动作淘汰候选。若 `a` 和 `b` 分别匹配 `<` 与 `<=`，输入 `<=` 时，`a | b` 取到 `<`，`a ^ b` 取到 `<=`。指定 `parse_all=True` 时，前者会因剩余的 `=` 报错，整串检查不会让 `MatchFirst` 重选分支。
- [`a - b`](pyparsing/core.py#L1706) 在 `And` 中插入停止回溯的标记。越过标记后的匹配错误会变成 [ParseSyntaxException](pyparsing/exceptions.py#L330)。它继承自 `ParseFatalException`，所以外层 `MatchFirst` 会立即抛出异常。
- [scan_string()](pyparsing/core.py#L1443) 在循环中尝试不同起点。普通匹配失败后从试探位置的下一个字符继续。示例 06 中，匹配 `123` 后默认从下标 3 继续，`overlap=True` 时从下标 1 继续。每产生一组结果就计数，达到 `max_matches` 时停止。

### 重复、嵌套与递归

- [`_MultipleMatch`](pyparsing/core.py#L5748) 先匹配一次，再循环追加，直到后续匹配失败、遇到 `stop_on` 或达到次数上限。若首次匹配就抛出 `ParseException`，`OneOrMore` 会向上传递异常，`ZeroOrMore` 会返回原位置和空结果。[DelimitedList](pyparsing/core.py#L5945) 将列表拆成首项和重复的“分隔符加下一项”，允许尾分隔符时再追加一个 `Opt`。
- [nested_expr() 的实现](pyparsing/helpers.py#L681) 用显式栈保存各层结果。遇到左括号就压入空的 `ParseResults`，遇到右括号就弹出当前层并并入父层。默认优先匹配引号字符串，所以引号里的括号不会改变层级。`(a (b c))` 最终导出为 `[["a", ["b", "c"]]]`。
- 开启左递归支持后，[Forward](pyparsing/core.py#L6357) 以 `(位置, 规则对象, 是否执行动作)` 为键保存当前最佳结果。首次递归先按失败处理，让基础分支有机会匹配，再反复使用上轮结果扩展。以 `E → E "+" 数字 | 数字` 为例，解析 `1+2+3` 时匹配终点依次从 1 推进到 3、5，无法再前进时结束。

### Packrat 如何避免重复匹配

调用 `ParserElement.enable_packrat()` 会把 `_parse` 切换到 [`_parseCache()`](pyparsing/core.py#L1110)。缓存键为 `(表达式对象, 输入字符串, loc, callPreParse, do_actions)`，后两个标志区分是否预处理、是否执行解析动作。缓存既保存成功结果，也保存解析异常。命中时返回结果的浅拷贝或重新抛出异常。

例如令 `word = pp.Word(pp.alphas)`，用 `(word + "!") | (word + "?")` 匹配 `abc?`。第一支读完 `abc` 后期望 `!`，却遇到 `?`。第二支复用同一个 `word` 对象，就能直接取回第一次匹配的结果，相关解析动作也不会重跑。默认缓存容量为 128 项，[按先进先出淘汰](pyparsing/util.py#L107)。新一次 `parse_string()` 会清空缓存。Packrat 和左递归支持默认都关闭，二者互斥。

## 示例 01 · 解析简单配置项

[ex01_basic.py](examples_local/ex01_basic.py) 用 `pp.Word(pp.alphas) + "=" + pp.Word(pp.nums)` 匹配键名、等号和数字。两次输入只改变了等号两侧的空格。

在项目根目录运行 `python3 -B -S examples_local/ex01_basic.py`，实际输出如下。

```text
size = 007 -> ['size', '=', '007']
size=007 -> ['size', '=', '007']
```

两次结果相同，因为规则之间的空格默认会被跳过。这里直接写 `"="`，所以结果保留等号。`Word(pp.nums)` 返回字符串，`"007"` 的前导零也保留下来。

## 示例 02 · 解析二维或三维坐标

[ex02_more.py](examples_local/ex02_more.py) 把配置项的值扩展为坐标列表。用 `pp.DelimitedList(pp.common.signed_integer, min=2, max=3, allow_trailing_delim=True)` 匹配两个或三个整数，允许末尾多一个逗号。`signed_integer` 接受正负号，并把 `007` 转为整数 `7`。

`pp.Suppress("=")` 和 `DelimitedList` 分别去掉等号和分隔逗号。给键名和坐标列表分别命名为 `key` 和 `coords` 后，就能用 `result.as_dict()` 导出这两个字段。

在项目根目录运行 `python3 -B -S examples_local/ex02_more.py`，实际输出如下。

```text
point = 007, 12 -> {'key': 'point', 'coords': [7, 12]}
offset = -3, 4, 5, -> {'key': 'offset', 'coords': [-3, 4, 5]}
```

边界验证中，`point = 7` 因为少于两项而失败。`point = 1, 2, 3, 4` 也会失败，因为 `max=3` 限制了读取的项数，`parse_all=True` 会检查到剩余的第四项。

## 示例 03 · 空输入、特殊字符和解析异常

[ex03_edge.py](examples_local/ex03_edge.py) 要求配置项的值用双引号包围。每条输入单独解析，捕获 `pp.ParseException` 后打印行号、列号和原因，再继续下一条。输入用 `repr` 格式显示，方便看清空格和换行。

在项目根目录运行 `python3 -B -S examples_local/ex03_edge.py`，实际输出如下。

```text
'' -> ParseException（第 1 行，第 1 列） Expected key
'   ' -> ParseException（第 1 行，第 4 列） Expected key
'tag = ""' -> {'key': 'tag', 'value': ''}
'tag = "蓝色, #1 = A" # 注释' -> {'key': 'tag', 'value': '蓝色, #1 = A'}
'tag = "say ""hi"""' -> {'key': 'tag', 'value': 'say "hi"'}
'tag =' -> ParseException（第 1 行，第 6 列） Expected quoted value
'tag = "unfinished' -> ParseException（第 1 行，第 7 列） Expected quoted value
'tag = "ok"\nextra' -> ParseException（第 2 行，第 1 列） Expected end of text
```

- 空输入缺少键名。三个空格会被跳过，所以错误位置在第 4 列。`tag = ""` 则是完整的配置项，值为空字符串。
- `QuotedString('"', esc_quote='""')` 保留引号内的中文、标点和 `#`，并把成对的双引号还原成一个。`ignore(pp.python_style_comment)` 跳过引号外的注释。
- 缺值时，错误指向等号之后。引号未闭合时，错误指向起始引号。最后一例中，`parse_all=True` 让第二行多出的 `extra` 触发异常。

## 示例 04 · 生成办公用品补货清单

[ex04_real.py](examples_local/ex04_real.py) 读取脚本内的四条模拟库存记录，计算每种商品需要订几箱。例如 `"A4 复印纸" stock=3 target=10 pack=5` 表示现有 3 件，目标库存 10 件，每箱 5 件。缺口为 7 件，只能整箱采购，所以要订 2 箱。

`QuotedString` 读取含空格的商品名。`field()` 用 `Suppress` 略去字段名和等号，再把整数保存到对应的命名字段。每箱件数必须大于零，因此只给 `pp.common.integer` 的副本添加 `add_condition()` 校验，现有库存仍可为零。

在项目根目录运行 `python3 -B -S examples_local/ex04_real.py`，实际输出如下。

```text
办公用品补货清单
A4 复印纸：缺 7 件，每箱 5 件，订 2 箱
中性笔：缺 24 件，每箱 8 件，订 3 箱
合计 2 种商品，共 5 箱
```

文件夹库存刚好达到目标，订书机库存超过目标，两者都无需补货。中性笔缺 24 件，刚好订满 3 箱。

## 示例 05 · 用 datetime 计算到货日期并输出 JSON

[ex05_compose.py](examples_local/ex05_compose.py) 解析模拟采购记录。例如 `"A4 复印纸" 2027-12-30 +3d` 表示 12 月 30 日下单，运输需要 3 个自然日。

1. `pyparsing` 用 `QuotedString` 读取商品名，用 `pp.common.integer` 读取天数。把 `pp.common.convert_to_date()` 设为日期规则的解析动作，就能直接得到 `datetime.date` 对象。
2. 将下单日期加上 `timedelta(days=item.days)`，由标准库处理跨年和闰日。
3. 用 `isoformat()` 把日期转成字符串，再用 `json.dumps(..., ensure_ascii=False, indent=2)` 输出保留中文的 JSON。

在项目根目录运行 `python3 -B -S examples_local/ex05_compose.py`，实际输出如下。

```json
[
  {
    "商品": "A4 复印纸",
    "下单日期": "2027-12-30",
    "运输天数": 3,
    "预计到货日期": "2028-01-02"
  },
  {
    "商品": "中性笔",
    "下单日期": "2028-02-28",
    "运输天数": 2,
    "预计到货日期": "2028-03-01"
  }
]
```

第二条记录从 2028 年 2 月 28 日算起，经过 2 月 29 日，预计 3 月 1 日到货。

## 示例 06 · 扫描重叠的三位数字

[ex06_options.py](examples_local/ex06_options.py) 用 `pp.Word(pp.nums, exact=3)` 每次匹配恰好三个连续数字，再对同一串文本使用三种 `scan_string()` 设置。输出中的三元组依次是匹配文本、起始下标和结束下标，范围与 Python 切片 `text[start:end]` 一致。

在项目根目录运行 `python3 -B -S examples_local/ex06_options.py`，实际输出如下。

```text
输入 '12345-6789'
默认扫描 -> [('123', 0, 3), ('678', 6, 9)]
overlap=True -> [('123', 0, 3), ('234', 1, 4), ('345', 2, 5), ('678', 6, 9), ('789', 7, 10)]
overlap=True, max_matches=2 -> [('123', 0, 3), ('234', 1, 4)]
```

- 默认扫描匹配到 `123` 后，从下标 3 继续。连字符前只剩 `45`，所以下一次匹配是 `678`。
- `overlap=True` 允许相邻匹配共用字符。匹配到 `123` 后，从下标 1 就能找到 `234`，总共找到 5 组。
- 加上 `max_matches=2` 后，生成器返回前两组就停止。每组的长度仍由 `exact=3` 决定。

## 示例 07 · 解析中文库存记录

[ex07_unicode.py](examples_local/ex07_unicode.py) 先用两套字符集匹配同一个词，再从一行混用全角和半角字符的文本中提取商品、数量和单位。

在项目根目录运行 `python3 -B -S examples_local/ex07_unicode.py`，实际输出如下。

```text
Word(pp.alphas) 匹配 '复印纸' -> False
Word(pp.unicode.Chinese.alphas) 匹配 '复印纸' -> True
输入 'A4复印纸：１２包，中性笔: 8支, 文件夹：３个'
{'商品': 'A4复印纸', '数量': 12, '单位': '包'}
{'商品': '中性笔', '数量': 8, '单位': '支'}
{'商品': '文件夹', '数量': 3, '单位': '个'}
```

- `pp.alphas` 只包含 ASCII 字母。`han = pp.unicode.Chinese.alphas` 提供中文字符集，`pp.Word(han)` 可匹配连续汉字。它按字符匹配，无法自动划分中文词语。
- `pp.Word(han + pp.alphas, han + pp.alphanums)` 允许商品名以汉字或英文字母开头，后续还可出现数字，所以能完整读出 `A4复印纸`。
- `pp.nums` 只含半角数字。这里用 `pp.Regex(r"\d+")` 匹配 Unicode 十进制数字，再用 `pp.token_map(int)` 把全角的 `１２` 转成整数 `12`。
- `pp.one_of(": ：")` 和 `pp.one_of(", ，")` 分别列出两种冒号和逗号。`DelimitedList` 按逗号分隔条目，`Group` 让每件商品保留各自的命名字段。
