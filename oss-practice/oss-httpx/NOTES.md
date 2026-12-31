# HTTPX 源码与 README 阅读笔记

## 1. 它解决什么问题

HTTPX 是面向 Python 3 的完整 HTTP 客户端库。它把易用、接近 `requests` 的 API 与更现代的能力放在同一个库中，主要解决以下需求：

- 同时提供同步和异步请求接口。
- 支持 HTTP/1.1 与可选的 HTTP/2。
- 通过可复用的客户端提供连接池、Keep-Alive 和 Cookie 持久化。
- 统一处理 URL、查询参数、请求体、响应体、字符集、压缩解码、multipart 文件上传和流式传输。
- 提供 TLS/证书校验、HTTP(S)/SOCKS 代理、`.netrc`、Basic/Digest 认证、严格的连接/读取/写入/连接池超时和重定向处理。
- 允许把请求直接交给 WSGI 或 ASGI 应用，便于测试和应用内调用。
- 提供可选依赖支持 Brotli、Zstandard、HTTP/2、SOCKS，以及集成的命令行客户端。

README 将它描述为 “A next-generation HTTP client for Python”。库要求 Python 3.9+，源码中 `__version__` 为 `0.29.0`。高层调用的大致链路是：

```text
httpx.get()/post()/...
        ↓
Client 或 AsyncClient
        ↓
Request → Transport → httpcore/应用
        ↓
Response
```

顶层 `get`、`post` 等快捷函数会临时创建并关闭 `Client`，适合一次性请求。需要复用连接、保存 Cookie、统一配置或添加事件钩子时，应显式创建 `Client` 或 `AsyncClient`。客户端负责合并客户端级与请求级配置、认证、重定向、Cookie 和事件钩子，Transport 负责一次底层请求，Response 负责读取、解码和关闭响应流。

## 2. 公开 API 清单

下面按 `httpx.__all__` 和源码各模块的导出声明整理。以下名称可以从 `import httpx` 访问。

### 2.1 顶层请求函数

- `request(method, url, ...)`：一次性发送任意 HTTP 方法的请求。
- `stream(method, url, ...)`：上下文管理器形式的流式请求，退出时关闭响应。
- `get(url, ...)`
- `options(url, ...)`
- `head(url, ...)`
- `post(url, ...)`
- `put(url, ...)`
- `patch(url, ...)`
- `delete(url, ...)`

这些函数支持 URL、查询参数、请求头、Cookie、认证、代理、超时、重定向、TLS 校验和 `trust_env` 等选项。带请求体的函数还支持 `content`、`data`、`files`、`json`。

### 2.2 客户端

- `Client`：同步客户端，可在线程间共享。支持连接池、HTTP/2、代理 mounts、Cookie 持久化、认证、重定向、超时、事件钩子、基础 URL、自定义 Transport 和默认响应编码。
- `AsyncClient`：异步客户端，可在任务间共享，接口与 `Client` 对应。
- `USE_CLIENT_DEFAULT`：请求方法中表示“沿用客户端默认值”的哨兵对象。

两种客户端共同继承的配置和方法包括：

- 属性：`is_closed`、`trust_env`、`timeout`、`event_hooks`、`auth`、`base_url`、`headers`、`cookies`、`params`。
- `build_request(...)`：合并客户端配置并构造 `Request`。
- `request(...)`、`stream(...)`、`send(...)`。
- HTTP 方法快捷方法：`get`、`options`、`head`、`post`、`put`、`patch`、`delete`。
- 生命周期：同步 `close()`、`with Client(...)`，异步 `aclose()`、`async with AsyncClient(...)`。

同步与异步的区别是调用方式和流接口分别使用普通迭代器/上下文管理器与 `await`、异步迭代器/异步上下文管理器。

### 2.3 请求、响应和集合模型

- `Request`：请求模型。保存大写的 `method`、规范化的 `url`、`headers`、请求 `stream` 和 `extensions`。构造时可传 `content`、表单 `data`、`files` 或 `json`。`read()` 和 `aread()` 读取请求体，`content` 在请求体已读取后可用。
- `Response`：响应模型。常用属性有 `status_code`、`headers`、`content`、`text`、`json()`、`url`、`request`、`history`、`next_request`、`elapsed`、`encoding`、`charset_encoding`、`http_version`、`reason_phrase`、`cookies`、`links` 和 `num_bytes_downloaded`。
  - 状态判断属性：`is_informational`、`is_success`、`is_redirect`、`is_client_error`、`is_server_error`、`is_error`、`has_redirect_location`。
  - 状态和内容操作：`raise_for_status()`、`read()`、`iter_bytes()`、`iter_text()`、`iter_lines()`、`iter_raw()`、`close()`，以及异步对应的 `aread()`、`aiter_bytes()`、`aiter_text()`、`aiter_lines()`、`aiter_raw()`、`aclose()`。
  - 普通请求会读取响应体。使用 `Client.stream()` 或 `stream()` 时可以逐块消费响应，读取完成或显式关闭后才释放连接。
- `Headers`：大小写不敏感的可变多字典。支持映射操作，以及 `encoding`、`raw`、`keys()`、`values()`、`items()`、`multi_items()`、`get()`、`get_list()`、`update()`、`copy()`。
- `Cookies`：基于 `CookieJar` 的可变 Cookie 映射。支持 `set()`、`get()`、`delete()`、`clear()`、`update()`、`extract_cookies()`、`set_cookie_header()` 和映射操作。
- `URL`：规范化和验证 URL，支持 IDNA 主机名。提供 `scheme`、`userinfo`、`username`、`password`、`host`、`raw_host`、`port`、`netloc`、`path`、`query`、`params`、`raw_path`、`fragment`、`is_absolute_url`、`is_relative_url` 等属性，以及 `copy_with()`、`copy_set_param()`、`copy_add_param()`、`copy_remove_param()`、`copy_merge_params()`、`join()`。
- `QueryParams`：不可变的多值查询参数映射。提供 `keys()`、`values()`、`items()`、`multi_items()`、`get()`、`get_list()`、`set()`、`add()`、`remove()`、`merge()`。

### 2.4 认证、配置和状态码

- 认证：`Auth`、`BasicAuth`、`DigestAuth`、`FunctionAuth`、`NetRCAuth`。
  - `Auth` 是可扩展的认证基类。自定义认证通常重写 `auth_flow()`，涉及 I/O 或同步原语时可分别重写 `sync_auth_flow()`、`async_auth_flow()`。
- 配置：`Timeout`、`Limits`、`Proxy`、`create_ssl_context()`。
  - `Timeout` 可分别配置 `connect`、`read`、`write`、`pool`，也支持统一默认值和 `as_dict()`。
  - `Limits` 控制最大连接数、最大 keep-alive 连接数和 keep-alive 过期时间。
  - `Proxy` 保存代理 URL、认证、代理请求头和可选的 SSL context。
- `codes`：继承 `IntEnum` 的 HTTP 状态码集合，成员带 reason phrase，并提供 `get_reason_phrase()`、`is_informational()`、`is_success()`、`is_redirect()`、`is_client_error()`、`is_server_error()`、`is_error()`。源码还为状态码提供小写名称别名。

### 2.5 Transport 和字节流

- `BaseTransport`、`AsyncBaseTransport`：自定义同步/异步 Transport 的基类。核心方法分别是 `handle_request()`、`close()` 和 `handle_async_request()`、`aclose()`。
- `HTTPTransport`、`AsyncHTTPTransport`：默认网络 Transport，封装 `httpcore` 连接池，支持 HTTP/1.1、HTTP/2、TLS、代理、连接限制、Unix domain socket、本地地址、重试和 socket 选项。
- `MockTransport`：把请求交给用户提供的同步或异步 handler，适合测试。
- `WSGITransport`：把同步请求转换为 WSGI environ，直接调用 WSGI 应用。
- `ASGITransport`：把异步请求转换为 ASGI scope/receive/send，直接调用 ASGI 应用。
- `SyncByteStream`、`AsyncByteStream`：自定义请求或响应字节流的接口，分别实现 `__iter__`/`close` 和 `__aiter__`/`aclose`。
- `ByteStream`：内置的同步/异步字节流实现，用于已经在内存中的 bytes。

### 2.6 异常

HTTP 请求异常以 `HTTPError` 为根，主要层级如下：

```text
HTTPError
├─ RequestError
│  ├─ TransportError
│  │  ├─ TimeoutException
│  │  │  ├─ ConnectTimeout
│  │  │  ├─ ReadTimeout
│  │  │  ├─ WriteTimeout
│  │  │  └─ PoolTimeout
│  │  ├─ NetworkError
│  │  │  ├─ ReadError
│  │  │  ├─ WriteError
│  │  │  ├─ ConnectError
│  │  │  └─ CloseError
│  │  ├─ ProtocolError
│  │  │  ├─ LocalProtocolError
│  │  │  └─ RemoteProtocolError
│  │  ├─ ProxyError
│  │  └─ UnsupportedProtocol
│  ├─ DecodingError
│  └─ TooManyRedirects
└─ HTTPStatusError
```

另外公开：`InvalidURL`、`CookieConflict`、`StreamError` 及其子类 `StreamConsumed`、`StreamClosed`、`ResponseNotRead`、`RequestNotRead`。`HTTPError` 相关异常会尽量附带导致异常的 `request`。

### 2.7 命令行入口和元数据

- `main`：集成命令行客户端入口。支持方法、查询参数、内容、表单、文件、JSON、请求头、Cookie、认证、代理、超时、重定向、SSL 校验、HTTP/2、下载文件、verbose 输出等选项。CLI 依赖 `click`、`rich`、`pygments`，未安装可选依赖时源码提供提示性 fallback。
- `__title__`、`__description__`、`__version__`：包的元数据。

## 3. 源码实现要点

- `_api.py` 的顶层函数复用 `Client`，因此快捷函数不会保留连接池或 Cookie 状态。
- `Client`/`AsyncClient` 在发送前构造 `Request`，把 `content`、URL 编码表单、multipart 表单或 JSON 编码为字节流，并自动补充必要的 `Host`、`Content-Length`、`Content-Type` 或 chunked 传输头。
- `Response` 可按 `content`、`text`、`json` 或流构造。读取时使用 `Content-Encoding` 选择 identity、gzip、deflate，以及可选的 Brotli、Zstandard 解码器，再按响应字符集产生 `text`。
- 重定向会维护 `history`，在不跟随重定向时设置 `next_request`。客户端还处理跨 origin 时的认证头、Host 和请求体头。
- `trust_env=True` 时会读取环境中的代理设置和 SSL 证书相关设置。默认超时是 5 秒，默认最大重定向次数是 20，默认连接限制是最大 100 个连接、最多 20 个 keep-alive 连接。
- Transport 层把 `httpcore` 的异常映射为 HTTPX 异常。`HTTPTransport`/`AsyncHTTPTransport` 是真实网络实现，WSGI、ASGI、Mock Transport 则提供应用内和测试场景的替代实现。
- README 列出的核心依赖是 `httpcore`、`certifi`、`idna`、`sniffio`。HTTP/2、SOCKS、CLI、Brotli 和 Zstandard 分别通过可选依赖启用。

## 4. 本地基础示例

示例文件是 `examples_local/ex01_basic.py`。它创建 `MockTransport` 作为本地响应处理器，再用 `Client` 发出一次 `GET` 请求，读取状态码、URL 和 JSON 响应。这样可以在不联网的情况下展示最基本的客户端用法。

从仓库根目录运行，并把仓库根目录放在导入路径最前面：

```console
$ PYTHONPATH="$PWD" python3 examples_local/ex01_basic.py
status: 200
url: https://example.test/greeting
json: {'message': 'hello', 'method': 'GET'}
```

以上是本次实际运行输出。

## 5. 参数组合示例

示例文件是 `examples_local/ex02_more.py`。它在一个 `Client` 上设置 `base_url`、默认查询参数、默认请求头和 `Timeout`，再在 `post()` 调用中添加请求级查询参数、请求头和 JSON 请求体。`MockTransport` 会读取客户端最终构造的请求，响应中展示合并后的请求信息。

从仓库根目录运行：

```console
$ PYTHONPATH="$PWD" python3 examples_local/ex02_more.py
status: 201
request: POST https://example.test/api/items?source=local&page=2
received: {'client_header': 'local-demo', 'request_header': 'example', 'content_type': 'application/json', 'body': {'name': 'widget', 'count': 2}}
```

以上是本次实际运行输出。

## 6. 边界情况示例

示例文件是 `examples_local/ex03_edge.py`。它使用内存中的 HTTPX 对象检查空查询参数、包含空格和中文的 URL 编码、空响应体，以及非法 URL 和不完整 `Timeout` 配置的异常类型与消息。

从仓库根目录运行：

```console
$ PYTHONPATH="$PWD" python3 examples_local/ex03_edge.py
empty params: '' []
special URL: https://example.test/search?q=a+b&tag=%E4%B8%AD%E5%9B%BD
empty response: 204 b'' ''
invalid URL: InvalidURL Invalid port: 'bad'
empty timeout: ValueError httpx.Timeout must either include a default, or set all four parameters explicitly.
```

以上是本次实际运行输出。

## 7. 贴近应用的示例

示例文件是 `examples_local/ex04_real.py`。它把 HTTPX 封装在一个 `TaskService` 类中，提供查询任务和创建任务的方法。服务类集中配置 `base_url`、默认请求头、超时和响应事件钩子，并在每次调用后使用 `raise_for_status()` 检查结果。示例中的 `MockTransport` 模拟了一个有状态的任务 API，因此不会访问网络。

从仓库根目录运行：

```console
$ PYTHONPATH="$PWD" python3 examples_local/ex04_real.py
open tasks: [{'id': 1, 'title': 'backup', 'status': 'open'}]
created task: {'id': 3, 'title': 'rotate logs', 'status': 'open'}
open tasks after create: [{'id': 1, 'title': 'backup', 'status': 'open'}, {'id': 3, 'title': 'rotate logs', 'status': 'open'}]
request log: ['GET https://api.example.test/v1/tasks?status=open -> 200', 'POST https://api.example.test/v1/tasks -> 201', 'GET https://api.example.test/v1/tasks?status=open -> 200']
```

以上是本次实际运行输出。


## 8. 与标准库组合示例

示例文件是 `examples_local/ex05_compose.py`。它使用 HTTPX 获取 JSON 响应，再用标准库 `dataclasses` 将记录转换为 `Task` 对象，用 `urllib.parse.urlparse` 解析响应主机，并用 `csv` 和 `io.StringIO` 生成 CSV 文本。Transport 仍是本地 `MockTransport`，所以示例不访问网络。

从仓库根目录运行：

```console
$ PYTHONPATH="$PWD" python3 examples_local/ex05_compose.py
host: api.example.test
task count: 2
csv:
task_id,title,status
1,backup,open
2,report,done
```

以上是本次实际运行输出。

## 9. 不常用选项示例

示例文件是 `examples_local/ex06_options.py`。它演示了按 URL 使用 `mounts` 选择不同 Transport，用 `default_encoding` 回调解码没有字符集声明的 UTF-16 响应，用 `event_hooks` 收集请求/响应事件，并通过 `trust_env=False` 关闭环境配置读取。请求还通过 `extensions` 传递了自定义追踪值。

从仓库根目录运行：

```console
$ PYTHONPATH="$PWD" python3 examples_local/ex06_options.py
default route: {'route': 'default', 'trace_id': 'primary'}
mounted text: café
trace IDs: ['primary', 'mounted']
events: ['request:GET:https://normal.example.test/ping', 'response:200:https://normal.example.test/ping', 'request:GET:https://special.example.test/message', 'response:200:https://special.example.test/message']
```

以上是本次实际运行输出。

## 10. 内部实现

### 10.1 模块分层和一次请求的生命周期

包入口通过各模块的 `__all__` 重新导出 API。高层请求先由 `_api.py` 或客户端方法构造 `Request`，`Client`/`AsyncClient` 再负责合并配置、认证、事件钩子、重定向和 Transport 选择。Transport 返回带字节流的 `Response`，客户端把请求对象绑定到响应上，补充 Cookie 和默认编码，非流式调用随后读取响应体。

一次同步请求的主要顺序如下，异步客户端使用对应的异步生成器和异步字节流：

```text
build_request
  → _set_timeout
  → Auth.sync_auth_flow
  → request hooks
  → _send_single_request
  → Transport.handle_request
  → response hooks
  → redirect handling
  → response.read 或交给调用方流式读取
```

客户端有 `UNOPENED`、`OPENED`、`CLOSED` 三种状态。关闭后再次发送会抛出 `RuntimeError`。`with Client(...)` 和 `async with AsyncClient(...)` 会在退出时关闭主 Transport 和所有挂载的 Transport。

### 10.2 URL 和查询参数的数据结构

- `_urlparse.py` 使用 `ParseResult` 这个 `NamedTuple` 保存 `scheme`、`userinfo`、`host`、`port`、`path`、`query` 和 `fragment`。`URL` 对象只保存这个规范化结果，属性都从它派生。
- `urlparse()` 先限制 URL 和各组件长度为 65536，拒绝不可打印的 ASCII 控制字符，再通过正则拆分组件。它会把 scheme 和主机名转为小写，使用 IDNA 编码主机，校验 IPv4/IPv6，省略 HTTP、HTTPS 等协议的默认端口，并删除路径中的 `.` 和 `..` 段。
- 路径、查询和片段通过不同的安全字符集合进行百分号编码。`quote()` 会保留已有的 `%XX` 序列，避免重复编码。`raw_path` 和 `query` 保留发送 HTTP 请求时需要的 ASCII 字节表示。
- `QueryParams` 内部使用从字符串键到字符串列表的字典，列表保存重复键的多个值。`set()`、`add()`、`remove()` 和 `merge()` 都复制内部字典并返回新对象，原对象保持不可变。字符串输出使用标准库 `urlencode()`。

### 10.3 Headers 和 Cookies 的存储方式

- `Headers` 使用三元组列表保存每一项，三元组依次是原始键、用于查找的小写键和字节值。这样既保留原始大小写和插入顺序，也能实现大小写不敏感查找和重复头。
- `items()` 和单键读取会把同名头合并为逗号分隔的值，`multi_items()` 保留每一次出现。编码在第一次需要解码时按 ASCII、UTF-8、ISO-8859-1 的顺序探测。
- `Cookies` 包装标准库 `http.cookiejar.CookieJar`。它通过兼容 `urllib.request` 的请求和响应对象处理 `Set-Cookie` 与 `Cookie` 头。同名 Cookie 在限定条件不足时会抛出 `CookieConflict`。

### 10.4 请求体和响应体的流算法

`_content.encode_request()` 按优先级选择请求体编码。原始 `content` 使用 `ByteStream` 或迭代器流，`files` 进入 multipart，映射类型的 `data` 使用 URL 编码，最后才处理 `json`。空请求体也是一个空的 `ByteStream`。文件或迭代器的长度无法预先确定时，编码器设置 `Transfer-Encoding: chunked`，否则设置 `Content-Length`。

`MultipartStream` 把 `DataField` 和 `FileField` 组织成字段序列。每个字段负责生成自己的头和数据，流按边界、字段内容和结束边界逐块产生。只要所有文件长度可探测，就能计算总长度，否则回退到分块传输。

`SyncByteStream` 和 `AsyncByteStream` 分别定义同步和异步字节迭代接口。`ByteStream` 同时实现两者。迭代器流会记录是否已经消费过生成器，避免不可重放的生成器被重复使用。读取 `Request` 会拼接所有块并缓存到 `_content`，对不可重放的流会替换成缓存后的 `ByteStream`。

`Response` 维护 `is_closed`、`is_stream_consumed` 和 `_content` 三个关键状态。`iter_raw()` 先检查流是否已经消费或关闭，再统计下载字节数，使用 `ByteChunker` 分块，迭代结束后自动关闭连接。`iter_bytes()` 在原始流之上叠加内容解码，`iter_text()` 继续叠加增量字符解码，`iter_lines()` 使用 `LineDecoder` 处理跨块换行。同步和异步版本保持相同的状态约束。

客户端把 Transport 返回的流包装成 `BoundSyncStream` 或 `BoundAsyncStream`。包装器在关闭时计算 `time.perf_counter()` 的差值写入 `response.elapsed`，然后释放底层连接。

### 10.5 内容解码和字符集处理

响应根据 `Content-Encoding` 查找 `SUPPORTED_DECODERS`。内置解码器包括 identity、gzip 和 deflate，Brotli 与 Zstandard 只有在可选依赖存在时才加入映射。多个编码会构成 `MultiDecoder`，解码时按应用编码的逆序处理。`ByteChunker` 和 `TextChunker` 负责把解码后的内容整理成调用方要求的块大小，`TextDecoder` 使用增量 codec，因而不会在多字节字符跨块时截断。

响应的 `encoding` 首先使用显式设置，其次读取 `Content-Type` 的 charset，最后使用客户端的 `default_encoding`。默认值是 UTF-8，也可以传入根据完整字节内容返回编码名称的回调。

### 10.6 认证、重定向和错误上下文

`Auth` 的核心是一个生成器。认证流程 `yield` 一个请求，客户端把响应通过 `send()` 送回生成器，生成器可以据此生成后续请求。Basic 认证直接设置 Authorization 头，Digest 认证先处理 401 的 challenge，再计算 nonce、计数器和摘要。`FunctionAuth` 把普通的请求变换函数包装成同一流程。

重定向处理只接受带 `Location` 的 301、302、303、307 和 308。客户端会解析相对地址、继承必要的片段、按状态码调整方法，并在跨 origin 时移除 Authorization 或更新 Host。跟随重定向时响应被读取并加入 `history`，不跟随时将下一次请求放入 `response.next_request`。超过 `max_redirects` 会抛出 `TooManyRedirects`。

`request_context()` 是异常上下文管理器。它捕获 `RequestError` 并把当前 `Request` 写入异常，使调用方可以通过异常的 `.request` 找到失败请求。Transport 层的 `map_httpcore_exceptions()` 则把 httpcore 异常映射到 HTTPX 的最具体异常类。

### 10.7 Transport 挂载和底层连接池

`BaseTransport` 与 `AsyncBaseTransport` 只规定单次请求和关闭方法。默认的 `HTTPTransport`、`AsyncHTTPTransport` 将 HTTPX 的 Request 转换为 httpcore 的 Request，使用连接池处理连接复用、HTTP/1.1、HTTP/2、代理和 TLS。

客户端把代理和 `mounts` 键解析为 `URLPattern`。模式支持 `all://`、精确主机和带 `*` 的域名通配符，并按端口是否指定、主机名长度和 scheme 长度形成优先级。客户端先查找已排序的模式，命中后选择对应 Transport，否则使用默认连接池。`MockTransport` 直接调用用户 handler，`WSGITransport` 构造 WSGI environ，`ASGITransport` 构造 ASGI scope 并驱动 receive/send 协程。

### 10.8 超时配置和请求扩展

`Timeout` 最终保存 `connect`、`read`、`write`、`pool` 四个阶段的值。传入一个默认值时，未单独指定的阶段继承它，传入四元组或四个关键字时则逐项保存。客户端在发送前把这些值写入 `request.extensions["timeout"]`，Transport 再把扩展交给 httpcore。其他扩展也沿着 Request 传递，因此 trace 等底层功能可以使用同一个通道。

## 11. Unicode 和中文示例

示例文件是 `examples_local/ex07_unicode.py`。它构造中文域名、路径和查询参数，发送包含中文的 UTF-8 JSON 请求体，再读取中文 JSON 响应。输出同时展示 URL 的 ASCII/IDNA 形式、Unicode 主机名和原始主机字节。示例使用本地 `MockTransport`，不访问网络。

从仓库根目录运行：

```console
$ PYTHONPATH="$PWD" python3 examples_local/ex07_unicode.py
url: https://xn--fsqu00a.xn--0zwm56d/%E6%AC%A2%E8%BF%8E?q=%E4%B8%AD%E6%96%87+%E7%A9%BA%E6%A0%BC
host: 例子.测试
raw host: b'xn--fsqu00a.xn--0zwm56d'
message: 已收到
echo: {'title': '学习 HTTPX', 'text': '你好，世界'}
```

以上是本次实际运行输出。
