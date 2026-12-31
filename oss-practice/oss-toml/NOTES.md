# toml 学习笔记

## 第 1/17 步：库的用途与公开 API

### 解决什么问题

`toml` 让 Python 程序可以直接用字典读取、修改和保存 TOML 配置。读取时，表对应嵌套字典，数组对应列表，日期和时间对应 `datetime` 模块中的类型。写出时，库把这些数据转换为 TOML 文本。当前库版本为 `0.10.2`，README 和源码标明支持 TOML `0.5.0`。

例如，`toml.loads("[app]\nenabled = true")` 返回 `{"app": {"enabled": True}}`。把这个字典传给 `toml.dumps` 就能重新生成 TOML 文本。默认读写不保留注释和原始排版。

### 公开 API

以下函数和类均由 `toml/__init__.py` 导出。函数签名以 `toml/decoder.py` 和 `toml/encoder.py` 的实现为准。

| 函数 | 输入与返回值 |
| --- | --- |
| `toml.loads(s, _dict=dict, decoder=None)` | 解析 TOML 字符串，返回字典。 |
| `toml.load(f, _dict=dict, decoder=None)` | 从文件路径、可读文本文件对象或路径列表读取，返回字典。多个文件按顺序合并，后面的同名顶层键会覆盖前面的整个值。 |
| `toml.dumps(o, encoder=None)` | 将字典转换为 TOML 字符串并返回。 |
| `toml.dump(o, f, encoder=None)` | 将字典转换为 TOML 字符串，写入已打开的可写文本文件对象 `f`，并返回同一字符串。 |

`_dict` 指定默认解码器创建表时使用的字典类型。`decoder` 和 `encoder` 分别接受解码器和编码器实例。

| 异常与编解码器 | 用途 |
| --- | --- |
| `TomlDecodeError` | 解析出错时抛出的 `ValueError` 子类，提供错误消息 `msg`、原文 `doc`、字符位置 `pos`、行号 `lineno` 和列号 `colno`。 |
| `TomlDecoder`、`TomlEncoder` | 默认解码器和编码器，可通过继承自定义读写行为。 |
| `TomlPreserveCommentDecoder`、`TomlPreserveCommentEncoder` | 配合使用，读取并写回与键关联的注释。 |
| `TomlPreserveInlineDictEncoder` | 写出时保留解析得到的内联表形式，如 `point = { x = 1, y = 2 }`。 |
| `TomlArraySeparatorEncoder` | 通过 `separator` 调整数组元素之间的逗号和空白。 |
| `TomlNumpyEncoder` | 将部分 NumPy 整数和浮点数类型写为 TOML 数值。 |
| `TomlPathlibEncoder` | 将 `pathlib` 路径值写为字符串。 |

另可从 `toml.ordered` 导入 `TomlOrderedDecoder` 和 `TomlOrderedEncoder`，两者使用 `OrderedDict`。`toml.tz.TomlTz` 用于表示日期时间中的固定时区偏移。

## 第 2/17 步：基本用法

[ex01_basic.py](examples_local/ex01_basic.py) 用 `toml.loads` 将 TOML 中的 `true` 解析为 Python 的 `True`。把 `config["app"]["enabled"]` 改为 `False` 后，`toml.dumps` 将它写成小写的 `false`。

在项目根目录运行 `python3 -B examples_local/ex01_basic.py`，实际输出如下。

```text
解析后的字典：
{'app': {'name': 'demo', 'enabled': True}}
修改后的 TOML：
[app]
name = "demo"
enabled = false
```

## 第 3/17 步：用 load 和 dump 读写文件对象

[ex02_more.py](examples_local/ex02_more.py) 用 `io.StringIO` 在内存中模拟文本文件。`toml.load(source, _dict=OrderedDict)` 返回有序字典。脚本创建 `toml.TomlArraySeparatorEncoder(separator=",\n")` 实例并传给 `toml.dump(config, output, encoder=encoder)`，在每个数组元素后写入逗号和换行，包括最后一个元素。

脚本验证了返回的字典类型、`dump` 返回的字符串与写入内容一致，以及用 `seek(0)` 回到开头后重新读取的数据与键顺序都和原来一致。

在项目根目录运行 `python3 -B examples_local/ex02_more.py`，实际输出如下。

```text
读取结果： OrderedDict({'name': 'demo', 'ports': [8000, 8001]})
写出的 TOML：
name = "demo"
ports = [ 8000,
 8001,
]
```

## 第 4/17 步：解析边界情况

[ex03_edge.py](examples_local/ex03_edge.py) 验证了 `toml.loads` 对三种输入的处理。

- 空字符串解析为空字典 `{}`。
- 双引号内的 `#` 属于字符串，外面的 `#` 引出行尾注释。TOML 双引号字符串中的 `\n` 会解析为换行符，打印字典时显示为 `\n`。单引号字符串中的 `\n` 则保留为反斜杠和字母 `n`。用 `toml.dumps` 写出再解析，字符串内容保持一致。
- 在同一张表中第二次定义 `port` 会触发 `toml.TomlDecodeError`。本例中，异常的 `lineno` 和 `colno` 指向第 2 行第 1 列。

在项目根目录运行 `python3 -B examples_local/ex03_edge.py`，实际输出如下。

```text
空输入： {}
特殊字符： {'message': '你好 #1\n第二行'}
重复键：TomlDecodeError — Duplicate keys! (line 2 column 1 char 12)
```

## 第 5/17 步：预览构建任务与耗时

[ex04_real.py](examples_local/ex04_real.py) 用 `toml.loads` 读取脚本内的示例配置。`[build]` 表设置项目名和时间预算，`[[task]]` 表数组按执行顺序列出各项任务及预计耗时。脚本只预览计划，不执行构建。

`preview_build` 用 `task.get("enabled", True)` 筛选任务，因此脚本会启用未写 `enabled` 的任务。“生成文档”设置了 `enabled = false`，因此不计入串行总耗时。其余三项合计 8 分钟。验证时临时启用“生成文档”，总耗时变为 12 分钟，脚本提示超出预算 2 分钟。

在项目根目录运行 `python3 -B examples_local/ex04_real.py`，默认配置的实际输出如下。

```text
demo-cli 构建计划（串行）
1. 代码检查（1 分钟）
2. 单元测试（5 分钟）
3. 打包（2 分钟）
预计耗时 8 分钟，预算 10 分钟
剩余预算 2 分钟
```

## 第 9/17 步：用 datetime 和 json 转换维护日程

[ex05_compose.py](examples_local/ex05_compose.py) 用 `toml.loads` 读取维护计划。配置中的 `start` 没有加引号，解析后是带时区偏移的 `datetime` 对象。脚本用 `start + timedelta(minutes=plan["duration_minutes"])` 计算结束时间。本例配置的时长为 30 分钟，从年末 23:45 开始，结束时间自动跨到次年 1 月 1 日 00:15。

JSON 没有日期时间类型。示例先用 `isoformat()` 把起止时间转为保留 `+08:00` 偏移的字符串，再用 `json.dumps(..., ensure_ascii=False, indent=2)` 输出带中文标题的 JSON。

在项目根目录运行 `python3 -B examples_local/ex05_compose.py`，实际输出如下。

```json
{
  "title": "索引维护",
  "start": "2026-12-31T23:45:00+08:00",
  "end": "2027-01-01T00:15:00+08:00"
}
```

## 第 10/17 步：用 preserve=True 保留内联表

[ex06_options.py](examples_local/ex06_options.py) 读取内联表 `window = {width=800, height=600}`，将宽度改为 1024。默认情况下，`toml.dumps` 会把它展开为 `[window]` 表。传入 `encoder=toml.TomlEncoder(preserve=True)` 后，`window` 仍用花括号写在一行，普通表 `[editor]` 也保留原来的表形式。编码器会重新排版空格。

脚本验证了两种输出重新解析后都与修改后的配置相同。使用 `toml.TomlPreserveInlineDictEncoder()` 也能得到与 `preserve=True` 相同的输出。

在项目根目录运行 `python3 -B examples_local/ex06_options.py`，实际输出如下。

```text
默认输出：
[window]
width = 1024
height = 600

[editor]
font_size = 14

启用 preserve=True：
window = { width = 1024, height = 600 }

[editor]
font_size = 14
```

## 第 12/17 步：内部实现

四个入口在 [toml/__init__.py](toml/__init__.py#L12) 中直接指向解码和编码模块的函数。`load` 读完整个文件后调用 `loads`，多文件输入则逐个解析，用 `dict.update` 合并顶层键。`dump` 先调用 `dumps` 生成完整字符串，再调用一次 `f.write`。读写两端都需要在内存中容纳整份文本。

### 从文本到嵌套字典

用下面这段配置跟踪 [`loads`](toml/decoder.py#L165) 的两个处理阶段。

```toml
[app.server]
ports = [8000,
         8001]
[[task]]
name = "检查 #1" # 任务名
[[task]]
name = "打包"
```

1. **逐字符扫描。** `original` 保存原文，`sl = list(s)` 提供可修改的字符列表。扫描时用 `openstring`、`openstrchar` 跟踪引号，用 `openarr` 记录数组嵌套深度。上例中，数组内的换行和行尾注释被替换为空格，字符串里的 `#1` 得以保留。等长替换让处理后的字符位置仍能对应原文。
2. **按行构建结果。** `retval` 是根字典，`currentlevel` 指向当前接收键值对的表。遇到 `[app.server]` 时，解析器从根开始逐层建表，把隐式创建的父表名 `app` 记入 `implicitgroups`，允许后面再显式声明 `[app]`。每遇到一次 `[[task]]`，就向 `task` 列表添加一个新字典，并把后续键值写入该字典。

解析结果如下。两个 `name` 分属不同的字典，所以不会触发重复键错误。

```python
{
    "app": {"server": {"ports": [8000, 8001]}},
    "task": [{"name": "检查 #1"}, {"name": "打包"}],
}
```

### 键值解析与错误定位

[`TomlDecoder.load_line`](toml/decoder.py#L706) 寻找引号外的 `=`，沿点分键逐层进入子表，再检查目标键是否已经存在。跨行字符串由 `loads` 暂存键名和已读文本，直到读到结束引号。

[`load_value`](toml/decoder.py#L810) 返回 `(值, 类型标签)`，例如 `(True, "bool")`。写入结果字典的是值本身。几个关键分支如下。

| 输入 | 处理方式 |
| --- | --- |
| 双引号字符串 | 先处理 Unicode 转义，再用 `_unescape` 还原换行、引号等字符。 |
| 数组 | [`load_array`](toml/decoder.py#L944) 对嵌套数组按方括号深度识别外层逗号，对字符串数组重新拼接被逗号拆开的字符串，再递归调用 `load_value` 解析各元素。 |
| 日期时间 | `_load_date` 提取年月日、时分秒及偏移量，借助 [`TomlTz`](toml/tz.py#L4) 表示固定时区偏移。这让 ex05 可以直接对解析结果做时间运算。 |
| 数字 | `_strictly_valid_num` 检查前导零和下划线的位置。数值分支去掉下划线，用 `int(v, 0)` 识别整数进制，或用 `float(v)` 转换浮点数。 |

同一表中重复赋值时，`load_line` 抛出 `ValueError`。`loads` 用原文和当前行的起始位置 `pos` 包装成 [`TomlDecodeError`](toml/decoder.py#L50)。异常类统计此前的换行符并查找最近一次换行，算出从 1 开始的行号和列号。这解释了 ex03 中第二次定义 `port` 的报错位置。

### 从字典生成 TOML

[`TomlEncoder.dump_sections`](toml/encoder.py#L182) 遍历一张表，返回二元组 `(retstr, retdict)`。前者是本轮生成的文本，后者保存留待展开的普通子表。

- **标量和普通数组**由 `dump_value` 按顺序检查 `dump_funcs` 中的类型，调用第一个满足 `isinstance` 的处理函数。由于 Python 的 `bool` 继承自 `int`，布尔处理函数排在整数之前，才能把 `True` 写成 `true`。
- **表数组**逐项递归调用 `dump_sections`，把每项的标题和内容拼入 `arraystr`，再追加到本轮文本。
- **普通子表**由 [`dumps`](toml/encoder.py#L34) 逐层展开。`sections` 保存当前层，`newsections` 保存下一层，父子表名用点连接。每轮还会把当前层的对象 ID 与此前各层记录的 ID 比较，发现重复就抛出 `ValueError`，防止循环引用导致无限展开。

上例写回时，第一轮就生成了两个 `[[task]]`，而 `app` 进入待展开的子表字典。由于 `app` 只有子表，编码器省略单独的 `[app]` 标题，稍后直接写出 `[app.server]`。因此输出中的表顺序会变化，重新解析后仍得到相同的数据。

### 内联表和注释如何保留

- [`get_empty_inline_table`](toml/decoder.py#L643) 动态创建同时继承 `_dict` 和 `InlineTableDict` 的类。ex06 原地修改 `config["window"]["width"]` 后，`config["window"]` 仍带有这个类型标记。`preserve=True` 时编码器据此调用 `dump_inline_table`，普通字典仍按子表处理。
- [`TomlPreserveCommentDecoder`](toml/decoder.py#L1036) 用 `saved_comments` 按行号暂存键名、注释和行首标志，再用 `CommentValue` 包装对应的值。[`TomlPreserveCommentEncoder`](toml/encoder.py#L286) 在 `dump_funcs` 中注册该类型的处理函数，写出时把值和注释重新组合。

## 第 13/17 步：中文键名与 Unicode 转义

[ex07_unicode.py](examples_local/ex07_unicode.py) 用引号包住中文表名和键名，并用 Python 原始字符串保存 TOML 文本，让 `toml.loads` 处理转义。

- TOML 双引号字符串中的 `\u4F60\u597D` 和 `\U0001F30D` 分别解析为“你好”和“🌍”，与直接写入这些字符的结果相同。
- 单引号字符串 `'\u4F60'` 保留反斜杠及后面的五个字符。`toml.dumps` 改用双引号写出时，用两个反斜杠表示一个反斜杠。脚本验证了重新解析后的整个字典与原字典相同。

在项目根目录运行 `python3 -B examples_local/ex07_unicode.py`，实际输出如下。

```text
双引号中的转义： 你好，世界！🌍
单引号中的字面量： \u4F60
重新生成的 TOML：
["界面"]
"欢迎语" = "你好，世界！🌍"
"转义写法" = "你好，世界！🌍"
"字面量" = "\\u4F60"
```

## 第 15/17 步：常见坑

以下行为已用项目中的 `toml 0.10.2` 和 CPython 3.12.3 验证。

| 现象 | 原因与处理方法 |
| --- | --- |
| 写入后马上读，得到空字典（ex02） | `toml.dump` 写完后，`StringIO` 的游标停在末尾。再次调用 `toml.load` 前先执行 `output.seek(0)`。只需查看文本时，可直接使用 `dump` 的返回值。 |
| 写了 `"false"`，任务仍计入总耗时（ex04） | `enabled = "false"` 解析为非空字符串，筛选时会被视为真。使用小写且不带引号的 `enabled = false`。 |
| 给开始时间加上时长时出现 `TypeError`（ex05） | 给日期时间加引号会得到字符串。要直接与 `timedelta` 相加，应写成 `start = 2026-12-31T23:45:00+08:00`。 |
| 启用 `preserve=True` 后内联表仍被展开（ex06） | 用 `dict(config["window"])` 替换原表会丢失内联表的类型标记。直接修改 `config["window"]["width"]` 即可保留标记。 |
| 反斜杠在解析前就消失了（ex03、ex07） | Python 会先处理普通字符串中的 `\n`、`\u4F60` 等转义。把 TOML 文本嵌入 Python 代码时，用原始字符串，例如 `r'message = "第一行\n第二行"'`，让 TOML 解析器处理转义。 |
| 键名中的点变成了层级分隔符 | `menu.title = "示例"` 创建嵌套字典。若点属于键名，给整个键加引号，写成 `"menu.title" = "示例"`。中文键名同样可以这样引用。 |
| 写回后某个键消失了 | `toml.dumps` 会跳过值为 `None` 的字典项，保留 `0` 和 `False`。如果业务需要区分“未设置”和“空字符串”，读取时先检查键是否存在。 |

## 第 16/17 步：本地测试与示例运行汇总

在项目根目录使用 CPython 3.12.3 离线运行，已确认测试和示例均导入当前项目的 `toml/__init__.py`（版本 `0.10.2`）。

| 检查范围 | 运行结果 |
| --- | --- |
| [test_local.py](test_local.py) | 39 项测试全部通过，0 失败、0 错误、0 跳过。按测试方法计数，`subTest` 子用例不单独计数。 |
| [examples_local/](examples_local/) 下的 ex01 至 ex07 | 7 个示例全部正常退出，标准输出与本笔记对应章节的记录逐字节一致。 |

本次没有需要修复的失败项。可在项目根目录执行以下命令复跑。

```bash
python3 -B -E -S -m unittest -v test_local
for script in examples_local/*.py; do
    python3 -B -E -S "$script"
done
```
