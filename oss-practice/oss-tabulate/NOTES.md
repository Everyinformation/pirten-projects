# tabulate 学习笔记

## 第 1/17 步　tabulate 解决什么问题

把混有文本、数字和缺失值的二维数据排成易读的表格。调用一次 `tabulate()` 就能自动推断列类型、计算显示宽度、对齐小数点，并生成适合终端或文档的字符串。函数会把整张表放进内存，适合展示小表。

```python
from tabulate import tabulate

rows = [["Pen", 2, 1.5], ["Book", 10, None]]
print(tabulate(
    rows,
    headers=["Item", "Qty", "Price"],
    tablefmt="github",
    colalign=("left", "center", "right"),
    floatfmt=".2f",
    missingval="-",
))
```

```text
| Item   |  Qty  |   Price |
|:-------|:-----:|--------:|
| Pen    |   2   |    1.50 |
| Book   |  10   |       - |
```

## 公开 API

当前 [源码](tabulate/__init__.py) 的 `__all__` 列出三个名称。

| 名称 | 用途 |
| --- | --- |
| `tabulate(tabular_data, ...)` | 返回表格字符串，调用者可用 `print()` 显示。没有数据和表头时返回 `""`。 |
| `tabulate_formats` | 按名称排序的内置格式列表，可用来查找 `tablefmt` 的取值。 |
| `simple_separated_format(separator)` | 返回可传给 `tablefmt` 的 `TableFormat` 对象，使用指定字符串分隔列，例如 `simple_separated_format(" / ")`。 |

## tabulate() 参数速查

### 数据、表头与格式

| 参数 | 默认值 | 用法 |
| --- | --- | --- |
| `tabular_data` | 必填 | 接受二维可迭代对象、字典行、按列组织的字典、命名元组或数据类实例序列、NumPy 二维数组或记录数组、pandas DataFrame、可迭代的数据库游标。 |
| `headers` | `()` | 默认无表头。二维列表可传列名序列，字典行可传映射重命名列。`"firstrow"` 取首行，`"keys"` 根据输入类型取键名、字段名或从 0 开始的列号。 |
| `tablefmt` | `"simple"` | 传内置格式名或自定义 `TableFormat` 对象。 |
| `showindex` | `"default"` | 默认只显示 DataFrame 的行索引。`"always"` 或 `True` 显示索引，普通列表从 0 编号。`"never"` 或 `False` 隐藏索引，也可传自定义索引序列。 |

### 数值与文本

| 参数 | 默认值 | 用法 |
| --- | --- | --- |
| `floatfmt` | `"g"` | 浮点数的 Python 格式说明符，如 `".2f"` 保留两位小数。 |
| `intfmt` | `""` | 整数格式，如 `","` 添加千位分隔符。 |
| `missingval` | `""` | 替换 `None` 的显示文本。原有空字符串仍显示为空。以上三项都可按列传列表或元组。 |
| `disable_numparse` | `False` | 默认尝试把数字字符串识别为数值。传 `True` 全部关闭，或传列号列表，如 `[0, 2]` 让第 1、3 列的编号按文本显示。 |
| `preserve_whitespace` | `False` | 设为 `True` 可在对齐时保留文本首尾的空白。 |

### 对齐

数据列先按类型确定对齐方式，再应用全表设置，最后应用逐列设置。水平方向可用 `"left"`、`"center"`、`"right"`，数字还可用 `"decimal"` 对齐小数点。

| 参数 | 默认值 | 用法 |
| --- | --- | --- |
| `numalign` | `"default"` | 数值列通常按小数点对齐，纯整数列效果为右对齐。 |
| `stralign` | `"default"` | 文本列通常左对齐。两种类型的对齐参数都可传 `None` 关闭对齐。 |
| `colglobalalign` | `None` | 统一设置所有数据列的对齐方式。 |
| `colalign` | `None` | 从最左列起逐列覆盖，包含显示的索引列。传列表或元组，如 `("center",)` 只改第一列。`"global"` 或省略表示沿用已有设置。 |
| `headersglobalalign` | `None` | 统一设置表头对齐方式，默认跟随各列。 |
| `headersalign` | `None` | 按给出的表头顺序逐项覆盖。`"global"` 沿用表头设置，`"same"` 跟随对应数据列。表头少于列数时，左侧补空，设置从第一个给出的表头开始。 |
| `rowalign` | `None` | 在 `grid` 等带行间分隔线的多行表格中，控制单元格垂直对齐。可统一或逐行指定 `"top"`（默认效果）、`"center"`、`"bottom"`。 |

### 自动换行

| 参数 | 默认值 | 用法 |
| --- | --- | --- |
| `maxcolwidths` | `None` | 设置数据文本的换行宽度。正整数作用于所有列，序列按列设置，如 `[None, 20]` 只限制第二列。 |
| `maxheadercolwidths` | `None` | 单独设置表头换行宽度，用法同上。 |
| `break_long_words` | `True` | 允许拆分超宽单词。关闭后单词可能超出指定宽度。 |
| `break_on_hyphens` | `True` | 允许在复合词的连字符后换行。 |

## tablefmt 内置格式

| 用途 | 格式名 |
| --- | --- |
| 纯文本与终端 | `simple`、`plain`、`pretty`、`psql`、`presto`、`tsv` |
| 带行间分隔线的网格 | `grid`、`simple_grid`、`rounded_grid`、`heavy_grid`、`mixed_grid`、`double_grid`、`fancy_grid`、`colon_grid` |
| 省去数据行间分隔线的边框 | `outline`、`simple_outline`、`rounded_outline`、`heavy_outline`、`mixed_outline`、`double_outline`、`fancy_outline` |
| Markdown 与其他文档标记 | `pipe`、`github`（`pipe` 的别名）、`orgtbl`、`rst`、`asciidoc`、`jira`、`mediawiki`、`moinmoin`、`textile` |
| HTML | `html` 转义单元格内容，`unsafehtml` 原样保留标记。 |
| LaTeX | `latex`、`latex_raw`、`latex_booktabs`、`latex_longtable` |

## README 补充用法

- 可显式导入 `SEPARATING_LINE`，放在两条数据行之间，按当前格式插入分隔线。
- 当前 Python 进程能导入 `wcwidth` 时，模块默认启用 `WIDE_CHARS_MODE`，按终端显示宽度对齐汉字等宽字符。
- [README](README.md) 还介绍了命令行入口 `tabulate [选项] [文件 ...]`，可读取标准输入或文件，用 `-r` 选择 `rsv`、`csv` 或 `jsonl`，用 `-f` 选择输出格式。

## 第 2/17 步　最基本的用法

[ex01_basic.py](examples_local/ex01_basic.py) 用二维列表表示商品、数量和单价。只需调用 `print(tabulate(rows))`，就能按默认的 `simple` 格式打印无表头的表格。商品名左对齐，数量右对齐，单价按小数点对齐。

在项目根目录运行以下命令。

```bash
python3 -I -B -S examples_local/ex01_basic.py
```

本次运行的实际输出如下。

```text
------  --  -----
Pen      2   1.5
Book    10  12.75
Eraser   5   0.8
------  --  -----
```

## 第 3/17 步　用字典生成带表头的网格

[ex02_more.py](examples_local/ex02_more.py) 沿用上一步的商品数据，把每行写成一个字典。一次调用 `tabulate()` 就能组合以下四个参数。

| 参数 | 输出效果 |
| --- | --- |
| `headers="keys"` | 用字典键 `Item`、`Qty`、`Price` 作为表头，保留全部三行商品。 |
| `tablefmt="grid"` | 绘制网格，用双横线分隔表头和数据。 |
| `colalign=("left", "center", "right")` | 商品名左对齐，数量居中，单价右对齐。 |
| `floatfmt=".2f"` | 单价保留两位小数，例如 `1.5` 显示为 `1.50`，整数数量保持原样。 |

在项目根目录运行以下命令。

```bash
python3 -I -B -S examples_local/ex02_more.py
```

本次运行的实际输出如下。

```text
+--------+-------+---------+
| Item   |  Qty  |   Price |
+========+=======+=========+
| Pen    |   2   |    1.50 |
+--------+-------+---------+
| Book   |  10   |   12.75 |
+--------+-------+---------+
| Eraser |   5   |    0.80 |
+--------+-------+---------+
```

## 第 4/17 步　边界情况

在项目根目录运行 [ex03_edge.py](examples_local/ex03_edge.py)。

```bash
python3 -I -B -S examples_local/ex03_edge.py
```

本次运行的实际输出如下。

```text
1. 空输入
无表头 ''
+--------+-------+
| Item   | Qty   |
+========+=======+
+--------+-------+

2. 缺失值、空字符串和零
+--------+-------+
| Item   |   Qty |
+========+=======+
| Pen    |   N/A |
+--------+-------+
| Book   |       |
+--------+-------+
| Eraser |     0 |
+--------+-------+

3. Markdown 单元格中的竖线
| Item   | Color     |
|:-------|:----------|
| Pen    | red\|blue |

4. 字典行搭配列名列表
ValueError headers for a list of dicts is not a dict or a keyword
```

1. `tabulate([])` 返回空字符串，用 `repr()` 可以看到 `''`。显式指定表头后，空表仍能显示列名和网格。
2. `missingval="N/A"` 只替换 `None`。空字符串对应的单元格保持空白，数量为零时仍显示 `0`。
3. `tablefmt="github"` 把单元格中的 `|` 转义为 `\|`，使 `red|blue` 保留在同一列。
4. 对字典行传入非空列名列表会触发 `ValueError`。示例捕获并打印了这个异常。要保留原键名可用 `headers="keys"`，要重命名可用 `headers={"item": "Item", "qty": "Qty"}`。

## 第 5/17 步　文具店补货清单

[ex04_real.py](examples_local/ex04_real.py) 用四种文具的模拟库存估算采购预算。`restock_report()` 只列出现有库存低于目标的商品，按差额从大到小排列，并用 `Decimal` 计算每项费用和合计金额。库存全部达标时，函数返回 `"库存均已达到目标，无需补货。"`。

在项目根目录运行以下命令。

```bash
python3 -I -B -S examples_local/ex04_real.py
```

本次运行的实际输出如下。

```text
+--------+---------+----------+---------+--------------+--------------+
| Item   |   Stock |   Target |   Order |   Unit (CNY) |   Cost (CNY) |
|--------+---------+----------+---------+--------------+--------------|
| Pen    |       2 |       20 |      18 |         1.50 |        27.00 |
| Eraser |       5 |       15 |      10 |         0.80 |         8.00 |
| Book   |      10 |       15 |       5 |        12.75 |        63.75 |
|--------+---------+----------+---------+--------------+--------------|
| Total  |         |          |      33 |              |        98.75 |
+--------+---------+----------+---------+--------------+--------------+
```

直尺（Ruler）现有 12 把，超过目标库存 10 把，因此清单中只有另外三种商品。共需补货 **33 件**，预计花费 **98.75 元**。

表格使用 `tablefmt="psql"`，用 `SEPARATING_LINE` 隔开明细与合计行。单价和金额通过 `floatfmt=".2f"` 保留两位小数，合计行中不适用的字段用 `None` 留空。

## 第 9/17 步　用标准库汇总 CSV 销量

[ex05_compose.py](examples_local/ex05_compose.py) 将 6 条模拟销售记录汇总成一张商品销量排行榜。

1. `io.StringIO` 把内存中的 CSV 字符串包装成文本流，`csv.DictReader` 按首行字段名读取每条记录。
2. 用 `int()` 把数量转成整数，`collections.Counter` 按商品累加销量。`most_common()` 按销量降序返回结果。
3. 总销量为 0 时，`sales_report()` 直接返回 `"暂无销量。"`。否则，用各商品销量除以总销量得到占比。
4. 脚本用 `showindex=range(1, len(rows) + 1)` 指定从 1 开始的名次。表格采用 `tablefmt="outline"` 和 `numalign="right"`，用 `floatfmt=".1%"` 把占比显示为保留一位小数的百分比。

在项目根目录运行以下命令。

```bash
python3 -I -B -S examples_local/ex05_compose.py
```

本次运行的实际输出如下。

```text
+--------+--------+---------+---------+
|   Rank | Item   |   Units |   Share |
+========+========+=========+=========+
|      1 | Pen    |      15 |   50.0% |
|      2 | Eraser |      10 |   33.3% |
|      3 | Book   |       5 |   16.7% |
+--------+--------+---------+---------+
```

共售出 30 件商品。Pen 的两笔销量分别为 8 件和 7 件，合计 15 件，占总销量的 50.0%。

## 第 10/17 步　表头换行与多行单元格对齐

[ex06_options.py](examples_local/ex06_options.py) 用一张文具包装说明表演示四个排版选项。每条包装说明都占三行，方便比较商品名和库存数字的垂直位置。

| 参数 | 作用 |
| --- | --- |
| `headersglobalalign="center"` | 表头水平居中，商品名仍靠左，库存数字仍靠右。 |
| `maxheadercolwidths=[None, 7, 5]` | 第二、三列表头分别按 7 和 5 的宽度换行。第一列不限制。 |
| `maxcolwidths=[None, 13, None]` | 只对包装说明按宽度 13 自动换行，独立于表头的换行宽度。 |
| `rowalign=("top", "center", "bottom")` | 逐条设置垂直对齐。商品名和库存数字在各自的三行说明中分别靠上（Pen）、居中（Book）、靠下（Eraser）。 |

在项目根目录运行以下命令。

```bash
python3 -I -B -S examples_local/ex06_options.py
```

本次运行的实际输出如下。

```text
+--------+---------------+---------+
|  Item  |    Packing    |  Units  |
|        |     notes     |  left   |
+========+===============+=========+
| Pen    | Pack in sets  |      30 |
|        | of ten and    |         |
|        | seal each bag |         |
+--------+---------------+---------+
|        | Protect each  |         |
| Book   | cover with a  |      12 |
|        | paper sleeve  |         |
+--------+---------------+---------+
|        | Keep dry and  |         |
|        | store out of  |         |
| Eraser | direct light  |       8 |
+--------+---------------+---------+
```

## 内部实现

第 12/17 步从 [`tabulate()` 的函数体](tabulate/__init__.py#L2246) 跟踪一次调用。核心思路是**先把输入整理成行，再按列决定类型、格式和宽度，最后转回行绘制表格**。这样，最后一行出现的长文本也能决定第一行需要补多少空格。

```python
from tabulate import tabulate

items = [
    {"Item": "Pen", "Price": 1.5},
    {"Item": "Book", "Price": "12.75"},
    {"Item": "Box"},
]
print(tabulate(items, headers="keys", tablefmt="grid", missingval="-"))
```

### 1. 统一输入与表头

[`_normalize_tabular_data()`](tabulate/__init__.py#L1435) 返回数据行列表、表头列表和 `headers_pad`。最后一项记录表头左侧补了几个空位，让 `headersalign` 从用户给出的第一个表头开始生效。

- 输入是字典行时，用集合 `uniq_keys` 去重，用列表 `keys` 保留键首次出现的顺序。再按这个顺序调用 `row.get(k)`，所以缺少 `Price` 的商品会得到 `None`。
- 输入是按列组织的字典时，用 `zip_longest` 把各列配成行。需要显示索引时，`_prepend_row_index()` 在最左侧加入一列。
- [`_remove_separating_lines()`](tabulate/__init__.py#L1387) 暂时取出 `SEPARATING_LINE` 并记录位置，让分隔线跳过类型推断和宽度计算，绘制前再按原位置插回。
- 指定换行宽度时，[`_wrap_text_to_colwidths()`](tabulate/__init__.py#L1634) 在转置前分别处理数据和表头。它调用继承自 `textwrap.TextWrapper` 的 `_CustomTextWrap` 插入换行，跳过启用了数字解析且能识别为数字的单元格。

本例中，表头是 `["Item", "Price"]`，`headers_pad` 为 0。下面是运行时的中间值。

| 处理阶段 | 数据 |
| --- | --- |
| 统一为行列表 | `[["Pen", 1.5], ["Book", "12.75"], ["Box", None]]` |
| 转置为列 | `[("Pen", "Book", "Box"), (1.5, "12.75", None)]` |
| 推断列类型 | `[str, float]` |
| 格式化为字符串 | `[["Pen", "Book", "Box"], ["1.5", "12.75", "-"]]` |

### 2. 按列推断类型并格式化

[`izip_longest(*list_of_lists)`](tabulate/__init__.py#L2359) 把行转成列，短行缺失的位置补 `None`。`izip_longest` 是标准库 `itertools.zip_longest` 在此模块中的别名。`_expand_numparse()` 把 `disable_numparse` 展开成每列一个布尔值，决定哪些列尝试解析数字。

[`_type()`](tabulate/__init__.py#L961) 判断单个值的类型。[`_column_type()`](tabulate/__init__.py#L1276) 用 `reduce(_more_generic, types, bool)` 合并整列的判断结果，按 `NoneType < bool < int < float < bytes < str` 选优先级较高的类型。这里的顺序由库定义。价格列的 `"12.75"` 可解析为浮点数，`None` 不影响其余值的判断，因此整列按 `float` 处理。

[`_format()`](tabulate/__init__.py#L1302) 根据列类型应用 `intfmt` 或 `floatfmt`。它把 `None` 替换为 `missingval`，保留空字符串。若行格式提供了 `escape_map`，接着逐字符转义，再测量列宽。例如 `github` 会把 `|` 写成 `\|`，新增的反斜杠也占一格。

### 3. 计算显示宽度与对齐

[`_choose_width_fn()`](tabulate/__init__.py#L1135) 按内容选择测宽方法。普通文本可用 `len`，ANSI 颜色控制码不计入显示宽度，启用 `wcwidth` 时按终端占用的格数计算宽字符。多行模式取最宽一行的显示宽度。

[`_align_column()`](tabulate/__init__.py#L1207) 根据每列的对齐方式补空格。默认数值列按小数点对齐，分两步完成。

1. [`_afterpoint()`](tabulate/__init__.py#L1011) 统计小数点后的字符数，整数和非数值文本记为 `-1`。本例的 `"1.5"`、`"12.75"`、`"-"` 分别得到 `1`、`2`、`-1`。用最大值 2 减去各自的结果，在右侧分别补 1、0、3 个空格。
2. 再将这些字符串整体右对齐。表头 `Price` 宽 5，加上 `MIN_PADDING` 的 2 格，给出最小列宽 7。数据都能放下，因此最终内容宽度为 7。

### 4. 用格式定义拼出表格

[`_table_formats`](tabulate/__init__.py#L352) 将格式名映射到 [`TableFormat`](tabulate/__init__.py#L103) 对象。`github` 和 `pipe` 共享同一个对象。渲染时主要用到三种结构。

| 结构 | 作用 |
| --- | --- |
| `TableFormat`（具名元组） | 定义顶线、表头下划线、行间线、底线、表头行、数据行、两侧留白和有表头时要隐藏的元素。行或线还可由函数动态生成。 |
| `Line`（具名元组） | 保存起始符、填充字符、列间连接符和结束符。`grid` 的表头下方用 `=` 填充，其余横线用 `-`。 |
| `DataRow`（数据类） | 保存行首、列分隔符、行尾以及可选的字符转义映射。 |

`zip(*cols)` 将对齐后的列转回数据行。[`_format_table()`](tabulate/__init__.py#L2631) 按格式调用 `_build_line()` 和 `_build_row()`，最后用 `"\n".join(lines)` 拼成字符串。本例中 `grid` 的 `padding=1` 让价格列左右各多一格，所以两条竖线之间共有 `7 + 2 × 1 = 9` 格。

```text
+--------+---------+
| Item   |   Price |
+========+=========+
| Pen    |    1.5  |
+--------+---------+
| Book   |   12.75 |
+--------+---------+
| Box    |    -    |
+--------+---------+
```

在 [ex06 的多行网格](examples_local/ex06_options.py) 中，[`_append_multiline_row()`](tabulate/__init__.py#L2579) 按换行符拆开每个单元格，以最多的行数作为整条记录的高度。较短的单元格按 `rowalign` 在下方、上下两端或上方补空行，从而实现顶端、居中或底端对齐。

**内存开销**来自整表处理。即使输入是生成器，函数也会先收集数据行，再建立列、格式化字符串和输出行。对齐需要知道整列的宽度，因此调用方要等整张表处理完才能拿到结果。

## 第 13/17 步　Unicode 与中文显示宽度

[ex07_unicode.py](examples_local/ex07_unicode.py) 用 `tablefmt="github"` 输出中英文商品名，对比 Python 的 `len()` 和终端中的显示宽度。`A4纸` 和 `Ａ４纸` 都有 3 个 Unicode 码点。把前两个字符换成全角后，预计占用的宽度从 4 格增加到 6 格。

在项目根目录运行以下命令。保留 Python 的系统包搜索路径，以便 `tabulate` 自动检测可选依赖 `wcwidth`。

```bash
python3 -I -B examples_local/ex07_unicode.py
```

本次运行的实际输出如下。

```text
WIDE_CHARS_MODE = False
| 商品   |   码点数 |   估算占格数 |
|:-----|------:|--------:|
| Pen  |     3 |       3 |
| 铅笔   |     2 |       4 |
| A4纸  |     3 |       4 |
| Ａ４纸  |     3 |       6 |
```

本地未安装 `wcwidth`，所以 `WIDE_CHARS_MODE` 为 `False`。本例中 `tabulate` 按 `len()` 补空格，在汉字占两格的终端里，原始文本的竖线可能错位。Markdown 渲染器会按分隔符划分单元格，渲染效果如下。

| 商品   |   码点数 |   估算占格数 |
|:-----|------:|--------:|
| Pen  |     3 |       3 |
| 铅笔   |     2 |       4 |
| A4纸  |     3 |       4 |
| Ａ４纸  |     3 |       6 |

“估算占格数”由示例用标准库 `unicodedata.east_asian_width()` 单独计算。宽字符（`W`）和全角字符（`F`）算两格，样例中的 ASCII 字符算一格。这个估算只用于展示，不改变库的排版，也没有处理组合字符或复杂表情符号。

## 常见坑

| 现象 | 原因与处理 |
| --- | --- |
| 字典行传入列名列表时报 `ValueError` | 如 [ex03](examples_local/ex03_edge.py) 所示，字典行按键匹配。用 `headers="keys"` 保留原键名，或传 `headers={"item": "商品", "qty": "数量"}` 重命名。 |
| 商品编码 `"1e2"` 显示成 `100` | 默认会尝试数值解析。编码在第一列时用 `disable_numparse=[0]`。若左侧另加索引列，编码列号随之变为 1。 |
| 空白单元格没有显示 `N/A` | `missingval="N/A"` 只替换 `None`。如需把空字符串也标为缺失，应先将 `""` 转成 `None`，保留有效的 `0`。 |
| `colalign="right"` 触发警告 | 字符串会被逐字符读取。只改第一列用 `colalign=("right",)`，统一所有列用 `colglobalalign="right"`。 |
| 加入排名后对齐错了一列 | `colalign` 从显示的最左列开始。[ex05](examples_local/ex05_compose.py) 的第一列是名次，第二列才是商品名。只让商品列居中可用 `colalign=("global", "center")`。 |
| 指定换行宽度后，表格仍比预期宽 | `maxcolwidths` 控制数据文本换行。表头宽度与两侧留白也会影响最终列宽。可像 [ex06](examples_local/ex06_options.py) 一样单独设置 `maxheadercolwidths`。 |
| 格式名拼错却没有报错 | Python 函数遇到未知格式名时回退到 `simple`。例如把 `grid` 写成 `gird` 就会丢失网格。可先检查 `tablefmt in tabulate_formats`。 |
| 中文表格在不同环境里对不齐 | 检查 [ex07](examples_local/ex07_unicode.py) 打印的 `WIDE_CHARS_MODE`。前六个示例的命令使用了 `-S`，会跳过 `site` 初始化，可能使已安装的 `wcwidth` 无法导入。复现 ex07 时使用该节给出的命令。 |
