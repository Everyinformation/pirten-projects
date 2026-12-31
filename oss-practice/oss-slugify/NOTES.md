# python-slugify 学习笔记

## 第 1 步：用途与公开 API

### 解决什么问题

`python-slugify` 把标题等自由文本转换成适合放在 URL 路径中的可读短标签（slug）。
默认会把非 ASCII 文本转写为 ASCII，转成小写，并用连字符分隔单词。也可以保留 Unicode 文字。

```python
from slugify import slugify

slugify("Hello, World!")                # "hello-world"
slugify("影師嗎", allow_unicode=True)   # "影師嗎"
```

作为对照，[README 中的转写示例](README.md#L28) 使用 `slugify("影師嗎", backend="text-unidecode")`，结果为 `"ying-shi-ma"`。当前环境缺少该后端，这一结果取自 README。

不同文本可能生成相同的 slug，结果也可能为空，或随库版本、转写后端而变化。
应用应保存生成的 slug，用独立的唯一 ID 查找记录，并自行处理冲突和 URL 转义。

### 公开 API

以下按本地 10.0.1 版的 [README](README.md) 和 [包入口](slugify/__init__.py) 整理。安装包名为 `python-slugify`，Python 导入名为 `slugify`。

#### `slugify(...)` 生成标签

[主函数](slugify/slugify.py) 返回 `str`。下方是简化的函数签名。`*` 标记仅限关键字传参的起点，实际调用时直接写 `replacement_stage=...` 或 `backend=...`，省略这个星号。

```text
slugify(
    text, entities=True, decimal=True, hexadecimal=True,
    max_length=0, word_boundary=False, separator="-", save_order=False,
    stopwords=(), regex_pattern=None, lowercase=True, replacements=(),
    allow_unicode=False, *, replacement_stage="both", backend="auto",
) -> str
```

| 参数 | 用途 |
| --- | --- |
| `text` | 接受 `str`、`bytes` 或 `bytearray`。字节数据按 UTF-8 解码，忽略无效字节。 |
| `entities`、`decimal`、`hexadecimal` | 分别控制 HTML 命名实体、十进制和十六进制字符引用的解码。转写前只解码一轮。 |
| `allow_unicode`、`backend` | 默认用 NFKD 规范化并转写。`auto` 优先使用已安装的 Unidecode，否则用 text-unidecode。开启 Unicode 模式后使用 NFKC 规范化并跳过转写。 |
| `lowercase`、`separator` | 控制是否转小写和输出的分隔符。分隔符可以是空串或多个字符。 |
| `regex_pattern`、`stopwords` | 正则表达式匹配要过滤的字符。停用词按清理后、以内部连字符分隔的整词匹配。 |
| `replacements`、`replacement_stage` | 按顺序执行 `(原文, 替换文本)` 字面替换。可在规范化前、去除停用词后或两个阶段执行。后置替换的结果不会再次过滤。 |
| `max_length`、`word_boundary`、`save_order` | 长度按最终字符数计算，含分隔符，非正数表示不限。按整词截断时可跳过放不下的词，开启 `save_order` 则遇到第一个放不下的词就停止。整词筛选未保留任何词时，回到原串按字符截断。 |

#### 其他函数和导出项

| 名称 | 用途 |
| --- | --- |
| `smart_truncate(string, max_length=0, word_boundary=False, separator=" ", save_order=False) -> str` | 独立的字符串截断函数。默认用空格分词，首尾按分隔符中的字符集合清理。长度为零时不限，负数遵循切片语义。`slugify` 使用自己的截断逻辑。 |
| `add_uppercase_char(char_list)` | [替换表辅助函数](slugify/special.py)。在传入的规则列表开头补入大写形式，返回同一列表。 |
| `CYRILLIC`、`GERMAN`、`GREEK`、`PRE_TRANSLATIONS` | 前三项分别是西里尔字母、德语和希腊字母的替换表，最后一项合并三表。需显式传给 `replacements`，例如 `slugify("ÜBER", replacements=GERMAN, replacement_stage="pre")` 得到 `"ueber"`。 |
| `Backend` | 转写后端类型别名，可选 `"auto"`、`"text-unidecode"`、`"unidecode"`、`"anyascii"`。 |
| `ReplacementStage` | 替换阶段类型别名，可选 `"pre"`、`"post"`、`"both"`。 |
| `Algorithm` | 仅为兼容旧代码导入而保留的类型别名。 |
| `__version__` 等 | 包元数据，包括版本、名称、描述、项目地址和许可证等。 |

### 命令行入口

[`slugify` 和 `python -m slugify`](slugify/__main__.py) 都调用同一个 `slugify()` 函数。
可直接传入文本，也可用 `--stdin` 从标准输入读取，二者互斥。`--help` 查看选项，`--version` 查看版本。

## 第 2 步：基本用法

[ex01_basic.py](examples_local/ex01_basic.py) 直接调用 `slugify(text)`。示例中的英文字母转为小写，首尾的空格和标点被去掉，词间的逗号、冒号和相邻空格合并为一个连字符。数字之间的逗号会被删除，例如 `slugify("1,000")` 得到 `"1000"`。

在项目根目录运行 `python3 -B examples_local/ex01_basic.py`，实际输出如下。

```text
hello-world
python-3-getting-started
```

## 第 3 步：按整词截断

[ex02_more.py](examples_local/ex02_more.py) 用 `slugify()` 处理 `"Python Programming Tips"`，固定 `max_length=11` 和 `word_boundary=True`，只改变 `save_order`。

在项目根目录运行 `python3 -B examples_local/ex02_more.py`，实际输出如下。

```text
save_order=False -> python-tips
save_order=True -> python
```

`python` 占 6 个字符，剩下 5 个字符放不下 `-programming`，刚好能放下 `-tips`。
默认的 `save_order=False` 会跳过过长的词，继续尝试后面的词。`save_order=True` 则在遇到 `programming` 时停止。

## 第 4 步：边界输入

[ex03_edge.py](examples_local/ex03_edge.py) 用 `!r` 显示输入和返回值，方便看清空字符串、制表符和换行符。
在项目根目录运行 `python3 -B examples_local/ex03_edge.py`，实际输出如下。

```text
'' -> ''
' \t\n' -> ''
'!@#$%' -> ''
'A...B___C' -> 'a-b-c'
b'ab\xffcd' -> 'abcd'
None -> TypeError: text must be str, bytes or bytearray, not NoneType
```

- 空字符串、纯空白和纯标点都得到空字符串。单词之间连续的句点或下划线会合并为一个连字符。
- 字节串按 UTF-8 解码时会跳过无效字节 `\xff`，所以 `ab` 和 `cd` 直接拼接。
- 传入 `None` 会触发 `TypeError`。示例捕获并打印了这条异常。

## 第 5 步：生成博客文章的 URL 路径

[ex04_real.py](examples_local/ex04_real.py) 模拟发布四篇文章。`build_post_path()` 将文章编号和标题生成的 slug 组合为 `/posts/{编号}/{slug}/`。

在项目根目录运行 `python3 -B examples_local/ex04_real.py`，实际输出如下。

```text
'Python Tips!' -> /posts/101/python-tips/
'Python: Tips' -> /posts/102/python-tips/
'Python 入门' -> /posts/103/python-%E5%85%A5%E9%97%A8/
'???' -> /posts/104/post/
```

- 前两篇文章的 slug 都是 `python-tips`，独立编号让路径保持唯一。实际发布时应保存生成的路径，后续按编号查找文章。
- `allow_unicode=True` 保留了“入门”，再由 `urllib.parse.quote` 对这个路径段做百分号编码。
- 纯标点标题生成空字符串，示例用 `post` 补上空缺的路径段。

## 第 9 步：给 CSV 文章清单添加 slug 列

[ex05_compose.py](examples_local/ex05_compose.py) 用标准库 `io.StringIO` 在内存中读写 CSV。
`csv.DictReader` 按列名读取每篇文章，`slugify(row["title"], allow_unicode=True)` 生成标签，`csv.DictWriter` 把原编号、标题和新增的 `slug` 列一起写出。

在项目根目录运行 `python3 -B examples_local/ex05_compose.py`，实际输出如下。

```csv
id,title,slug
1,"Hello, World!",hello-world
2,Python 入门,python-入门
3,CSV & JSON,csv-json
```

第一行数据的标题含有逗号，`csv` 模块会处理引号，让整个标题保留在同一列中。

## 第 10 步：不常用的选项

[ex06_options.py](examples_local/ex06_options.py) 用三组对照示例展示参数对输出的影响。
在项目根目录运行 `python3 -B examples_local/ex06_options.py`，实际输出如下。

```text
replacement_stage=pre -> r-and-d-api
replacement_stage=post -> r-d-API
replacement_stage=both -> r-and-d-API
默认解码 -> a-b-c
entities=False -> a-amp-b-c
decimal=False -> a-66-c
hexadecimal=False -> a-b-x43
默认过滤 -> release-notes-v2-1
自定义过滤 -> release_notes-v2.1
```

- **替换时机**。处理 `R&D API` 时，`pre` 能在过滤前把 `&` 换成两侧带空格的 `" and "`，`post` 能在转小写后把 `api` 恢复为 `API`。默认的 `both` 会执行两轮替换。
- **独立解码开关**。输入为 `A &amp; &#66; &#x43;`。示例每次只关闭一种解码，另外两种保持开启。未解码的命名实体、十进制引用和十六进制引用经过普通过滤，分别留下 `amp`、`66`、`x43`。
- **自定义过滤**。对于 `Release_Notes v2.1!`，`regex_pattern=r"[^a-z0-9_.-]+"` 匹配要过滤的字符，因此保留了下划线和版本号中的点。

## 第 12 步：内部实现

### 跟踪一次调用

核心逻辑在 [slugify()](slugify/slugify.py#L255)。[命令行入口](slugify/__main__.py) 用 `argparse` 解析参数，再由 `slugify_params()` 组装字典，调用同一个 `slugify(**params)`。

```python
from slugify import slugify

slugify(
    "The R&amp;D API 2,000!",
    stopwords=("the",),
    replacements=[("api", "API")],
    replacement_stage="post",
    separator="_",
    max_length=7,
    word_boundary=True,
)
```

下表记录了这次调用中实际观察到的字符串。内部一直用 `-` 标记词边界，直到最后一步才使用指定的 `_`。

| 处理阶段 | 阶段结束时的字符串 |
| --- | --- |
| 解码 HTML 实体 | `The R&D API 2,000!` |
| 规范化、转小写、删除数字之间的逗号 | `the r&d api 2000!` |
| 过滤字符、合并连续连字符、去掉首尾连字符 | `the-r-d-api-2000` |
| 按整词删除停用词 | `r-d-api-2000` |
| 执行后置替换 | `r-d-API-2000` |
| 按整词截断并输出分隔符 | `r_d_API` |

### 替换、解码与分词用到的数据结构

- **有序元组**。函数把替换规则收集成由 `(old, new)` 对组成的元组，依次调用 `str.replace()`。这样即使传入生成器，前置和后置替换也能复用同一批规则。前置替换在实体解码前执行，后置替换在去除停用词后执行，结果不再转小写或过滤。
- **字典与预编译正则**。[`_decode_entities()`](slugify/slugify.py#L60) 用 `ENTITY_PATTERN.sub()` 扫描一遍输入。回调根据命名捕获组选择查 `NAMED_ENTITIES` 字典，或用 `int()` 和 `chr()` 转换数字引用。无效数字引用保留原文供后续过滤。替换结果不会再次扫描，所以 `&amp;#65;` 在此阶段只变成 `&#65;`，最终得到 `65`。
- **停用词集合**。清理后按 `-` 拆词，用 `excluded` 集合检查每个完整单词，再按原顺序拼回。开启小写转换时，停用词也会转小写。这个过程不会误删其他单词中的同名片段。

### Unicode 规范化与字符过滤

默认先清除软连字符等不可见字符，把零宽空格换成普通空格。随后按模式处理文本。

- **ASCII 模式**先做 NFKD 规范化。[`_transliterate()`](slugify/slugify.py#L87) 遇到纯 ASCII 文本会直接返回，否则按需导入转写后端。`auto` 优先导入 `unidecode`，只有该模块本身缺失时才尝试 `text_unidecode`。
- **Unicode 模式**采用 NFKC 规范化，跳过转写。

两种模式都会在可选的小写转换后再做一次相应的规范化，因为大小写变化可能产生新的可组合字符序列。

默认的 ASCII 过滤用正则把不允许的字符替换成 `-`。Unicode 模式下，[`_replace_disallowed_unicode()`](slugify/slugify.py#L112) 对纯 ASCII 文本也走正则分支，遇到非 ASCII 文本时逐字符扫描。布尔值 `in_word` 记录当前位置是否在词内，两个 `frozenset` 保存组合标记类别和连接字符。扫描时保留词内的组合标记，并查看下一个字符来判断是否保留连接字符，最后将字符列表用 `''.join()` 拼回。这样能避免把 `कि` 这样的音节拆开。

非空的 `regex_pattern` 会接管默认过滤。在 Unicode 模式下，它还会让程序跳过前面的不可见字符清理。

### 截断如何计算长度

[`_truncate()`](slugify/slugify.py#L178) 按 Python 字符数计算长度。上限为正时，它先计算替换分隔符后的总长度。

```python
output_length = len(text) + text.count("-") * (len(separator) - 1)
```

长度未超限或上限非正时，直接替换分隔符即可。超限时才按内部的 `-` 拆成词列表，这样即使输出分隔符也出现在词中，仍能区分词的内容和边界。

1. 开启 `word_boundary` 时，从左到右尝试加入完整的分隔符和单词。放不下就跳过该词，若同时开启 `save_order` 则停止。上例的 `r_d_API` 正好占 7 个字符，已经放不下 `_2000`。
2. 未开启整词截断，或一个整词也没保留时，按剩余长度截取。程序将分隔符和后面的词一起加入结果，避免留下半个分隔符。如果切点落在组合标记前，就向前回退，并去掉末尾悬空的连接字符。

公开函数 [`smart_truncate()`](slugify/slugify.py#L139) 独立实现截断。它用 `strip(separator)` 按字符集合清理首尾，负数长度沿用切片语义。例如 `smart_truncate("Hello", max_length=-1)` 返回 `"Hell"`，而 `slugify("Hello", max_length=-1)` 返回 `"hello"`。

## 第 13 步：Unicode 与中文标题

[ex07_unicode.py](examples_local/ex07_unicode.py) 使用 `slugify(title, allow_unicode=True)` 保留汉字，跳过转写。在项目根目录运行 `python3 -B examples_local/ex07_unicode.py`，实际输出如下。

```text
'你好，世界！' -> 你好-世界
'Python入门指南' -> python入门指南
'Python 入门 指南' -> python-入门-指南
'Ｐｙｔｈｏｎ ３：入门' -> python-3-入门
'中文\u200b标题' -> 中文-标题
'读书📚笔记' -> 读书-笔记
```

- 对比第 2、3 行可以看到，连续的中英文会连在一起。库不会自动给中文分词，输入中的空格可以明确标出分词位置。
- NFKC 规范化会把全角英文字母和数字转成半角形式，默认的小写转换仍然生效。
- 示例用 `!r` 将零宽空格显示成 `\u200b`。零宽空格、中文逗号和书本表情出现在词间时，在默认过滤规则下都产生了连字符。

## 第 15 步：常见坑

| 容易遇到的问题 | 原因与处理方法 |
| --- | --- |
| 整词截断后仍出现半个词（ex02） | 如果一个词也没保留下来，函数会按字符截断。例如 `slugify("One Two", max_length=2, word_boundary=True, save_order=True)` 返回 `"on"`。需要完整首词时，先确认长度上限能容纳它。 |
| 路径为空或重名（ex03、ex04） | 纯标点标题会得到空串，不同标题也可能生成同一标签。可用 `or "post"` 补空值，用独立编号区分文章，并保存首次生成的路径。 |
| 替换次数超出预期（ex06） | `slugify("a", replacements=[("a", "aa")])` 默认执行两轮，得到 `"aaaa"`。只想在清理前替换一次时，指定 `replacement_stage="pre"`，结果为 `"aa"`。 |
| 自定义正则删掉了想保留的字符（ex06） | `regex_pattern` 匹配要过滤的内容。对 `"v2.1"` 使用 `r"[a-z0-9]+"` 只会留下 `"."`。用 `r"[^a-z0-9.]+"` 才能保留这个版本号。 |
| 中文被转写，或提示缺少转写模块（ex07） | 需要保留中文时传入 `allow_unicode=True`。需要 ASCII 转写时，先确认所选后端在本地可用。显式指定的后端缺失时不会自动换用其他后端。 |

## 第 16 步：本地测试与示例运行汇总

在项目根目录使用 Python 3.12.3 离线运行，确认导入的是当前目录的 `slugify/` 包（10.0.1）。

| 检查范围 | 实际结果 |
| --- | --- |
| `python3 -B -m unittest test_local` | 43 项测试全部通过，0 失败、0 错误、0 跳过。 |
| `examples_local/` 下的全部 7 个脚本（ex01 至 ex07） | 逐个运行，退出码均为 0。共 33 行标准输出，与各节记录逐行一致。 |

本次没有需要修复的失败项。ex03 中的 `TypeError` 是示例主动捕获并打印的预期结果。本次统计仅覆盖学习项目的测试与示例，未运行仓库原有的 `tests/` 测试套件。

## 第 17 步：学习总结与适用场景

`slugify()` 适合把标题转换为便于阅读和分享的短标签。选择参数时，先确定要保留的文字，再决定分隔符、长度和替换规则。用真实业务中可能出现的文本类型做对照测试，尤其要检查空结果、重名和截断位置。

| 适用场景 | 推荐做法 | 对应示例 |
| --- | --- | --- |
| 博客文章或商品详情页 | 用独立 ID 定位记录。发布时生成并保存 slug，对路径段做 URL 编码。标题变更或升级依赖后保留已发布的路径。 | [文章路径](examples_local/ex04_real.py) |
| 批量整理文章清单 | 保留原始编号和标题，另加一列保存 slug，便于检查空值和重复项。 | [CSV 处理](examples_local/ex05_compose.py) |
| 中文或多语言目录 | 用 `allow_unicode=True` 保留文字。需要明确词边界时，在输入中加入空格。若目标系统只接受 ASCII，选定转写后端并核对输出。 | [中文标题](examples_local/ex07_unicode.py) |
| 有长度限制的标签 | 用 `max_length` 限制字符数，按需要配合 `word_boundary` 和 `save_order`。若目标限制的是字节数，还要检查编码后的长度。 | [整词截断](examples_local/ex02_more.py) |

**使用边界**。生成过程会丢失信息，例如 `Python Tips!` 和 `Python: Tips` 都会变成 `python-tips`。需要还原输入时保留原文，需要唯一性时由应用检查冲突。自定义正则和后置替换还可能保留特殊字符，写入文件名或 URL 路径前应按目标系统的规则校验。

### 最终测试结果

在 Python 3.12.3 下离线运行，确认导入的是当前项目的 `slugify/`。完整的 pytest 套件因环境缺少 `pytest` 无法启动，以下为实际完成的检查。

| 检查方式 | 结果 |
| --- | --- |
| `python3 -B -m unittest test_local` | 本地 43 项全部通过，已包含在下一行的统计中。 |
| `python3 -B -m unittest discover -v` | 共 180 项，150 项通过，28 项报错，1 项整体跳过，另 1 项中有 7 个子用例跳过。无断言失败。 |
| 用 `unittest.FunctionTestCase` 单独运行 [test_interface.py](tests/test_interface.py) 中的函数 | 4 项全部通过。默认的 `unittest` 发现机制未收集这 4 项。 |

去重后共计 **184 项检查记录，154 项通过**。28 项报错包括 8 个测试模块因缺少 `pytest` 导入失败，以及 20 项因缺少转写后端报错（含 1 项命令行测试）。`unittest` 报告的 8 次跳过包含 7 个子用例。由于部分模块未能加载，完整套件的用例总数尚未确认。
