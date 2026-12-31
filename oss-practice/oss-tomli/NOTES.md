# Tomli 阅读笔记

## 解决什么问题

Tomli 让 Python 程序可以直接读取 TOML 配置。它解析字符串或文件，检查语法和重复键等问题，并返回普通的 Python 字典。当前版本 `2.5.0` 支持 TOML 1.1.0。

表和内联表对应 `dict`，数组对应 `list`，表数组对应由字典组成的列表。字符串、整数、浮点数和布尔值默认分别对应 `str`、`int`、`float` 和 `bool`。日期和时间使用标准库 `datetime` 模块中的类型。

Tomli 只负责读取，不提供 `dump` 或 `dumps`，解析结果也不保留注释和原始排版。

## 公开 API

[`src/tomli/__init__.py`](src/tomli/__init__.py) 的 `__all__` 列出以下三个名称，均在 [`_parser.py`](src/tomli/_parser.py) 中实现。

| 接口 | 用法与行为 |
| --- | --- |
| `tomli.loads(s, /, *, parse_float=float)` | 解析包含 TOML 文本的 `str`，返回 `dict[str, Any]`。 |
| `tomli.load(fp, /, *, parse_float=float)` | 接收以 `"rb"` 打开的二进制文件对象，按 UTF-8 解码后交给 `loads`，返回同样类型的字典。传入文本文件对象会抛出 `TypeError`。 |
| `tomli.TOMLDecodeError` | TOML 文档无效时抛出的异常，继承自 `ValueError`。可通过 `msg` 查看原因，通过 `doc` 和 `pos` 定位出错字符，或直接读取从 1 开始的行号 `lineno` 和列号 `colno`。 |

两个函数都按位置接收输入。`parse_float` 只能按关键字传入，它接收浮点数的原始字符串。例如，执行 `from decimal import Decimal` 后，`tomli.loads("price = 0.10", parse_float=Decimal)` 会将 `price` 解析为 `Decimal("0.10")`。若回调返回 `dict`、`list` 或其子类的实例，解析器会抛出 `ValueError`。

另可通过 `tomli.__version__` 查看版本号。该属性未列入 `__all__`。

## 示例 01：解析 TOML 字符串

[`ex01_basic.py`](examples_local/ex01_basic.py) 用 `tomli.loads` 将 `[server]` 表解析为嵌套字典，再用 `config["server"]["port"]` 读取端口。

在项目根目录运行 `python3 -B examples_local/ex01_basic.py`，实际输出如下。

```text
{'title': 'Demo', 'server': {'port': 8080, 'enabled': True}}
服务端口 8080
```

## 示例 02：用 `load` 和 `parse_float` 读取十进制单价

[`ex02_more.py`](examples_local/ex02_more.py) 用 `BytesIO` 模拟以 `"rb"` 打开的文件。调用 `tomli.load(fp, parse_float=Decimal)` 时，解析器将浮点数字符串 `"0.10"` 直接传给 `Decimal`，整数数量 `3` 仍为 `int`。示例通过断言验证了单价和数量的类型、取值及总价。

在项目根目录运行 `python3 -B examples_local/ex02_more.py`，实际输出如下。

```text
{'price': Decimal('0.10'), 'quantity': 3}
总价 0.30
```

## 示例 03：空文档、特殊字符与重复键

[`ex03_edge.py`](examples_local/ex03_edge.py) 验证了 `tomli.loads` 对三种输入的处理。

- 空字符串是合法的 TOML 文档，解析结果为空字典 `{}`。
- 字符串内的 `#` 是文本内容，字符串外的 `#` 开始注释。本例的双引号字符串中，`\n` 会被解析为换行符，打印字典时显示为 `\n`。单引号字符串会保留反斜杠，见示例 07。
- 同一个表中第二次给 `port` 赋值会触发 `TOMLDecodeError`。示例检查异常的 `lineno` 为 2，避免依赖可能随版本变化的报错文本。

在项目根目录运行 `python3 -B examples_local/ex03_edge.py`，实际输出如下。

```text
空文档 {}
特殊字符 {'message': '你好 #1\n下一行'}
重复键 TOMLDecodeError Cannot overwrite a value (at line 2, column 10)
```

## 示例 04：发布前检查项目版本

[`ex04_real.py`](examples_local/ex04_real.py) 用 `tomli.load` 读取仓库根目录的 `pyproject.toml`，从 `[project]` 和 `[build-system]` 提取项目名称、版本、Python 版本要求和构建后端。脚本将 `project["version"]` 与本地包的 `tomli.__version__` 比对。若两者不一致，脚本会报告差异并以非零状态退出。

在项目根目录运行 `python3 -B examples_local/ex04_real.py`，实际输出如下。

```text
项目 tomli 2.5.0
Python 要求 >=3.8
构建后端 flit_core.buildapi
版本检查通过，项目声明与本地包版本一致
```

## 示例 05：用 TOML 配置 CSV 库存报表

[`ex05_compose.py`](examples_local/ex05_compose.py) 用 `tomli.loads` 解析导出配置和示例库存。`[export]` 指定列顺序和分隔符，`[[products]]` 表数组解析成字典列表，可直接传给 `csv.DictWriter.writerows`。

报表写入 `io.StringIO`，无需创建文件。商品名 `笔记本, A5` 含有分隔符，`csv` 会自动为它加上双引号，使整个名称保留在同一列。

在项目根目录运行 `python3 -B examples_local/ex05_compose.py`，实际输出如下。

```csv
name,stock
"笔记本, A5",12
铅笔,30
```

## 示例 06：用自定义 `parse_float` 回调解析分数

[`ex06_options.py`](examples_local/ex06_options.py) 调用 `tomli.loads(text, parse_float=parse_fraction)`。回调接收浮点数的原始文本，去掉数字分隔符 `_` 后直接交给 `fractions.Fraction`。这样，`0.1_0` 和 `2e-1` 分别解析为 `1/10` 和 `1/5`，相加得到精确的 `3/10`。

`inf` 和 `nan` 也会传给回调。由于分数无法表示这两种值，本例用 `float` 处理它们。整数不经过该回调，仍为 `int`。

在项目根目录运行 `python3 -B examples_local/ex06_options.py`，实际输出如下。

```text
权重 1/10 1/5
权重之和 3/10
上限 inf
数量 2 int
```

## 示例 07：中文键名与 Unicode 转义

[`ex07_unicode.py`](examples_local/ex07_unicode.py) 使用带引号的中文表名和键名。示例把同一份配置分别交给 `tomli.loads` 和 `tomli.load`，验证直接解析字符串与读取 UTF-8 二进制流得到的字典相同。

Python 原始字符串 `r"""..."""` 将反斜杠保留给 Tomli 处理。在 TOML 双引号字符串中，`\u4F60` 解析为“你”，`\U0001F30D` 解析为“🌍”。单引号字符串则原样保留这些转义序列。

在项目根目录运行 `python3 -B examples_local/ex07_unicode.py`，实际输出如下。

```text
直接书写 你好，世界 🌍
双引号 你好，世界 🌍
单引号 \u4F60\u597D，\u4E16\u754C \U0001F30D
```

## 常见坑

| 遇到的情况 | 原因与处理方法 |
| --- | --- |
| 读取文件时出现 `TypeError`（示例 02、04） | `loads` 接收字符串，传入 `bytes` 会报错。`load` 接收二进制文件对象，用 `open(path, "rb")` 打开文件后传入。文件内容必须是有效的 UTF-8，否则会抛出 `UnicodeDecodeError`。 |
| 有效的配置里找不到预期字段（示例 01、03） | 空文档也能解析成功，结果为 `{}`。应用需要自行检查必填字段，并按表的层级取值，例如 `config["server"]["port"]`。 |
| 第二条记录触发重复键错误（示例 03、05） | 同一张表内的键只能赋值一次。记录多件商品时，每件商品都用 `[[products]]` 开始，读取时遍历 `config["products"]`。 |
| 自定义浮点回调遇到特殊值时报错（示例 06） | `parse_float` 也会收到 `+inf`、`-inf` 和 `nan` 等文本。使用 `Fraction` 时先单独处理这些值。回调抛出的异常会直接传给调用方。 |
| 中文键解析失败（示例 07） | 中文表名和键名需要加引号，例如 `["问候"]` 和 `"标题" = "示例"`。`"界面.标题"` 表示一个含点的键，`"界面"."标题"` 表示两层键。 |
| 反斜杠提前被转换（示例 03、07） | 在 Python 中嵌入 TOML 时，用原始字符串保留反斜杠。解析 `r's = "\n"'` 后，字段 `s` 的值是一个换行符。解析 `r"s = '\n'"` 后，字段 `s` 的值是反斜杠和字母 `n` 两个字符。 |

## 内部实现

### 从输入到字典

[`_parser.py`](src/tomli/_parser.py) 中的 `load` 一次读完二进制流，按 UTF-8 解码后调用 `loads`。`loads` 把 `\r\n` 统一为 `\n`，用整数 `pos` 记录下一个待读取的字符位置，用 `header` 记录当前表的路径。解析器边读边构建字典，省去了单独构建语法树的步骤。

主循环跳过行首空白后，根据开头的字符选择规则。每条语句结束后，解析器跳过空白和注释，检查接下来是否为换行或文档末尾。

| 语句 | 处理函数 | 对解析状态的影响 |
| --- | --- | --- |
| `port = 80` | `key_value_rule` | 将值写入当前表，保持 `header` 不变。 |
| `[server]` | `create_dict_rule` | 找到或创建对应字典，将 `header` 切换到该表。 |
| `[[products]]` | `create_list_rule` | 向表数组追加一个空字典，后续键值写入新元素。 |

### 键路径、结果与冲突检查

[`_types.py`](src/tomli/_types.py) 将 `Key` 定义为字符串元组。`parse_key` 逐段解析键，因此 `a.b` 对应 `("a", "b")`，而 `"a.b"` 对应 `("a.b",)`。赋值时，解析器把当前表路径与键的父路径拼接起来，再用最后一段作为字典键。

`Output` 将解析结果和声明规则分开存放。

- `data` 是 `NestedDict`。`get_or_create_nest` 沿路径逐层补齐字典，遇到表数组就进入最后一个元素。示例 05 中，两次 `[[products]]` 分别追加字典，因此第二个 `name` 会写入 `products[1]`。同一字典内重复写入已有键会报错。
- `flags` 是 `Flags`，用一棵按键分段组织的树记录声明状态。`EXPLICIT_NEST` 阻止重复声明同一张表。`FROZEN` 作用于整个子树，阻止后续语句扩展已赋值的内联表或数组。这些限制只在解析期间生效，最终返回的 `out.data.dict` 仍可修改。

点分键的标记需要延迟生效。下面两行可以共用父路径 `server`。

```toml
server.host = "localhost"
server.port = 8080
```

`key_value_rule` 先把父路径的标记存入 `_pending_flags` 集合。遇到下一个表头时，`finalize_pending()` 才应用这些标记。因此，若接着写 `[server]`，就会触发重复声明错误。

### 值的识别与递归解析

`parse_value` 返回一对结果 `(新位置, Python 值)`。调用方直接从新位置继续读取分隔符或下一项。

1. 先看首字符识别字符串、布尔值、数组和内联表。双引号字符串需要处理转义，单引号字符串保留反斜杠。数组和内联表分别通过 `parse_array` 和 `parse_inline_table` 递归解析其中的值。
2. 再用 [`_re.py`](src/tomli/_re.py) 中预编译的正则表达式依次匹配日期或日期时间、本地时间、数字。顺序很重要，若先匹配数字，`2024-02-29` 开头的 `2024` 就会被当成整数。
3. `match_to_number` 用 `int(文本, 0)` 转换整数，把带小数部分或指数的原始文本交给 `parse_float`。特殊值 `inf` 和 `nan` 由 `parse_value` 单独识别并交给同一回调。`make_safe_parse_float` 检查自定义回调的返回值，避免把数值误当成表或数组。

### 错误定位与深度限制

解析失败时，`TOMLDecodeError` 根据规范化后的文本和从 0 开始的 `pos` 计算行列号。它统计出错位置之前的换行符，再根据最近的换行位置计算列号，行列号都从 1 开始。

`parse_value` 在 `nest_lvl > 400` 时抛出 `RecursionError`。`parse_key` 通过循环读取点分键，但反复检查各级前缀可能产生二次方开销，因此键的段数也有限制。上限取模块加载时的 `sys.getrecursionlimit()`，超过时同样抛出 `RecursionError`。

## 总结与适用场景

Tomli 适合把整份 TOML 配置读入内存，供 Python 程序直接使用。已有字符串时用 `loads`，读取文件时用 `load` 并以 `"rb"` 打开文件。两种入口都返回字典，因此可以共用同一套配置检查逻辑。

**解析成功后，还要检查配置是否满足应用要求。** 例如，`port = "8080"` 和 `port = 8080` 都是合法 TOML，前者得到字符串，后者得到整数。如果服务要求端口为 1 到 65535 的整数，应用应检查字段是否存在、类型是否正确、数值是否在范围内。遇到 TOML 语法错误时，则可以用 `TOMLDecodeError` 的行号和列号提示用户修改文件。

| 适用场景 | 实际做法 | 对应示例 |
| --- | --- | --- |
| 应用启动时读取配置 | 按表名和键名读取端口、开关及中文界面文案，处理重复键等错误。 | [01](examples_local/ex01_basic.py)、[03](examples_local/ex03_edge.py)、[07](examples_local/ex07_unicode.py) |
| 发布前检查项目元数据 | 读取 `pyproject.toml` 中声明的版本，与本地包版本比对。 | [04](examples_local/ex04_real.py) |
| 按配置导出报表 | 用 TOML 指定列顺序和分隔符，把表数组交给 `csv.DictWriter`。 | [05](examples_local/ex05_compose.py) |
| 精确计算金额或权重 | 通过 `parse_float` 将原始数字文本直接转换为 `Decimal` 或 `Fraction`，避免先转换为二进制浮点数产生舍入误差。 | [02](examples_local/ex02_more.py)、[06](examples_local/ex06_options.py) |

如果任务需要编辑配置并保留注释和排版，应选用支持保留原文格式的 TOML 编辑工具。Tomli 返回的字典只保存解析后的数据，修改字典不会更新原文件。

## 测试与示例运行汇总

本次使用 Python 3.12.3，已确认测试和示例均从当前仓库的 `src/tomli` 导入 Tomli 2.5.0。

| 测试范围 | 总数 | 通过 | 跳过 | 失败 | 错误 |
| --- | ---: | ---: | ---: | ---: | ---: |
| 本地测试 `test_local.py` | 36 | 36 | 0 | 0 | 0 |
| 仓库自带测试 `tests/` | 18 | 17 | 1 | 0 | 0 |
| 合计 | 54 | 53 | 1 | 0 | 0 |

唯一跳过的测试是 `tests/test_misc.py` 中的 `test_lazy_import`。它要求使用 Python 3.15 或更高版本，并运行 Tomli 的纯 Python 实现。

`examples_local/` 下的 7 个示例（`ex01` 至 `ex07`）均以状态码 0 退出，标准输出与各节记录逐字一致。本次没有需要修复的失败项。
