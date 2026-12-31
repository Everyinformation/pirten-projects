# parse 学习笔记

## 第 1 步 · parse 解决什么问题

`str.format()` 把值填入模板，`parse` 则从格式已知的文本中提取值。它支持 Python 格式字符串的部分语法，能在匹配时把字段转成整数、日期等类型，适合读取结构固定的日志或命令输出。

```python
import parse

r = parse.parse("{} items={count:d}", "batch items=12")
assert r[0] == "batch"          # 匿名字段，保留字符串
assert r["count"] == 12         # 命名字段，转为整数
assert r.spans["count"] == (12, 14)
```

## 公开 API

| 模块函数 | 何时使用 | 默认返回值 |
| --- | --- | --- |
| `parse(format, string, extra_types=None, evaluate_result=True, case_sensitive=False)` | 模板必须匹配整个字符串 | `Result`，不匹配时为 `None` |
| `search(format, string, pos=0, endpos=None, extra_types=None, evaluate_result=True, case_sensitive=False)` | 在指定范围内找第一处匹配 | `Result`，找不到时为 `None` |
| `findall(format, string, pos=0, endpos=None, extra_types=None, evaluate_result=True, case_sensitive=False)` | 从左到右找出所有互不重叠的匹配 | 逐个产出 `Result` 的迭代器，无匹配时为空 |
| `compile(format, extra_types=None, case_sensitive=False)` | 多次使用同一模板 | 可复用的 `Parser`，提供 `.parse()`、`.search()`、`.findall()`，调用时省去模板 |
| `with_pattern(pattern, regex_group_count=None)` | 为自定义转换函数指定匹配规则 | 装饰器 |

- 默认忽略大小写，传入 `case_sensitive=True` 可区分大小写。`search` 和 `findall` 的范围是 `[pos, endpos)`，默认搜索到字符串末尾。
- `Result.fixed` 是按出现顺序排列的匿名字段元组，`Result.named` 是命名字段字典。`Result.spans` 用匿名字段索引或字段名记录原文中的 `(起点, 终点)`，不含终点。
- 前三个函数传入 `evaluate_result=False` 后，每次匹配成功会得到 `Match`，调用 `match.evaluate_result()` 才执行转换并生成 `Result`。
- `from parse import *` 导出 `parse`、`search`、`findall` 和 `with_pattern`。为避免覆盖 Python 内置的 `compile`，可用 `import parse` 后的 `parse.compile(...)`。

## 字段与类型转换

`{}` 和 `{name}` 默认提取非空字符串，并尽量少匹配字符。`{:d}` 和 `{count:d}` 在冒号后指定类型。要匹配字面花括号，模板中写 `{{` 和 `}}`。

| 类型标记 | 匹配内容 | Python 结果 |
| --- | --- | --- |
| `l`、`w` | `l` 使用 `[A-Za-z]+`，`w` 使用 `\w+`，可匹配汉字、数字和下划线 | `str` |
| `W`、`s`、`S`、`D` | 依次为非单词字符、空白、非空白、非数字 | `str` |
| `d`、`n` | `d` 用 `[0-9]` 匹配十进制数字，也识别 `0b`、`0o`、`0x` 前缀。`n` 匹配以逗号或点分隔千位的整数 | `int` |
| `b`、`o`、`x` / `X` | 二进制、八进制、十六进制整数 | `int` |
| `f`、`e` / `E`、`g` / `G` | 定点数、科学计数法、通用数字格式 | `float` |
| `%` | 百分数，如 `25%` 转为 `0.25` | `float` |
| `F` | 十进制小数 | `decimal.Decimal` |
| `ti`、`te`、`tg`、`ta` | ISO 8601、邮件日期、日/月/年、月/日/年 | `datetime.datetime` |
| `tc`、`th`、`ts` | `ctime`、HTTP 日志、系统日志时间戳 | `datetime.datetime` |
| `tt` | 仅时间 | `datetime.time` |
| `%Y-%m-%d`、`%H:%M` 等 | 按支持的 `strptime` 指令解析日期、时间或两者的组合 | `date`、`time` 或 `datetime` |

### 自定义类型

四个解析入口都接受 `extra_types` 字典，将类型名映射到接收字段文本的转换函数。函数返回值会写入结果，同名类型可覆盖内置转换。

```python
import parse

@parse.with_pattern(r"yes|no")
def yes_no(text):
    return text.lower() == "yes"

p = parse.compile("ready={flag:YesNo}", extra_types={"YesNo": yes_no})
assert p.parse("ready=YES")["flag"] is True
assert p.parse("ready=maybe") is None
```

若自定义正则包含捕获组，用 `regex_group_count` 指明组数，确保后续匿名字段的索引正确。匹配成功后，转换函数抛出的异常会向外传播。

## 第 2 步 · 基本用法

在项目根目录运行 [ex01_basic.py](examples_local/ex01_basic.py)。

```bash
python3 -I -B -S examples_local/ex01_basic.py
```

模板 `{} items={count:d}` 用 `{}` 提取批次名称，用 `{count:d}` 把数量转换成整数。`batch items=12` 匹配成功，换成 `batch items=many` 后，`many` 不符合整数格式，整次解析返回 `None`。

实际输出

```text
解析结果 <Result ('batch',) {'count': 12}>
匿名字段 batch
命名字段 12 int
数量不匹配 None
```

## 第 3 步 · 用 search 限定搜索范围

在项目根目录运行 [ex02_more.py](examples_local/ex02_more.py)。

```bash
python3 -I -B -S examples_local/ex02_more.py
```

用模板 `items={count:d}` 搜索 `items=3 | ITEMS=12 | items=25`。`search()` 只返回搜索范围内的第一个匹配，默认忽略大小写。

将 `pos` 设为第二项的起点，`endpos` 设为第三项的起点。范围 `[pos, endpos)` 不含第三项，因此默认能匹配 `ITEMS=12`，开启 `case_sensitive=True` 后找不到匹配。保留 `pos` 和大小写限制，省略 `endpos`，就能继续找到 `items=25`。

实际输出

```text
全文首次匹配 3
只查中间一项 12
只查中间一项，区分大小写 None
从中间查到末尾，区分大小写 25
```

## 第 4 步 · parse 的边界情况

在项目根目录运行 [ex03_edge.py](examples_local/ex03_edge.py)。

```bash
python3 -I -B -S examples_local/ex03_edge.py
```

- 空模板能匹配**空字符串**，得到没有字段的 `Result`。匿名字段 `{}` 至少要匹配一个字符，因此同样的输入会返回 `None`。
- 要匹配**字面花括号**，可以在模板中双写它们。例如，`{{items={count:d}}}` 能从 `{items=12}` 中提取整数 `12`。
- 解析日期时，**格式不匹配**和**转换失败**有不同的结果。模板 `{day:%Y-%m-%d}` 无法匹配使用斜杠的 `2023/02/28`，返回 `None`。`2023-02-29` 的格式匹配成功，但 2023 年是平年，日期转换时会抛出 `ValueError`。示例捕获该异常并打印异常类型。

实际输出

```text
空模板匹配空输入 <Result () {}>
匿名字段匹配空输入 None
花括号内的数量 12
日期分隔符不符 None
日期不存在 ValueError
```

## 第 5 步 · 汇总批处理任务日志

在项目根目录运行 [ex04_real.py](examples_local/ex04_real.py)。脚本内置四行虚构日志，无需外部文件。

```bash
python3 -I -B -S examples_local/ex04_real.py
```

示例调用 `parse.compile(..., case_sensitive=True)`，逐行匹配 `job={job:w} status={status:w} elapsed={ms:d}ms`。模板中的 `job=`、`status=`、`elapsed=` 和 `ms` 都区分大小写。例如，`job=build_index status=FAIL elapsed=45ms` 会把 `build_index` 加入失败列表，并将整数 `45` 计入累计耗时。

只统计状态为 `OK` 或 `FAIL` 且耗时非负的有效记录。样本中 `archive` 的耗时写成了 `?ms`，因此整行跳过。其余三项任务的耗时相加为 `120 + 45 + 235 = 400` 毫秒。

实际输出

```text
成功 2 项，失败 1 项
失败任务 build_index
累计耗时 400 ms
跳过无效日志 1 行
```

## 第 9 步 · 结合 csv、parse 和 Counter 汇总订单

在项目根目录运行 [ex05_compose.py](examples_local/ex05_compose.py)。

```bash
python3 -I -B -S examples_local/ex05_compose.py
```

1. `io.StringIO` 把三行虚构订单放进内存中的文本流。`csv.DictReader` 按表头读取每行，保留引号内的逗号，因此第一行的 `items` 字段是完整的 `铅笔×2, 笔记本×1`。
2. `parse.findall("{item:w}×{qty:d}", row["items"])` 只提取符合模板的片段，跳过未匹配的文本。第一笔订单得到铅笔 2 件、笔记本 1 件。
3. `collections.Counter` 按商品名累加件数，再用 `most_common()` 按件数从多到少输出。铅笔在两笔订单中分别出现 2 件和 3 件，合计 5 件。

实际输出

```text
铅笔 5 件
笔记本 3 件
橡皮 2 件
合计 10 件
```

## 第 10 步 · 延迟转换与正则捕获组计数

在项目根目录运行 [ex06_options.py](examples_local/ex06_options.py)。

```bash
python3 -I -B -S examples_local/ex06_options.py
```

示例用模板 `delay={delay:Duration} retries={:d}` 匹配两条重试日志，只读取最后一条的延迟和重试次数。

- `evaluate_result=False` 让 `findall()` 逐个返回 `Match`。即使已收集两条匹配，转换函数也还没执行。调用 `matches[-1].evaluate_result()` 后，只有第二条的 `3s` 被转换为 `3000` 毫秒。
- 自定义类型 `Duration` 的正则 `\d+(ms|s)` 含一个捕获组 `(ms|s)`。在 `@parse.with_pattern` 中指定 `regex_group_count=1`，解析器就能正确定位后面的匿名字段 `{:d}`，用 `result[0]` 取得重试次数。

实际输出

```text
匹配 2 条，已调用转换函数 0 次
实际转换的时长 ['3s']
最后一条记录的延迟为 3000 毫秒，重试 1 次
```

## 内部实现

第 12 步沿用 [ex06 的重试日志](examples_local/ex06_options.py)，跟踪两个字段如何变成一个 `Result`。核心是 [`Parser`](parse/__init__.py#L427)。它把模板翻译成正则表达式，同时记录每个字段对应哪个捕获组、如何转换。匹配成功后，解析器根据这些记录组装结果。

### 从模板生成正则表达式

1. [模块入口](parse/__init__.py#L983) `parse()`、`search()`、`findall()` 每次都创建一个 `Parser`，再调用同名方法。`compile()` 直接返回这个对象，方便多次复用同一模板。
2. 构造时，[`_generate_expression()`](parse/__init__.py#L626) 用 `PARSE_RE.split()` 拆分模板。普通文本中的正则特殊字符由 `REGEX_SAFETY` 转义，`{{` 和 `}}` 分别匹配字面花括号。各片段最后拼成字符串 `_expression`。
3. [`_handle_field()`](parse/__init__.py#L667) 在第一个冒号处分开字段名和格式说明。无格式的字段使用 `.+?`，先取一个字符，后续匹配失败时再尝试扩展。有格式说明时，[`extract_format()`](parse/__init__.py#L366) 拆出对齐、宽度、精度和类型等信息。解析器优先查找 `extra_types`，再选用内置规则。

### 字段和捕获组如何对应

| `Parser` 的内部属性 | 记录的内容 | 用途 |
| --- | --- | --- |
| `_group_index` | 已分配的捕获组总数，包括字段内部的组 | 确定下一个字段在 `m.groups()` 中从零开始的索引 |
| `_fixed_fields`、`_named_fields` | 匿名字段的索引列表、命名字段的正则组名列表 | 只提取模板字段，跳过辅助捕获组 |
| `_name_to_group_map`、`_group_to_name_map` | 原字段名与正则组名之间的双向映射 | 生成合法组名，并在返回结果时还原原名 |
| `_name_types` | 每个命名字段首次出现时的完整格式说明 | 检查重复字段的格式是否一致 |
| `_type_conversions` | 以匿名字段索引或正则组名为键的转换函数字典 | 匹配成功后按字段调用转换函数 |

重复的命名字段使用正则反向引用。例如 `{n:d}/{n:d}` 的第二个字段生成 `(?P=n)`，直接匹配第一次捕获的文本。因此解析 `01/01` 时，`result.named` 为 `{"n": 1}`，而 `01/1` 在整数转换前就匹配失败。若写成 `{n:d}/{n:w}`，解析器在构造时就会抛出 `RepeatedNameError`。

### 按需编译和迭代匹配

[`_match_re` 和 `_search_re`](parse/__init__.py#L466) 首次使用时分别编译并缓存完整正则。两者都启用 `re.DOTALL`，让点号也能匹配换行符，默认还启用 `re.IGNORECASE`。

- `parse()` 用 `\A` 和 `\Z` 限定整串的起点和终点，再调用 `match()`。
- `search()` 在 `[pos, endpos)` 范围内调用无首尾限定的 `search()`，返回第一处匹配。
- `findall()` 返回 [`ResultIterator`](parse/__init__.py#L952)。每次 `next()` 才搜索一次，成功就将 `pos` 更新为 `m.end()`，找不到则抛出 `StopIteration`。这样可以逐条处理日志。若模板能匹配空串，游标可能停在原处，迭代时应避免这类模板。

### 从捕获组得到结果

解析器调用转换函数时传入字段文本和原始正则匹配对象 `m`。例如，内置的 [`date_convert()`](parse/__init__.py#L180) 会读取 `m.groups()` 中的日期、时间和时区分组。对于只接收文本的自定义函数，解析器用 [`convert_first`](parse/__init__.py#L101) 包装它，只转交第一个参数。

沿用模板 `delay={delay:Duration} retries={:d}`。对整段日志 `delay=250ms retries=2 | delay=3s retries=1` 执行查找时，第二次匹配的 `m.groups()` 是 `('3s', 's', '1')`。

| 元组索引 | 捕获文本 | 处理方式 |
| --- | --- | --- |
| 0 | `'3s'` | 命名组 `delay`，交给自定义函数转成 `3000` 毫秒 |
| 1 | `'s'` | 时长正则内部的单位组，由 `regex_group_count=1` 计入组数，不单独输出 |
| 2 | `'1'` | 唯一的匿名字段，由 `int_convert` 转成整数 `1` |

此时 `_fixed_fields == [2]`，`_named_fields == ['delay']`。[`Parser.evaluate_result()`](parse/__init__.py#L591) 按这两个列表从 `m.groups()` 和 `m.groupdict()` 取值并转换。第三个捕获组因此成为第一个匿名结果 `result[0]`。计算位置时，正则组号从 1 开始，所以匿名字段使用 `m.span(2 + 1)`。

```text
result.fixed  = (1,)
result.named  = {'delay': 3000}
result.spans  = {'delay': (30, 32), 0: (41, 42)}
```

`spans` 记录原文中的半开区间，所以 `(30, 32)` 指向转换前的 `3s`。若字段名包含方括号，[`_expand_named_fields()`](parse/__init__.py#L567) 会把 `job[id]` 展开成嵌套字典，`spans` 仍用原名 `job[id]` 作键。

默认匹配成功就执行转换。设置 `evaluate_result=False` 后，[`Match`](parse/__init__.py#L936) 先保存解析器和原始正则匹配对象，调用 `match.evaluate_result()` 时才执行上述步骤。这样，ex06 虽然找到了两条日志，却只对最后一条调用了时长转换函数。

## 第 13 步 · 中文字段与全角数字

在项目根目录运行 [ex07_unicode.py](examples_local/ex07_unicode.py)。

```bash
python3 -I -B -S examples_local/ex07_unicode.py
```

示例解析 `📦商品：乌龙茶，数量：１２`。模板中的 `{商品:w}` 用中文作字段名，类型 `w` 对应的正则 `\w+` 能匹配汉字。内置类型 `d` 的十进制分支使用 `[0-9]`，遇到全角数字 `１２` 时整条记录匹配失败。

第二次解析用 `@parse.with_pattern(r"\d+")` 和 `extra_types` 注册自定义类型 `数字`。Python 的正则 `\d+` 可以匹配全角十进制数字，随后 `int("１２")` 得到整数 `12`。

`result.spans` 使用 Python 字符串的 Unicode 码点索引。开头的 `📦` 占一个位置，所以商品名从索引 4 开始。用 `text[11:13]` 仍能取回转换前的 `１２`。

实际输出

```text
内置 d 匹配全角数字 None
解析结果 {'商品': '乌龙茶', '数量': 12}
商品原文 [4:7] = 乌龙茶
数量原文 [11:13] = １２
```

## 常见坑

| 现象 | 原因与处理 |
| --- | --- |
| `parse.search("items={:d}", "items=12件")` 仍能提取 `12` | `search()` 允许匹配子串。像 ex04 那样校验整行时，用 `parse()` 并检查返回值是否为 `None`。 |
| `parse.search("商品={}", "商品=乌龙茶")` 只取到 `乌` | `{}` 尽可能少匹配字符，搜索时末尾的字段只需一个字符就能匹配成功。这个例子用 `商品={:w}` 可以取到 `乌龙茶`。 |
| 默认用 `status={:w}` 匹配 `STATUS=ok`，得到小写的 `ok` | 忽略大小写只影响匹配，捕获值保留原文的大小写。若要接受不同写法，可在比较前调用 `.upper()`。ex04 明确要求状态值为 `OK` 或 `FAIL`。 |
| 日期解析有时返回 `None`，有时抛出 `ValueError` | ex03 中斜杠分隔的日期不符合模板，平年的 2 月 29 日在转换时出错。若像 ex06 那样延迟转换，应在调用 `evaluate_result()` 时处理转换异常。 |
| 订单汇总少算了商品 | ex05 用 `findall()` 处理 `尺子×?, 画笔×2` 时只统计画笔。要报告无效项，可先拆分明细，再逐项用 `parse()` 检查。 |
| 自定义类型后面的匿名字段取值错位 | ex06 的时长单位占一个捕获组，应指定 `regex_group_count=1`。也可把单位分组改成非捕获组 `(?:...)` 并省略计数参数。 |
| `{:d}` 无法匹配全角数字 `１２` | 按 ex07 的写法注册使用 `\d+` 的自定义类型并调用 `int()`。如需保留原始写法，可按 `result.spans` 切片。 |

## 第 16 步 · 本地测试与示例运行汇总

在项目根目录使用 Python 3.12.3 离线运行，已核实导入的是当前目录的 `parse/__init__.py`（1.22.4）。本次没有失败，无需修复。

| 检查范围 | 结果 |
| --- | --- |
| `test_local.py` | 37 个测试方法全部通过，无跳过 |
| `examples_local/` 下的 ex01 至 ex07 | 7 个脚本均正常退出，标准输出与各节记录逐字一致 |
| `tests/test_*.py` | 189 个用例通过，1 个按 Python 版本条件跳过 |
| `doctest` | 源码中的 4 个示例和 README 中的 62 个示例全部通过 |

本机未安装 `pytest`，仓库的 `tests/test_*.py` 用例通过临时的标准库兼容脚本执行。`test_too_many_fields` 检查旧版 Python 的正则命名组数量限制，Python 3.5 起已移除该限制。

在项目根目录复跑本地单元测试和七个示例可用以下命令。

```bash
python3 -E -B -S -m unittest -v test_local
for script in examples_local/ex*.py; do
    python3 -I -B -S "$script"
done
```
