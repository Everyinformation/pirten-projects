# h11 学习笔记 · 第 1 步

## h11 解决什么问题

网络读取的字节可能只包含半个请求头，也可能跨越多条 HTTP 消息。h11 用纯 Python 在字节流与 HTTP/1.1 事件之间转换，供客户端和服务端共用。它校验起始行、首部和事件顺序，根据 `Content-Length`、分块传输或连接关闭判断消息体边界，并跟踪连接能否复用。

应用负责实际的网络读写和关闭连接，因此同步、线程和异步程序都能使用 h11。URL 路由、Cookie 策略和内容协商等由上层处理。

## 一轮普通的请求与响应

- 客户端发送 `Request` → 零个或多个 `Data` → `EndOfMessage`。
- 服务端可以先发送信息性响应，再发送 `Response` → 零个或多个 `Data` → `EndOfMessage`。

发送方把每个事件交给 `send()`，由应用写出返回的字节。接收方调用 `receive_data()` 后反复调用 `next_event()`，逐个取出事件。即使没有消息体，也要用 `EndOfMessage` 结束消息。双方都到达 `DONE` 后，可调用 `start_next_cycle()` 复用连接。

> [README](README.rst) 提到 `receive_data()` 会返回事件列表。按当前 [Connection 实现](h11/_connection.py)，它只缓存输入并返回 `None`，解析发生在 `next_event()`。

## 公开 API 清单

以下名称以 [h11/__init__.py](h11/__init__.py) 的 `__all__` 为准，省略 `h11.` 前缀。

### 连接与收发

`Connection(our_role, max_incomplete_event_size=16384)` 跟踪一条连接上双方的状态。本端角色取 `CLIENT` 或 `SERVER`。第二个参数限制尚未解析成完整事件的缓冲字节数。

| 方法或返回标记 | 用法 |
| --- | --- |
| `receive_data(data)` | 传入收到的字节。仅在对端关闭发送方向时传入 `b""`，表示 EOF。 |
| `next_event()` | 每次取出一个事件并按事件更新状态，或返回下列两个标记之一。 |
| `NEED_DATA` | 现有字节不足，继续读取并交给 `receive_data()`。 |
| `PAUSED` | 当前状态暂停解析。检查是否需完成本轮、开始下一轮或移交给新协议。 |
| `send(event)` | 返回待写出的字节，可能是 `b""`。发送 `ConnectionClosed()` 时返回 `None`。 |
| `send_with_data_passthrough(event)` | 分段返回待写出的数据，保留正文对象以避免拼接。关闭时返回 `None`。 |
| `send_failed()` | 实际写出失败时通知 h11，本端进入 `ERROR`。 |
| `start_next_cycle()` | 双方均为 `DONE` 时重置为 `IDLE`，否则抛出 `LocalProtocolError`。 |

连接属性中，`our_role`、`their_role` 表示双方角色，`our_state`、`their_state` 和 `states` 提供单方或双方的状态。`their_http_version` 记录对端 HTTP 版本。`client_is_waiting_for_100_continue` 和 `they_are_waiting_for_100_continue` 分别表示客户端、对端是否在等待 100 Continue。`trailing_data` 返回未处理的字节和是否已收到 EOF，便于切换协议。

### 事件

| [事件类型](h11/_events.py) | 含义与主要参数 |
| --- | --- |
| `Event` | 所有事件的基类。 |
| `Request` | 请求开始。用关键字传入 `method`、`target`、`headers`。HTTP/1.1 请求必须恰有一个 `Host` 首部。 |
| `InformationalResponse` | 信息性响应，传入 `status_code`（100–199）和 `headers`，例如 100 Continue。 |
| `Response` | 最终响应，传入 `status_code`（实现接受 200–999）和 `headers`。 |
| `Data` | `data` 携带一段消息体。接收分块传输时，`chunk_start`、`chunk_end` 标识块边界。 |
| `EndOfMessage` | 一条消息结束。仅分块传输可通过 `headers` 携带非空尾部字段。 |
| `ConnectionClosed` | 发送方已关闭自己的发送方向，仍可能继续接收数据。 |

请求和两类响应的 `http_version` 默认为 `b"1.1"`，两类响应还可传入 `reason`。遍历 `headers` 得到有序的字节串对，字段名为小写。`headers.raw_items()` 保留字段名的原始大小写。

### 状态与异常

- `IDLE` 表示空闲，`SEND_RESPONSE` 表示服务端准备发送响应，`SEND_BODY` 表示可发送正文或结束消息，`DONE` 表示该方已完成本轮。
- `MUST_CLOSE` 表示必须关闭，`CLOSED` 表示该方已关闭发送方向，`ERROR` 表示出错，`SWITCHED_PROTOCOL` 表示已切换协议。
- `ProtocolError` 是协议异常基类。`LocalProtocolError` 表示本端构造事件或调用顺序有误，`RemoteProtocolError` 表示解析时发现对端违反协议。异常的 `error_status_hint` 提供建议的 HTTP 状态码。

另有三个顶层名称未列入 `__all__`。`h11.MIGHT_SWITCH_PROTOCOL` 表示客户端正等待协议切换结果，`h11.__version__` 和 `h11.PRODUCT_ID` 分别提供版本号和产品标识。

# h11 学习笔记 · 第 2 步

## 在内存中完成一次 GET 请求和响应

[ex01_basic.py](examples_local/ex01_basic.py) 用两个 `Connection` 分别模拟客户端和服务端。每次先打印发送方生成的 HTTP 字节，再打印接收方解析出的事件。请求没有正文，响应的正文由一个 `Data` 事件携带。

在项目根目录运行 `python3 -B examples_local/ex01_basic.py`，实际输出如下。

```text
服务端收到的请求
b'GET / HTTP/1.1\r\nHost: example.test\r\n\r\n'
Request(method=b'GET', headers=<Headers([(b'host', b'example.test')])>, target=b'/', http_version=b'1.1')
EndOfMessage(headers=<Headers([])>)

客户端收到的响应
b'HTTP/1.1 200 OK\r\nContent-Length: 11\r\n\r\nHello, h11!'
Response(headers=<Headers([(b'content-length', b'11')])>, http_version=b'1.1', reason=b'OK', status_code=200)
Data(data=bytearray(b'Hello, h11!'), chunk_start=False, chunk_end=False)
EndOfMessage(headers=<Headers([])>)
```

# h11 学习笔记 · 第 3 步

## 分两次接收分块 POST 请求

[ex02_more.py](examples_local/ex02_more.py) 在内存中发送 `POST /upload`。客户端设置 `Transfer-Encoding: chunked`，用两个 `Data` 事件分别发送 `b"hello"` 和 `b" world"`，最后用 `EndOfMessage(headers=...)` 附上预先在 `Trailer` 首部声明的 `X-Body-Bytes` 字段。

服务端第一次收到请求行、首部和 `b"5\r\nhe"`。h11 解析出第一个分块的长度为 5 字节，先交付已到达的 2 字节正文 `b"he"`，再调用 `next_event()` 就会得到 `NEED_DATA`。第二次读入剩余字节后，服务端依次取出 `b"llo"`、`b" world"` 和带尾部字段的 `EndOfMessage`。两个 HTTP 分块在接收端产生了三个 `Data` 事件，`chunk_start` 和 `chunk_end` 标明各段在分块中的位置。

在项目根目录运行 `python3 -B examples_local/ex02_more.py`。分块边界、完整正文和尾部字段的断言均通过，实际输出如下。

```text
请求 b'POST' b'/upload'
Data(data=bytearray(b'he'), chunk_start=True, chunk_end=False)
NEED_DATA
Data(data=bytearray(b'llo'), chunk_start=False, chunk_end=True)
Data(data=bytearray(b' world'), chunk_start=True, chunk_end=True)
EndOfMessage(headers=<Headers([(b'x-body-bytes', b'11')])>)
完整正文 b'hello world'
```

# h11 学习笔记 · 第 4 步

## 空输入、正文提前结束与非法首部值

[ex03_edge.py](examples_local/ex03_edge.py) 在内存中验证了三种边界情况。

- **空闲连接**。尚未收到数据时，`next_event()` 返回 `NEED_DATA`。调用 `receive_data(b"")` 表示对端已关闭发送方向（EOF），此时再调用 `next_event()` 会得到 `ConnectionClosed()`，对端状态变为 `CLOSED`。
- **正文提前结束**。请求声明 `Content-Length: 5`，实际只收到 2 字节。此时仍可等待更多数据。一旦传入 EOF，`next_event()` 就会抛出 `RemoteProtocolError`，对端状态变为 `ERROR`。
- **首部值含换行符**。本地构造 `Request` 时，首部值 `"one\ntwo"` 会触发 `LocalProtocolError`，无需调用 `send()`。

在项目根目录运行 `python3 -B examples_local/ex03_edge.py`。三项验证均通过，脚本捕获并打印了预期异常，实际输出如下。

```text
尚未收到数据 NEED_DATA
空闲时收到 EOF ConnectionClosed() CLOSED
正文只收到 2 字节 NEED_DATA
正文未收完时收到 EOF RemoteProtocolError('peer closed connection without sending complete message body (received 2 bytes, expected 5)') ERROR
本地首部值含换行符 LocalProtocolError("Illegal header value b'one\\ntwo'")
```

# h11 学习笔记 · 第 5 步

## 在同一条连接上查询库存

[ex04_real.py](examples_local/ex04_real.py) 在内存中模拟一个库存查询服务。客户端先查询中性笔，服务端从模拟库存表中找到 12 支，返回 `200 OK`。第二次查询的橡皮没有商品记录，服务端返回 `404 Not Found` 和 JSON 错误信息。

服务端将 JSON 编码为 UTF-8，再用字节数设置 `Content-Length`。客户端收集 `Data` 直到遇到 `EndOfMessage`，核对 `Content-Type` 和 `Content-Length` 后解析 JSON。第一次查询结束时，两个 `Connection` 各自的 `our_state` 和 `their_state` 都是 `DONE`。客户端和服务端各调用一次 `start_next_cycle()`，复用原连接发起第二次查询。

在项目根目录运行 `python3 -B examples_local/ex04_real.py`，两次查询的状态码和 JSON 内容均通过断言验证。实际输出如下。

```text
GET /stock/pen -> 200 OK
{"name": "中性笔", "quantity": 12}
GET /stock/eraser -> 404 Not Found
{"error": "商品不存在"}
```

# h11 学习笔记 · 第 9 步

## 用 io.BytesIO 和 gzip 收发压缩报告

[ex05_compose.py](examples_local/ex05_compose.py) 用两个 `io.BytesIO` 内存流分别传递请求和响应。每当 `next_event()` 返回 `NEED_DATA`，接收端就从流中读取最多 16 字节，交给 `receive_data()` 继续解析。

客户端用 `Accept-Encoding: gzip` 声明支持 gzip。服务端用 `gzip.compress()` 压缩一份 UTF-8 文本报告，设置 `Content-Encoding: gzip`，并把压缩后的字节数写入 `Content-Length`。客户端收集所有 `Data`，收到 `EndOfMessage` 后核对长度，再用 `gzip.decompress()` 解压并验证全文与原文一致。

在项目根目录运行 `python3 -B examples_local/ex05_compose.py`，实际输出如下。

```text
GET /report.txt -> 200
正文大小：原文 460 字节，gzip 压缩后 103 字节
解压后共 20 行，最后一行：第 20 批处理完成
```

# h11 学习笔记 · 第 10 步

## 用 max_incomplete_event_size 限制未完成事件的缓冲大小

[ex06_options.py](examples_local/ex06_options.py) 用同一条 38 字节的 GET 请求，对比 `Connection(h11.SERVER)` 的默认上限（16 KiB）与 `max_incomplete_event_size=32` 的行为。

- 默认设置下，只收到前 33 字节时，`next_event()` 返回 `NEED_DATA`。
- 上限设为 32 字节时，收到 32 字节仍可等待。再收到 1 字节后，请求头仍未收全，`next_event()` 抛出 `RemoteProtocolError`。异常的 `error_status_hint` 为 431，应用可据此决定如何响应。
- 同样设置 32 字节上限，如果第一次解析前就收到了全部 38 字节，h11 可以直接解析出 `Request` 和 `EndOfMessage`。这个上限只在解析还需要更多数据时检查。

在项目根目录运行 `python3 -B examples_local/ex06_options.py`，实际输出如下。

```text
默认上限，收到 33 字节：NEED_DATA
上限 32，收到 32 字节：NEED_DATA
上限 32，收到 33 字节：RemoteProtocolError
建议响应状态码 431，对端状态 ERROR
上限 32，一次收到完整的 38 字节：
Request(method=b'GET', headers=<Headers([(b'host', b'example.test')])>, target=b'/', http_version=b'1.1')
EndOfMessage(headers=<Headers([])>)
```

# h11 学习笔记 · 第 12 步

## 内部实现

一条 [`Connection`](h11/_connection.py) 同时跟踪客户端和服务端的进度。接收时，`_reader` 从缓冲区取出字节并生成事件。发送时，`_writer` 把事件编码为字节。两个方向都调用 `_process_event()`，由同一套状态转换规则检查事件顺序。

### 状态机如何选择读写器

[`ConnectionState`](h11/_state.py) 用 `states` 字典分别保存 `CLIENT` 和 `SERVER` 的状态，用 `keep_alive` 记录能否复用连接，用 `pending_switch_proposals` 集合记录待确认的 `CONNECT` 或 `Upgrade` 请求。

1. `process_event()` 按角色、当前状态、事件类型查询 `EVENT_TRIGGERED_TRANSITIONS`。找不到合法转换就抛出 `LocalProtocolError`。客户端的 `Request` 还会触发服务端的转换，让服务端可以在请求体收完前发送响应。
2. `_fire_state_triggered_transitions()` 结合双方状态、连接复用标志和协议切换请求，反复应用规则，直到双方状态不再变化。例如，禁用连接复用后，已完成消息的角色会从 `DONE` 转到 `MUST_CLOSE`。
3. `_respond_to_state_changes()` 比较转换前后的状态。本端状态变化时更新 `_writer`，对端状态变化时更新 `_reader`。通常按 `(角色, 状态)` 查 `WRITERS` 或 `READERS`，进入 `SEND_BODY` 时再按消息体的定界方式创建读写器。连续的 `Data` 保持同一状态，因此可以沿用读写器里的计数器。

下表以 [第 2 步的 GET 请求](examples_local/ex01_basic.py) 为例，按单个 `Connection` 处理事件的顺序列出它跟踪的两个角色状态。示例先拼好整条消息再交给接收端，因此两个 `Connection` 的状态可能暂时不同。第 2 步到双方 `DONE` 为止，最后一行的连接复用见 [第 5 步](examples_local/ex04_real.py)。

| 刚处理的事件或操作 | 客户端状态 | 服务端状态 |
| --- | --- | --- |
| 创建连接 | `IDLE` | `IDLE` |
| 客户端的 `Request` | `SEND_BODY` | `SEND_RESPONSE` |
| 客户端的 `EndOfMessage` | `DONE` | `SEND_RESPONSE` |
| 服务端的 `Response` 及后续 `Data` | `DONE` | `SEND_BODY` |
| 服务端的 `EndOfMessage` | `DONE` | `DONE` |
| 调用 `start_next_cycle()` | `IDLE` | `IDLE` |

### 如何从零散字节中取出一个事件

`receive_data()` 把非空输入追加到 [`ReceiveBuffer`](h11/_receivebuffer.py) 的 `bytearray`，空输入则设置 EOF 标志。`next_event()` 调用 `_extract_next_receive_event()`，每次最多交付一个事件。

- **寻找分隔符**。`_next_line_search` 和 `_multiple_lines_search` 分别记录单行和首部块的搜索进度。上次没找到分隔符时，下次搜索分别回看末尾 1 或 2 个字节，既能识别跨两次输入的分隔符，也避免每次从头扫描。取走缓冲区前缀后，两个位置归零。
- **解析起始行和首部**。[读入代码](h11/_readers.py) 用 [HTTP 语法规则](h11/_abnf.py) 编译正则表达式，通过 [`validate()`](h11/_util.py) 的 `fullmatch()` 校验整行，并把命名捕获组交给 [事件类](h11/_events.py)。首部续行会先合并到上一行。
- **保存首部**。[`Headers._full_items`](h11/_headers.py) 是有序的三元组列表，每项保存原始字段名、小写字段名和值。遍历时返回小写名和值，`raw_items()` 保留原始大小写。`normalize_and_validate()` 合并值相同的重复 `Content-Length`，拒绝冲突值。`Request` 还会检查 HTTP/1.1 请求中恰有一个 `Host`。

若解析仍需字节，`next_event()` 才检查未完成事件的缓冲上限，这解释了 [第 10 步](examples_local/ex06_options.py) 中完整请求可以超过 32 字节的现象。若对端已到 `DONE` 且缓冲区还有下一轮的数据，则返回 `PAUSED`，保留这些字节供下一轮解析。协议切换待确认或已完成时，对应方向也会暂停 HTTP 解析。

### 如何判断消息体结束

`_body_framing()` 按下表顺序判断。它返回定界方式和构造参数，供 `_get_io_object()` 选择读写器。

| 条件 | 处理方式 |
| --- | --- |
| 对 `HEAD` 的响应、204 或 304 响应、成功的 `CONNECT` 响应 | HTTP 正文长度为零。成功的 `CONNECT` 会切换到隧道模式。 |
| `Transfer-Encoding: chunked` | 优先按分块格式处理。零长度块后读取尾部字段，读到空行才产生 `EndOfMessage`。 |
| 存在 `Content-Length` | `ContentLengthReader` 每次最多取出剩余字节数，扣减 `_remaining`。归零后下次调用返回 `EndOfMessage`，多出的字节留在缓冲区。 |
| 以上均不适用 | 请求默认没有正文。接收响应时由 `Http10Reader` 读到 EOF，再依次交付 `EndOfMessage` 和 `ConnectionClosed`。 |

[第 3 步](examples_local/ex02_more.py) 的第一个分块是 `5\r\nhello\r\n`。第一次只收到 `5\r\nhe` 时，`ChunkedReader` 按十六进制解析长度 5，把 `_bytes_in_chunk` 减到 3，返回 `Data(b"he", chunk_start=True)`。读到剩余的 `llo` 后计数归零，返回 `Data(b"llo", chunk_end=True)`。下一次解析时还要校验块末尾的 `\r\n`。这就解释了一个 HTTP 分块可以产生多个 `Data` 事件。

### 发送顺序与错误处理

`send_with_data_passthrough()` 先保存当前写入器，再调用 `_process_event()` 检查并推进状态，最后用保存的写入器编码当前事件。这样，即使处理 `Request` 时已经切换到正文写入器，当前请求行和首部仍由 [`write_request()`](h11/_writers.py) 输出。写入器通过 `list.append` 收集字节片段，`send()` 再用 `b"".join(...)` 拼接。发送长度未知且允许带正文的响应时，h11 会为 HTTP/1.1 对端自动选择分块传输。

发送过程中违反协议会使本端进入 `ERROR`。接收时若共用的校验逻辑抛出 `LocalProtocolError`，`next_event()` 会将对端标为 `ERROR`，并把异常转换为 `RemoteProtocolError`。因此，应用构造缺少 `Host` 的 HTTP/1.1 请求与从对端收到同样的请求，会得到不同的异常类型。

# h11 学习笔记 · 第 13 步

## 中文请求路径与 UTF-8 正文

[ex07_unicode.py](examples_local/ex07_unicode.py) 在内存中向 `/留言` 发送一条 POST 请求。h11 要求请求目标由可见 ASCII 字符组成。客户端先用 `urllib.parse.quote()` 对中文路径做百分号编码，服务端再用 `unquote()` 还原路径。

正文「你好，h11！」有 7 个字符，编码为 UTF-8 后占 15 字节，因此 `Content-Length` 填 15。第一次读取只拿到正文的前 4 字节，包含完整的「你」和「好」的第一个字节。h11 的 `Data` 可能在一个字符中间断开。服务端复用同一个 UTF-8 增量解码器，先输出「你」，等剩余字节到达后再解出「好」和后续文本。收到 `EndOfMessage` 后用 `final=True` 解码最后一段，检查末尾是否有残缺的字符。

在项目根目录运行 `python3 -B examples_local/ex07_unicode.py`，路径和正文还原验证均通过。实际输出如下。

```text
请求路径 /%E7%95%99%E8%A8%80 -> /留言
正文共 7 个字符，Content-Length 为 15 字节
第一段 4 字节，已解码「你」
第二段 11 字节，继续解码「好，h11！」
还原正文「你好，h11！」
```

# h11 学习笔记 · 第 15 步

## 常见坑

| 容易遇到的问题 | 处理方法 | 对照示例 |
| --- | --- | --- |
| 发送空正文后，对端意外收到 EOF | `send(EndOfMessage())` 可能返回 `b""`，表示没有字节要写。转发时跳过空输出。只有确认对端关闭发送方向后，才调用 `receive_data(b"")`。 | [ex01](examples_local/ex01_basic.py) · [ex03](examples_local/ex03_edge.py) |
| 收到第一个 `Data` 就停止读取，导致正文或尾部字段缺失 | 持续取事件直到 `EndOfMessage`。一个分块可以拆成多个 `Data`，`chunk_end=True` 只表示当前分块结束。尾部字段在 `EndOfMessage.headers` 中。 | [ex02](examples_local/ex02_more.py) |
| 接收循环反复得到同一标记 | 遇到 `NEED_DATA` 时读取更多字节。遇到 `PAUSED` 时先检查双方状态。如果下一条请求已到达，先完成当前响应，等双方都到 `DONE` 后调用 `start_next_cycle()`，再取缓冲区中的事件。 | [ex04](examples_local/ex04_real.py) · [ex05](examples_local/ex05_compose.py) · [连续请求测试](test_local.py) |
| 按字符数或压缩前的大小填写 `Content-Length` | 先编码，如需 gzip 再压缩，最后用实际发送的正文字节数。本次运行中，第 9 步压缩后的正文占 103 字节，第 13 步的 7 个字符占 15 字节。 | [ex05](examples_local/ex05_compose.py) · [ex07](examples_local/ex07_unicode.py) |
| 把 `max_incomplete_event_size` 当成整条消息的大小上限 | 该选项仅在解析需要更多字节时检查缓冲区。若应用还要限制正文总量，应累计各次 `len(event.data)` 并检查总数。 | [ex06](examples_local/ex06_options.py) |
| 中文路径或正文触发编码异常 | 路径先用 `quote()` 做百分号编码。正文可收齐后统一解码，或跨多个 `Data` 复用一个增量解码器，避免在汉字中间截断。 | [ex07](examples_local/ex07_unicode.py) |
