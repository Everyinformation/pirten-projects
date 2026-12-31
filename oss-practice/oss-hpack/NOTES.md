# hpack 学习笔记

## 解决什么问题

同一条 HTTP/2 连接上的请求和响应常常重复发送相同的首部字段。`hpack` 用纯 Python 实现 RFC 7541 定义的 HPACK，在有序的首部字段列表与压缩后的二进制首部块之间转换，减少传输量。它供 `h2` 等 HTTP/2 实现调用，网络收发和帧处理由调用方负责。

静态表预存常用字段。例如，`(':method', 'GET')` 对应静态表第 2 项，编码后只占一个字节 `0x82`。动态表记录此前添加的字段，后续首部块可以用索引引用它们。需要直接写出的字段名或值还可以用 Huffman 编码压缩。

动态表会跨首部块保留状态。同一连接上，发送时应复用同一个编码器，接收时应复用同一个解码器，并按传输顺序处理首部块。

## 公开 API

以下 10 个名称均可从 `hpack` 直接导入，清单依据 `src/hpack/__init__.py` 的 `__all__` 和 `docs/source/api.rst`。

### 编码与解码

| 接口 | 用途 |
| --- | --- |
| `Encoder()` | 创建有状态的编码器。 |
| `Encoder.encode(headers, huffman=True)` | 将字典或可迭代的字段序列编码为一个首部块，返回 `bytes`。默认启用 Huffman 编码。 |
| `Decoder(max_header_list_size=65536)` | 创建有状态的解码器，默认允许单个首部块解压后最多占 64 KiB。每个字段按名称与值的字节数之和再加 32 字节计算。 |
| `Decoder.decode(data, raw=False)` | 接收一个完整的首部块，按原顺序返回字段二元组列表。默认按 UTF-8 解码为 `str`，指定 `raw=True` 则保留 `bytes`。 |
| `Encoder.header_table_size`、`Decoder.header_table_size` | 读写各自动态表的容量上限，默认均为 4096 字节。 |

解码器的 `max_header_list_size` 限制解压后的首部列表大小，`max_allowed_table_size` 限制对端可以指定的动态表容量。两者独立。

### 字段表示

传给 `encode()` 的字段序列中，每一项可以是 `(name, value)` 或 `(name, value, sensitive)`，名称和值可以是 `str` 或 `bytes`。`sensitive=True` 表示不将此字段加入动态表。也可以使用以下两种二元组类型。

- `HeaderTuple(name, value)` 的 `indexable=True`，允许加入动态表。
- `NeverIndexedHeaderTuple(name, value)` 继承自 `HeaderTuple`，其 `indexable=False`，用于标记敏感字段。

传入字典时，编码器会把 `:method` 等以 `:` 开头的伪首部排在前面。传入字段序列时，调用方需自行把伪首部放在最前面。序列也能保留同名的多个字段。

### 异常

| 异常 | 含义 |
| --- | --- |
| `HPACKError` | 库自定义异常的基类。 |
| `HPACKDecodingError` | 解码错误的基类，包括首部块截断、Huffman 编码无效或 UTF-8 解码失败。 |
| `InvalidTableIndexError` | 首部表索引无效。 |
| `InvalidTableIndex` | 自 4.1.0 起弃用的兼容子类。新代码应捕获 `InvalidTableIndexError`。 |
| `InvalidTableSizeError` | 对端指定的动态表容量超出允许值，或未按要求缩小容量。 |
| `OversizedHeaderListError` | 解压后的首部列表超限。此时压缩状态已不可靠，应关闭连接。 |

## 示例 01：首部编码与解码

在仓库根目录运行 `python3 -B examples_local/ex01_basic.py`。以下 7 个示例都从本地 `src/hpack` 导入编解码器并检查导入路径。若源码缺少构建生成的版本文件且没有安装元数据，脚本仅在当前进程中补充开发版标记。

本次运行的实际输出如下。

```text
原始首部： [(':method', 'GET'), (':scheme', 'https'), (':authority', 'example.org'), (':path', '/')]
编码结果（十六进制）： 828741882f91d35d055cf64d84
解码首部： [(':method', 'GET'), (':scheme', 'https'), (':authority', 'example.org'), (':path', '/')]
```

编码结果共 13 字节。脚本用 `assert decoded == headers` 验证了首部名称、值和顺序均与输入一致。

## 示例 02：关闭 Huffman 编码，按字节解码

在仓库根目录运行 `python3 -B examples_local/ex02_more.py`。示例沿用示例 01 的四个字段，改用 `bytes` 输入，组合使用两个参数。

- `Encoder.encode(headers, huffman=False)` 关闭字面量的 Huffman 编码。首部块中可以直接看到 `example.org`，其他字段仍可使用静态表索引。
- `Decoder.decode(encoded, raw=True)` 跳过 UTF-8 文本转换，返回的字段名和值均为 `bytes`。

本次运行的实际输出如下。

```text
编码结果： b'\x82\x87A\x0bexample.org\x84'
首部块长度： 16 字节
解码首部： [(b':method', b'GET'), (b':scheme', b'https'), (b':authority', b'example.org'), (b':path', b'/')]
```

这组首部关闭 Huffman 编码后从 13 字节增至 16 字节。两项断言均通过，确认首部块包含原始字节串 `b"example.org"`，且解码后的字段名、值和顺序与输入一致。

## 示例 03：空输入、Unicode 与截断的首部块

在仓库根目录运行 `python3 -B examples_local/ex03_edge.py`，实际输出如下。

```text
空首部列表：[] → b'' → []
Unicode 字段解码结果： [('x-note', '你好，HPACK！')]
截断首部块：HPACKDecodingError: Truncated header block
```

- 新建的编码器将空首部列表编码为 `b''`，解码后得到空列表。这里验证的是 HPACK 层的行为。
- 字段值中的中文和全角标点经默认的 UTF-8 编解码后保持不变。
- 从同一个首部块删除最后一个字节后，字段值的实际长度小于声明长度。解码器按预期抛出 `HPACKDecodingError`，示例捕获该异常并正常结束。

## 示例 04：模拟在同一条 HTTP/2 连接上翻页查询商品

在仓库根目录运行 `python3 -B examples_local/ex04_real.py`。客户端复用一个 `Encoder` 编码两次请求，服务端用同一个 `Decoder` 按顺序解码，根据 `:path` 从本地模拟目录中取出对应页的商品。

本次离线运行的实际输出如下。

```text
GET /api/products?page=1 → 铅笔、橡皮
请求首部块：复用连接 59 字节，新建连接 59 字节
GET /api/products?page=2 → 直尺、笔记本
请求首部块：复用连接 22 字节，新建连接 59 字节
共获取 4 件商品，复用连接共节省 37 字节的请求首部。
```

第一页请求结束后，双方的动态表中已有 `:authority`、`:path`、`accept` 和 `user-agent` 四个字段。第二页的 `:path` 从 `/api/products?page=1` 改为 `/api/products?page=2`，编码器复用名称索引并写入新值。其余五个字段都能用完整字段的索引表示。

脚本用每页新建编码器来模拟每页新建连接。复用连接后，两次请求的首部块合计从 118 字节降至 81 字节，节省 37 字节。统计只包含 HPACK 请求首部块，不含帧开销和响应数据。

脚本已验证两次解码得到的首部均与输入一致，翻页结果包含预期的四件商品，且本例中复用连接的首部总字节数更小。

## 示例 05：用 urllib.parse、json 和 hpack 组合商品搜索请求

在仓库根目录运行 `python3 -B examples_local/ex05_compose.py`。整个请求在内存中构造和解析，实际输出如下。

```text
POST /api/products/search?category=%E6%96%87%E5%85%B7&sort=price
还原的查询参数： {'category': '文具', 'sort': 'price'}
JSON 请求体： {"keyword":"铅笔","max_price":10}
HPACK 首部块 78 字节，JSON 请求体 35 字节
```

- `urllib.parse.urlencode()` 将分类和排序参数编码到 `:path` 的查询串中。解码首部后，`urlsplit()` 和 `parse_qsl()` 将其中的中文分类还原为“文具”。
- `json.dumps()` 将搜索条件序列化为 JSON 文本。客户端将文本编码为 UTF-8 后，用字节数设置 `content-length`。本例中“铅笔”两个字占 6 字节，整个请求体占 35 字节。
- `hpack` 只处理请求首部，生成的首部块占 78 字节。脚本验证了首部和查询参数的往返结果、请求体长度，以及 `json.loads()` 还原的搜索条件。

## 示例 06：动态表容量与接收端上限

在仓库根目录运行 `python3 -B examples_local/ex06_options.py`。每组实验都新建一对编解码器。`Encoder.header_table_size` 分别取 42、43、44 字节，`Decoder.max_allowed_table_size` 固定为 43 字节。脚本用 `encode([])` 单独发送容量更新，只有接收端接受更新后才连续编码两次相同的字段。输出中的首次和重复编码长度都不包含容量更新指令。

本次运行的实际输出如下。

```text
接收端允许的动态表上限：43 字节
动态表 42 字节：首次 11 字节，重复 11 字节
动态表 43 字节：首次 11 字节，重复 1 字节
动态表 44 字节：接收端拒绝更新（InvalidTableSizeError）
```

字段 `x-color: blue` 首次编码占 11 字节，存入动态表则需要 43 字节，其中字段名占 7 字节，值占 4 字节，固定开销为 32 字节。

- 容量为 42 字节时，表中放不下该字段，第二次仍需发送完整的字面量。
- 容量为 43 字节时，字段刚好能存入表中，第二次只需发送 1 字节的索引。两组实验的首部均正确解码。
- 容量为 44 字节时，解码器在处理容量更新时抛出 `InvalidTableSizeError`。脚本捕获异常后跳过本组的字段编码和长度比较。

## 示例 07：中文和表情符号的 UTF-8 编解码

在仓库根目录运行 `python3 -B examples_local/ex07_unicode.py`。示例把“你好，世界🌏”作为 `x-greeting` 的值，用两个新编码器分别关闭和开启 Huffman 编码，避免动态表复用影响比较。实际输出如下。

```text
字段值：你好，世界🌏（6 个 Unicode 码点，19 个 UTF-8 字节）
huffman=False：首部块 32 字节，解码值 你好，世界🌏
raw=True 的字段值（十六进制）： e4 bd a0 e5 a5 bd ef bc 8c e4 b8 96 e7 95 8c f0 9f 8c 8f
huffman=True：首部块 65 字节，解码值 你好，世界🌏
raw=True 的字段值（十六进制）： e4 bd a0 e5 a5 bd ef bc 8c e4 b8 96 e7 95 8c f0 9f 8c 8f
```

四个汉字和一个全角逗号各占 3 个 UTF-8 字节，🌏 占 4 个字节，合计 19 字节。默认解码返回原始文本。`raw=True` 跳过最后的 UTF-8 文本转换，因此两种编码方式都还原出相同的 19 个字节。

这里的 32 和 65 字节是整个首部块的长度。HPACK 使用固定的 Huffman 码表，这组 UTF-8 字节对应的码字较长，因此开启 Huffman 编码后，首部块反而变大了。

## 常见坑

| 容易出错的地方 | 处理方法 | 对照示例 |
| --- | --- | --- |
| 把同名字段合并成字典 | 需要保留重复字段时使用二元组列表，并把伪首部放在最前面。示例中使用 `dict(decoded)` 是因为各字段名都唯一。 | 04、05 |
| 把首部块片段直接交给 `decode()` | 先按顺序拼齐一个完整的 HPACK 首部块。截断的字段可能触发 `HPACKDecodingError`。 | 03 |
| 每次请求都重建解码器 | 同一连接的同一传输方向要按顺序复用编解码器，否则后续块引用的动态表项可能不存在。 | 04 |
| 假定 `encode([])` 总返回 `b''` | 如果有待发送的容量更新，空字段列表也会产生字节。接收端仍需解码这些字节以同步表容量。 | 03、06 |
| 把首部块长度当作动态表占用量 | 动态表按字段名和值的原始字节数再加 32 字节计量。示例 06 中传输只需 11 字节的字段，入表需要 43 字节。 | 06 |
| 用字符数填写 `content-length` | 先把请求体编码为字节串，再取 `len(body)`。示例 05 的 JSON 请求体占 35 字节，HPACK 首部块另占 78 字节。 | 05、07 |
| 混淆 `raw=True` 和 `huffman=False` | `raw=True` 控制解码结果的类型，`huffman=False` 控制发送时的字面量编码。比较压缩效果时用相同的初始表状态，Huffman 编码也可能使首部块变大。 | 01、02、07 |

## 内部实现

### 同一组首部为什么从 13 字节缩到 4 字节

示例 01 的脚本只编码一次。为了观察动态表复用的效果，这里另用同一对 `Encoder` 和 `Decoder` 连续处理两次相同的首部，两次解码结果相同。下表按字段拆开本地运行得到的两个首部块，字节均用十六进制表示。

| 字段 | 首次编码 | 第二次编码 |
| --- | --- | --- |
| `:method: GET` | `82` | `82` |
| `:scheme: https` | `87` | `87` |
| `:authority: example.org` | `41 88 2f 91 d3 5d 05 5c f6 4d` | `be` |
| `:path: /` | `84` | `84` |

其中三个字段在静态表中完全匹配，索引分别为 2、7、4。首次发送 `:authority` 时，`41` 的高两位 `01` 表示要把字段加入动态表，低六位给出静态表中的名称索引 1。`88` 的最高位标记 Huffman 编码，低七位表示后面有 8 字节的值。

双方都将 `(b':authority', b'example.org')` 存入动态表。它是最新的一项，在静态表和动态表合用的索引空间中编号为 62。第二次发送时，编码器将索引 62 与最高位标记合并，得到 `0x80 | 62 = 0xbe`。若此时换用全新的解码器，它的动态表为空，无法解析该索引。

### 首部表如何查找和淘汰字段

发送端和接收端各自维护一个 [`HeaderTable`](src/hpack/table.py)，通过按相同顺序插入和淘汰字段保持同步。

- **静态表** `STATIC_TABLE` 是包含 61 个字节串二元组的元组，索引从 1 开始。模块加载时，`_build_static_table_mapping()` 按名称构建字典，保存该名称的首个索引和从值到索引的映射。
- **动态表** `dynamic_entries` 是双端队列 `deque`。新项用 `appendleft()` 放在左端，取得索引 62，原有各项的索引依次加一。读取已有项不会改变顺序。
- **查找** `search()` 先查静态字典。若只有名称匹配，会暂存该结果，再从新到旧扫描动态表，优先返回名称和值都匹配的项。若名称也找不到，则返回 `None`。
- **容量** `table_entry_size()` 按 `32 + len(name) + len(value)` 计算，使用未经 Huffman 压缩的字节长度。上例中这项占 `32 + 10 + 11 = 53` 字节。超出容量时，`_shrink()` 从右端逐项移除最旧的记录。若新项本身就超过容量，`add()` 清空动态表并放弃插入。

### 编码器如何选择字段表示

修改 `Encoder.header_table_size` 时，编码器把容量变化记入 `table_size_changes`。下次 [`Encoder.encode()`](src/hpack/hpack.py) 会在首部块开头写入更新指令，所以示例 06 可以用 `encode([])` 单独发送容量更新。

对于字典输入，`_dict_to_iterable()` 将伪首部排在前面。随后 `_to_bytes()` 把文本转成 UTF-8 字节串，`Encoder.add()` 根据查表结果选择编码方式，最后用 `b"".join()` 拼成首部块。

| 查表结果 | 调用的方法 | 写入的内容 |
| --- | --- | --- |
| 名称和值都匹配 | `_encode_indexed()` | 整个字段的索引 |
| 仅名称匹配 | `_encode_indexed_literal()` | 名称索引和新值 |
| 名称未匹配 | `_encode_literal()` | 名称索引 0，随后写出名称和值 |

对于需要写出字面量的字段，编码器根据三元组的 `sensitive` 或 [`HeaderTuple.indexable`](src/hpack/struct.py) 决定是否新增表项。普通字段采用增量索引，敏感字段采用“永不索引”表示。解码器用 `NeverIndexedHeaderTuple` 保留这一标记。

### 整数和字符串如何编码

索引、长度和容量都用**变长整数**表示，由 `encode_integer()` 和 `decode_integer()` 处理。首字节的低 `N` 位用于存数值。若数值达到或超过 `2**N - 1`，先将这 `N` 位全部设为 1，再从数值中减去 `2**N - 1`，把余数从低位到高位每 7 位写入一个后续字节。后续字节的最高位为 1 表示还有下一个字节。以 7 位前缀为例，126、127、128 分别编码为 `7e`、`7f 00`、`7f 01`。

每个字面量字符串都单独记录 **Huffman 标记**和编码后的字节长度。

- 编码时，[`HuffmanEncoder.encode()`](src/hpack/huffman.py) 按输入字节查询[码字和码长表](src/hpack/huffman_constants.py)，用左移和按位或把码字依次拼入一个整数，末尾用 1 补齐到整字节。
- 解码时，[`decode_huffman()`](src/hpack/huffman_table.py) 使用一个有 256 个状态的有限状态机，每个状态对应 16 个表项。每个字节先取高 4 位再取低 4 位，分别用 `state * 16 + nibble` 查出下一状态、标志和输出字节。标志决定是否输出字节、是否出错，以及输入能否在此处结束。

### 解码器如何推进和校验

`Decoder.decode()` 用 `memoryview` 和偏移量遍历首部块，根据当前首字节的高位选择分支。每个分支返回消耗的字节数，主循环据此移动到下一项。

| 起始位 | 整数前缀宽度 | 解码动作 |
| --- | --- | --- |
| `1` | 7 位 | 按索引取出完整字段 |
| `01` | 6 位 | 读取字面量字段并加入动态表 |
| `001` | 5 位 | 更新动态表容量，不产生字段 |
| `0001` | 4 位 | 读取永不索引的字段，保留标记 |
| `0000` | 4 位 | 读取字面量字段，不更新动态表 |

容量更新只允许出现在第一个字段之前。解码器在收到更新和读完整块时都检查 `max_allowed_table_size`。每还原一个字段，它还会按 `table_entry_size()` 累加解压后的列表大小，即使字段只用 1 字节的索引传输也要计入完整大小。总量超过 `max_header_list_size` 时立即抛出 `OversizedHeaderListError`。校验通过后，`_unicode_if_needed()` 根据 `raw` 返回字节串或 UTF-8 文本。

## 总结与适用场景

`hpack` 适合需要直接处理 HTTP/2 首部块的 Python 程序。发送端把有序字段编码成字节串，接收端从完整的首部块中还原字段。**同一连接的各条流共用同一方向的动态表**，因此每个端点应按连接保留一个发送编码器和一个接收解码器，按传输顺序处理首部块。新连接从空动态表开始。

| 场景 | 如何使用 | 参考示例 |
| --- | --- | --- |
| 实现 HTTP/2 客户端、服务端或代理的首部处理逻辑 | 让 HTTP/2 协议层负责分帧、重组和连接管理。将完整首部块交给 `Decoder`，用 `Encoder` 准备待发送的首部块。 | 01、04、05 |
| 离线验证协议实现 | 按顺序回放同一方向的首部块，检查字段顺序、原始字节和异常类型。若从连接中途开始，需先恢复相应的动态表状态。 | 02、03、06 |
| 评估首部压缩效果 | 用相同的初始表状态比较编码选项，再复用编解码器观察后续请求。分别记录传输字节数、动态表占用和解压后的首部列表大小。 | 04、06、07 |

压缩收益取决于字段内容和历史状态。示例 04 中，复用动态表让两次分页请求的首部总量从 118 字节降至 81 字节。示例 07 中，开启 Huffman 编码却让含中文和表情符号的首部块从 32 字节增至 65 字节。评估实际收益时，应选用能代表应用的字段和请求顺序。

如果应用只需发送普通 HTTP 请求，通常由支持 HTTP/2 的客户端库处理 HPACK。请求体的序列化、压缩和网络传输均由其他组件负责。

## 本地测试与示例验证汇总

在仓库根目录使用 Python 3.12.3 离线运行，已确认 `Encoder` 和 `Decoder` 均来自当前仓库的 `src/hpack/hpack.py`。

| 验证范围 | 结果 |
| --- | --- |
| `test_local.py` | 37 个测试方法全部通过，0 个失败、0 个错误、0 个跳过。方法内的 46 个 `subTest` 子用例也全部通过，其中 36 个覆盖 Unicode 参数组合。 |
| `examples_local/` 中的示例 01 至 07 | 7 个脚本均以退出码 0 结束，标准错误输出为空。标准输出共 27 行，与上文各示例的记录逐行一致。 |

示例 03 的 `HPACKDecodingError` 和示例 06 的 `InvalidTableSizeError` 均由脚本按预期捕获。

最终复测的 37 个测试方法均来自 `test_local.py`。当前离线环境缺少 `pytest` 和 `hypothesis`，仓库自带的 `tests/` 测试套件未能启动，未计入上述总数。

在仓库根目录可用以下命令复跑。

```bash
python3 -B -m unittest -v test_local
for script in examples_local/*.py; do
    python3 -B "$script"
done
```
