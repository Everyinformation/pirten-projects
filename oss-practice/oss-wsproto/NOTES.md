# wsproto 学习笔记 · 第 1/17 步

## 解决什么问题

wsproto 是一个纯 Python 的 WebSocket 协议状态机。它在内存中把收到的字节转换为事件，把要发送的事件编码为字节。客户端和服务端都能用它处理 HTTP/1.1 升级握手、帧编解码、掩码、消息分片和关闭握手（RFC 6455），也能协商逐消息压缩（RFC 7692）。

应用负责建立连接、读写套接字和安排并发。因此，同一套协议逻辑可以用于同步或异步程序。

## 公开 API

公开接口范围以仓库的 [API 文档](docs/source/api.rst) 为准，参数与行为按 [当前源码](src/wsproto/) 核对。包顶层的 `__all__` 只列出 `WSConnection` 和 `ConnectionType`。

### 连接与收发

- `wsproto.WSConnection(connection_type)` 是常用入口，从 HTTP 握手一直管理到 WebSocket 关闭。导入 `ConnectionType` 后，用 `ConnectionType.CLIENT` 或 `ConnectionType.SERVER` 指定角色。
- `wsproto.Connection(connection_type, extensions=None, trailing_data=b"")` 适合已在别处完成握手的场景。它从 `OPEN` 开始，可接收已协商的扩展和握手后剩余的字节。
- `wsproto.connection.ConnectionState` 包含握手中 `CONNECTING`、已建立 `OPEN`、拒绝中 `REJECTING`、本端发起关闭 `LOCAL_CLOSING`、对端发起关闭 `REMOTE_CLOSING` 和已关闭 `CLOSED`。

| 接口 | 用法 |
| --- | --- |
| `send(event) -> bytes` | 将返回的字节交给应用的传输层写出。 |
| `receive_data(data)` | 输入收到的字节。已建立连接时，传入 `None` 表示底层连接断开。 |
| `events()` | 逐个取出待处理事件。每次输入后应遍历生成器，部分状态变化发生在迭代期间。 |
| `state` | 读取当前连接状态。例如，对端先发起关闭时，迭代出关闭事件才会进入 `REMOTE_CLOSING`。 |
| `WSConnection.initiate_upgrade_connection(headers, path)` | 仅服务端使用，将外部已解析的 HTTP 升级请求交给握手逻辑。 |

### 事件类（`wsproto.events`）

| 类 | 关键字段与用途 |
| --- | --- |
| `Event` | 所有事件的基类。 |
| `Request` | 客户端发起升级，服务端收到。必填 `host`、`target`，可选 `extensions`、`extra_headers`、`subprotocols`。 |
| `AcceptConnection` | 服务端接受升级，客户端收到。可指定 `subprotocol`、`extensions`、`extra_headers`。 |
| `RejectConnection` | 服务端拒绝升级。含 `status_code=400`、`headers`、`has_body=False`。有响应体时设为 `True`，接着发送 `RejectData`。 |
| `RejectData` | 拒绝响应的正文块，`data` 为字节，最后一块用 `body_finished=True` 标记。 |
| `Message` | 数据消息基类。含 `data`、`frame_finished=True`、`message_finished=True`。 |
| `TextMessage` | 文本消息块，`data` 为已解码的 `str`。 |
| `BytesMessage` | 二进制消息块，`data` 为 `bytes` 或 `bytearray`。 |
| `Ping` | 探测对端，默认 `payload=b""`。`response()` 生成携带相同数据的 `Pong`。 |
| `Pong` | 心跳应答，默认 `payload=b""`。 |
| `CloseConnection` | 关闭事件，含必填状态码 `code` 和可选原因 `reason`。`response()` 生成对应的关闭应答。 |

一次读取可能只得到一帧的一部分，一条消息也可能跨多帧。需要完整消息时，应用应按顺序拼接同一消息的 `data`，直到 `message_finished` 为真。`frame_finished` 仅表示当前帧结束。

wsproto 不会自动回复 Ping 或关闭帧。连接处于 `OPEN` 时，收到 Ping 应及时调用 `send(event.response())` 并写出返回值。收到对端的关闭帧且状态为 `REMOTE_CLOSING` 时也要这样应答。

### 握手、帧、扩展与异常

| 模块 | 接口与用途 |
| --- | --- |
| `wsproto.handshake` | `H11Handshake(connection_type)` 单独处理 HTTP/1.1 握手，提供 `send()`、`receive_data()`、`events()`、`state` 和 `initiate_upgrade_connection()`。握手成功后可从 `connection` 取得已建立的连接。 |
| `wsproto.handshake` | `server_extensions_handshake(requested, supported)` 生成扩展响应头值或返回 `None`。`client_extensions_handshake(accepted, supported)` 校验并返回已协商的扩展列表。 |
| `wsproto.frame_protocol` | `Opcode` 枚举帧类型，`iscontrol()` 判断是否为控制帧。`CloseReason` 枚举关闭码，如 `NORMAL_CLOSURE`（1000）和 `ABNORMAL_CLOSURE`（1006）。 |
| `wsproto.extensions` | `Extension` 定义扩展协商和帧处理接口。`SUPPORTED_EXTENSIONS` 将扩展名映射到实现类，当前内置 `permessage-deflate` 对应 `PerMessageDeflate`。 |
| `wsproto.utilities` | `LocalProtocolError` 表示本端操作违反协议或当前状态限制。`RemoteProtocolError` 表示对端协议错误，`event_hint` 提供建议的应答事件。 |

### 阅读 README 时注意

[README](README.rst) 的部分示例与当前实现有出入。两端都应使用 `from wsproto import WSConnection, ConnectionType`。客户端发送 `Request`，服务端接收它。待写出的字节由 `send(event)` 直接返回，当前没有 `bytes_to_send()` 方法。

# wsproto 学习笔记 · 第 2/17 步

## 最基本用法

[ex01_basic.py](examples_local/ex01_basic.py) 在内存中创建客户端和服务端。每次把一端 `send()` 返回的字节传给另一端的 `receive_data()`，再遍历接收端的 `events()`。服务端接受升级请求后，客户端发送一条文本消息。

在仓库根目录运行以下命令。本次运行使用本仓库的 `src/wsproto` 和相邻目录 `../oss-h11` 中的本地依赖，全程没有网络连接。

```bash
python3 -B examples_local/ex01_basic.py
```

实际输出

```text
服务端收到升级请求 example.test/chat
握手成功，客户端和服务端状态分别为 OPEN OPEN
服务端收到文本 你好，wsproto！
```

# wsproto 学习笔记 · 第 3/17 步

## 一条消息、两帧、三次输入

[ex02_more.py](examples_local/ex02_more.py) 用 `Connection` 模拟握手已完成的两端。服务端连续发送两个 `TextMessage`，第一次设 `message_finished=False`，第二次设为 `True`，把一条消息分成两帧。

客户端分两次把第一帧交给 `receive_data()`，切分点落在全角逗号的 UTF-8 编码中间。每次输入后遍历 `events()`。第二次输入补齐逗号时，`frame_finished=True` 表示第一帧已收完。直到第三次输入收到第二帧，`message_finished` 才变为 `True`，此时可以拼出完整消息。

在仓库根目录运行以下命令，三个事件的内容、结束标志和拼接结果均通过断言验证。

```bash
python3 -B examples_local/ex02_more.py
```

实际输出

```text
TextMessage(data='你好', frame_finished=False, message_finished=False)
TextMessage(data='，', frame_finished=True, message_finished=False)
TextMessage(data='wsproto！', frame_finished=True, message_finished=True)
完整消息 你好，wsproto！
```

# wsproto 学习笔记 · 第 4/17 步

## 空输入、控制帧上限与异常断开

[ex03_edge.py](examples_local/ex03_edge.py) 在内存中用两个已处于 `OPEN` 状态的 `Connection` 验证以下边界情况。示例只检查 Ping 的载荷上限，省略了 Pong 应答。

| 操作 | 观察结果 |
| --- | --- |
| `receive_data(b"")` | 没有新字节，事件列表为空，连接保持 `OPEN`。 |
| 发送 `TextMessage(data="")` | 空文本仍有帧头，接收端得到一条完整的空消息。 |
| 发送载荷为 125 或 126 字节的 `Ping` | 125 字节可完整接收。多一个字节，发送端的 `send()` 就会抛出 `ValueError`。该上限适用于控制帧。 |
| 未收到关闭帧就调用 `receive_data(None)` | 表示底层连接中断，产生 `CloseConnection` 事件，状态变为 `CLOSED`。1006 是本地记录的异常关闭码。 |

在仓库根目录运行以下命令，所有断言通过，示例捕获了预期的超限异常。

```bash
python3 -B examples_local/ex03_edge.py
```

实际输出

```text
空字节输入 [] OPEN
空文本消息 TextMessage(data='', frame_finished=True, message_finished=True)
收到 Ping，载荷字节数 125
发送 126 字节 Ping ValueError payload too long for control frame
底层连接中断 1006 CLOSED
```

# wsproto 学习笔记 · 第 5/17 步

## 小应用：库存查询

[ex04_real.py](examples_local/ex04_real.py) 用两个 `WSConnection` 在内存中模拟库存查询服务。客户端向 `/stock` 发起握手，在同一条连接上依次查询三个虚构的商品编号。服务端按编号查表，区分有库存、库存为零和商品不存在三种情况。

请求和响应都用 `TextMessage` 传输 JSON。`transfer_json()` 每次向接收端输入最多 8 字节，等到 `message_finished=True` 再拼接文本并解析 JSON。查询结束后，客户端发送关闭码 1000。服务端用 `close.response()` 创建应答事件，用 `server.send()` 编码，再将返回的字节交给 `client.receive_data()`。

在仓库根目录运行以下命令，三次查询的结果和两端的关闭状态均通过断言验证。

```bash
python3 -B examples_local/ex04_real.py
```

实际输出

```text
库存查询已连接 /stock
PEN-01 库存 12
BOOK-02 库存 0
BOX-03 商品不存在
正常关闭 1000 CLOSED CLOSED
```

# wsproto 学习笔记 · 第 9/17 步

## 组合使用 csv、io 和 wsproto 传输库存表

[ex05_compose.py](examples_local/ex05_compose.py) 用 `csv.DictWriter` 把两条虚构的库存记录写入 `io.StringIO`。两端使用已处于 `OPEN` 状态的 `Connection`。服务端把整份 CSV 编成一个文本帧，一次交给客户端。因此这里可以用 `(message,) = client.events()` 取出唯一的事件。客户端用 `csv.DictReader` 读回记录，将数量转换为整数后求和。

两条备注分别含英文逗号和换行符。读写时使用 `newline=""`，由 `csv` 处理换行和字段引用。运行时断言确认读回的记录与原始记录完全相同。输出用 `repr()` 把备注中的换行显示为 `\n`，方便逐行查看。

在仓库根目录运行

```bash
python3 -B examples_local/ex05_compose.py
```

实际输出

```text
PEN-01 库存 12 备注 '蓝色, 0.5 mm'
BOOK-02 库存 8 备注 '方格本\n第二层'
共 2 种商品，库存合计 20 件
```

# wsproto 学习笔记 · 第 10/17 步

## 逐消息压缩的窗口大小和上下文复用

[ex06_options.py](examples_local/ex06_options.py) 使用 `PerMessageDeflate` 协商服务端发往客户端的压缩参数。每组实验都创建一对新的 `WSConnection`，握手后服务端连续发送两条相同的虚构仓库状态消息。断言检查两端协商的参数和客户端解压后的文本。

- `server_max_window_bits=12` 将服务端压缩窗口上限设为 2¹² 字节（4 KiB）。当前实现支持 9 到 15，默认值为 15。
- `server_no_context_takeover=False` 允许服务端沿用上一条消息的压缩历史。设为 `True` 时，每条消息结束后重置压缩上下文。

在仓库根目录运行

```bash
python3 -B examples_local/ex06_options.py
```

实际输出

```text
每条消息的 UTF-8 字节数 64
server_no_context_takeover=False，两帧大小 [67, 8] 字节
server_no_context_takeover=True，两帧大小 [67, 67] 字节
```

本次运行中，复用压缩历史时第二帧缩小到 8 字节，重置上下文时两帧均为 67 字节。64 字节是原始文本长度，帧大小包含 WebSocket 帧头。具体压缩效果随消息内容和压缩库版本而变。

# wsproto 学习笔记 · 第 12/17 步

## 内部实现

理解接收流程的关键是区分**一次输入、一帧和一条消息**。一次输入可能只有半个帧头，也可能包含多帧。一条消息可以跨帧，帧中的一个 UTF-8 字符也可以跨两次输入。wsproto 分层保存这些进度。

### 握手如何切换到帧处理

[`WSConnection`](src/wsproto/__init__.py#L23) 用 `connection is None` 判断当前阶段。握手时，`send()`、`receive_data()` 和 `state` 都委托给 `H11Handshake`。升级成功后，这三个接口改由 `Connection` 处理。

1. [握手层](src/wsproto/handshake.py#L123) 用 h11 解析 HTTP/1.1。服务端检查请求方法、升级头和版本，保存 `_initiating_request`，再把 `Request` 放入 `deque`。应用遍历 `events()` 时，握手层用 `popleft()` 按到达顺序交付事件。
2. 服务端[接受升级](src/wsproto/handshake.py#L270)时检查所选子协议、协商扩展并生成 HTTP 101 响应。客户端[校验响应](src/wsproto/handshake.py#L388)时，用保存的随机值和协议规定的 GUID [计算并比对握手应答值](src/wsproto/utilities.py#L93)。双方各自创建处于 `OPEN` 状态的 `Connection`。
3. 如果客户端一次读到 101 响应和首帧，h11 会把响应之后的字节保留在 `trailing_data[0]`。客户端把它交给新建的 `Connection`。由于 [`WSConnection.events()`](src/wsproto/__init__.py#L88) 先遍历握手事件，再遍历帧事件，应用会先看到 `AcceptConnection`，随后就能读到首帧对应的事件。

### 接收端如何保存进度

连接建立后，常规的 `receive_data(bytes)` 把字节追加到缓冲区。遍历 [`Connection.events()`](src/wsproto/connection.py#L155) 才会驱动帧解析。下面列出各层跨调用保留的数据。

| 结构 | 保存的内容与作用 |
| --- | --- |
| [`Buffer`](src/wsproto/frame_protocol.py#L257) | `bytearray` 保存输入，`bytes_used` 标记试读位置。帧头不全时 `rollback()` 将游标归零，保留原字节。确认读取成功后 `commit()` 删除已消费的前缀。 |
| [`FrameDecoder`](src/wsproto/frame_protocol.py#L333) | 用 `Header` 保存当前帧的结束位、保留位、操作码和载荷长度，用 `payload_consumed` 记录已读字节数。数据帧可分块交付，控制帧等载荷收齐后才交付。 |
| [`Frame`](src/wsproto/frame_protocol.py#L235) | 具名元组，携带操作码、当前载荷块和两个结束标志。即使只读到一帧的部分载荷，也能向下一层传递。 |
| [`MessageDecoder`](src/wsproto/frame_protocol.py#L293) | 记住消息起始帧的 `TEXT` 或 `BINARY` 类型，检查后续分片的顺序。文本使用增量 UTF-8 解码器，暂存不完整字符的字节。消息结束后清空类型和解码器。 |

[`FrameProtocol`](src/wsproto/frame_protocol.py#L558) 持有可继续迭代的生成器 `_parse_more`。数据不足时，生成器产出内部标记 `None`，`received_frames()` 结束本轮迭代。下次输入后可从暂停处继续。数据帧交给消息解码器，控制帧单独处理。最后，`Connection.events()` 把结果转换为 [`events.py` 中的冻结数据类](src/wsproto/events.py#L200)。

以 [ex02_more.py](examples_local/ex02_more.py) 为例，第一帧的文本是「你好，」，占 9 个 UTF-8 字节。第一批只交付其中 7 个字节，解码器会暂存全角逗号的第一个字节。

| 输入 | 本次得到的文本 | `frame_finished` | `message_finished` |
| --- | --- | --- | --- |
| 第一帧的帧头和前 7 个载荷字节 | `你好` | False | False |
| 第一帧剩余的 2 个字节 | `，` | True | False |
| 完整的第二帧 | `wsproto！` | True | True |

只有当这一帧的载荷收齐且帧头的 `FIN` 位为 1 时，消息事件的 `message_finished` 才为真。因此，应用可以边收边处理，也可以自行拼接整条消息。

### 发送端如何组帧

1. [`Connection.send()`](src/wsproto/connection.py#L99) 检查当前状态和事件类型。发送消息时，它把 `data` 和 `message_finished` 传给 [`FrameProtocol.send_data()`](src/wsproto/frame_protocol.py#L613)，后者将文本编码为 UTF-8，并用 `_outbound_opcode` 记住首帧类型。后续帧使用 `CONTINUATION`，中途切换数据类型会触发 `TypeError`。
2. [`_serialize_frame()`](src/wsproto/frame_protocol.py#L645) 逆序调用已启用的扩展，再按处理后的载荷长度编码帧头。首字节包含 `FIN`、三个保留位和操作码。第二字节包含掩码标志和 7 位长度字段。长度为 0–125 时直接写入，126–65535 时写标记 126 并追加 2 字节，更长时写标记 127 并追加 8 字节。扩展长度使用网络字节序。
3. 客户端每帧附加 4 字节随机掩码。[`XorMaskerSimple`](src/wsproto/frame_protocol.py#L22) 使用模块加载时建立的异或查找表，按位置模 4 把载荷分成四组，用 `translate()` 批量转换。接收端分块去掩码时，按本次处理的字节数模 4 轮转掩码，保证下一块从正确位置继续。

### 逐消息压缩如何接入

握手期间，客户端用 `offer()` 提议参数，服务端用 `accept()` 选择，客户端用 `finalize()` 确认。[`PerMessageDeflate`](src/wsproto/extensions.py#L195) 只在压缩消息的首帧设置 `RSV1`，后续分片沿用该消息的压缩状态。发送端在消息结束时调用压缩器的 `flush(zlib.Z_SYNC_FLUSH)` 并去掉末尾 4 字节，接收端在解压结束前补回这 4 字节。

这解释了 [ex06_options.py](examples_local/ex06_options.py) 的两组结果。允许复用上下文时，第二条消息可以引用第一条消息的重复内容。协商了 `server_no_context_takeover=True` 后，服务端在每条消息结束时丢弃压缩器，客户端也丢弃对应的解压器。

### 关闭事件与状态变化

[`Connection`](src/wsproto/connection.py#L123) 对几种关闭路径的处理时机不同。应用处理 `CloseConnection` 时需要同时查看 `state`。

| 触发条件 | 处理过程 |
| --- | --- |
| 本端先发送关闭帧 | 发送时从 `OPEN` 进入 `LOCAL_CLOSING`，迭代出对端的关闭应答时进入 `CLOSED`。 |
| 对端先发送关闭帧 | 迭代出关闭事件时进入 `REMOTE_CLOSING`。应用调用 `send(event.response())` 后进入 `CLOSED`，还需写出返回的字节。 |
| 底层连接中断 | `receive_data(None)` 立即设为 `CLOSED`，把关闭码为 1006 的事件加入队列。 |
| 帧解析失败 | `events()` 捕获 `ParseFailed`，产出带错误码和原因的关闭事件。该分支本身没有修改连接状态。例如非法 UTF-8 对应 1007。 |

# wsproto 学习笔记 · 第 13/17 步

## Unicode 字符跨输入和跨帧

[ex07_unicode.py](examples_local/ex07_unicode.py) 只创建客户端 `Connection`，手工构造两个来自服务端的无掩码帧，分三次输入。消息 `中文🚀` 中两个汉字各占 3 个 UTF-8 字节，表情符号占 4 个。手工组帧可以把同一个表情符号的字节分到两帧中。

| 输入 | UTF-8 增量解码器的处理 |
| --- | --- |
| 首帧帧头和「中」的前 2 个字节 | 暂存这两个字节，事件的 `data` 为空。此时 `message_finished=False`，消息仍在接收中。 |
| 首帧剩余字节 | 输出 `中文`，保留 🚀 的前 2 个字节。首帧结束时解码器仍保留进度。 |
| 末尾续帧 | 收到 🚀 的后 2 个字节，输出完整的表情符号，消息结束。 |

在仓库根目录运行以下命令。三个事件的内容、结束标志和最终还原的文本均通过断言验证。

```bash
python3 -B examples_local/ex07_unicode.py
```

实际输出

```text
原文 中文🚀，3 个码点，10 个 UTF-8 字节
TextMessage(data='', frame_finished=False, message_finished=False)
TextMessage(data='中文', frame_finished=True, message_finished=False)
TextMessage(data='🚀', frame_finished=True, message_finished=True)
还原消息 中文🚀
```

# wsproto 学习笔记 · 第 15/17 步

## 常见坑

| 容易遇到的问题 | 原因和处理方法 |
| --- | --- |
| 刚创建连接就发文本，触发 `LocalProtocolError` | [ex01](examples_local/ex01_basic.py) 的 `WSConnection` 从 `CONNECTING` 开始，先完成握手再发消息。[ex02](examples_local/ex02_more.py) 的 `Connection` 假定握手已完成。 |
| 调了 `send()`，对端却收不到事件 | `send()` 只返回字节。按 [ex01](examples_local/ex01_basic.py) 的方式把字节传给对端的 `receive_data()`，再遍历对端的 `events()`。已取出的事件不会在下一次遍历时重放。 |
| 解包 `(message,) = client.events()` 失败，或只读到半条消息 | [ex05](examples_local/ex05_compose.py) 的写法依赖恰好一个事件。分批输入时可能出现零个或多个事件。参考 [ex04](examples_local/ex04_real.py)，按顺序收集文本块，等 `message_finished=True` 再解析 JSON 或 CSV。 |
| 收到空字符串就判断消息结束 | [ex07](examples_local/ex07_unicode.py) 的首个事件中，解码器还在等「中」的最后一个字节。[ex03](examples_local/ex03_edge.py) 的空文本则是完整消息。两者都返回 `data=""`，要看 `message_finished` 才能区分。 |
| 把空输入当作断开，或对 1006 再发关闭应答 | 对已建立的连接，`receive_data(b"")` 没有追加新字节。底层连接中断时传入 `None`，连接立即进入 `CLOSED`。只有收到对端关闭帧并进入 `REMOTE_CLOSING` 时，才按 [ex04](examples_local/ex04_real.py) 的方式回复。 |
| 比较压缩结果时把帧大小当成文本长度 | [ex06](examples_local/ex06_options.py) 的 `len(text.encode("utf-8"))` 统计原文的字节数，`len(frame)` 包含帧头。比较两种配置时，两端各用独立的扩展实例，每组都从新连接开始，避免沿用上一组的压缩历史。 |

# wsproto 学习笔记 · 第 16/17 步

## 本地测试与示例运行汇总

本次使用 Python 3.12.3、h11 0.16.0+dev 和 pytest 9.2.0 离线运行，已确认测试和示例均从本仓库的 `src/wsproto` 导入。

| 运行范围 | 结果 |
| --- | --- |
| [test_local.py](test_local.py) | 用 unittest 单独运行，31 项全部通过。 |
| [仓库原有测试](tests/) 和 `test_local.py` | 用 pytest 合并运行，230 项原有测试和 31 项本地测试共 261 项全部通过，另有 25 个子测试通过。 |
| [examples_local](examples_local/) | 逐个运行 ex01 至 ex07，7 个示例全部成功，28 行标准输出与各节记录逐字一致。 |

本轮没有失败项，无需修改源码、测试或示例。

# wsproto 学习笔记 · 第 17/17 步

## 总结与适用场景

**wsproto 适合已有网络读写逻辑、需要自己控制 WebSocket 连接生命周期的程序。** 它把协议处理集中在每条连接独立的状态机里，同步程序和异步框架都可以使用相同的事件接口。

从 [握手示例](examples_local/ex01_basic.py) 到 [库存查询](examples_local/ex04_real.py)，收发流程始终相同。应用把读到的字节交给 `receive_data()`，遍历 `events()` 处理消息和状态变化，再把 `send(event)` 返回的字节写给对端。一次读取可能只有半个字符，也可能包含多帧。需要完整消息时，以 `message_finished` 为准。

| 使用场景 | 接入方式 |
| --- | --- |
| 自己管理套接字或事件循环 | 每条连接创建一个 `WSConnection`，按客户端或服务端角色完成 HTTP/1.1 升级，再处理业务事件。 |
| 为已有 HTTP 服务增加 WebSocket 支持 | 如果只解析了升级请求，服务端用 `WSConnection.initiate_upgrade_connection(headers, path)` 接手握手。如果升级已经完成，直接创建 `Connection`，传入已协商的扩展和剩余字节。 |
| 分批接收文本或二进制消息 | 按事件逐块处理，或像库存查询示例那样收齐再解析 JSON。需要缓存完整消息时，应用应限制累计大小。 |
| 离线学习和测试协议行为 | 在内存中把一端的输出交给另一端，像 [本地测试](test_local.py) 那样验证分片、UTF-8 解码、扩展协商和关闭状态。 |

wsproto 不负责建立 TCP 或 TLS 连接，也不安排超时、重连和读写调度。若应用只想传入 URL 后直接收发完整消息，提供这些功能的高层 WebSocket 客户端更合适。

### 最终验证

从本仓库的 `src/wsproto` 导入并离线运行全部测试。**261 项测试全部通过**，其中仓库原有 230 项，本地新增 31 项。另有 25 个子测试全部通过，无失败、错误或跳过。
