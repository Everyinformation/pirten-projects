# urllib3 学习笔记

## 第 1 步 · urllib3 解决什么问题

urllib3 是 Python 的同步 HTTP/HTTPS 客户端。程序反复访问同一站点时，每次新建 TCP 连接、重新做 TLS 握手都有开销。urllib3 用线程安全的连接池复用已有连接，访问多个站点时由 `PoolManager` 自动选池。

它还统一处理 HTTPS 证书与主机名校验、代理、超时、重试和重定向。发送请求时可以编码查询参数、JSON、表单和上传文件。读取响应时可以一次取回正文，也可以分块处理大文件。支持 gzip、deflate 解压，环境提供相应解码器时还支持 Brotli 和 Zstandard。

## 顶层公开 API

下表列出当前 [`urllib3.__all__`](src/urllib3/__init__.py) 声明的全部 16 个名称，均可通过 `urllib3.名称` 访问。功能概览参照本地 [README](README.md)。

| 名称 | 用途 | 源码 |
| --- | --- | --- |
| `request` | 通过模块共享的 `PoolManager` 发起请求，返回响应对象。 | [__init__.py](src/urllib3/__init__.py) |
| `PoolManager` | 按协议、主机、端口和连接配置缓存连接池。用 `request()` 请求完整 URL，用 `clear()` 清空池缓存。 | [poolmanager.py](src/urllib3/poolmanager.py) |
| `HTTPConnectionPool` | 为单个 HTTP 目标管理连接，通常向 `request()` 传入路径。用 `close()` 关闭池。 | [connectionpool.py](src/urllib3/connectionpool.py) |
| `HTTPSConnectionPool` | 在单目标连接池上增加 TLS 配置和证书校验。 | [connectionpool.py](src/urllib3/connectionpool.py) |
| `connection_from_url` | 解析 URL 并新建对应的 HTTP 或 HTTPS 连接池。管理器的同名方法会优先复用缓存的池。 | [connectionpool.py](src/urllib3/connectionpool.py) |
| `ProxyManager` | 通过 HTTP 或 HTTPS 代理发送请求，访问 HTTPS 目标时默认用 CONNECT 建立隧道。 | [poolmanager.py](src/urllib3/poolmanager.py) |
| `proxy_from_url` | 根据代理 URL 创建 `ProxyManager`。 | [poolmanager.py](src/urllib3/poolmanager.py) |
| `Retry` | 设置重试总次数、各类失败的次数上限、重定向次数、允许的方法、状态码和退避策略。 | [retry.py](src/urllib3/util/retry.py) |
| `Timeout` | 用 `connect`、`read`、`total` 配置连接和读取的等待时间，单位为秒。 | [timeout.py](src/urllib3/util/timeout.py) |
| `HTTPHeaderDict` | 按名称忽略大小写查找 HTTP 头。用 `add()` 追加同名字段，用 `getlist()` 分别取值。 | [_collections.py](src/urllib3/_collections.py) |
| `make_headers` | 生成常用请求头字典，如 `User-Agent` 和 `Accept-Encoding`。 | [request.py](src/urllib3/util/request.py) |
| `encode_multipart_formdata` | 将表单字段和文件编码为 multipart 请求体，返回正文的字节串和对应的 `Content-Type` 值。 | [filepost.py](src/urllib3/filepost.py) |
| `BaseHTTPResponse` | 响应基类，定义状态、响应头、正文读取和连接释放等通用接口。 | [response.py](src/urllib3/response.py) |
| `HTTPResponse` | 常规 HTTP 响应。用 `status` 查看状态码，`headers` 查看响应头，`data` 取正文，`json()` 解析 JSON。 | [response.py](src/urllib3/response.py) |
| `add_stderr_logger` | 为 urllib3 添加输出到标准错误流的日志处理器，默认级别为 DEBUG。 | [__init__.py](src/urllib3/__init__.py) |
| `disable_warnings` | 按类别过滤警告，默认忽略 `HTTPWarning` 及其子类。此操作不改变证书校验设置。 | [__init__.py](src/urllib3/__init__.py) |

## 常用参数与默认行为

### 连接池容量

需要独立配置时可创建自己的 `PoolManager`。`num_pools=10` 表示最多缓存 10 个池，`maxsize=1` 表示每个池保留 1 条可复用连接。默认 `block=False` 时允许临时创建额外连接。设为 `True` 后，所有连接都在使用时，新请求会等待，可用 `pool_timeout` 限制等待时间。

### 请求编码

[`request()`](src/urllib3/_request_methods.py) 将 GET、HEAD、DELETE、OPTIONS 的 `fields` 编入查询串，POST 等方法的 `fields` 默认编码为 multipart 表单。`body` 直接提供请求体，`json` 负责 JSON 序列化，两者互斥。

### 重试与重定向

连接池默认使用 `Retry.DEFAULT`，即 `Retry(3)`。显式创建 `Retry()` 时，`total` 默认为 10。次数上限不含首次请求，每次跟随重定向也会消耗重试次数。`allowed_methods` 和 `status_forcelist` 可指定哪些方法和状态码触发重试。`retries=False` 同时关闭重试和自动重定向。

### 超时

顶层 `urllib3.request()` 默认传入 `timeout=3`，分别给连接和读取设置 3 秒超时。单独创建的连接池默认沿用系统套接字超时。`Timeout(total=...)` 会从总预算中扣除连接耗时来计算读取超时。读取超时限制相邻读取之间的等待时间，整个下载仍可能更久。

### 流式响应

默认 `preload_content=True`，读取完整正文后连接可归还池中。设为 `False` 时可用 `read(amt)` 或 `stream(amt)` 分块读取。若提前停止又想复用连接，先用 `drain_conn()` 读完并丢弃余下内容，再用 `release_conn()` 归还连接。

## 常用子模块入口

| 模块 | 公开接口举例 |
| --- | --- |
| [`urllib3.util`](src/urllib3/util/__init__.py) | `parse_url()` 返回结构化的 `Url`，`create_urllib3_context()` 创建 TLS 上下文。也可从这里导入 `Retry`、`Timeout` 和 `make_headers`。 |
| [`urllib3.exceptions`](src/urllib3/exceptions.py) | `HTTPError` 是常用异常的基类。常见子类有 `ConnectTimeoutError`、`ReadTimeoutError`、`SSLError`、`ProxyError` 和 `MaxRetryError`。重试耗尽时可查看 `MaxRetryError.reason`。 |
| [`urllib3.fields`](src/urllib3/fields.py) | `RequestField` 描述单个表单字段或文件及其分段头。 |
| [`urllib3.connection`](src/urllib3/connection.py) | `HTTPConnection`、`HTTPSConnection` 管理单条底层连接。 |
| [`urllib3.contrib.socks`](src/urllib3/contrib/socks.py) | `SOCKSProxyManager` 通过 SOCKS 代理发送请求，依赖可选的 PySocks。 |

## 第 2 步 · 离线运行基本 GET 示例

[`examples_local/ex01_basic.py`](examples_local/ex01_basic.py) 用 `PoolManager.request()` 发起 GET 请求。`response.status` 是状态码，`response.data` 是字节串。脚本打印 `Content-Type`，再显式调用 `response.data.decode("utf-8")`。这里写定的编码与模拟响应声明的字符集一致。

示例从当前项目的 `src/urllib3` 导入库。由于源码目录缺少构建时生成的 `_version.py`，脚本在内存中提供占位版本号。底层连接从内存返回预设的 HTTP 报文，urllib3 实际构造请求并解析响应，全程无需联网。

在项目根目录运行

```bash
python3 -B -I -S examples_local/ex01_basic.py
```

实际输出

```text
状态码 200
内容类型 text/plain; charset=utf-8
正文 Hello, urllib3!
```

## 第 3 步 · 组合使用 Retry 和 Timeout

[`examples_local/ex02_more.py`](examples_local/ex02_more.py) 只调用一次 `http.request()`。模拟连接依次返回 503 和 200，由本地 urllib3 判断是否重试。脚本沿用上一步的本地源码加载函数和内存占位版本号。

- 在 `PoolManager` 上设置 `Retry(total=1, allowed_methods={"GET"}, status_forcelist={503})`。本例的 GET 请求收到 503 后可再试一次。`response.retries.history` 仅保存触发重试的请求元数据，首条记录的 `status` 为 503。脚本将它与最终的 `response.status` 拼成 `503 -> 200`。
- 本次请求传入 `Timeout(connect=1.0, read=2.0)`。脚本断言两次尝试传给底层的连接超时均为 1 秒，读取超时均为 2 秒。本例验证了参数传递，未模拟超时异常。

在项目根目录运行

```bash
python3 -B -I -S examples_local/ex02_more.py
```

实际输出

```text
状态码顺序 503 -> 200
重试次数 1
正文 Ready
```

## 第 4 步 · URL 解析的边界情况

[`examples_local/ex03_edge.py`](examples_local/ex03_edge.py) 复用本地源码加载函数，直接调用 [`urllib3.util.parse_url()`](src/urllib3/util/url.py) 解析字符串，全程不发送请求。

| 输入 | 验证结果 |
| --- | --- |
| 空字符串 `""` | `host` 和 `path` 均为 `None`，但 `request_uri` 默认取 `/`。 |
| `https://example.invalid/a b?q=茶#top` | 路径中的空格编码为 `%20`。“茶”的 UTF-8 字节经过百分号编码得到 `%E8%8C%B6`。`fragment` 保存 `top`，`request_uri` 只包含路径和查询串。 |
| 端口 `65535` 和 `65536` | 解析器接受上限 `65535`。超出上限时抛出 `LocationParseError`，脚本捕获该异常并打印其 `location` 属性。 |

在项目根目录运行

```bash
python3 -B -I -S examples_local/ex03_edge.py
```

实际输出

```text
空输入  host=None  path=None  请求目标=/
请求目标 /a%20b?q=%E8%8C%B6
片段 top
端口上限 65535
端口越界 LocationParseError https://example.invalid:65536/
```

## 第 5 步 · 从分页库存接口生成补货清单

[`examples_local/ex04_real.py`](examples_local/ex04_real.py) 为虚构的 A1 仓库生成补货清单。脚本复用第 2 步的本地源码加载函数，用内存中的两页 HTTP 响应模拟库存接口，全程离线。

`PoolManager.request()` 通过 `fields` 传入仓库编号和页码。每页先检查 HTTP 状态码，再用 `response.json()` 解析库存，按 `next_page` 继续读取，直到其值为 `None`。若某页状态码不是 200，脚本会报错，避免输出不完整的清单。

补货量等于目标库存减去现有库存。文件夹缺 12 件，记号笔缺 4 件，按缺口从大到小排列。便签本库存充足，订书机刚好达到目标，两者都无需补货。

在项目根目录运行

```bash
python3 -B -I -S examples_local/ex04_real.py
```

实际输出

```text
A1 仓库补货清单
文件夹  12 件
记号笔  4 件
合计 2 种，16 件
```

## 第 9 步 · 结合标准库读取压缩的 CSV 报表

[`examples_local/ex05_compose.py`](examples_local/ex05_compose.py) 复用第 2 步的本地源码加载函数。示例用 `gzip.compress()` 压缩四行虚构销售记录，再用 `io.BytesIO` 和 `urllib3.HTTPResponse` 在内存中构造响应，无需发送请求。

1. `preload_content=False` 让 `HTTPResponse` 在构造时跳过正文预读。默认的 `decode_content=True` 让 urllib3 根据 `Content-Encoding: gzip` 在读取时解压数据。
2. `sales_by_category()` 设置 `response.auto_close = False`，避免底层读到末尾时响应过早显示为已关闭。`io.TextIOWrapper` 按 UTF-8 解码文本，`newline=""` 将换行处理交给 CSV 解析器。退出 `with` 时，文本流会关闭响应。
3. `csv.DictReader` 按列名逐行取值，能正确识别商品名 `"记号笔,蓝色"` 中的逗号。`collections.Counter` 按类别累加销量，`most_common()` 按销量从高到低排列。

在项目根目录运行

```bash
python3 -B -I -S examples_local/ex05_compose.py
```

实际输出

```text
按类别汇总销量
文具  13 件
收纳  9 件
合计 22 件
```

## 第 10 步 · 控制 POST 表单的编码和分隔符

[`examples_local/ex06_options.py`](examples_local/ex06_options.py) 用本地 `PoolManager.request()` 两次提交相同的 `fields`。`capture_form()` 从内存中捕获的请求报文提取 `Content-Type` 和请求体。脚本先核对 multipart 原始分隔行中的 `\r\n`，打印时统一用 `\n` 换行。

- `encode_multipart=False` 适用于接收 URL 编码表单的接口。字段之间用 `&` 分隔，`green tea` 中的空格编码为 `+`。
- `multipart_boundary="demo-form"` 在默认的 multipart 模式下指定分隔符。每个字段独占一段，字段值保留空格。示例固定分隔符以便复现输出，实际使用时通常让 urllib3 自动生成。

在项目根目录运行

```bash
python3 -B -I -S examples_local/ex06_options.py
```

实际输出

```text
application/x-www-form-urlencoded
item=green+tea&qty=2

multipart/form-data; boundary=demo-form
--demo-form
Content-Disposition: form-data; name="item"

green tea
--demo-form
Content-Disposition: form-data; name="qty"

2
--demo-form--
```

## 第 12 步 · 内部实现

以默认的 HTTP/1.1 直连请求为例。顶层 [`urllib3.request()`](src/urllib3/__init__.py) 把请求交给模块共享的 `_DEFAULT_POOL`。显式创建 `PoolManager` 时，调用流程相同，管理器有自己的连接池缓存。

```text
RequestMethods.request                   编码参数并调用 urlopen
└─ PoolManager.urlopen                   解析 URL，选池，处理跨站重定向
   └─ HTTPConnectionPool.urlopen         借还连接，判断是否重试
      └─ _make_request                   设置超时，调用连接对象
         ├─ HTTPConnection.request       发送请求头和请求体
         └─ HTTPConnection.getresponse   封装为 HTTPResponse
```

### 从参数到 HTTP 报文

- [`RequestMethods`](src/urllib3/_request_methods.py) 把方法名转成大写，再按方法选择 `request_encode_url()` 或 `request_encode_body()`。前者把字段拼入查询串。后者按 `encode_multipart` 选择 [multipart 编码](src/urllib3/filepost.py) 或 `urlencode()`，这就产生了 [ex06](examples_local/ex06_options.py) 中的两种请求体。
- [`parse_url()`](src/urllib3/util/url.py) 返回命名元组 `Url`。规范化路径时，`_remove_path_dot_segments()` 把列表当作栈，跳过 `.`，遇到 `..` 就弹出上一段。例如 `/a/b/../c?q=1#top` 的 `request_uri` 为 `/a/c?q=1`，片段留在 `Url.fragment` 中。
- [`HTTPHeaderDict`](src/urllib3/_collections.py) 用小写字段名作字典键。依次追加两个同名值后，内部可表示为 `{"x-tag": ["X-Tag", "red", "blue"]}`。首项保留字段名的写法，`getlist()` 返回后面的值，按键读取则得到 `"red, blue"`。
- [`body_to_chunks()`](src/urllib3/util/request.py) 返回命名元组 `ChunksAndContentLength`，其中包含可迭代的数据块和可选的字节长度。对于有正文且未指定传输方式的请求，[`HTTPConnection.request()`](src/urllib3/connection.py) 在长度已知时写入 `Content-Length`，遇到长度未知的文件流时采用分块传输，最后发送零长度块。

### 两层复用机制

| 层级 | 数据结构与算法 | 容量参数 |
| --- | --- | --- |
| [`PoolManager`](src/urllib3/poolmanager.py) 选择连接池 | `PoolKey` → 连接池的映射。[`RecentlyUsedContainer`](src/urllib3/_collections.py) 用 `OrderedDict` 实现最近最少使用淘汰策略（LRU）。命中时移到末尾，超限时从头部淘汰。 | `num_pools` 控制缓存的池数。 |
| [`HTTPConnectionPool`](src/urllib3/connectionpool.py) 选择连接 | `queue.LifoQueue` 后进先出（LIFO），优先取最近归还的连接。初始化时放入 `maxsize` 个 `None` 占位，取到占位时才创建连接对象。 | `maxsize` 控制每池可保留的连接数。 |

`_default_key_normalizer()` 把协议、主机、端口和建池配置整理成可哈希的 `PoolKey` 命名元组。它把配置中的头字段映射转成 `frozenset`，把套接字选项列表转成元组。路径和查询串不参与选池，所以同一站点的两个路径可以复用同一个池。`connection_from_pool_key()` 用可重入锁 `RLock` 保护查找、创建和写入，避免并发请求为同一键重复建池。

例如 `num_pools=2, maxsize=2` 时依次访问站点 A、B、A、C，第二次访问 A 会把它移到末尾，加入 C 时淘汰 B。在 A 的池中，若连接 1 和 2 依次归还，下一次 `_get_conn()` 先取 2，并检查连接是否仍然可用。

队列为空时，`block=True` 会等待，超过指定的 `pool_timeout` 抛出 `EmptyPoolError`。默认的非阻塞模式允许临时新建连接，归还时若队列已满，`_put_conn()` 会关闭多出的连接。

### 一次尝试如何计算超时

连接池为每次尝试复制 [`Timeout`](src/urllib3/util/timeout.py)，在 `_make_request()` 中用 `time.monotonic()` 记录起点。若 `connect`、`read`、`total` 都是正数，连接超时取 `min(connect, total)`，发送请求后，读取超时取 `max(0, min(read, total - 已用时间))`。

例如 `Timeout(total=5, connect=2, read=8)` 在开始读取前已用 1.5 秒，读取等待上限就是 3.5 秒。等待池中连接发生在计时开始前，重试会重新计时，持续收到数据的下载也可能超过 5 秒。

### 重试与重定向如何推进

1. 收到响应后，连接池调用 [`Retry.is_retry()`](src/urllib3/util/retry.py) 检查方法和状态码。以 [ex02](examples_local/ex02_more.py) 为例，GET 收到 503，命中 `status_forcelist`。
2. `increment()` 扣减已配置的总次数和相应的分类次数，在 `history` 元组末尾追加一条 `RequestHistory`，再生成新的 `Retry` 对象。例中的 `total` 从 1 变为 0，仍可执行这次重试。若再遇到 503，计数会降到负数，默认抛出 `MaxRetryError`。实际第二次返回 200，所以历史中只有 503。
3. 重试前，池先排空响应，再调用 `Retry.sleep(response)`。默认优先采用 `Retry-After` 指定的正等待时间。否则从历史末尾统计连续失败次数 `n`，遇到重定向停止。首次失败的退避为 0，之后按 `backoff_factor × 2^(n-1)` 计算，可加随机抖动并受 `backoff_max` 限制。

通过管理器发起请求时，[`PoolManager.urlopen()`](src/urllib3/poolmanager.py) 关闭池内的自动跳转，自行用 `urljoin()` 解析相对地址，更新重试计数后按新 URL 重新选池。遇到 303 时，它会把方法改为 GET，清除原请求体及相关头字段。

### 响应解码与连接归还

[`HTTPResponse`](src/urllib3/response.py) 包装标准库 `http.client` 的响应。分块传输和内容压缩可同时存在。当底层支持分块读取且响应采用分块传输时，`stream()` 交给 `read_chunked()` 解析十六进制块长度，用 `chunk_left` 记录当前块还剩多少字节。解压则按 `Content-Encoding` 选择解码器，多层压缩由 `MultiDecoder` 按编码的相反顺序解开。

解压得到的字节数与调用方请求的 `read(n)` 大小可能不同。`BytesQueueBuffer` 用 `deque` 保存已解码的字节块，用 `_size` 跟踪可读字节数。若只需取出块的前半部分，它会用 `memoryview` 把剩余部分放回队首，留给下次读取。

默认预加载时，连接池在 `urlopen()` 的 `finally` 中归还连接。设为 `preload_content=False` 时，响应对象通常持有连接，读完并检测到底层响应关闭后，`release_conn()` 把连接放回池中并清空引用。若只读了一部分，`drain_conn()` 可读完并丢弃剩余数据，单独调用 `release_conn()` 不会清理未读正文。

## 第 13 步 · 中文和 emoji 在查询串与 JSON 中的往返

[`examples_local/ex07_unicode.py`](examples_local/ex07_unicode.py) 通过 `PoolManager.request()` 的 `fields` 传入查询词 `绿茶 + 🍋`。这段文本含 6 个 Unicode 码点，编码为 UTF-8 后占 13 字节。两个汉字各占 3 字节，两个空格和一个加号各占 1 字节，🍋 占 4 字节。

通过 `fields` 构造 GET 查询串时，`urlencode()` 用 `+` 表示空格，用 `%2B` 表示原文中的加号，因此加号及其两侧的空格一起编码为 `+%2B+`。脚本在内存中捕获本地 urllib3 生成的请求行，用 `parse_qs()` 还原查询词，再将它编码为 UTF-8 JSON 响应。最后用 `response.json()` 取出回显，断言与原文完全一致。全程无需联网。

在项目根目录运行

```bash
python3 -B -I -S examples_local/ex07_unicode.py
```

实际输出

```text
原始查询 绿茶 + 🍋
查询词长度 6 个码点，13 个 UTF-8 字节
请求行 GET /search?q=%E7%BB%BF%E8%8C%B6+%2B+%F0%9F%8D%8B HTTP/1.1
JSON 回显 绿茶 + 🍋
```

## 第 15 步 · 常见坑

| 现象 | 原因与处理 |
| --- | --- |
| 直接导入时找不到 `urllib3._version`，或加载了系统安装的版本 | 沿用 [ex01](examples_local/ex01_basic.py) 的 `load_local_urllib3()`。它优先加载项目的 `src` 并校验模块路径，缺少构建版本文件时仅在内存中提供占位值。 |
| 设置了 `Retry(total=1)`，收到 503 仍未重试 | `total` 限制次数。[ex02](examples_local/ex02_more.py) 的 503 响应没有 `Retry-After`。要触发重试，需让 `allowed_methods` 包含 GET，并将 503 加入 `status_forcelist`。一次重试加上首次请求共两次尝试。 |
| `parse_url("")` 返回的 `request_uri` 是 `/`，但无法选池 | [ex03](examples_local/ex03_edge.py) 中的 `/` 只是默认路径，`host` 仍为 `None`。给 `PoolManager` 传入含协议和主机的完整 URL。 |
| 接口返回 404，代码却继续解析 JSON | 默认情况下 urllib3 会返回 404 响应。像 [ex04](examples_local/ex04_real.py) 一样先检查 `status`，再按接口约定读取正文。空正文或无效 JSON 会让 `response.json()` 抛出 `json.JSONDecodeError`。 |
| 流式读取 CSV 时只剩部分记录或读不到内容 | 在 [ex05](examples_local/ex05_compose.py) 中，先访问 `response.data` 会读完底层流。应直接把未预加载的响应交给 `sales_by_category()`，由它读取并关闭。 |
| 给顶层 `urllib3.request()` 传入 `encode_multipart` 或 `multipart_boundary` 出现 `TypeError` | 这两个选项由 [ex06](examples_local/ex06_options.py) 使用的 `PoolManager.request()` 接收。用 `fields` 提交表单时，让 urllib3 生成与正文分隔符匹配的 `Content-Type`。 |
| 查询值中的 `%2B` 变成了 `%252B` | [ex07](examples_local/ex07_unicode.py) 的 `fields` 会自动编码。要传递字面加号，直接传 `+`。预先编码的百分号会再次被编码成 `%25`。 |
