# Tomli-W 学习笔记

## 第 1/17 步：库的用途与公开 API

### 解决什么问题

Tomli-W 把 Python 中以字符串为键的映射（如 `dict`）序列化为 TOML 1.0.0 文档。生成配置时，可以直接获取 TOML 文本，也可以写入文件。它只负责写入。示例中需要读回 TOML 的脚本（`ex04`、`ex05`、`ex07`）使用 Python 3.11 起提供的标准库 `tomllib`。

### 公开 API

`src/tomli_w/__init__.py` 的 `__all__` 只列出两个函数，均在 `_writer.py` 中实现。

| 函数签名 | 用途 |
| --- | --- |
| `tomli_w.dumps(obj, /, *, multiline_strings=False, indent=4) -> str` | 返回完整的 TOML 字符串。 |
| `tomli_w.dump(obj, fp, /, *, multiline_strings=False, indent=4) -> None` | 将 TOML 分块编码为 UTF-8，写入已打开的二进制流 `fp`（如以 `"wb"` 模式打开的文件），返回 `None`。 |

`obj` 和 `fp` 只能按位置传入。两个函数都接受以下仅限关键字的选项。

- `multiline_strings` 默认为 `False`，此时转义换行符以保留原始换行序列。设为 `True` 时，含 `\n` 的字符串值使用三引号，并将 `\r\n` 统一为 `\n`。
- `indent`（默认 `4`）指定数组内容每层缩进的空格数，允许为零，负数会引发 `ValueError`。

包还提供版本属性 `tomli_w.__version__`，当前值为 `"1.2.0"`。

## 第 2/17 步：基本用法

[`ex01_basic.py`](examples_local/ex01_basic.py) 用 `tomli_w.dumps(config)` 将字典转换成 TOML 文本。这个非空字典的输出自带末尾换行，所以用 `print(..., end="")` 避免多打印一个空行。空字典的情况见第 4 步。

在项目根目录运行 `python3 -B examples_local/ex01_basic.py`，实际输出如下。

```toml
title = "Demo"
enabled = true
retries = 3
```

## 第 3/17 步：用 `dump` 写入二进制流

[`ex02_more.py`](examples_local/ex02_more.py) 调用 `tomli_w.dump(config, buffer, indent=2, multiline_strings=True)`，将 TOML 写入内存中的 `BytesIO`。用 `buffer.getvalue().decode("utf-8")` 取得文本。

在项目根目录运行 `python3 -B examples_local/ex02_more.py`，实际输出如下。

```toml
description = """
本地预览
自动刷新"""
formats = [
  "html",
  "pdf",
]
```

`indent=2` 让数组元素缩进两个空格，`multiline_strings=True` 让含换行符的描述以三引号形式跨行显示。脚本只写入并打印配置。另用 `tomllib.loads` 解析打印的文本，结果与原字典一致。

## 第 4/17 步：空输入、特殊字符和异常输入

在项目根目录运行 [`ex03_edge.py`](examples_local/ex03_edge.py)（`python3 -B examples_local/ex03_edge.py`），实际输出如下。

```text
空字典的输出 ''
"log.message" = "打开 \"demo\"\n目录 docs\\draft"
TypeError Object of type 'NoneType' is not TOML serializable
```

- `dumps({})` 返回空字符串。第一行的两个单引号来自 `repr()`，方便看清结果。
- `"log.message"` 的引号让点号保留在键名中。值中的双引号、换行符和反斜杠都被转义。用 `tomllib.loads()` 解析第二行，得到的字典与输入一致。
- TOML 没有表示 `None` 的值。传入 `{"timeout": None}` 时，`dumps` 抛出 `TypeError`，示例捕获并打印了异常。

## 第 5/17 步：为 mdBook 项目生成构建配置

[`ex04_real.py`](examples_local/ex04_real.py) 每次运行生成一份 `book.toml` 配置。默认生成预览配置，允许 mdBook 自动创建缺失的章节文件。加上 `--release` 后生成发布配置，关闭自动创建选项，并将构建目录切换到 `public`。

在项目根目录运行 `python3 -B examples_local/ex04_real.py`，得到预览配置。

```toml
[book]
title = "项目手册"
language = "zh-CN"
src = "docs"

[build]
build-dir = "preview"
create-missing = true
```

运行 `python3 -B examples_local/ex04_real.py --release`，得到发布配置。

```toml
[book]
title = "项目手册"
language = "zh-CN"
src = "docs"

[build]
build-dir = "public"
create-missing = false
```

两次运行都用 `tomli_w.dump` 写入临时目录中的 `book.toml`，再用 Python 3.11+ 的 `tomllib.load` 读回，结果均与原字典一致。脚本打印文件内容后自动清理临时目录，未调用 mdBook 构建网站。

## 第 9/17 步：将 JSON 校准参数转换为 TOML

[`ex05_compose.py`](examples_local/ex05_compose.py) 用 `json.loads` 读取示例配置，用 `tomli_w.dumps` 生成 TOML，再用 Python 3.11+ 的 `tomllib.loads` 读回核对。两次解析均指定 `parse_float=Decimal`，直接将小数读为标准库 `decimal.Decimal` 对象。

在项目根目录运行 `python3 -B examples_local/ex05_compose.py`，实际输出如下。

```toml
[calibration]
gain = 1.0000000000000001
offset = -0.00250
```

读回的参数与原配置一致。对照验证发现，默认的 `json.loads` 会把这里的 `gain` 舍入为 `1.0`。使用 `Decimal` 后，输出保留了 `gain` 的最后一位和 `offset` 的末尾零。

## 第 10/17 步：零缩进与多行字符串

[`ex06_options.py`](examples_local/ex06_options.py) 用两组参数序列化同一份配置。输入中 `note` 的两行用 `\r\n`（CRLF）分隔。在项目根目录运行 `python3 -B examples_local/ex06_options.py`，实际输出如下。

```text
--- 默认参数 ---
formats = [
    "html",
    "pdf",
]
steps = [
    { note = "检查配置\r\n生成文档" },
]

--- indent=0, multiline_strings=True ---
formats = [
"html",
"pdf",
]

[[steps]]
note = """
检查配置
生成文档"""
```

- `indent=0` 去掉了 `formats` 数组元素前的空格，仍然每行写一个元素。
- `multiline_strings=True` 让 `note` 使用三引号跨行显示。Tomli-W 检测到表内出现实际换行后，将 `steps` 从内联表组成的数组改写为表数组 `[[steps]]`。

核对时，去掉脚本打印的两行标题，用 `tomllib.loads` 分别解析两段 TOML。默认输出保留了原始的 `\r\n`，开启多行字符串后读到的是 `\n`（LF）。需要保留 CRLF 时，保持 `multiline_strings=False`。另用 `indent=0` 和 `indent=4` 分别验证，改变缩进不影响换行符的转换。

## 第 12/17 步：内部实现

### 两个入口共用一个生成器

[`_writer.py` 第 33–60 行](src/tomli_w/_writer.py#L33) 中，`dump` 和 `dumps` 每次调用都新建一个 `Context`，再从根表开始调用 `gen_table_chunks(obj, ctx, name="")`。递归处理子表时沿用同一个上下文。

| `Context` 字段 | 用途 |
| --- | --- |
| `allow_multiline` | 控制含换行符的字符串值能否使用三引号。 |
| `indent_str` | 保存一层缩进的空格串。构造时先检查 `indent`，负数会引发 `ValueError`。 |
| `inline_table_cache` | 用 `dict[int, str]` 将映射对象的 `id` 对应到已生成的内联表文本，供本次调用复用。 |

生成器依次产出表头、键值行和分隔用的空行。`dumps` 用 `"".join(...)` 拼成完整字符串，`dump` 则将每块编码为 UTF-8 后立即写入二进制流。因此，后续字段序列化失败时，流中可能已留有前几行。

### 每层表先分组，再递归

[`gen_table_chunks`（第 63–97 行）](src/tomli_w/_writer.py#L63) 遍历当前表的 `items()`，用两个列表保留各组内的输入顺序。

1. `literals` 存放可直接写成 `键 = 值` 的二元组，包括普通数组和可内联的表数组。`tables` 存放 `(键, 子表, 是否为表数组元素)`，等待递归处理。
2. 根表没有表头。普通子表有直接键值或为空时写出 `[表名]`，只有子表的中间层可省略表头。展开的表数组为每个元素写出 `[[表名]]`。
3. 先输出 `literals`，再遍历 `tables`。每次把格式化后的键名用点号接到父表名后，通过 `yield from` 深度优先地输出子表。`yielded` 记录本层是否已有输出，用于决定何时插入空行。

例如，`{"site": {"build": {}}, "enabled": True}` 中的 `site` 虽然排在前面，根表的 `enabled` 仍需先写，否则它会归入后面的子表。`site` 只有子表，空表 `build` 则需要显式保留。实际输出如下。

```toml
enabled = true

[site.build]
```

### 如何选择内联表与表数组

[`is_aot` 和 `is_suitable_inline_table`（第 215–229 行）](src/tomli_w/_writer.py#L215) 用于判断当前表中的数组字段。只有非空且元素全为 `Mapping` 的 `list` 或 `tuple` 才进入这一步，空数组直接写成 `[]`。

写入器尝试把每个元素排成一行，计算「一层缩进 + 内联表文本 + 逗号」的字符数。所有元素都不超过 100 个字符且不含实际换行时，数组保留内联表形式。只要一个元素不合适，整组就展开为 `[[表名]]`。第 10 步的 `steps` 正是因为多行字符串引入了实际换行而切换格式。

[`format_inline_table`（第 135–153 行）](src/tomli_w/_writer.py#L135) 会缓存试排结果。确定采用内联形式后，再次遇到同一个映射对象即可直接取出文本，省去重复格式化。

### 值、键与字符串的格式化

- **值的类型**　[`format_literal`（第 100–132 行）](src/tomli_w/_writer.py#L100) 先处理 `bool`，因为它是 `int` 的子类，TOML 需要小写的 `true` 和 `false`。整数、浮点数、日期和日期时间直接用 `str`。带时区的 `time` 会引发 `ValueError`，不支持的值类型会引发 `TypeError`。
- **十进制数**　`format_decimal` 直接使用 `Decimal` 的字符串表示，将指数标记转为小写，对没有小数点和指数的有限值补上 `.0`。这解释了第 9 步为何能保留精度和末尾零。
- **数组**　[`format_inline_array`（第 156–168 行）](src/tomli_w/_writer.py#L156) 递归格式化每个元素。当前嵌套深度为 `n` 时，元素缩进 `n + 1` 层，右括号缩进 `n` 层。
- **键名**　[`format_key_part`（第 171–182 行）](src/tomli_w/_writer.py#L171) 用字符集合 `BARE_KEY_CHARS` 检查每段键名。仅含 ASCII 字母、数字、下划线或连字符的非空键可直接写出。其他字符串键加双引号，始终禁用多行格式。
- **字符串**　[`format_string`（第 185–212 行）](src/tomli_w/_writer.py#L185) 用 `pos` 向前扫描，用 `seq_start` 标记尚未复制的片段起点。遇到需转义的字符时，先复制前面的普通文本，再查只读映射 `COMPACT_ESCAPES` 写入短转义，其余需转义的控制字符写成 `\uXXXX`。多行模式下，含 `\n` 的值先将 CRLF 统一为 LF，再保留实际换行。

## 第 13/17 步：中文与 Unicode 字符

[`ex07_unicode.py`](examples_local/ex07_unicode.py) 用 `tomli_w.dump` 将界面文案和两种写法的重音字符写入 `BytesIO`，再用 Python 3.11+ 的 `tomllib.load` 读回。运行 `python3 -B examples_local/ex07_unicode.py`，实际输出如下。

```toml
["界面"]
"标题" = "你好，世界 🌏"
"提示.打开" = "点击\"打开\"按钮"

["重音字符"]
"预组合" = "é"
"分解" = "é"
```

- 中文表名和键名自动加上双引号。`"提示.打开"` 是一个完整的键名，点号不会拆分出子表。值中的双引号被转义，中文和表情符号按 UTF-8 原样写入。
- 两行重音字符看起来都像 `é`。读回后，预组合形式仍是单个码点 `U+00E9`，分解形式仍是 `U+0065`（字母 e）和 `U+0301`（组合锐音符）。脚本保留两种写法。另做对照验证时，两者直接比较不相等，经 `unicodedata.normalize("NFC", ...)` 规范化后相等。

已验证读回的字典与原配置完全一致，写入和读取都保留了原始码点序列。

## 第 15/17 步：常见坑

| 遇到的情况 | 原因与处理 |
| --- | --- |
| `dump` 写文件时报 `TypeError` | `dump` 写入 UTF-8 字节，文件用 `"wb"` 模式打开。需要字符串时用 `dumps`。 |
| 写入 `BytesIO` 后读回空字典 | 写入后游标停在末尾。像 `ex07` 一样，先调用 `stream.seek(0)`，再调用 `tomllib.load(stream)`。`ex02` 的 `getvalue()` 可直接取得全部字节。 |
| 键名中的点号没有生成子表 | `{"log.level": "info"}` 表示一个带点号的键。需要 `[log]` 表时，用 `{"log": {"level": "info"}}`。 |
| JSON 转 TOML 时遇到 `None` | JSON 的 `null` 会被解析为 `None`，TOML 没有对应值。写入前按业务含义省略可选字段或填入明确的默认值。 |
| 配置文件只写了一部分 | `dump` 分块写入，后续字段报错时不会撤销已写入的内容。更新小型配置时，可先用 `dumps` 生成并检查完整文本，再打开目标文件，避免序列化失败时清空旧文件。 |
| 整段示例输出无法解析 | `ex03` 只有第二行是 TOML，另外两行展示空字符串和异常。`ex06` 包含两份配置，需去掉标题后分别解析。 |

## 第 16/17 步：本地测试与示例运行汇总

使用 Python 3.12.3 离线运行，已确认测试和示例均从当前项目的 `src/tomli_w/` 导入库。

| 检查范围 | 运行结果 |
| --- | --- |
| `python3 -B -m unittest -v test_local.py` | 33 个测试方法全部通过，包括 2 个参数化方法中的 14 个子用例。 |
| `examples_local/` 下的 7 个脚本 | 共运行 8 次，包含 `ex04_real.py` 的默认和 `--release` 两种模式。全部正常退出，标准输出与前文记录逐字节一致。 |
| 仓库自带的 `tests/` | 共 271 个用例，269 个通过，2 个跳过。 |

环境中未安装 `pytest`，仓库自带测试沿用临时的 `unittest` 适配方式运行。两个嵌套 1000 层的用例（`qa-array-inline-nested-1000` 和 `qa-table-inline-nested-1000`）在原测试中标记为 `xfail`，本次按跳过统计。

本次没有测试或示例运行失败，无需修复。

## 第 17/17 步：总结与适用场景

Tomli-W 适合由 Python 程序生成整份 TOML 配置。先用字符串键和嵌套字典表达配置结构，再按输出去向选择接口。需要预览、比较或校验文本时用 `dumps`，已有可写的二进制流时用 `dump`。两个接口共用同一套格式化逻辑。

| 场景 | 做法与示例 |
| --- | --- |
| 为不同环境生成配置 | 像 [ex04](examples_local/ex04_real.py) 一样共用配置结构，按预览或发布模式设置构建目录和选项，再生成 `book.toml`。 |
| 将 JSON 参数迁移到 TOML | 先处理 `null` 等无法直接表示的值。需要保留十进制精度时，参考 [ex05](examples_local/ex05_compose.py)，在读取 JSON 和读回 TOML 时都指定 `parse_float=Decimal`。 |
| 导出多语言文案 | 参考 [ex07](examples_local/ex07_unicode.py)，将中文键名和 Unicode 字符写成 UTF-8，再读回核对。若文案要求保留 CRLF，沿用 [ex06](examples_local/ex06_options.py) 的默认换行处理方式。 |

### 何时需要额外处理

- **修改手写配置**　Tomli-W 会根据数据重新排版，无法保留原文件中的注释和空白。如果只想改一个字段并保留其他排版，应选用支持保留原文格式的编辑工具。
- **覆盖已有文件**　对小型配置，先用 `dumps` 生成文本，再用 `tomllib.loads` 检查语法并核对关键字段。确认无误后再写入，避免因序列化失败丢失原配置。解析成功只能说明语法有效，字段名和取值还需按目标应用的要求检查。

### 最终测试结果

本次复测共 **304 项，302 项通过，0 项失败，2 项跳过**。本地 33 个测试方法全部通过，参数化子用例不重复计数。环境中未安装 `pytest`，仓库自带的 271 个用例沿用第 16 步的临时 `unittest` 适配方式运行，269 个通过，2 个标记为 `xfail` 的深层嵌套用例按跳过统计。
