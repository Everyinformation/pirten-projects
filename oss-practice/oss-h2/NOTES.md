# h2 的用途与公开 API

## h2 解决什么问题

同一条 HTTP/2 连接上，多个请求和响应的帧可以交错到达。**h2 是可嵌入客户端或服务端的纯 Python HTTP/2 协议栈**。它在内存中维护连接和各条流的状态，借助 `hyperframe` 解析和序列化帧，借助 `hpack` 压缩和解压首部，并处理协议校验、设置协商和流量控制窗口。

应用负责建立连接、TLS/ALPN 协商、网络读写、并发调度和业务逻辑。h2 支持 RFC 8441 的扩展 CONNECT 和相关设置，WebSocket 握手与消息处理由上层实现。

一次典型的收发过程如下。

1. 每条连接创建一个 `H2Connection`，调用 `initiate_connection()`，取出 `data_to_send()` 的结果交给网络层发送。
2. 应用把收到的字节交给 `receive_data(data)`，按返回的事件及其流 ID 分派处理。帧尚未收全时，事件列表可能为空。
3. 调用 `send_headers()`、`send_data()` 等方法生成待发字节。每轮处理后都检查 `data_to_send()`，因为接收 SETTINGS、PING 等帧也会自动生成应答。

以下清单依据 [README](README.rst) 和 [本地源码](src/h2/)，公开范围以 [API 文档](docs/source/api.rst) 为准。只有文档列出的接口享有语义化版本兼容保证。`H2Stream`、状态机、`FrameBuffer` 和 `WindowManager` 属于内部实现。

## 连接与配置

[`h2.connection.H2Connection(config=None)`](src/h2/connection.py) 默认作为客户端。服务端传入 [`h2.config.H2Configuration(client_side=False)`](src/h2/config.py)。

| `H2Configuration` 选项 | 含义与默认值 |
| --- | --- |
| `client_side` | 默认 `True`，决定连接角色和可用流 ID。 |
| `header_encoding` | 默认 `None`，事件中的首部名和值为字节串。指定编码后返回字符串。 |
| `validate_inbound_headers`、`validate_outbound_headers` | 分别校验接收和发送的首部，默认均开启。 |
| `normalize_inbound_headers`、`normalize_outbound_headers` | 分别规范化接收和发送的首部，默认均开启。 |
| `split_outbound_cookies` | 发送时拆分 Cookie 字段，默认关闭。 |
| `max_concurrent_connect_streams` | 服务端同时接受的入站 CONNECT 流上限，默认 10。 |
| `logger` | 自定义日志对象，默认不输出日志。 |

### H2Connection 方法

| 连接与缓冲区 | 用途 |
| --- | --- |
| `initiate_connection()` | 双方准备初始 SETTINGS，客户端还生成连接前言。 |
| `initiate_upgrade_connection(settings_header=None)` | 用于 HTTP/1.1 升级到 h2c，初始化流 1。客户端返回 `HTTP2-Settings` 字段值，服务端传入该值。 |
| `receive_data(data)` | 接收字节缓冲区，返回事件列表。 |
| `data_to_send(amount=None)` | 取出并移除至多 `amount` 字节，默认取出全部，返回 `bytes`。 |
| `clear_outbound_data_buffer()` | 丢弃尚未取出的待发字节。 |
| `update_settings(new_settings)` | 提交本端设置变更，生成 SETTINGS 帧。 |
| `ping(opaque_data)` | 生成 PING，参数必须是恰好 8 字节的 `bytes`。 |
| `close_connection(error_code=0, additional_data=None, last_stream_id=None)` | 生成 GOAWAY。底层传输由应用关闭。 |

| 流与消息 | 用途 |
| --- | --- |
| `get_next_available_stream_id()` | 查询下一个可用 ID，客户端为奇数，服务端为偶数。查询本身不会占用 ID。 |
| `send_headers(stream_id, headers, end_stream=False, priority_weight=None, priority_depends_on=None, priority_exclusive=None)` | 发送请求、响应或尾部字段。伪首部须排在普通字段之前。客户端可借此开流，服务端在已有或已预留的流上响应。 |
| `send_data(stream_id, data, end_stream=False, pad_length=None)` | 生成一个 DATA 帧。应用负责拆分大块数据。 |
| `end_stream(stream_id)` | 用空 DATA 帧结束本端发送。也可在最后一次发送首部或数据时设 `end_stream=True`。 |
| `reset_stream(stream_id, error_code=0)` | 用 RST_STREAM 强制终止该流。 |
| `push_stream(stream_id, promised_stream_id, request_headers)` | 在客户端允许推送时，服务端用 PUSH_PROMISE 预留推送流。 |
| `prioritize(stream_id, weight=None, depends_on=None, exclusive=None)` | 客户端向服务端提供优先级建议。 |
| `advertise_alternative_service(field_value, origin=None, stream_id=None)` | 服务端通过 ALTSVC 通告替代服务，指定 `origin` 或 `stream_id` 其中之一。 |

| 流量控制 | 用途 |
| --- | --- |
| `local_flow_control_window(stream_id)` | 查询本端还能发送多少字节，取连接和流两个发送窗口的较小值。 |
| `remote_flow_control_window(stream_id)` | 查询对端在该流上还能发送多少字节，同样受两级窗口限制。 |
| `acknowledge_received_data(acknowledged_size, stream_id)` | 告知 h2 应用已处理的字节数，由 h2 适时生成 WINDOW_UPDATE。 |
| `increment_flow_control_window(increment, stream_id=None)` | 手动增加接收窗口。省略流 ID 时调整连接窗口，指定时调整单条流的窗口。 |

**发送时**，单个非空 DATA 帧的载荷不能超过 `local_flow_control_window(stream_id)` 和 `max_outbound_frame_size` 中的较小值。使用填充时要计入填充及其长度字段。**接收时**，处理完一个 `DataReceived` 事件 `event` 的数据后，调用 `conn.acknowledge_received_data(event.flow_controlled_length, event.stream_id)`，以免漏算填充。

连接属性包括 `config`、帧载荷上限 `max_inbound_frame_size` 和 `max_outbound_frame_size`、开放流计数 `open_inbound_streams` 和 `open_outbound_streams`，以及优雅关闭标志 `is_in_graceful_shutdown`。

## 接收事件

[`h2.events`](src/h2/events.py) 中的以下 17 个事件类均继承自 `Event`。一个帧可以产生多个事件，例如最后一个 DATA 帧可同时产生 `DataReceived` 和 `StreamEnded`。通过 `stream_ended` 或 `priority_updated` 引用的关联事件也会出现在列表中，处理一次即可。

| 事件类 | 含义与主要字段 |
| --- | --- |
| `RequestReceived` | 收齐请求首部，携带 `stream_id`、`headers`。 |
| `InformationalResponseReceived` | 收到 1xx 临时响应，携带 `stream_id`、`headers`。 |
| `ResponseReceived` | 收到最终响应首部，携带 `stream_id`、`headers`。 |
| `DataReceived` | 收到一块数据，携带 `stream_id`、`data`、`flow_controlled_length`。 |
| `TrailersReceived` | 收到尾部字段，携带 `stream_id`、`headers`，同时结束对端发送。 |
| `StreamEnded` | 对端正常结束在 `stream_id` 上的发送，本端可能仍可发送。 |
| `StreamReset` | 流被重置，携带 `stream_id`、`error_code`，`remote_reset` 表示是否由对端发起。 |
| `PushedStreamReceived` | 收到推送承诺，携带 `parent_stream_id`、`pushed_stream_id`、`headers`。 |
| `PriorityUpdated` | 收到优先级建议，携带 `stream_id`、`weight`、`depends_on`、`exclusive`。 |
| `WindowUpdated` | 收到窗口增量 `delta`，`stream_id=0` 表示连接窗口。 |
| `RemoteSettingsChanged` | 对端更改设置，`changed_settings` 记录变更，h2 自动准备确认帧。 |
| `SettingsAcknowledged` | 对端确认本端设置，`changed_settings` 记录生效的变更。 |
| `PingReceived` | 收到 PING，h2 自动准备带相同 `ping_data` 的应答。 |
| `PingAckReceived` | 收到 PING 应答，可用 `ping_data` 匹配原请求。 |
| `ConnectionTerminated` | 收到 GOAWAY，携带 `error_code`、`last_stream_id`、`additional_data`。 |
| `AlternativeServiceAvailable` | 客户端收到替代服务通告，携带 `origin` 和未解析的 `field_value`。 |
| `UnknownFrameReceived` | h2 忽略未知帧的协议语义，应用仍可读取 `frame`。 |

收到 GOAWAY 后，本端不能再开新流。若错误码为 `NO_ERROR` 且 `is_in_graceful_shutdown` 为真，已有流仍可继续处理。应用可根据 `last_stream_id` 判断哪些本端请求需要在其他连接上重试。

## 设置、错误码与异常

- [`h2.settings.Settings`](src/h2/settings.py) 是字典式设置对象。连接分别用 `local_settings` 和 `remote_settings` 跟踪双方的当前值与待确认值。`validate_received_setting()` 校验收到的设置，`acknowledge()` 应用待确认的变更。连接会自动处理协议确认。
- `SettingCodes` 枚举包含 `HEADER_TABLE_SIZE`、`ENABLE_PUSH`、`MAX_CONCURRENT_STREAMS`、`INITIAL_WINDOW_SIZE`、`MAX_FRAME_SIZE`、`MAX_HEADER_LIST_SIZE`、`ENABLE_CONNECT_PROTOCOL`。`Settings` 也提供对应的小写属性。
- `ChangedSetting` 用 `setting`、`original_value`、`new_value` 描述单项变更。两种设置事件的 `changed_settings` 都将设置代码映射到该对象。`RemoteSettingsChanged.from_settings(old_settings, new_settings)` 可根据新旧设置构造变更事件。
- [`h2.errors.ErrorCodes`](src/h2/errors.py) 是 HTTP/2 错误码枚举，用于 GOAWAY、RST_STREAM 和协议异常，例如 `NO_ERROR`、`PROTOCOL_ERROR`、`FLOW_CONTROL_ERROR`、`CANCEL`。事件里的未知错误码可保留为整数。

[`h2.exceptions`](src/h2/exceptions.py) 以 `H2Error` 为异常基类。`RFC1122Error` 表示库拒绝执行规范允许但行为不明确的操作。`ProtocolError` 及其子类表示协议错误，带有 `error_code`。

| 协议异常分组 | 异常类 |
| --- | --- |
| 帧格式与大小 | `FrameTooLargeError`、`FrameDataMissingError`、`UnsupportedFrameError` |
| 流编号、状态与并发 | `StreamIDTooLowError`、`NoAvailableStreamIDError`、`NoSuchStreamError` 及其子类 `StreamClosedError`、`TooManyStreamsError` |
| 窗口、设置与正文 | `FlowControlError`、`InvalidSettingsValueError`、`InvalidBodyLengthError` |
| 资源保护 | `DenialOfServiceError` |

连接方法抛出 `ProtocolError` 或其子类后，应停止在该连接上处理请求。若错误发生在 `receive_data()`，应调用 `data_to_send()` 取出并发送缓冲区中的字节（可能包含 GOAWAY），然后关闭底层连接。

## 示例 01 · 在内存中完成一次 GET 请求

[`examples_local/ex01_basic.py`](examples_local/ex01_basic.py) 用两个 `H2Connection` 分别模拟客户端和服务端。两端直接把 `data_to_send()` 取出的字节交给对方的 `receive_data()`，全程无需网络。客户端发送请求首部后结束发送，服务端仍可在同一条流上返回状态码和正文。

在仓库根目录运行 `python3 -I -B examples_local/ex01_basic.py`。本次运行加载了当前仓库的 `src/h2` 及相邻仓库的 `oss-hpack/src` 和 `oss-hyperframe/src`。这三个源码包都缺少构建生成的 `_version.py`，示例仅在当前进程中提供开发版标记。

### 实际输出

```text
服务端收到请求（流 1） GET /
客户端收到响应（流 1） 200
客户端收到正文 Hello, HTTP/2!
流 1 的响应结束
```

## 示例 02 · POST 分帧发送与流量控制

[`examples_local/ex02_more.py`](examples_local/ex02_more.py) 复用示例 01 的本地源码加载方式。服务端用 `update_settings({SettingCodes.INITIAL_WINDOW_SIZE: 12})` 将每条流的初始窗口设为 12 字节。客户端用 `send_headers(..., end_stream=False)` 保留发送方向，随后分两帧发送正文。

| 调用 | 正文字节 | 占用窗口的字节 | 剩余窗口 |
| --- | ---: | ---: | ---: |
| `send_data(stream_id, b"hello", pad_length=2)` | 5 | 5 + 1 个长度字节 + 2 个填充字节 = 8 | 4 |
| `send_data(stream_id, b" h2!", end_stream=True)` | 4 | 4 | 0 |

`Content-Length` 只计算 9 字节正文。服务端收到 `StreamEnded` 后，将两个 `DataReceived.flow_controlled_length` 相加，调用 `acknowledge_received_data(12, stream_id)`。客户端收到 `WindowUpdated`，窗口恢复到 12 字节，但客户端已结束发送，不能再向该流写入正文。服务端最后以 204 响应结束该流。

### 实际输出

在仓库根目录运行 `python3 -I -B examples_local/ex02_more.py`，所有断言通过。

```text
客户端发送窗口（字节） 12 → 4 → 0
服务端收到完整正文 hello h2!（9 字节）
服务端确认 12 字节，客户端发送窗口恢复到 12 字节
客户端收到响应 204，流 1 结束
```

## 示例 03 · PING 的参数边界与分段接收

[`examples_local/ex03_edge.py`](examples_local/ex03_edge.py) 在内存中验证了三个边界情况。

- **参数类型和长度**。在当前版本中，`ping()` 要求恰好 8 字节的 `bytes`。传入 7 或 9 字节的载荷、8 个字符的 `str` 都会抛出 `ValueError`，发送缓冲区仍为空。
- **分段接收和空输入**。一个 PING 帧有 9 字节帧头和 8 字节载荷。先后传入 8 字节、8 字节和空字节串时，`receive_data()` 都返回空列表。空输入保留了已缓冲的 16 字节，补齐最后 1 字节才产生 `PingReceived`。
- **二进制载荷**。服务端自动生成 ACK。客户端从 `PingAckReceived.ping_data` 取回原始 8 字节，包括空字节、回车、换行和 `0xff`。

### 实际输出

在仓库根目录运行 `python3 -I -B examples_local/ex03_edge.py`，所有断言通过。

```text
ping(b'1234567') 抛出 ValueError
ping(b'123456789') 抛出 ValueError
ping('12345678') 抛出 ValueError
本次输入 8 字节，累计 8/17 字节，事件列表为 []
本次输入 8 字节，累计 16/17 字节，事件列表为 []
本次输入 0 字节，累计 16/17 字节，事件列表为 []
补齐最后 1 字节，服务端收到 PingReceived b'\x00PING\r\n\xff'
客户端收到 PingAckReceived b'\x00PING\r\n\xff'
```

## 示例 04 · 用 HTTP/2 多路复用生成补货清单

[`examples_local/ex04_real.py`](examples_local/ex04_real.py) 在内存中模拟文具店的库存看板。客户端在同一条连接上发出两个 GET 请求，分别查询现有库存和目标数量。服务端先发送流 1 的部分库存数据，接着在流 3 上发完目标数量，最后发完流 1 的剩余数据。

客户端用 `stream_id` 匹配请求路径，为每条流单独累积 `DataReceived.data`，收到对应的 `StreamEnded` 后再解析 JSON。即使流 3 先完成，两份数据仍能按商品名正确匹配。看板只列出库存低于目标的商品。模拟数据中橡皮有 12 件，已超过 10 件的目标，因此无需补货。

### 实际输出

在仓库根目录运行 `python3 -I -B examples_local/ex04_real.py`。响应完成顺序、缓冲区清空和补货数量的断言均通过。

```text
流 1 发出 GET /api/stock
流 3 发出 GET /api/targets
流 3 收齐 /api/targets
流 1 收齐 /api/stock
补货清单
  铅笔现有 8 件，目标 20 件，需补 12 件
  笔记本现有 3 件，目标 8 件，需补 5 件
合计补货 17 件
```

## 示例 05 · 用 gzip 传输 JSON 并统计气温

[`examples_local/ex05_compose.py`](examples_local/ex05_compose.py) 在内存中模拟一次每小时气温查询。客户端用 `accept-encoding` 表明支持 gzip。服务端用 `json.dumps()` 序列化 24 条模拟记录，将 UTF-8 字节交给 `gzip.compress()`，再用 `send_data()` 按每帧最多 64 字节发送。

这里的 `content-length` 是压缩后正文的字节数。多个 DATA 帧承载同一份 gzip 数据，客户端收到 `StreamEnded` 后检查总长度，调用 `gzip.decompress()` 和 `json.loads()` 还原记录，再用 `statistics.mean()` 计算日均气温。示例还断言还原的记录与原始数据完全一致。

### 实际输出

在仓库根目录运行 `python3 -I -B examples_local/ex05_compose.py`，所有断言通过。

```text
JSON 正文 783 字节，gzip 压缩后 175 字节
客户端从 3 个 DATA 帧还原了 24 条模拟气温记录
日均气温 21.0 °C，最低 18.0 °C，最高 24.0 °C
```

## 示例 06 · Cookie 首部的拆分与合并

[`examples_local/ex06_options.py`](examples_local/ex06_options.py) 用同一个虚构的 Cookie 字段测试两个 `H2Configuration` 选项的四种组合。每组都在内存中创建一对新连接，保持首部校验开启。

- 客户端的 `split_outbound_cookies` 默认为 `False`。设为 `True` 并保留默认的出站首部规范化后，h2 按分号加空格拆分 Cookie。
- 服务端的 `normalize_inbound_headers` 默认为 `True`，会把多个 `cookie` 字段重新合并。设为 `False` 可观察拆分后的字段。

只有客户端开启拆分、服务端关闭规范化时，`RequestReceived.headers` 中才会出现三个同名字段。示例用列表推导式提取全部值，直接转成字典会只保留最后一个。

### 实际输出

在仓库根目录运行 `python3 -I -B examples_local/ex06_options.py`，四组断言均通过。

```text
客户端拆分=False，服务端规范化=False，收到 1 个 cookie 字段 ['layout=grid; theme=light; page=2']
客户端拆分=False，服务端规范化=True，收到 1 个 cookie 字段 ['layout=grid; theme=light; page=2']
客户端拆分=True，服务端规范化=False，收到 3 个 cookie 字段 ['layout=grid', 'theme=light', 'page=2']
客户端拆分=True，服务端规范化=True，收到 1 个 cookie 字段 ['layout=grid; theme=light; page=2']
```

## 示例 07 · 中文路径与跨帧 UTF-8 解码

[`examples_local/ex07_unicode.py`](examples_local/ex07_unicode.py) 在内存中发送中文问候。客户端用 `urllib.parse.quote()` 对路径 `/问候` 做百分号编码，服务端用 `unquote()` 还原。双方约定自定义首部 `x-topic` 的值使用 UTF-8，设置 `header_encoding="utf-8"` 后，服务端直接从请求事件读取字符串 `春天`。

`header_encoding` 只影响首部，`DataReceived.data` 仍是字节串。示例把“春”的 3 个 UTF-8 字节分到两帧中。客户端为这条流创建一个增量解码器，第一帧末尾的 1 个字节留在解码器中，第二帧补齐后才输出“春”。最后一帧带有 `END_STREAM`，此时传入 `final=True` 检查是否还剩不完整的字符。`Content-Length` 按编码后的 22 字节计算。

### 实际输出

在仓库根目录运行 `python3 -I -B examples_local/ex07_unicode.py`，所有断言通过。

```text
请求路径 /%E9%97%AE%E5%80%99 → /问候，主题 春天
第 1 帧收到 10 字节，解码得到「你好，」
第 2 帧收到 12 字节，解码得到「春天！🌱」
完整正文「你好，春天！🌱」共 7 个 Unicode 码点，22 个 UTF-8 字节
```

## 内部实现

**一条连接共享帧缓冲区、HPACK 编解码器和连接窗口，每条流独立维护状态、正文长度和流窗口。** 因此，示例 04 中流 3 可以在流 1 的两段正文之间完成。以下按当前仓库的实现说明，带下划线的名称用于定位源码。

### 字节如何变成事件

从 [`H2Connection.receive_data()`](src/h2/connection.py#L1642) 开始，接收路径有两个输出。应用拿到事件列表，协议自动生成的应答则留在发送缓冲区。

```text
FrameBuffer 从字节中解析出完整帧
↓
_receive_frame() 按帧类型选择处理方法
├─ 事件 → 返回给应用
└─ 应答帧 → 序列化 → 发送缓冲区 → data_to_send()
```

1. **增量解析。** [`FrameBuffer.add_data()`](src/h2/frame_buffer.py#L44) 用 `memoryview` 读取输入。服务端先逐段核对客户端的连接前言，再把剩余字节追加到 `bytearray`。迭代器先等齐 9 字节帧头，由 `hyperframe` 读出载荷长度。整帧未到齐时停止本轮迭代，保留未消费的字节。示例 03 中输入空字节串后还能接着解析，原因就在这里。
2. **拼接首部块。** [`_update_header_buffer()`](src/h2/frame_buffer.py#L74) 将缺少 `END_HEADERS` 的 HEADERS 或 PUSH_PROMISE 放入列表，随后只接受同一条流的 CONTINUATION。收到 `END_HEADERS` 后，它把各段数据拼回首帧再交给上层。当前列表上限为 64 帧，包含首帧。
3. **分派与回写。** [`_frame_dispatch_table`](src/h2/connection.py#L498) 将帧类映射到处理方法。例如收到普通 PING 时，处理方法同时生成 `PingReceived` 和带 ACK 的 PING 帧。[`_prepare_for_sending()`](src/h2/connection.py#L512) 把应答帧序列化并追加到 `_data_to_send`。应用调用 `data_to_send(amount)` 按字节取走数据，一次读取可以只取到半帧。

### 连接和流如何协作

[`H2ConnectionStateMachine`](src/h2/connection.py#L116) 和 [`H2StreamStateMachine`](src/h2/stream.py#L107) 都以 `(当前状态, 输入)` 查询转换表，得到 `(回调, 目标状态)`。常规路径先更新状态，再执行回调。找不到合法转换时，相应状态机进入 `CLOSED` 并抛出 `ProtocolError`。连接层约束客户端、服务端各自允许的操作，流层约束单次请求和响应的先后次序。

以示例 01 的 GET 为例，[流状态转换表](src/h2/stream.py#L558) 将首部和 `END_STREAM` 作为两个输入处理。表中每一行都表示双方已经处理完相应帧。

| 已处理的帧 | 客户端的流状态 | 服务端的流状态 |
| --- | --- | --- |
| 请求 HEADERS 携带 `END_STREAM` | `IDLE → OPEN → HALF_CLOSED_LOCAL` | `IDLE → OPEN → HALF_CLOSED_REMOTE` |
| 响应 HEADERS | `HALF_CLOSED_LOCAL` | `HALF_CLOSED_REMOTE` |
| 最后一帧响应 DATA 携带 `END_STREAM` | `CLOSED` | `CLOSED` |

客户端结束请求后仍能接收响应。处理最后一帧时，[`H2Stream.receive_data()`](src/h2/stream.py#L1113) 先生成 `DataReceived`，再处理 `RECV_END_STREAM`。它把同一个 `StreamEnded` 对象放入事件列表并赋给 `DataReceived.stream_ended`，所以两处引用只需处理一次。

连接用 `streams` 字典按流 ID 查找 `H2Stream`，查找平均耗时为 O(1)。[`_open_streams()`](src/h2/connection.py#L519) 统计并发数时会扫描整个字典，耗时为 O(n)。它统计指定方向的开放流和半关闭流，同时移除已关闭的流，将关闭原因写入 [`SizeLimitDict`](src/h2/utilities.py#L956)。这个有序字典最多保留 65,536 条记录，超限时淘汰最早插入的记录，供后续判断迟到帧应如何处理。

### 首部如何压缩和分帧

- **发送。** [`H2Stream.send_headers()`](src/h2/stream.py#L859) 先推进流状态，再调用 HPACK 编码器，因为编码会改变同一连接上各流共享的压缩上下文。默认情况下，[`utilities.py`](src/h2/utilities.py#L893) 中的生成器依次规范化和校验字段，例如将字段名转为小写、检查伪首部顺序。示例 06 的 Cookie 拆分发生在规范化阶段。
- **分帧。** [`_build_headers_frames()`](src/h2/stream.py#L1289) 按对端允许的最大帧载荷切分压缩结果。带优先级的 HEADERS 首帧要为优先级信息预留 5 字节，PUSH_PROMISE 首帧要为承诺的流 ID 预留 4 字节。后续分片使用 CONTINUATION。最后一帧标记 `END_HEADERS`，若请求或响应同时结束，`END_STREAM` 仍标在最初的 HEADERS 上。
- **接收。** [`_receive_headers_frame()`](src/h2/connection.py#L1783) 用连接的 HPACK 解码器还原字段，再交给对应的流。[`_process_received_headers()`](src/h2/stream.py#L1347) 按配置执行规范化、校验和字符解码，最后将生成器展开成有序列表。这样既能保留重复字段，也能按配置合并 Cookie。

### 设置为何要排队

[`Settings._settings`](src/h2/settings.py#L131) 把每个设置代码映射到一个 `deque`。队首是当前值，写入时校验并追加到队尾。[`acknowledge()`](src/h2/settings.py#L158) 遍历各设置，对有待确认值的队列各执行一次 `popleft()`，用 `ChangedSetting` 记录旧值和新值。例如同一项连续提交两次后，队列 `[65535, 12, 24]` 在两次确认后依次变为 `[12, 24]` 和 `[24]`。

收到对端的 SETTINGS 时，连接更新 `remote_settings`，自动准备 ACK，并调整本端的发送参数。本端提交的 `local_settings` 变更则在收到 ACK 时生效，影响接收参数。以 `INITIAL_WINDOW_SIZE` 为例，连接把新旧值的差额加到已有流相应方向的窗口，保留此前的消耗量，连接级窗口保持不变。

### 两级窗口如何扣减和恢复

[`send_data()`](src/h2/connection.py#L970) 每次构造一个 DATA 帧。非空载荷必须同时满足连接发送窗口、流发送窗口和最大帧载荷三个上限。接收端分别从连接窗口和流窗口扣除 `flow_controlled_length`，而 [`_track_content_length()`](src/h2/stream.py#L1413) 只按 `len(data)` 累加正文长度。示例 02 的 9 字节正文加上 1 字节填充长度和 2 字节填充，恰好消耗 12 字节窗口。

应用调用 [`acknowledge_received_data()`](src/h2/connection.py#L1486) 后，连接和仍开放的流各自用 [`WindowManager`](src/h2/windows.py#L93) 累计已处理量。设目标窗口为 `M`，当前剩余额度为 `W`，累计已处理字节数为 `P`。当 `P > 0` 时，满足下列任一条件就计算窗口增量。

- `P >= M // 2`，将多个小块的确认合并处理。
- `W == 0` 且 `P > min(1024, M // 4)`，在窗口耗尽时提前恢复发送。

增量为 `min(P, M - W)`，随后清零累计量。只有正增量才生成 WINDOW_UPDATE。示例 02 中，流窗口的 `M = 12`、`W = 0`、`P = 12`，因此补回 12 字节。连接窗口初始为 65,535 字节，同样的 12 字节尚未达到阈值，所以客户端只收到一次针对该流的 `WindowUpdated`。

### 窗口溢出时如何决定关闭范围

收到 WINDOW_UPDATE 时，[`_receive_window_update_frame()`](src/h2/connection.py#L2040) 根据流 ID 选择处理范围。两条路径都检查增加后的窗口是否超过 `2**31 - 1`。

- **单条流溢出。** [`H2Stream.receive_window_update()`](src/h2/stream.py#L1137) 捕获 `FlowControlError`，生成 RST_STREAM 帧和 `StreamReset(remote_reset=False)` 事件。其他流可以继续工作。
- **连接窗口溢出。** 流 ID 为 0 时，异常向上传到 `H2Connection.receive_data()`。连接调用 [`_terminate_connection()`](src/h2/connection.py#L1772) 准备带 `FLOW_CONTROL_ERROR` 的 GOAWAY 帧，再向应用重新抛出异常。
