# Inflection 学习笔记

## 解决什么问题

Inflection 将 Ruby on Rails 的 Inflector 移植到 Python，用于处理英语名词的单复数和字符串命名格式。它能在驼峰命名与下划线命名之间转换，也能从模型名生成表名、从字段名生成显示文本，或把标题转换成适合 URL 的短串。

## 公开 API

根据 `README.rst` 和 `inflection/__init__.py`，包中有 12 个公开函数，返回类型均标注为 `str`。下表的数字参数使用整数，其余示例的输入文本使用字符串。

| 函数签名 | 用途 | 示例 |
| --- | --- | --- |
| `pluralize(word)` | 将末尾的英语名词转为复数 | `"child"` → `"children"` |
| `singularize(word)` | 将英语复数名词转为单数 | `"children"` → `"child"` |
| `camelize(string, uppercase_first_letter=True)` | 默认转为大驼峰，第二个参数传 `False` 可转为小驼峰 | `"device_type"` → `"DeviceType"` 或 `"deviceType"` |
| `underscore(word)` | 拆分驼峰单词，将连字符换成下划线并转为小写 | `"DeviceType"` → `"device_type"` |
| `dasherize(word)` | 将下划线替换为连字符 | `"device_type"` → `"device-type"` |
| `tableize(word)` | 先调用 `underscore`，再调用 `pluralize`，生成表名 | `"DeviceType"` → `"device_types"` |
| `humanize(word)` | 去掉末尾的 `_id`，将下划线换成空格，首字母大写 | `"device_type_id"` → `"Device type"` |
| `titleize(word)` | 将字符串整理为各词首字母大写的标题 | `"device_type"` → `"Device Type"` |
| `transliterate(string)` | 用 Unicode NFKD 分解字符，丢弃分解后仍非 ASCII 的字符 | `"café"` → `"cafe"` |
| `parameterize(string, separator='-')` | 生成小写的 URL 短串，可指定分隔符 | `"Café Menu!"` → `"cafe-menu"` |
| `ordinal(number)` | 返回整数的英语序数词后缀 | `21` → `"st"` |
| `ordinalize(number)` | 返回带序数词后缀的数字字符串 | `21` → `"21st"` |

## 常见坑

- **单复数转换依赖词尾规则。** `sheep` 在两个方向上都保持原样，但对已经是单数的 `campus` 调用 `singularize` 会得到 `campu`。只在已知输入是复数时做还原。
- **缺失值和空串的处理不同。** 示例 03 中 `pluralize("")` 返回空串，`underscore(None)` 抛出 `TypeError`。当前版本的 `pluralize(None)` 却会原样返回 `None`。从外部读取字段时，先处理缺失值再调用字符串函数。
- **命名转换会丢失信息。** 示例 01 中的 `device_type` 能往返转换，但 `camelize(underscore("IOError"))` 得到 `"IoError"`。示例 04 中的 `humanize` 还会去掉末尾的 `_id`。需要还原字段名时应保留原名。
- **统一 CSV 表头可能覆盖数据。** 示例 05 用转换后的列名构建字典。如果同时出现 `stockCount` 和 `stock-count`，两者都会变成 `stock_count`，后一列会覆盖前一列。导入前可先检查转换后的列名是否重复。
- **空分隔符仍会保留原有的下划线和连字符。** 示例 02 中 `separator=""` 能拼接各词，但 `parameterize("A_B-C D", separator="")` 得到 `"a_b-cd"`。如需纯字母数字结果，还要单独处理 `_` 和 `-`。
- **中文标题可能生成空串或重复的 URL 短串。** 示例 07 中 `商品目录` 得到空串，`红茶Ａ１２` 和 `绿茶Ａ１２` 都得到 `a12`。用作商品链接时，可用唯一商品编号区分结果，并在短串为空时直接使用编号。

## 内部实现

实现集中在 [inflection/__init__.py](inflection/__init__.py)。以 `tableize("ProductCategory")` 为例，`underscore` 先把模型名拆成 `product_category`，`pluralize` 再把末尾的 `ry` 换成 `ries`，得到 `product_categories`。这两步分别依赖单词边界和词尾规则。

### 单复数规则怎样存储和匹配

| 模块级数据结构 | 内容 | 用途 |
| --- | --- | --- |
| `PLURALS` | 复数规则列表，导入时从 23 条扩充到 47 条 | 按优先级查找复数替换规则，最后一条在末尾加 `s` |
| `SINGULARS` | 单数规则列表，导入时从 34 条扩充到 46 条 | 按优先级查找单数替换规则，最后一条去掉末尾的 `s` |
| `UNCOUNTABLES` | 含 11 个小写词的集合，如 `sheep`、`rice` | 在查规则表之前判断是否保留原词 |

两个列表共用类型别名 `RegexReplaceList`，每项是 `(正则表达式, 替换模板)` 字符串对。大多数表达式用 `(?i)` 忽略大小写，用 `$` 限定词尾。函数依次调用 `re.search`，找到第一条匹配的规则就用 `re.sub` 替换并立即返回。没有匹配时返回原串。

以开头的表名为例，规则 `(?i)([^aeiouy]|qu)y$` 匹配 `product_category` 末尾的 `ry`。第一组捕获 `r`，替换模板 `\1ies` 用 `\1` 保留这个字母，再接上 `ies`。后面追加 `s` 的通用规则不会再执行。

**规则顺序决定结果。** 模块末尾调用私有函数 `_irregular`，用 `insert(0, ...)` 把不规则词的规则插到列表头部。后注册的 `human → humans` 排在 `man → men` 前面，避免把 `human` 误改成 `humen`。它还会为已有的复数注册保留规则，所以 `pluralize("people")` 仍是 `people`。单复数首字母相同时用捕获组保留其大小写，首字母不同时分别生成大小写规则，如 `cow → kine` 和 `Cow → Kine`。

**两个方向对集合的检查不同。** `pluralize` 对空串直接返回，其他字符串转小写后按整串查集合。`singularize` 则遍历集合，用 `\b` 和 `\Z` 检查末尾的完整单词。因此 `"white sheep"` 转单数时原样返回，转复数时却会得到 `"white sheeps"`。处理短语时需要留意这一点。

### 命名拆分与显示文本

- `underscore` 用两次正则替换插入下划线。第一遍识别大写缩写与后续单词的边界，将 `HTTPServer2Port` 拆成 `HTTP_Server2Port`。第二遍在小写字母或数字与大写字母之间分隔，得到 `HTTP_Server2_Port`。最后将连字符换成下划线并转小写，得到 `http_server2_port`。
- `camelize` 用 `(?:^|_)(.)` 捕获开头或下划线后的字符，回调函数将其大写并替换整个匹配片段。小驼峰模式把原串的小写首字符与大驼峰结果去掉首字符后的部分拼接起来。`dasherize` 只调用 `replace("_", "-")`。
- `humanize` 依次去掉末尾的 `_id`、把下划线换成空格、将英文字母转小写，再将开头的字母大写。`titleize` 组合 `underscore`、`humanize` 和 `str.title`，再用正则处理词首。它在这组操作前后都将序数词后缀转为小写，避免拆开数字与后缀，并让 `"2ND PART"` 最终变成 `"2nd Part"`。

### 从 Unicode 文本生成 URL 短串

1. `transliterate` 用 `unicodedata.normalize("NFKD", string)` 分解字符，再以 `ascii` 编码并忽略无法编码的部分，最后解码为字符串。`é` 分解后保留 `e`，而 `中文` 没有可保留的 ASCII 部分。
2. `parameterize` 在上述结果中保留英文字母、数字、连字符和下划线，将连续的其他字符替换成一个分隔符。替换时用回调直接返回分隔符，所以示例 06 中的 `r"\1"` 会按字面值插入。
3. 分隔符非空时，函数先用 `re.escape` 将它转义后放入正则，再处理重复和首尾分隔符。去重表达式直接在分隔符后接 `{2,}`，量词只作用于最后一个字符，因此多字符分隔符未必会按整体去重。最后对结果调用 `lower()`。

### 序数词后缀

`ordinal` 先取 `abs(int(number))`，用 `% 100` 检查末两位是否为 11、12、13，命中就返回 `th`。其余情况用 `% 10` 取个位，查字典 `{1: "st", 2: "nd", 3: "rd"}`，默认返回 `th`。`ordinalize` 将原数值和后缀拼接，因此负号会保留，如 `-112th` 和 `-21st`。

## 示例 01 · 基本用法

在项目根目录运行 [ex01_basic.py](examples_local/ex01_basic.py)。

```bash
python3 -B examples_local/ex01_basic.py
```

实际输出如下。

```text
pluralize("child") -> children
singularize("children") -> child
camelize("device_type") -> DeviceType
camelize("device_type", False) -> deviceType
underscore("DeviceType") -> device_type
```

## 示例 02 · 用 `parameterize` 指定 URL 分隔符

在项目根目录运行 [ex02_more.py](examples_local/ex02_more.py)。

```bash
python3 -B examples_local/ex02_more.py
```

实际输出如下。

```text
title = 'Café & Tea Menu!'
parameterize(title) -> cafe-tea-menu
parameterize(title, separator="_") -> cafe_tea_menu
parameterize(title, separator="") -> cafeteamenu
```

这个例子中，`Café` 变为 `cafe`。词间的空格和 `&` 默认替换为连字符，传入 `separator="_"` 时改用下划线，传入 `separator=""` 时直接拼接各词。

## 示例 03 · 边界情况

在项目根目录运行 [ex03_edge.py](examples_local/ex03_edge.py)。

```bash
python3 -B examples_local/ex03_edge.py
```

实际输出如下，其中 `''` 表示空字符串。

```text
pluralize('') -> ''
pluralize('sheep') -> 'sheep'
parameterize('!!!') -> ''
parameterize('中文') -> ''
parameterize('  Café  &  Tea!!!  ') -> 'cafe-tea'
underscore(None) -> TypeError
```

- `pluralize` 原样返回空字符串和单复数同形的 `sheep`。
- `parameterize` 会去掉首尾分隔符，所以 `'!!!'` 得到空串。`'中文'` 也得到空串，因为这两个汉字在转换为 ASCII 时被丢弃。
- `underscore` 需要字符串。传入 `None` 时，示例捕获了 `TypeError` 并打印异常类型。

## 示例 04 · 生成商品分类数据字典

商品后台的 API 使用小驼峰字段名，数据库使用下划线列名。可以用 [ex04_real.py](examples_local/ex04_real.py) 从模型名和字段列表生成 Markdown 对照表，供开发人员核对字段和界面标签。

在项目根目录运行以下命令。

```bash
python3 -B examples_local/ex04_real.py
```

实际输出如下。

```markdown
## Product Category (`product_categories`)

| API 字段 | 数据库列名 | 界面标签 |
| --- | --- | --- |
| `categoryName` | `category_name` | Category name |
| `parentCategoryId` | `parent_category_id` | Parent category |
| `displayOrder` | `display_order` | Display order |
| `isActive` | `is_active` | Is active |
```

`titleize` 和 `tableize` 分别从模型名生成标题和表名。以 `parentCategoryId` 为例，`underscore` 生成列名 `parent_category_id`，再由 `humanize` 去掉末尾的 `_id`，得到界面标签 `Parent category`。

## 示例 05 · 将库存 CSV 转为 JSON

[ex05_compose.py](examples_local/ex05_compose.py) 用 `io.StringIO` 把示例文本当作文件交给 `csv.DictReader` 读取，再用 `inflection.underscore` 统一表头 `ProductCode,productName,stock-count` 的命名格式。最后将库存量转为整数，用 `json.dumps` 输出 JSON。

在项目根目录运行以下命令。

```bash
python3 -B examples_local/ex05_compose.py
```

实际输出如下。

```json
[
  {
    "product_code": "001",
    "product_name": "陶瓷杯",
    "stock_count": 12
  },
  {
    "product_code": "002",
    "product_name": "笔记本, A5",
    "stock_count": 0
  }
]
```

示例只将 `stock_count` 转为整数，商品编码仍是字符串，因此保留了前导零。第二条商品记录的名称在 CSV 中用双引号包围，`csv.DictReader` 会将 `笔记本, A5` 读成一个字段。

## 示例 06 · 多字符分隔符与特殊字符

在项目根目录运行 [ex06_options.py](examples_local/ex06_options.py)，比较 `parameterize` 的三种 `separator` 设置。

```bash
python3 -B examples_local/ex06_options.py
```

实际输出如下。

```text
text = '!!API v2 / Product_List!!'
separator='::' -> api::v2::product_list
separator='.' -> api.v2.product_list
separator='\\1' -> api\1v2\1product_list
```

- `"::"` 展示了多字符分隔符。中间的 ` / ` 整段被替换为一组 `::`，原有的下划线保留。
- `"."` 和 `r"\1"` 都按字面值插入。最后一行左侧用 `repr` 显示分隔符，所以一个反斜杠显示为两个。右侧直接打印结果，每个分隔符都是一个反斜杠和数字 1。

## 示例 07 · 中文与 Unicode 字符

在项目根目录运行 [ex07_unicode.py](examples_local/ex07_unicode.py)，比较命名转换和生成 URL 短串时保留的字符。

```bash
python3 -B examples_local/ex07_unicode.py
```

实际输出如下。

```text
underscore('商品ItemCount') -> '商品item_count'
transliterate('商品目录') -> ''
parameterize('商品目录') -> ''
transliterate('Café 中文 Menu') -> 'Cafe  Menu'
parameterize('Café 中文 Menu') -> 'cafe-menu'
transliterate('红茶Ａ１２') -> 'A12'
parameterize('红茶Ａ１２') -> 'a12'
transliterate('绿茶Ａ１２') -> 'A12'
parameterize('绿茶Ａ１２') -> 'a12'
```

- `underscore` 保留汉字。它能识别 `ItemCount` 中的大小写边界，但不会在 `商品` 和 `Item` 之间插入下划线。
- `transliterate` 先做 Unicode NFKD 分解，再丢弃非 ASCII 字符。`é` 变成 `e`，汉字被移除。去掉 `中文` 后留下的两个空格会被 `parameterize` 合并为一个连字符。
- 全角编号 `Ａ１２` 转成 `A12`，红茶和绿茶最终都得到 `a12`。用商品名生成 URL 时，要留意结果可能为空或重复。

## 学习总结与适用场景

Inflection 适合处理命名约定明确的英文标识符和短文本。同一个字段可以有多种写法。以 [示例 04](examples_local/ex04_real.py) 为例，接口传入 `parentCategoryId`，用 `underscore` 得到数据库列名 `parent_category_id`，再用 `humanize` 得到界面标签 `Parent category`。标签已丢失 `_id`，写回数据时仍要使用原字段名。

| 场景 | 推荐用法 | 使用边界 |
| --- | --- | --- |
| 接口字段与 CSV 表头 | 用 `underscore` 统一列名，用 `camelize(name, False)` 生成小驼峰字段名 | [示例 05](examples_local/ex05_compose.py) 分开处理字段名和字段值。实际导入时还应在建字典前检查重名 |
| 模型与数据库表 | 使用英文复数表名的项目可用 `tableize` 生成候选表名 | 已有表名和特殊词形需与实际数据库核对 |
| 英文界面和报表 | 用 `humanize` 生成字段标签、`titleize` 生成标题、`ordinalize` 显示名次 | 单复数规则只处理词形。涉及完整句子或多语言文案时，仍需按语境选择表达 |
| 商品链接 | 用 `parameterize` 从标题生成可读的 URL 片段 | [示例 07](examples_local/ex07_unicode.py) 展示了中文被丢弃的情况。保留原标题，用唯一商品编号定位记录 |

实际选用时，先判断结果是否需要**可逆**或**唯一**。需要还原输入时保留原值或映射表，需要区分不同记录时检查空值和冲突。对项目中的缩写、不规则名词和中英文混排字段，可参照 [test_local.py](test_local.py) 将预期转换写成多组测试用例。

## 本地测试与示例运行汇总（第 16、17 步）

在项目根目录使用 Python 3.12.3 离线运行，确认导入的是当前目录的 `inflection/__init__.py`（0.6.1）。

| 检查范围 | 通过数 / 总数 | 运行方式与结果 |
| --- | ---: | --- |
| 本地单元测试 `test_local.py` | 48 / 48 | 运行 `python3 -B -m unittest -v test_local`，无失败、错误或跳过 |
| 示例脚本 `examples_local/` | 7 / 7 | 按示例 01 至 07 的命令逐个运行，退出码均为 0，标准错误均为空，标准输出与上文记录逐字节一致 |
| 仓库原有测试 `test_inflection.py` | 517 / 517 | 环境未安装 `pytest`，用标准库在内存中展开 27 个测试函数的参数组合，再用 `unittest` 执行 |
| 源码文档示例 | 39 / 39 | 用 `doctest.testmod(inflection)` 验证函数文档中的示例 |

**最终复测共 604 项，全部通过。** 本地单元测试按 48 个测试方法计数，方法内的 `subTest` 不重复计数。加上仓库原有的 517 个用例和 39 个文档测试，失败、错误和跳过均为 0。另有 7 个示例脚本全部运行成功，示例 03 捕获的 `TypeError` 符合预期。
