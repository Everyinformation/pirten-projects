# iniconfig 源码阅读笔记

## 解决什么问题

`iniconfig` 从文件或字符串读取 INI 配置，让调用方按节名和键名取值、按原文顺序遍历，并能定位配置项或解析错误所在的行。它支持用 `=` 或 `:` 分隔键值，用缩进续写多行值（以 `\n` 拼接）。值默认是字符串，不做自动变量替换。

## 公开 API

`src/iniconfig/__init__.py` 的 `__all__` 列出四个名称：`IniConfig`、`ParseError`、`COMMENTCHARS` 和 `iscommentline`。通过下标或迭代得到的节对象叫 `SectionWrapper`，未列入 `__all__`。本版本没有名为 `Section` 的类。

### 创建配置

- `IniConfig.parse(path, data=None, encoding="utf-8", *, strip_inline_comments=True, strip_section_whitespace=False)` 是 README 推荐的入口。默认去掉值和续行中从 `#` 或 `;` 开始的行内注释。值本身含这些字符时，可设 `strip_inline_comments=False` 保留。设 `strip_section_whitespace=True` 会去掉节名两端的空白。键名与分隔符之间的空白会被去掉，键名应从行首写起。
- `IniConfig(path, data=None, encoding="utf-8")` 为兼容旧行为，保留值中的行内注释。

两种入口都接受字符串路径或路径对象。省略 `data` 时从文件读取，传入字符串时直接解析该字符串，仍用 `path` 标识来源。

### 查询与遍历

下表中 `ini` 是 `IniConfig` 实例，`sec` 是 `ini[section]` 返回的节对象。

| 接口 | 行为 |
| --- | --- |
| `ini.path`、`ini.sections` | 来源路径字符串、按节名和键名组织的两层映射 |
| `section in ini`、`for sec in ini` | 判断节是否存在、按原文顺序遍历节对象 |
| `sec.name`、`sec.config` | 节名、所属的配置对象 |
| `ini[section][key]` | 读取字符串值，缺少节或键时抛出 `KeyError` |
| `ini.get(section, name, default=None, convert=None)`、`sec.get(key, default=None, convert=None)` | 找到值时可用 `convert` 转换，缺失时直接返回 `default` |
| `for key in sec`、`sec.items()` | 按原文顺序分别遍历键名和 `(键名, 值)` 对 |
| `ini.lineof(section, name=None)`、`sec.lineof(name)` | 返回从 1 开始的行号，找不到时返回 `None`。省略 `ini.lineof` 的 `name` 时查询节标题行 |

### 注释与异常

- `COMMENTCHARS = "#;"` 定义两种注释起始字符。`iscommentline(line)` 忽略前导空白后判断是否以注释字符开头。当前实现对空行和纯空白行也返回 `True`。
- `ParseError(path, lineno, msg)` 表示解析失败，例如节名重复、同一节内键名重复或首个键之前缺少节标题。异常对象的 `lineno` 从 0 开始，`str(err)` 显示为 `路径:行号: 错误信息`，其中行号从 1 开始。

## 内部实现

解析器为同一份配置建立两张表。用 `sections` 查值，用 `_sources` 查节和键在原文中的位置。多行值合并后，仍能定位到写下键名的那一行。

### 从输入到逐行解析

1. [`IniConfig.parse`](src/iniconfig/__init__.py#L125) 用 `os.fspath` 取得路径字符串。只有 `data is None` 时才按指定编码读完整个文件，传入空字符串也会跳过读文件。
2. [`parse_ini_data`](src/iniconfig/_parse.py#L22) 去掉文本开头的一个 BOM，再调用 `split_lines`。后者用 `io.StringIO(data, newline=None).readlines()` 统一处理 `\n`、`\r\n` 和 `\r`，并用正则检查其他分行字符。遇到 `U+2028` 等字符会抛出 `ParseError`，仅含换页符的行按空行处理。
3. [`parse_lines`](src/iniconfig/_parse.py#L90) 用 `enumerate` 从 0 开始给行编号，维护当前节名和一个 `ParsedLine` 列表。它根据 [`_parseline`](src/iniconfig/_parse.py#L121) 返回的二元组决定下一步操作。

| 输入 | `_parseline` 返回值 | `parse_lines` 的操作 |
| --- | --- | --- |
| 空行或整行注释 | `(None, None)` | 跳过，保留当前节和上一条记录 |
| 节标题 | `(节名, None)` | 检查节名非空，切换当前节，追加节标题记录 |
| 键值行 | `(键名, 值)` | 在当前节下追加记录，首行值为空时用空列表保存 |
| 缩进续行 | `(None, 内容)` | 把内容追加到上一条记录的值列表。若没有上一条记录或上一条是节标题，则报错 |

键值行按最先出现的 `=` 或 `:` 分割一次。实现先尝试 `=`，若没有等号或等号左侧还有冒号，就改用 `:`。两者都没有时抛出 `ParseError`。另一个细节是，行首为 `[` 但去掉注释后未以 `]` 结尾的行会进入续行分支，因此它能否被接受取决于上一条记录。

### 从中间记录到两张表

[`ParsedLine`](src/iniconfig/_parse.py#L15) 是包含 `lineno`、`section`、`name` 和 `value` 四个字段的命名元组。节标题的后两个字段都是 `None`。键值记录的 `value` 是可追加的字符串列表，续行无需新建记录。以下配置只有两条记录。

```ini
[build]
steps =
    compile
    test
```

```python
# parse_lines 返回的记录
[
    ParsedLine(0, "build", None, None),
    ParsedLine(1, "build", "steps", ["compile", "test"]),
]

# IniConfig 实例上的两张表
sections = {"build": {"steps": "compile\ntest"}}
_sources = {("build", None): 0, ("build", "steps"): 1}
```

[`parse_ini_data`](src/iniconfig/_parse.py#L52) 遍历记录，遇到节标题就创建内层字典，遇到键就用 `"\n".join(value)` 合并各行。示例中 `steps =` 先生成空列表，两行续写内容依次追加进去。列表首项是 `"compile"`，所以结果没有开头的换行符。此阶段还检查缺少节标题、重复节名和同一节内的重复键。`IniConfig.parse` 把两张表传给构造函数，避免再次解析。

### 查询、行号与遍历

- [`SectionWrapper`](src/iniconfig/__init__.py#L24) 只保存配置对象的引用和节名。下标访问直接查两层字典。`get` 仅捕获查表时的 `KeyError`，找到值后才调用 `convert`，因此转换函数抛出的异常会传给调用方。
- [`lineof`](src/iniconfig/__init__.py#L180) 用 `(节名, 键名)` 查 `_sources`，用 `None` 代替键名时查节标题。命中后加 1，所以示例中 `ini.lineof("build", "steps")` 返回 `2`。[`ParseError`](src/iniconfig/exceptions.py#L4) 也保留从 0 开始的行号，在生成错误文本时加 1。
- 遍历配置或节时，两个 `__iter__` 都调用 `sorted`，以 `lineof` 的结果排序，再依次产出节对象或键名。`items()` 沿用键的遍历顺序，逐个取值。

## 示例 01 基本用法

[ex01_basic.py](examples_local/ex01_basic.py) 用 `IniConfig.parse` 解析内嵌字符串，无需创建 `demo.ini`。前两项通过下标读取，第三项因 `[app]` 中没有 `language` 键而使用 `get` 指定的默认值。

在项目根目录运行 `python3 -B examples_local/ex01_basic.py`，实际输出如下。

```text
应用名称: demo
主题: dark
语言: zh-CN
```

## 示例 02 保留颜色值并去掉节名两端的空白

[ex02_more.py](examples_local/ex02_more.py) 用 `IniConfig.parse` 两次解析同一段配置。默认设置保留 `[ theme ]` 中的空格，并把 `#336699` 当作注释，因此 `accent` 的值为空字符串。

同时设置 `strip_section_whitespace=True` 和 `strip_inline_comments=False` 后，就能用 `custom["theme"]["accent"]` 读到完整颜色值。关闭行内注释处理也会保留其他值中的 `#` 和 `;` 及其后面的内容。

在项目根目录运行 `python3 -B examples_local/ex02_more.py`，两项断言均通过，实际输出如下。

```text
默认  节名=' theme '  accent=''
自定义  节名='theme'  accent='#336699'
```

## 示例 03 边界情况

[ex03_edge.py](examples_local/ex03_edge.py) 用 `IniConfig.parse` 验证了三种输入。

- 传入 `data=""` 会得到一个没有任何节的配置对象。
- 在 `label: 温度=23°C 时间=08:30` 中，第一个 `:` 分隔键和值，后续的 `=` 和 `:` 都保留在值里。
- 同一节中第二次定义 `size` 会触发 `ParseError`。示例捕获了异常，并验证了 `err.lineno` 为 `2`，对应错误信息中的第 3 行。

在项目根目录运行 `python3 -B examples_local/ex03_edge.py`，所有断言均通过，实际输出如下。

```text
空输入的节数 = 0
label = '温度=23°C 时间=08:30'
捕获到 ParseError  duplicate.ini:3: duplicate name 'size'
```

## 示例 04 办公用品补货清单

[ex04_real.py](examples_local/ex04_real.py) 用 `IniConfig.parse` 读取内嵌的模拟库存，每个节代表一种办公用品。程序按配置顺序遍历各节，用 `item.get("threshold", default=5, convert=int)` 读取补货阈值。只有当前库存 `stock` 低于阈值时，才按 `target - stock` 计算补货量。

黑色签字笔还剩 3 支，补到 20 支需要 17 支。订书机库存恰好等于默认阈值 5，无需补货。文件夹单独设置了阈值 10，还剩 7 个，补到 15 个需要 8 个。

在项目根目录运行 `python3 -B examples_local/ex04_real.py`，实际输出如下。

```text
办公用品补货清单
黑色签字笔  17 件
文件夹  8 件
合计 2 种，25 件
```

## 示例 05 用 csv 和 json 转换报表配置

[ex05_compose.py](examples_local/ex05_compose.py) 从内嵌 INI 读取温室监测报表的设置。列名 `"坐标 (x,y)"` 自带逗号，因此示例通过 `report.get("columns", default=[], convert=parse_columns)` 调用 `parse_columns`。这个函数用标准库 `csv.reader` 解析一行 CSV，并设置 `skipinitialspace=True` 跳过分隔符后的空格，让双引号内的内容作为一个完整列名读入。

`convert=int` 将行数上限转成整数，`json.dumps` 再将报表配置输出为 JSON。已验证输出中共有三列，且 `limit` 为数字。

在项目根目录运行 `python3 -B examples_local/ex05_compose.py`，实际输出如下。

```json
{
  "title": "温室监测",
  "columns": [
    "测点",
    "坐标 (x,y)",
    "温度 (°C)"
  ],
  "limit": 50
}
```

## 示例 06 文件编码与字符串输入

[ex06_options.py](examples_local/ex06_options.py) 创建一个带字节顺序标记（BOM）的 UTF-16 临时配置文件。用默认的 UTF-8 读取时会触发 `UnicodeDecodeError`，改用 `IniConfig.parse(path, encoding="utf-16")` 就能读出中文主题。示例结束时会自动清理临时文件。

`encoding` 只在读取文件时生效。给同一路径传入 `data` 字符串后，解析器直接使用字符串，即使指定 `encoding="ascii"` 也能解析其中的中文。

在项目根目录运行 `python3 -B examples_local/ex06_options.py`，实际输出如下。

```text
默认 UTF-8 读取文件失败，捕获到 UnicodeDecodeError
指定 UTF-16 读取文件，主题为「深色」
直接传入 data，主题为「浅色」
```

## 示例 07 中文菜单与 Unicode 键名

[ex07_unicode.py](examples_local/ex07_unicode.py) 用 `strip_section_whitespace=True` 去掉节名「菜单」两端的全角空格（U+3000），再用中文键名「今日推荐」读出包含表情符号的值。

配置中 `café` 末尾的 `é` 是单个字符（U+00E9）。查询时若用 `e`（U+0065）和组合重音符（U+0301）拼出相同的字形，`get` 会返回 `None`，因为 iniconfig 按字符串精确匹配键名。示例用 `unicodedata.normalize("NFC", query)` 将查询键转换为与配置一致的形式。输出用 Python 转义序列显示两种写法的差别。

在项目根目录运行 `python3 -B examples_local/ex07_unicode.py`，所有断言均通过，实际输出如下。

```text
[菜单] 今日推荐 = 桂花乌龙茶 🍵
直接查询 'cafe\u0301' 得到 None
NFC 规范化后查询 'caf\xe9' 得到 咖啡 ☕
```

## 常见坑

| 现象 | 原因与处理 |
| --- | --- |
| `accent = "#336699"` 只读到一个双引号 | 默认的 `IniConfig.parse` 遇到 `#` 或 `;` 就截断值。示例 05 的引号由 CSV 解析器处理，无法阻止 INI 解析器先截断内容。保存颜色值时按示例 02 写 `accent = #336699` 并关闭行内注释。 |
| 新增的键查不到，上一项的值却变长了 | 行首缩进表示续行。例如在 `name = demo` 后缩进写 `theme = dark`，会得到 `name` 的值 `"demo\ntheme = dark"`。新键应顶格写。 |
| 已设默认值，读取空的 `threshold =` 仍抛出 `ValueError` | 示例 04 的 `default=5` 只在键缺失时生效。空值会传给 `int("")`。要用默认阈值，可以省略这个键。 |
| 开启节名去空白后出现重复节错误 | `[theme]` 和 `[ theme ]` 都会变成 `theme`。启用 `strip_section_whitespace=True` 前先合并或重命名这些节。 |
| 报错行号和编辑器相差一行 | 示例 03 中 `err.lineno` 从 0 开始。显示错误时可直接用 `str(err)`，它和 `lineof()` 都从 1 开始计数。 |
| 文件有内容，却读到空配置 | `data=""` 会直接解析空字符串。要按示例 06 从文件读取，请省略 `data` 或传入 `None`，并选用匹配文件的编码。 |
| 两个键看起来一样，查询却返回 `None` | iniconfig 不会自动做 Unicode 规范化。按示例 07 的做法，写入和查询键名时都使用相同的规范化形式，例如 NFC。 |

## 总结与适用场景

当配置可以用「节 → 键 → 字符串值」表达，并且需要保留条目顺序、定位原文行号时，`iniconfig` 很适合。读取时用 `IniConfig.parse()`，必填项用下标访问，可选项用 `get()` 指定默认值。读取成功后，再按业务规则验证取值。

| 适用场景 | 具体做法 |
| --- | --- |
| 命令行工具或小应用的偏好设置 | 像示例 01 和 02 一样，为缺失的语言设置默认值。若主题颜色含 `#`，读取时设置 `strip_inline_comments=False`。 |
| 按配置顺序处理一批条目 | 像示例 04 一样，每个节对应一种物品。按原文顺序遍历各节，将阈值转换为整数，再检查阈值是否超过目标库存。 |
| 将配置交给其他模块处理 | 像示例 05 一样，把列名交给 `csv.reader` 解析，保留带逗号的列名，再将结果输出为 JSON。 |
| 检查配置并提示修改位置 | 语法错误可直接显示 `str(err)`。若语法正确但阈值超出范围，可用 `item.lineof("threshold")` 指出对应的配置行。 |

### 使用限制

每个键必须属于一个节，节名和同一节内的键名必须唯一。库不会自动替换变量或验证业务规则，也没有将修改写回原文件并保留注释和排版的接口。需要这些能力时，应另行处理。

## 本地测试与示例运行汇总

在项目根目录使用 Python 3.12.3 离线运行。先执行 `export PYTHONPATH="$PWD/src"`，并确认导入的是本项目的 `src/iniconfig/__init__.py`。

| 检查范围 | 运行方式 | 结果 |
| --- | --- | --- |
| `test_local.py` | `python3 -B -S -m unittest discover -v` | 42 项全部通过 |
| `README.rst` | `python3 -B -S -m doctest -v README.rst` | 9 项全部通过 |
| `examples_local/` 中的 ex01 至 ex07 | 用 `python3 -B` 逐个运行脚本 | 7 个脚本均正常退出，标准输出与上文记录逐字一致 |

已运行的 51 项测试和 7 个示例均无失败，无需修改代码。示例 03 和 06 分别按预期捕获了 `ParseError` 和 `UnicodeDecodeError`。

仓库自带的 `testing/` 套件另需 `pytest` 和 `hypothesis`。当前环境缺少这两个依赖，`python3 -B -m pytest -q testing` 未能启动，该套件未计入上述结果。
