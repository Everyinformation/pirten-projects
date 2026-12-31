# hyperframe 学习笔记

## 解决什么问题

hyperframe 是供 `python-hyper/h2` 等上层库使用的纯 Python HTTP/2 分帧库。它把帧对象编码成 **9 字节帧头 + 帧体**，也能从二进制数据中还原帧对象，检查长度、流 ID、填充和部分字段取值。调用方负责网络读写、连接与流的状态管理，以及 HPACK 头部压缩和解压。库只把头块片段当作字节串处理。

## 如何读写一帧

帧类从 `hyperframe.frame` 导入。接收时先解析恰好 9 字节的帧头，再按返回的长度取出帧体。该长度不含帧头。

下方片段使用流 5 并启用填充，示例 01 使用流 1 且没有填充。要在本地试运行片段，可在项目根目录执行 `python3 -B -i examples_local/ex01_basic.py`，等示例输出完毕后将代码粘贴到交互提示符中。这样可以沿用脚本已加载的本地包。

```python
from hyperframe.frame import DataFrame, Frame

outgoing = DataFrame(stream_id=5, data=b"hello", flags=["END_STREAM", "PADDED"], pad_length=2)
wire = memoryview(outgoing.serialize())
incoming, length = Frame.parse_frame_header(wire[:9])
incoming.parse_body(wire[9:9 + length])
assert incoming.data == b"hello"
```

上例的帧体占 8 字节，包括 1 字节填充长度、5 字节数据和 2 字节填充。

## 公开 API

### `hyperframe.frame` 的基类与常量

- `Frame(stream_id, flags=())` 是帧基类。类属性有 `type`、`defined_flags`、`stream_association`，实例属性有 `stream_id`、`flags`、`flag_byte`、`body_len`。
- `Frame.parse_frame_header(header, strict=False)` 返回 `(frame, length)`，按类型选择子类并解析标志。未知类型默认返回 `ExtensionFrame`，开启严格模式时抛出 `UnknownFrameError`。
- `parse_flags(flag_byte)` 保存原始标志字节。已知帧返回当前置位且该帧类型支持的标志集合，`ExtensionFrame` 只保存字节并返回 `None`。`parse_body(data)` 从帧体的 `memoryview` 填充实例字段。
- `serialize_body()` 只编码帧体。`serialize(max_size=FRAME_MAX_ALLOWED_LEN)` 返回完整帧的 `bytes`，可传入对端允许的帧体长度上限。
- `Frame.explain(data)` 解析并打印第一帧，返回 `(frame, length)`，用于调试。
- `FRAME_MAX_LEN = 16384` 是初始帧体上限。`FRAME_MAX_ALLOWED_LEN = 16777215` 是 24 位长度字段的上限，也是 `serialize()` 的默认上限。

### `Frame` 子类

`FRAMES` 将类型字节映射到下列 13 个已知帧类。流 ID 为 0 表示作用于连接，非零表示作用于指定流。

| 类型 | 类 | 流 ID | 用途与主要字段 | 可用标志 |
| --- | --- | --- | --- | --- |
| `0x00` | `DataFrame` | 非零 | 传输正文 `data`，`flow_controlled_length` 给出计入流量控制的字节数 | `END_STREAM`、`PADDED` |
| `0x01` | `HeadersFrame` | 非零 | 携带头块片段 `data`，可附带优先级 | `END_STREAM`、`END_HEADERS`、`PADDED`、`PRIORITY` |
| `0x02` | `PriorityFrame` | 非零 | 用流依赖关系和权重表示优先级 | — |
| `0x03` | `RstStreamFrame` | 非零 | 以 `error_code` 终止流 | — |
| `0x04` | `SettingsFrame` | 0 | 传递配置字典 `settings`，确认时字典须为空 | `ACK` |
| `0x05` | `PushPromiseFrame` | 非零 | 预告推送流 `promised_stream_id`，携带头块片段 `data` | `END_HEADERS`、`PADDED` |
| `0x06` | `PingFrame` | 0 | 用 `opaque_data` 探测连接，`BODY_SIZE = 8` | `ACK` |
| `0x07` | `GoAwayFrame` | 0 | 通知停止新建流，携带 `last_stream_id`、`error_code`、`additional_data` | — |
| `0x08` | `WindowUpdateFrame` | 均可 | 用 `window_increment` 增加流量控制窗口，`BODY_SIZE = 4` | — |
| `0x09` | `ContinuationFrame` | 非零 | 用 `data` 续传头块片段 | `END_HEADERS` |
| `0x0A` | `AltSvcFrame` | 均可 | 用 `origin` 和 `field` 通告替代服务 | — |
| `0x0C` | `OriginFrame` | 0 | 通告源列表 `origin_entries`，`RESERVED_FLAGS = 0x0F` | — |
| `0x10` | `PriorityUpdateFrame` | 0 | 用 `priority_field_value` 更新目标流 `prioritized_stream_id` 的优先级 | — |

`ExtensionFrame(type, stream_id, flag_byte=0, body=b"")` 封装未知类型，不在 `FRAMES` 表内。它直接保存原始标志字节和帧体，使用 `serialize()` 重新编码，未单独实现 `serialize_body()`。

`SettingsFrame` 提供的配置项常量有 `HEADER_TABLE_SIZE`、`ENABLE_PUSH`、`MAX_CONCURRENT_STREAMS`、`INITIAL_WINDOW_SIZE`、`MAX_FRAME_SIZE`、`MAX_HEADER_LIST_SIZE`、`ENABLE_CONNECT_PROTOCOL` 和 `NO_RFC7540_PRIORITIES`。

### 共用字段与标志

- `hyperframe.frame.Padding` 为 `DataFrame`、`HeadersFrame`、`PushPromiseFrame` 提供 `pad_length`、`parse_padding_data()` 和 `serialize_padding_data()`。填充需设置 `PADDED`。旧属性 `total_padding` 已弃用。
- `hyperframe.frame.Priority` 为 `PriorityFrame` 和 `HeadersFrame` 提供 `depends_on`、`stream_weight`、`exclusive`、`parse_priority_data()` 和 `serialize_priority_data()`。
- `hyperframe.flags.Flag(name, bit)` 是标志名与位掩码组成的命名元组。`Flags(defined_flags)` 是标志名的可变集合，支持 `add()`、`discard()` 和成员检查。添加未定义的名称会抛出 `ValueError`。
- `hyperframe.__version__` 提供包版本号。

### `hyperframe.exceptions`

库自定义异常均继承自 `HyperframeError`。

| 异常 | 含义 |
| --- | --- |
| `UnknownFrameError` | 严格模式遇到未知帧类型，可读取 `frame_type` 和 `length` |
| `InvalidFrameError` | 帧头或帧体格式、长度不合法 |
| `InvalidPaddingError` | 声明的填充长度超过剩余帧体长度 |
| `InvalidDataError` | 流 ID、配置值等违反协议约束，`error_code` 默认为 `0x1`（协议错误） |

## 内部实现

### 从 9 字节帧头找到帧类

[frame.py](src/hyperframe/frame.py#L33) 在模块加载时创建 `struct.Struct(">HBBBL")`，收发帧头时复用同一套大端字节序格式。以“如何读写一帧”中的带填充 DATA 帧为例，整帧共 17 字节。下表偏移从 0 开始。

| 字节偏移 | 十六进制 | 解析结果 |
| --- | --- | --- |
| 0–2 | `00 00 08` | 帧体长度为 8。用 `H` 读取高 16 位，用第一个 `B` 读取低 8 位，再计算 `(高位 << 8) + 低位` |
| 3 | `00` | 类型为 DATA，查表得到 `DataFrame` |
| 4 | `09` | 同时设置了 `END_STREAM`（`0x01`）和 `PADDED`（`0x08`） |
| 5–8 | `00 00 00 05` | 流 ID 为 5。读取 32 位整数后用 `& 0x7FFFFFFF` 清除最高保留位 |
| 9 | `02` | 帧体首字节声明末尾有 2 字节填充 |
| 10–14 | `68 65 6c 6c 6f` | 正文 `b"hello"` |
| 15–16 | `00 00` | 填充字节 |

[帧类型表](src/hyperframe/frame.py#L1131) 由 `FRAMES = {cls.type: cls for cls in _FRAME_CLASSES}` 构建，字典的值是类。[Frame.parse_frame_header()](src/hyperframe/frame.py#L122) 解包后调用 `FRAMES[typ_e](stream_id)` 创建实例。基类构造函数按 `stream_association` 检查流 ID 是否允许为零。类型未注册时，默认创建 `ExtensionFrame`，严格模式抛出 `UnknownFrameError`。

**帧头声明的长度与已解析的长度分开保存。** 上例解析完帧头时，返回值 `length` 为 8，新实例的 `body_len` 仍为 0。调用方收齐 8 字节再调用 `parse_body()`，此时 `DataFrame` 才把实际传入的长度记入 `body_len`。这也解释了示例 04 为什么要先缓存不完整的帧。

### 标志位与序列化

[flags.py](src/hyperframe/flags.py) 用命名元组 `Flag(name, bit)` 描述一个标志。每个帧类的 `defined_flags` 决定位掩码的含义。实例中的 `Flags` 维护两个集合，`_valid_flags` 存放允许的名称，`_flags` 存放当前启用的名称。

[parse_flags()](src/hyperframe/frame.py#L163) 先保存原始 `flag_byte`，再用 `flag_byte & flag_bit` 逐项判断并重建集合。发送已知帧时，`serialize()` 调用子类的 `serialize_body()`，再按位或合并当前启用的标志。例如收到标志字节 `0x81` 的 DATA 帧时，集合里只有 `END_STREAM`，重新编码得到 `0x01`。[ExtensionFrame](src/hyperframe/frame.py#L1105) 则直接用原始 `flag_byte` 和 `body` 编码，保留未知标志位。

两条路径最终都调用 [`_serialize()`](src/hyperframe/frame.py#L184)。它用 `len(body)` 更新 `body_len`，超过 `min(max_size, 2**24 - 1)` 就抛出 `InvalidFrameError`。通过检查后，把长度拆成高 16 位和低 8 位，打包帧头并返回 `header + body`。

### 帧体如何划分字段

[HeadersFrame(Padding, Priority, Frame)](src/hyperframe/frame.py#L797) 用多重继承复用两个混入类。解析时依次处理可选前缀，再从末尾扣除填充，剩下的字节就是头块片段。

1. [Padding](src/hyperframe/frame.py#L218) 在设置 `PADDED` 时读取 1 字节填充长度。`parse_padding_data()` 返回前缀占用的字节数（0 或 1），实际填充长度另存于 `pad_length`。
2. [Priority](src/hyperframe/frame.py#L262) 在 HEADERS 设置 `PRIORITY` 时读取 5 字节。前 4 字节的最高位表示 `exclusive`，低 31 位表示 `depends_on`，最后 1 字节保存 `stream_weight`。
3. 若剩余空间小于 `pad_length`，解析器抛出 `InvalidPaddingError`。否则用 `memoryview` 切片定位内容，再用 `.tobytes()` 复制为独立的 `bytes`。

[DataFrame](src/hyperframe/frame.py#L347) 只复用填充逻辑。开头的带填充示例中，`len(incoming.data)` 为 5，流量控制计入的 `incoming.flow_controlled_length` 为 `5 + 1 + 2 = 8`。即使填充长度为 0，只要设置了 `PADDED`，长度字段仍占 1 字节。

### 两种遍历帧体的方法

- **定长条目**。[SettingsFrame](src/hyperframe/frame.py#L510) 每次前进 6 字节，用 `_STRUCT_HL.unpack_from(data, i)` 读取 2 字节标识符和 4 字节值，写入 `settings` 字典。同一标识符的后值覆盖前值，读完后才校验最终值。末尾不足 6 字节会触发 `InvalidFrameError`。带 `ACK` 的非空帧体在遍历前就会触发 `InvalidDataError`。
- **变长条目**。[OriginFrame](src/hyperframe/frame.py#L997) 用 `offset` 记录当前位置，先确认能读取 2 字节长度，再检查条目结束位置是否越界。两次检查都通过后，游标移到下一项。遇到非 ASCII 内容时跳过当前项，后续合法条目仍能加入 `origin_entries` 列表。

## 示例 01：读写一个 DATA 帧

在项目根目录运行 `python3 -B examples_local/ex01_basic.py`。脚本从本地 `src/hyperframe/` 导入。若缺少构建生成的 `_version.py` 和安装元数据，脚本仅在当前进程内补上开发版本号 `0.0.0-dev`。

实际输出如下：

```text
完整帧（十六进制） 00 00 05 00 01 00 00 00 01 68 65 6c 6c 6f
帧类型 DataFrame
流 ID 1
标志 ['END_STREAM']
帧体长度 5
数据 b'hello'
```

前 9 字节是帧头，其中 `00 00 05` 表示帧体长 5 字节。最后 5 字节是原始数据 `b'hello'`。这个示例没有填充，整帧共 14 字节。

## 示例 02：发送 SETTINGS 配置并确认

在项目根目录运行 `python3 -B examples_local/ex02_more.py`。示例在内存中分别编码、解析两种组合，并用断言检查帧类型、流 ID、标志、配置值和长度。

- `SettingsFrame(stream_id=0, settings=settings)` 在连接上通告两项配置。字典的键为 `SettingsFrame.MAX_CONCURRENT_STREAMS` 和 `SettingsFrame.INITIAL_WINDOW_SIZE`。每项占 6 字节（2 字节标识符和 4 字节值），帧体共 12 字节。
- `SettingsFrame(stream_id=0, flags=["ACK"])` 模拟对端确认。设置 `ACK` 后，配置字典必须为空，帧体长度为 0。

实际输出如下：

```text
SETTINGS 流 ID 0，帧体 12 字节
最大并发流数 100
每个流的初始窗口（字节） 65536
SETTINGS ACK 流 ID 0，帧体 0 字节
确认帧配置项 {}
```

## 示例 03：DATA 帧的边界情况

在项目根目录运行 `python3 -B examples_local/ex03_edge.py`。前三项验证序列化后能还原原始字节，并核对计入流量控制的长度。后三项验证异常类型。

实际输出如下：

```text
空载荷：数据 b''，帧体 0 字节
特殊字节：数据 b'\x00\r\n\xff'，帧体 4 字节
最大填充：数据 b''，帧体 256 字节
空帧头：InvalidFrameError
填充长度为 256：InvalidDataError
声明填充 2 字节但仅剩 1 字节：InvalidPaddingError
```

- DATA 帧可以用空载荷结束流，但解析帧头仍需完整的 9 字节。载荷中的空字节、回车、换行和 `0xff` 均原样保留。
- 启用 `PADDED` 时，填充长度字段占 1 字节，最多表示 255 字节填充。因此即使载荷为空，最大填充也会占用 256 字节的流量控制窗口。
- 启用 `PADDED` 后，指定 `pad_length=256` 会在序列化时触发 `InvalidDataError`。接收时若声明的填充超过剩余帧体长度，解析会触发 `InvalidPaddingError`。

## 示例 04：并发读取两个监控接口的响应

在项目根目录运行 `python3 -B examples_local/ex04_real.py`。示例用内存中的合成数据模拟监控客户端通过同一条 HTTP/2 连接读取 `/health`（流 1）和 `/queue`（流 3）。假设响应头已经处理完毕，后续只接收 DATA 帧。

脚本将 71 字节的输入按每块最多 7 字节切分，最后一块只有 1 字节。`read_responses()` 先攒齐 9 字节帧头，再按声明的长度等待完整帧体。它按流 ID 分别累积 `frame.data`，收到该流的 `END_STREAM` 后产出 `(stream_id, body)`，由 `main()` 调用 `json.loads(body)` 解析。

实际输出如下：

```text
流 3 /queue 收到 13 字节正文
{"pending": 3}
流 1 /health 收到 19 字节正文
{"status": "正常"}
```

流 1 先开始，流 3 先完成。流 3 末帧的填充长度字段和 2 字节填充均未计入正文。流 1 中“正”的 UTF-8 字节分布在两帧中，拼齐正文后再解码即可正确还原。脚本用断言核对完成顺序和两份 JSON 内容。

## 示例 05：用 gzip 和 io.BytesIO 收发压缩正文

在项目根目录运行 `python3 -B examples_local/ex05_compose.py`。示例假设响应头已声明 `Content-Encoding: gzip`，在内存中模拟单个流的正文传输。

发送端用 `gzip.compress()` 压缩整份 UTF-8 文本，再将压缩数据按每帧最多 32 字节切分，依次写入 `io.BytesIO`。这里选用较小的分块以便观察帧边界。接收端按帧头声明的长度读取帧体，拼接各帧的 `data`，直到收到 `END_STREAM` 才调用 `gzip.decompress()`。帧边界可以落在压缩数据的任意位置。

实际输出如下：

```text
原始正文 251 字节，gzip 压缩后 79 字节
各 DATA 帧的帧体长度（字节） [32, 32, 15]
含帧头共 106 字节
解压后与原文一致，共 10 条记录
```

本次传输的 3 个 DATA 帧各有 9 字节帧头，因此共占 `79 + 3 × 9 = 106` 字节。脚本分别核对重组后的压缩数据和解压后的原始正文。

## 示例 06：未知帧的解析模式与序列化上限

在项目根目录运行 `python3 -B examples_local/ex06_options.py`。示例构造一个当前库未注册的 `0xFE` 扩展帧，用同一份数据比较以下选项。

- `Frame.parse_frame_header(..., strict=False)` 遇到未知类型时返回 `(ExtensionFrame 实例, 帧体长度)`。实例的 `flag_byte` 保存原始标志字节。本例解析帧体后重新序列化，所得字节与输入完全一致。
- `strict=True` 遇到未知类型时在解析帧头阶段抛出 `UnknownFrameError`。通过异常的 `frame_type` 和 `length` 可以读取类型和声明的帧体长度。
- `serialize(max_size=...)` 只限制帧体长度。示例把上限设为 4 和 3 字节，演示恰好容纳和超限两种情况。超限时会抛出 `InvalidFrameError`，库不会自动拆帧。

实际输出如下：

```text
strict=False：ExtensionFrame，标志 0xA5，帧体 b'demo'
strict=True：UnknownFrameError，类型 0xFE，帧体 4 字节
max_size=4：完整帧 13 字节，与原始字节一致
max_size=3：InvalidFrameError，帧体超过上限
```

## 示例 07：跨 DATA 帧解码中文和 emoji

在项目根目录运行 `python3 -B examples_local/ex07_unicode.py`。发送端将“你好🌍！”编码成 UTF-8 字节串，再按每帧最多 4 字节切分。接收端为流 1 创建一个 `codecs.getincrementaldecoder("utf-8")()`，每解析一帧就将 `incoming.data` 交给同一个解码器。

实际输出如下：

```text
原文“你好🌍！”包含 4 个码点，UTF-8 共 13 字节
帧 1 [e4 bd a0 e5] 解码得到 '你'
帧 2 [a5 bd f0 9f] 解码得到 '好'
帧 3 [8c 8d ef bc] 解码得到 '🌍'
帧 4 [81] 解码得到 '！'
还原结果 你好🌍！
```

第一帧末尾的 `e5` 是“好”的首字节。单独解码这一帧会抛出 `UnicodeDecodeError`。增量解码器先输出“你”，暂存 `e5`，等下一帧的 `a5 bd` 到达后再输出“好”。同样，第二帧的 `f0 9f` 和第三帧的 `8c 8d` 合起来才是“🌍”。

本例在收到 `END_STREAM` 时传入 `final=True`，让解码器检查末尾是否还有不完整的字节序列。脚本用断言验证了每帧的字节内容和最终还原的文本。

## 常见坑

| 遇到的情况 | 原因与处理 |
| --- | --- |
| 帧头解析成功，但正文被截断（示例 01、04） | `parse_frame_header()` 只读帧头。先确认缓冲区至少有 `9 + length` 字节，再将 `memoryview(buffer)[9:9 + length]` 传给 `parse_body()`，多出的字节留给下一帧。 |
| 确认配置时触发 `InvalidDataError`（示例 02） | SETTINGS 使用流 0。确认时新建 `SettingsFrame(flags=["ACK"])`，不要把收到的配置字典带回去。 |
| 指定了填充长度却没看到填充（示例 03） | `README.rst` 中的 `padding_length` 与当前实现不符。请使用 `pad_length` 并启用 `PADDED`。启用后，长度字段和填充都计入流量控制，应用正文只取 `frame.data`。 |
| 交错传输时拼错了正文（示例 04） | 为每个 `stream_id` 分开保存数据。示例中流 3 先结束，此时流 1 仍有数据待收。 |
| 逐帧解压或解码失败（示例 05、07） | 帧边界可能落在 gzip 数据或 UTF-8 字符中间。示例 05 拼齐同一流的压缩数据后再解压，示例 07 为同一流复用增量解码器。 |
| 设置 `max_size` 后仍然超限（示例 05、06） | `max_size` 只检查帧体大小。发送端要自行切分数据，并为可选字段和填充预留空间。9 字节帧头不计入上限。 |
| 开启 `strict=True` 后未定义的标志位仍被接受（示例 06） | `strict` 控制遇到未知帧类型时的行为。已知帧的 `flags` 只列出支持且已置位的标志，检查收到的全部标志位应读取 `flag_byte`。 |

## 本地测试与示例运行汇总（第 16 步）

本次在 Python 3.12.3 下离线运行，已核实测试与示例均从当前项目的 `src/hyperframe/` 导入。全量测试使用本机缓存中的 pytest 9.2.0。

| 运行范围 | 结果 |
| --- | --- |
| `python3 -B -m unittest test_local` | 43 项全部通过 |
| pytest 合并运行 `test_local.py` 和 `tests/` | 299 项通过，1 项跳过，0 项失败。另有 95 个子测试通过 |
| `examples_local/` 下的 7 个脚本（示例 01 至 07） | 逐个运行均正常退出，标准输出与上文记录逐字一致 |

全量结果已包含上述 43 项本地测试。`tests/http2-frame-test-case/` 中没有 JSON 用例，pytest 因参数集为空跳过了 `tests/test_external_collection.py` 中的 1 项测试。本次没有需要修复的失败。

## 总结与适用场景

hyperframe 处理的基本单位是**单个 HTTP/2 帧**。接收时，调用方先收齐 9 字节帧头，调用 `Frame.parse_frame_header()` 得到帧对象和帧体长度，再收齐对应字节交给 `parse_body()`。发送时，调用方选择帧类并填写字段，`serialize()` 负责校验长度并生成完整帧。

### 什么时候适合用 hyperframe

| 场景 | 实际做法 | 本地示例 |
| --- | --- | --- |
| 学习二进制帧格式 | 对照十六进制字节和对象字段，观察流 ID、标志位与配置项如何编码 | [DATA](examples_local/ex01_basic.py)、[SETTINGS](examples_local/ex02_more.py) |
| 离线排查帧格式错误 | 构造填充过长或类型未知的帧，核对异常类型及严格模式的行为 | [边界输入](examples_local/ex03_edge.py)、[扩展帧](examples_local/ex06_options.py) |
| 处理同一连接上的并发响应 | 先从分批到达的字节中取出完整帧，再按 `stream_id` 分别累积正文 | [交错响应](examples_local/ex04_real.py) |
| 传输压缩数据或多字节文本 | 按字节拆分 DATA 帧，接收端按流重组压缩内容或增量解码文本 | [gzip](examples_local/ex05_compose.py)、[UTF-8](examples_local/ex07_unicode.py) |

### 哪些工作留给上层

**一次读取可能只得到半帧，一份响应也可能跨越多帧。** 示例 04 中，第一批 7 字节连帧头都未收齐。即使读完流 1 的第一个 DATA 帧，正文中的“正”仍缺两个字节。接收端需要同时跟踪缓冲区里有多少字节，以及每个流已经收到哪些内容。

如果目标是发起完整的 HTTP/2 请求，应使用具备 HTTP/2 支持的客户端。自行实现协议栈时，还需处理网络读写、连接与流的状态、HPACK 头块编解码和流量控制。例如 `flow_controlled_length` 能告诉调用方一个 DATA 帧占用多少窗口额度，连接窗口和流窗口的余额仍由上层维护。

### 最终测试结果

第 17 步离线复测共收集 **300 项测试，299 项通过，1 项跳过，0 项失败**。其中 `test_local.py` 的 43 项全部通过。另有 95 个子测试全部通过，未重复计入总数。唯一跳过的测试依赖 `tests/http2-frame-test-case/` 下的外部 JSON 用例，当前目录中没有这些文件。
