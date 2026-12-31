# Boltons 学习笔记

## 解决什么问题

Boltons 补充 Python 标准库，帮开发者少写重复的工具代码。例如，`iterutils.chunked_iter` 能把记录分批并按需补齐末批，`urlutils.QueryParamDict` 能保留查询串中同名参数的所有值，`fileutils.atomic_save` 能避免文件写到一半就覆盖旧内容。

按 [README](README.md) 的介绍，库中有 230 多个工具，采用 BSD 许可，使用纯 Python 实现，无第三方运行时依赖。可以整包使用，也可以把需要的模块单独放进项目。[包入口](boltons/__init__.py) 只定义版本号 `__version__ = '26.2.1dev'`，具体工具从子模块导入。

```python
from boltons.iterutils import chunked, windowed

chunked([1, 2, 3, 4, 5], 2)   # [[1, 2], [3, 4], [5]]
windowed([1, 2, 3, 4, 5], 2)  # [(1, 2), (2, 3), (3, 4), (4, 5)]
```

## 示例 01　生成并缓存网址片段

在项目根目录运行 [ex01_basic.py](examples_local/ex01_basic.py) 的命令是 `python3 -B examples_local/ex01_basic.py`。本次运行的实际输出如下。

```text
Hello, World! -> hello_world
Python Basics -> python_basics
Hello, World! -> hello_world
缓存命中 1 次，未命中 2 次
```

`slugify` 默认把单词转为小写并用下划线连接。`LRU(on_miss=slugify)` 在首次遇到每个标题时调用它并缓存结果。第三个标题与第一个相同，所以第三次查找直接命中缓存。

## 示例 02　用 OrderedMultiDict 读取重复的查询参数

[ex02_more.py](examples_local/ex02_more.py) 用键值对列表表示 `tag=python&sort=new&tag=tools`，两个 `tag` 之间隔着一个 `sort`。在项目根目录运行 `python3 -B examples_local/ex02_more.py`，三项断言均通过，实际输出如下。

```text
items(multi=False) [('tag', 'tools'), ('sort', 'new')]
items(multi=True) [('tag', 'python'), ('sort', 'new'), ('tag', 'tools')]
todict(multi=True) {'tag': ['python', 'tools'], 'sort': ['new']}
```

- `items(multi=False)` 是默认行为。键按首次出现的顺序排列，每个键取最后一个值，所以第一项是 `('tag', 'tools')`。
- `items(multi=True)` 按原顺序返回所有键值对，保留两个 `tag` 在 `sort` 前后的位置。
- `todict(multi=True)` 按键把值归入列表，即使只有一个值，`sort` 对应的也是 `['new']`。

## 示例 03　空标题、特殊字符与截断长度

在项目根目录运行 `python3 -B examples_local/ex03_edge.py`。[ex03_edge.py](examples_local/ex03_edge.py) 的 6 个边界用例均通过，最后一行是脚本捕获的预期异常。

```text
slugify('') -> ''
slugify('  !!!  ') -> '_'
slugify('Café / Python，入门!') -> 'café_python，入门'
ellipsize('学习笔记', max_len=4) -> '学习笔记'
ellipsize('学习笔记', max_len=3) -> '学习…'
ellipsize('学习笔记', max_len=1) -> ValueError: expected max_len greater than length of ellipsis '…', not 1
```

- `slugify` 对空字符串返回空字符串。非空输入若全是 ASCII 标点和空白，则返回默认分隔符 `_`。第三个例子中，斜杠和两侧空格合并为一个 `_`，重音字母 `é` 和全角逗号 `，` 都保留。
- `ellipsize` 在标题长度刚好等于上限时保留原文。上限缩到 3 时，省略号占一个字符，正文只保留两个字。上限必须大于省略号的长度，因此 `max_len=1` 会触发 `ValueError`。

## 示例 04　从订单明细生成文具店销售日报

[ex04_real.py](examples_local/ex04_real.py) 用 `StringIO` 模拟当天导出的 JSON Lines 文件，内含 4 行虚构的订单明细。`JSONLIterator` 逐行读取，脚本只保留已付款记录，用 `OrderedMultiDict.add` 按商品编码（SKU）追加明细，再用 `todict(multi=True)` 取出每种商品的全部记录。最后用 `Table.to_text()` 输出销量（Qty）和销售额（Sales）。

在项目根目录运行 `python3 -B examples_local/ex04_real.py`，两种商品的明细汇总和合计行均通过断言。实际输出如下。

```text
文具店销售日报（仅已付款，金额单位为元）
 SKU  | Qty | Sales
------|-----|------
 PEN  |  3  | 10.20
 NOTE |  1  | 12.80
TOTAL |  4  | 23.00
```

同款笔（`PEN`）的两笔成交单价不同，用 `Decimal` 按每笔单价计算后相加，得到 `2 × 3.50 + 1 × 3.20 = 10.20` 元。取消的 5 本笔记本（`NOTE`）未计入，实际售出 1 本。全天共售出 4 件，销售额为 23.00 元。

## 示例 05　组合标准库与优先队列生成早班任务表

[ex05_compose.py](examples_local/ex05_compose.py) 用 `io.StringIO` 模拟文具店的 CSV 任务清单。`csv.DictReader` 把每行读成字典，脚本将优先级和分钟数转成整数，用 `boltons.queueutils.PriorityQueue.add` 登记任务。读完清单后，每次用 `pop()` 取出下一项工作，从 09:00 起用 `datetime` 和 `timedelta` 逐项计算起止时间。

在项目根目录运行 `python3 -B examples_local/ex05_compose.py`，任务顺序和总时长的断言均通过。实际输出如下。

```text
09:00–09:10  处理退货
09:10–09:25  核对库存
09:25–09:45  补充货架
09:45–09:50  整理单据
```

清单中用任务名标识同一项工作。第 5 行任务记录将“处理退货”的优先级从 1 提高到 3，因此它排到最前，且只执行一次。“核对库存”和“补充货架”的优先级都是 2，按入队顺序执行。4 项任务共用时 50 分钟。

## 示例 06　用 augpath 处理多重扩展名

[ex06_options.py](examples_local/ex06_options.py) 用同一个虚构路径演示 `boltons.pathutils.augpath` 的 `multidot` 选项。在项目根目录运行 `python3 -B examples_local/ex06_options.py`，路径断言均通过，实际输出如下。

```text
原路径 exports/orders.tar.gz
multidot=False  添加后缀 exports/orders.tar_v2.gz  替换扩展名 exports/orders.tar.zip
multidot=True  添加后缀 exports/orders_v2.tar.gz  替换扩展名 exports/orders.zip
组合选项 backup/daily_orders_v2.tar.gz
```

- 默认的 `multidot=False` 从文件名的最后一个点切分，扩展名为 `.gz`。因此 `suffix="_v2"` 插在 `.tar` 后面，`ext=".zip"` 只替换 `.gz`。
- `multidot=True` 从文件名的第一个点切分，把 `.tar.gz` 整体视为扩展名。要保留完整的 `.tar.gz` 并在它前面插入版本号，就用这个选项。
- 最后一行还用 `dpath="backup"` 替换目录，用 `prefix="daily_"` 添加文件名前缀。`augpath` 只生成路径字符串，不会移动文件或转换压缩格式。

## 公开 API 清单

以下按用途整理 29 个子模块，点击模块名可查看本地源码。对定义了 `__all__` 的模块，清单包含全部声明的导出项，并将表外可显式访问的工具标为“补充”。对其余模块，清单收录模块自身定义的非私有函数、类、别名及常用实例。每个类只列主要方法和属性，省略通用继承方法、内部常量和演示代码。

[迭代与容器](#迭代与容器) · [文本与格式](#文本与格式) · [文件与数据流](#文件与数据流) · [网址与通信](#网址与通信) · [数值与时间](#数值与时间) · [函数与类型](#函数与类型) · [调试与运行环境](#调试与运行环境)

## 迭代与容器

### [iterutils](boltons/iterutils.py)

成对出现的函数中，带 `_iter` 后缀的版本返回迭代器，另一版直接返回列表。

| 用途 | API 与行为 |
| --- | --- |
| 判断输入 | `is_iterable`、`is_scalar`、`is_collection`。字符串和字节串可迭代，这里按标量处理。 |
| 拆分与修剪 | `split`、`split_iter` 按分隔值、多个分隔值或判断函数拆分。用 `lstrip`、`lstrip_iter`、`rstrip`、`rstrip_iter`、`strip`、`strip_iter` 去掉首尾指定值。 |
| 分批 | `chunked`、`chunked_iter` 切成不重叠的批次，可用 `fill` 补齐末批。`chunked_filter` 按批求过滤标记，逐个产出保留项。`chunk_ranges` 生成左闭右开的索引区间，可设重叠量。 |
| 滑动窗口 | `windowed`、`windowed_iter` 每次移动一项。`pairwise`、`pairwise_iter` 专取相邻两项。 |
| 分组与筛选 | `bucketize` 按键分组。`partition` 按首个满足的条件分组，余项归最后一组。`first` 取首个匹配项，`one` 要求恰有一个匹配项，`same` 判断值是否相同。 |
| 去重与排序 | `unique`、`unique_iter` 保留首次出现的项，`redundant` 找重复项。`soft_sorted` 指定哪些项排在首尾，`untyped_sorted` 处理混合类型排序。 |
| 嵌套结构 | `flatten`、`flatten_iter` 递归展开。`remap` 遍历并重建容器，可定制 `default_enter`、`default_visit`、`default_exit` 对应的回调。 |
| 按路径查找 | `get_path` 接受点分字符串或路径序列，查找失败时返回指定默认值或抛出 `PathAccessError`。`research` 返回符合条件的路径和值。 |
| 数值序列 | `frange`、`xfrange` 生成浮点数范围。`backoff`、`backoff_iter` 计算指数退避间隔，支持随机抖动，实际等待和重试由调用方执行。 |
| 标识符 | `GUIDerator`、`SequentialGUIDerator` 生成十六进制标识符，后者按序递增。现成实例为 `guid_iter`、`seq_guid_iter`。 |

### [dictutils](boltons/dictutils.py)

- `OrderedMultiDict`（别名 `OMD`、`MultiDict`）按插入顺序保留重复键值对。`add`、`addlist`、`update_extend` 追加值，普通下标取最后一个值，`getlist` 取该键全部值，`items(multi=True)` 按原顺序取全部键值对。
- 多值操作还有 `poplast`、`popall`、`iterkeys`、`itervalues`、`iteritems`、`todict`、`sorted`、`sortedvalues`、`inverted`、`counts`。
- `OneToOne` 和 `ManyToMany` 维护双向关系，用 `inv` 反查。`OneToOne.unique` 在构造时拒绝重复值。`ManyToMany` 支持 `add`、`remove`、`replace`、`update` 和 `iteritems`。
- `subdict` 按 `keep`、`drop` 筛选键。`FrozenDict` 是不可变字典，`updated` 返回新对象，键值均可哈希时可用作字典键。
- 补充有优化键迭代的 `FastIterOrderedMultiDict` 和哈希失败异常 `FrozenHashError`。

### [cacheutils](boltons/cacheutils.py)

- `LRI` 和 `LRU` 是有容量上限的字典，默认容量 `DEFAULT_MAX_SIZE` 为 128。`LRI` 淘汰最久未写入的项，`LRU` 读取命中也会更新顺序。两者支持 `on_miss` 回调和 `hit_count`、`miss_count`、`soft_miss_count` 计数。
- `cached`、`cachedmethod` 分别用 `CachedFunction`、`CachedMethod` 包装函数和方法。`make_cache_key` 根据调用参数构造缓存键。`cachedproperty` 首次求值后把结果存到实例上。
- `ThresholdCounter` 定期舍弃低频项，适合近似统计高频值。用 `add`、`update` 计数，用 `elements`、`most_common`、`get_common_count`、`get_uncommon_count`、`get_commonality` 读取结果。
- `MinIDMap` 通过弱引用为对象分配可回收的小整数编号，提供 `get`、`drop`、`iteritems`。

### [listutils](boltons/listutils.py)

`BarrelList`（别名 `BList`）把大列表分段存储，适合频繁在中间插入和删除。除常见列表操作外，还有 `from_iterable`、`iter_slice`、`del_slice`。补充类 `SplayList` 用 `shift` 移动元素，用 `swap` 交换位置。

### [setutils](boltons/setutils.py)

- `IndexedSet` 去重并保持插入顺序，支持下标、切片、集合运算，以及 `from_iterable`、`index`、`count`、`pop`、`sort`、`reverse`、`iter_slice`、`iter_intersection`、`iter_difference`。
- `complement` 用排除项表示补集，无需枚举全集即可判断成员关系。例如 `2 in complement({1, 3})` 为真。

### [namedutils](boltons/namedutils.py)

`namedtuple`、`namedlist` 是类型工厂，分别生成字段只读的元组子类和字段可写的列表子类。两者都支持按名称和位置访问，并提供 `_fields`、`_make`、`_asdict`、`_replace`。

### [queueutils](boltons/queueutils.py)

`BasePriorityQueue` 定义 `add`、`remove`、`peek`、`pop`。`HeapPriorityQueue` 用堆，`SortedPriorityQueue` 用有序列表，`PriorityQueue` 是后者的别名。默认数值越大优先级越高，同优先级先入先出。再次添加同一任务可更新优先级。

## 文本与格式

### [strutils](boltons/strutils.py)

| 用途 | API 与行为 |
| --- | --- |
| 命名与拆词 | `camel2under`、`under2camel` 转换驼峰和下划线命名。`split_punct_ws` 按标点和空白拆词，`slugify` 用指定分隔符连接各词。 |
| 英文表达 | `unit_len` 描述数量，`ordinalize` 生成序数，`cardinalize` 按数量选词形，`pluralize`、`singularize` 转换单复数，`human_readable_list` 把列表连成自然语言。 |
| 提取与清理 | `find_hashtags` 提取标签，`a10n` 生成类似 `i18n` 的缩写，`html2text` 提取 HTML 文本，`strip_ansi` 清除终端转义序列，`removeprefix` 去掉指定前缀。 |
| 排版与替换 | `iter_splitlines` 逐行产出，`indent` 缩进，`unwrap_text` 合并段内换行，`ellipsize` 截短文本。`multi_replace` 一次应用多条替换规则，多次使用同组规则可复用 `MultiReplace.sub`。 |
| 编码与校验 | `asciify` 转为 ASCII 字节串，`is_ascii` 检查字符范围，`is_uuid` 校验 UUID，默认检查第 4 版。 |
| 字节处理 | `bytes2human` 格式化字节数，`gzip_bytes`、`gunzip_bytes` 压缩和解压字节串。 |
| 命令行参数 | `escape_shell_args` 选择转义风格，`args2sh`、`args2cmd` 分别按 sh 和 Windows 命令行规则拼接参数。 |
| 整数区间 | `parse_int_list` 展开如 `1-3,5` 的范围，`format_int_list` 压缩连续整数，`complement_int_list` 求缺失区间，`int_ranges_from_int_list` 返回起止值对。 |

补充类 `DeaccenterDict` 和 `HTMLTextExtractor` 分别用于去除重音和提取 HTML 文本。

### [formatutils](boltons/formatutils.py)

- `infer_positional_format_args` 给 `str.format` 模板中的匿名占位符编号。`get_format_args` 提取位置参数、关键字参数及推断类型。
- `tokenize_format_str` 把模板拆成文本和 `BaseFormatField` 对象。用 `set_fname`、`set_fspec`、`set_conv` 修改字段，通过 `fstr` 或 `construct_format_field_str` 还原字段字符串。补充函数 `split_format_str` 返回文本与字段字符串的配对。
- `DeferredValue` 把计算延迟到格式化或调用 `get_value` 时，默认缓存结果。

### [tableutils](boltons/tableutils.py)

`Table` 把内存数据整理成表格。`from_data` 自动判断输入类型，也可用 `from_dict`、`from_list`、`from_object` 指定来源。`extend` 追加行，`to_text` 和 `to_html` 输出文本和 HTML，`get_cell_html` 控制单元格渲染。

补充的模块级函数有 `to_text`、`escape_html`。输入适配类有 `InputType`、`DictInputType`、`ListInputType`、`TupleInputType`、`NamedTupleInputType`、`ObjectInputType`，相关异常为 `UnsupportedData`。

## 文件与数据流

### [fileutils](boltons/fileutils.py)

- `mkdir_p` 递归建目录，`iter_find_files` 按通配符、排除规则和深度查找文件，`copytree` 允许复制到已有目录。
- `atomic_save` 返回 `AtomicSaver` 上下文管理器。默认以二进制模式写同目录的 `.part` 文件，正常退出时刷新并替换目标，出错时默认清理临时文件。写文本可传 `text_mode=True`。
- `FilePerms` 用 `user`、`group`、`other` 表达 POSIX 读写执行权限。支持 `from_int`、`from_path` 和 `int()` 转换。
- 补充接口中，`copy_tree` 与 `copytree` 指向同一函数。`atomic_rename`、`replace` 用于重命名或替换，`rotate_file` 轮换备份，`DummyFile` 模拟空文件。底层辅助函数有 `set_cloexec`、`path_to_unicode`。

### [pathutils](boltons/pathutils.py)

`augpath` 可替换目录、基本名和扩展名，或在基本名前后添加文字。`expandpath` 展开 `~` 和环境变量，`shrinkuser` 把当前用户的主目录前缀缩写为 `~`。

### [ioutils](boltons/ioutils.py)

- `SpooledBytesIO` 和 `SpooledStringIO` 共享基类 `SpooledIOBase`，分别处理字节和文本。先在内存读写，达到阈值时转入临时文件，也可用 `rollover` 主动切换。支持 `read`、`write`、`seek`、`tell`、`getvalue` 等文件操作。
- `is_text_fileobj` 判断文件对象是否处理文本。`MultiFileReader` 把同为文本或同为二进制的多个流接起来读取，`read` 可以跨文件，`seek` 只支持回到开头。

### [jsonutils](boltons/jsonutils.py)

`reverse_iter_lines` 分块倒序读行。`JSONLIterator` 逐行解析 JSON Lines，跳过空行，可用 `reverse` 倒序读、`rel_seek` 按文件比例定位、`ignore_errors` 跳过解析错误。`cur_byte_pos` 给出底层文件当前位置。

### [mboxutils](boltons/mboxutils.py)

`mbox_readonlydir` 继承 `mailbox.mbox`，适用于目录只读、邮箱文件本身可写的场景。`flush` 可能重写并截断原文件，源码提示中断时有损坏邮箱的风险。

## 网址与通信

### [urlutils](boltons/urlutils.py)

- `URL` 可直接解析字符串，也可用 `from_parts` 从组件构建。可读写 `scheme`、`username`、`password`、`host`、`port`、`path`、`path_parts`、`fragment` 等组件。`normalize` 原地规范化，`navigate` 根据目标地址返回新对象。`get_authority` 默认输出主机名和非默认端口，`to_text` 输出完整地址。
- `query_params`（简写 `qp`）是 `QueryParamDict`。它继承 `OrderedMultiDict`（`OMD`），保留重复参数及顺序，支持 `from_text`、`to_text`。例如 `QueryParamDict.from_text("tag=a&tag=b").getlist("tag")` 得到 `["a", "b"]`。
- `find_all_links` 从文本中提取链接。`parse_url`、`parse_host`、`parse_qsl` 分别解析地址、主机和查询参数，`resolve_path_parts` 处理路径中的 `.` 和 `..`。解析异常为 `URLParseError`。
- `quote_userinfo_part`、`quote_path_part`、`quote_query_part`、`quote_fragment_part` 按组件做百分号编码。用 `unquote` 或 `unquote_to_bytes` 解码为文本或字节。模块还定义了 `to_unicode` 和用于延迟解析的 `cachedproperty`。
- `register_scheme` 更新协议规则，涉及 `SCHEME_PORT_MAP` 和 `NO_NETLOC_SCHEMES`。`URL.default_port` 与 `URL.uses_netloc` 据此判断默认端口和网络位置部分的使用规则。

### [socketutils](boltons/socketutils.py)

- `BufferedSocket` 包装已有套接字。`recv` 读取至多指定字节，`recv_size` 读满指定长度，`recv_until` 读到分隔符，`recv_close` 读到对端关闭，`peek` 预读。发送用 `send`、`sendall`，也可先 `buffer` 再 `flush`。
- 用 `getrecvbuffer`、`getsendbuffer` 查看缓冲区，用 `settimeout`、`gettimeout`、`setblocking`、`setmaxsize` 管理读写限制。模块常量 `DEFAULT_TIMEOUT` 为 10 秒，`DEFAULT_MAXSIZE` 为 32 KiB。
- `NetstringSocket` 用 `read_ns`、`write_ns` 按长度前缀收发消息。
- 异常基类为 `Error`，常见子类有 `Timeout`、`ConnectionClosed`、`MessageTooLong`。协议异常 `NetstringProtocolError` 下还有 `NetstringInvalidSize`、`NetstringMessageTooLong`。

## 数值与时间

### [mathutils](boltons/mathutils.py)

- `clamp` 把值限制在上下界内。`ceil`、`floor` 向上或向下取整，传入 `options` 时从候选值中选取相应方向的最近值。
- `Bits` 表示保留位宽的比特序列，支持索引、切片、按位与、按位或及移位。可用 `from_list`、`from_bin`、`from_hex`、`from_int`、`from_bytes` 构造，用 `as_list`、`as_bin`、`as_hex`、`as_int`、`as_bytes` 导出。

### [statsutils](boltons/statsutils.py)

`Stats` 包装一组数据，按需计算并缓存描述性统计量。下表中的名称既是实例属性，也是模块动态生成的同名函数。例如 `Stats([1, 2, 6]).mean` 和 `mean([1, 2, 6])` 都得到 `3.0`。

| 指标 | 属性及同名函数 |
| --- | --- |
| 集中趋势 | `mean`、`median`、`mode`、`trimean` |
| 离散程度 | `iqr`、`variance`、`std_dev`、`median_abs_dev`、`rel_std_dev` |
| 分布形态 | `skewness`、`kurtosis`、`pearson_type` |

- `count`、`min`、`max` 和 `mad` 只作为实例属性提供，`mad` 是 `median_abs_dev` 的别名。
- 实例方法 `get_quantile` 计算分位数，`get_zscore` 计算标准分数，`trim_relative` 按比例去掉两端数据，`clear_cache` 清空计算缓存。
- 实例方法和模块函数 `describe` 都能生成字典、列表或文本摘要。用 `Stats.get_histogram_counts` 分箱计数，用模块函数 `format_histogram_counts` 格式化计数，或直接调用 `Stats.format_histogram` 输出文本直方图。

### [timeutils](boltons/timeutils.py)

- `isoparse` 解析一部分 ISO 8601 日期时间格式，`strpdate` 按格式解析日期。`parse_timedelta`（别名 `parse_td`）把 `"1h 30m"` 这类时长转为 `timedelta`。
- `total_seconds` 计算时长的总秒数，`dt_to_timestamp` 转为 Unix 时间戳，未标时区时按 UTC 处理。`decimal_relative_time` 返回数值与单位，`relative_time` 返回英文相对时间。
- `daterange` 迭代日期，可用天数、`timedelta` 或年、月、日三元组作步长，默认不含终点。
- `ConstantTZInfo` 表示固定偏移，`LocalTZInfo` 表示本地时区，`USTimeZone` 实现美国时区规则。预定义实例有 `UTC`、`LocalTZ`、`Eastern`、`Central`、`Mountain`、`Pacific`。时间常量有 `EPOCH_AWARE`、`ZERO`、`HOUR`。

## 函数与类型

### [funcutils](boltons/funcutils.py)

- `wraps`、`update_wrapper` 在包装函数时保留或调整调用签名。`injected` 指明由包装器提供的参数，`expected` 声明对调用方新增的参数。
- `FunctionBuilder` 可以从零或用 `from_func` 构造函数定义。用 `get_arg_names`、`get_defaults_dict`、`get_sig_str`、`get_invocation_str` 查看参数和调用形式，`add_arg`、`remove_arg` 改参数，`get_func` 生成函数。相关异常为 `ExistingArgument`、`MissingArgument`，`NO_DEFAULT` 表示无默认值。
- `InstancePartial` 支持把偏函数绑定为实例方法，`CachedInstancePartial` 还缓存绑定结果，`partial` 是后者的别名。`once` 缓存无参函数首次成功调用的结果，`noop` 接受任意参数并返回 `None`。
- `get_module_callables` 查找模块定义的类型和函数，`mro_items` 按方法解析顺序遍历类属性，`dir_dict` 读取对象属性，`copy_function` 浅复制函数。
- `inspect_formatargspec`、`format_invocation` 分别格式化签名和调用表达式。`format_exp_repr`、`format_nonexp_repr` 生成两种对象表示。比较运算装饰器有 `partial_ordering` 和为兼容旧版本保留的 `total_ordering`。

### [typeutils](boltons/typeutils.py)

`make_sentinel` 创建唯一哨兵对象，便于区分“未传参”和显式传入 `None`。`issubclass` 在内置检查抛出 `TypeError` 时返回 `False`。`get_all_subclasses` 递归查找子类。`classproperty` 定义通过类访问的只读属性。

### [deprutils](boltons/deprutils.py)

`deprecate_module_member(mod_name, name, message)` 为已加载模块的成员登记弃用提示。`DeprecatableModule` 包装模块，在读取已登记的成员时发出 `DeprecationWarning`。

## 调试与运行环境

### [tbutils](boltons/tbutils.py)

- `Callpoint` 表示单帧，可由 `from_current`、`from_frame`、`from_tb` 创建。`TracebackInfo` 组织多帧，提供 `from_frame`、`from_traceback`、`from_dict`、`get_formatted`。
- `ExceptionInfo` 把异常类型、消息和回溯组合起来，提供 `from_current`、`from_exc_info`、`get_formatted`、`get_formatted_exception_only`。以上三类都支持 `to_dict`。
- `ContextualCallpoint`、`ContextualTracebackInfo`、`ContextualExceptionInfo` 还会记录附近源码和局部变量的字符串表示。
- `print_exception` 打印异常。`ParsedException` 从已有回溯文本提取结构化信息，提供 `from_string`、`to_string`、`to_dict` 和 `source_file`。
- 补充有 `ParsedException` 的别名 `ParsedTB`、单独格式化异常的 `format_exception_only` 和替换默认异常钩子的 `fix_print_exception`。

### [excutils](boltons/excutils.py)

`ExceptionCauseMixin` 让自定义异常保留原始异常 `cause` 和根因 `root_cause`，可用 `get_str` 格式化带原因的异常信息。源码标明该混入类仍在开发中。

### [debugutils](boltons/debugutils.py)

`pdb_on_signal`、`pdb_on_exception` 分别在收到信号和遇到未捕获异常时进入调试器。`wrap_trace` 跟踪对象的属性访问、方法调用、返回和异常。补充的默认输出钩子为 `trace_print_hook`，使用 `brief_repr` 缩短对象表示。

### [gcutils](boltons/gcutils.py)

`get_all` 查找垃圾回收器能发现的指定类型实例，可包含子类，PyPy 上不提供此函数。`GCToggler` 在代码块中暂停自动垃圾回收，退出时恢复原状态。预置上下文管理器有 `toggle_gc` 和退出时额外执行一次回收的 `toggle_gc_postcollect`。

### [ecoutils](boltons/ecoutils.py)

`get_python_info` 整理解释器信息，`get_profile` 汇总运行环境，`dumps` 和 `get_profile_json` 生成 JSON，`main` 打印报告。`ECO_VERSION` 表示报告格式版本。默认报告可能包含用户名、主机名、工作目录和命令行参数。`get_profile(scrub=True)` 可遮盖这些字段，`get_profile_json` 只接收 `indent` 参数。

### [easterutils](boltons/easterutils.py)

`gobs_program` 是彩蛋函数，调用后会持续循环打印，直到被中断。
