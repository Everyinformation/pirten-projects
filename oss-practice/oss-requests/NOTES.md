# Requests 源码笔记

本地版本为 2.34.2，[README](README.md) 标明支持 Python 3.10 及以上版本。API 清单和内部实现依据 [`src/requests/`](src/requests/) 整理。七个示例均从项目的 `src/` 导入 Requests，输出来自离线运行。

## 解决什么问题

Requests 是同步 HTTP/1.1 客户端。调用者可以直接传入查询参数、表单、JSON 或文件，由库负责拼接 URL、编码请求体、处理重定向和解压响应。收到的 `Response` 提供状态码、响应头、字节、文本和 JSON 等读取方式。

单次请求可直接用 `requests.get()` 等函数。需要连续访问同一服务时，复用一个 `Session` 可以保留 Cookie、共用默认配置，并通过连接池复用连接。库还支持国际化域名、认证、代理、TLS 证书校验、分块上传和流式下载。

## 顶层公开 API

[`requests.__all__`](src/requests/__init__.py) 明确导出下列 25 个名称。表中省略 `requests.` 前缀。

| 类别 | 名称 | 用途 |
| --- | --- | --- |
| 通用请求 | `request(method, url, **kwargs)` | 指定 HTTP 方法，返回 `Response` |
| 便捷函数 | `get`、`head`、`options`、`post`、`put`、`patch`、`delete` | 按同名 HTTP 方法发起请求 |
| 会话 | `Session`、`session` | 创建会话。小写工厂函数 `session()` 已弃用，推荐 `Session()` |
| 请求与响应 | `Request`、`PreparedRequest`、`Response` | 分别表示请求参数、准备好的请求和服务器响应 |
| 状态码 | `codes` | 按名称查数字，如 `codes.ok == 200`、`codes["not_found"] == 404` |
| 异常 | `RequestException`、`ConnectionError`、`Timeout`、`ConnectTimeout`、`ReadTimeout`、`HTTPError`、`TooManyRedirects`、`URLRequired`、`JSONDecodeError` | 按失败原因捕获异常 |
| 模块 | `utils`、`packages` | 前者提供工具函数，后者为依赖包保留旧的导入路径 |

## 从请求参数到响应

[`api.py`](src/requests/api.py) 中的便捷函数调用 `requests.request()`。它为每次调用创建临时会话，调用 `Session.request()`，退出时关闭会话。直接使用会话时也有同名的七个便捷方法。

### 请求参数

| 参数 | 行为 |
| --- | --- |
| `params` | 编码到 URL 查询串。可用键值对列表表示同名参数 |
| `data`、`json`、`files` | `data` 可传表单字段、原始数据或流。`json` 自动序列化对象，适合单独传入。`files` 构造多部分上传，可搭配表单字段 |
| `headers`、`cookies`、`auth`、`hooks` | 设置请求头、Cookie、认证和响应回调 |
| `timeout` | 默认 `None`。可传秒数或 `(连接超时, 读取超时)`。读取超时限制等待数据的间隔，整个下载可能耗时更长 |
| `allow_redirects`、`stream` | `request()` 默认跟随重定向，`head()` 默认关闭跟随。默认读完整个响应体，传 `stream=True` 可按需读取 |
| `proxies`、`verify`、`cert` | 配置代理、服务器证书校验和客户端证书。`verify` 默认开启，也可指定 CA 路径 |

### Request、PreparedRequest 和 Session

1. [`Request`](src/requests/models.py) 保存方法、URL、请求头和请求体等输入。`Request.prepare()` 仅用该请求的参数生成 `PreparedRequest`。要合并会话的默认头、查询参数、Cookie、认证和回调，使用 [`Session.prepare_request(request)`](src/requests/sessions.py)。这两种准备操作本身都不发送请求。
2. `PreparedRequest` 可检查或修改，主要属性有 `method`、`url`、`path_url`、`headers`、`body` 和 `hooks`。`path_url` 只含路径和查询串。`copy()` 可复制请求。两种请求对象都支持 `register_hook()` 和 `deregister_hook()`。
3. `Session.request()` 通过 `merge_environment_settings()` 合并传输配置，再交给 `Session.send(prepared_request)`。`send()` 选择适配器发送请求，随后调用响应钩子、保存 Cookie、按配置处理重定向并返回 `Response`。

| Session 接口 | 用途 |
| --- | --- |
| `headers`、`params`、`cookies`、`auth`、`hooks` | 跨请求共用的默认值。单次请求可覆盖同名头和查询参数 |
| `proxies`、`stream`、`verify`、`cert`、`trust_env` | 控制传输配置。`trust_env` 默认开启，可能采用环境代理、CA 配置和本机的认证配置 |
| `max_redirects`、`get_redirect_target()`、`resolve_redirects()` | 默认最多跟随 30 次重定向，可获取目标地址或逐次处理跳转 |
| `adapters`、`mount(prefix, adapter)`、`get_adapter(url)` | 按最长匹配的 URL 前缀选择适配器，默认支持 HTTP 和 HTTPS |
| `close()`、`with requests.Session() as s` | 关闭适配器，释放连接池资源 |

### Response

[`models.py`](src/requests/models.py) 中的 `Response` 把 HTTP 状态和正文解析分开处理。即使服务器返回 404，正文仍可能是合法 JSON。需要检查 HTTP 错误时，先调用 `raise_for_status()`，再按需调用 `json()`。

| 目的 | 属性或方法 |
| --- | --- |
| 判断状态 | `status_code`、`reason`。遇到 4xx 或 5xx 时，`ok` 和 `bool(response)` 为假，`raise_for_status()` 抛出 `HTTPError`。重定向响应也可能为真 |
| 查看上下文 | `url` 为最终地址，`request` 为对应的 `PreparedRequest`。`headers` 的键不区分大小写。`cookies` 保存本次响应的 Cookie，`links` 解析 Link 头，`elapsed` 计时至响应头解析完成 |
| 查看跳转 | `history` 按从早到晚列出之前的响应。`is_redirect`、`is_permanent_redirect` 判断重定向。关闭自动跟随后，`next` 可给出下一条准备好的请求 |
| 读取正文 | `content` 取字节，`text` 取文本，`encoding` 可调整解码方式，`apparent_encoding` 给出推测编码。`json()` 返回 Python 对象，解析失败抛出 `JSONDecodeError` |
| 流式读取 | 配合 `stream=True`，用 `iter_content()` 分块、`iter_lines()` 逐行读取，或通过 `raw` 访问底层流。提前停止时用 `close()` 或 `with` 释放连接 |

## requests.utils 工具函数

[`utils.py`](src/requests/utils.py) 同时供库内部和外部调用。以下按用途列出模块中的工具，省略 `requests.utils.` 前缀。

| 用途 | 函数 |
| --- | --- |
| 规范化 URL、处理转义与认证信息 | `requote_uri`、`unquote_unreserved`、`prepend_scheme_if_needed`、`urldefragauth`、`get_auth_from_url`、`get_netrc_auth` |
| 生成、校验和解析 HTTP 头 | `default_headers`、`default_user_agent`、`check_header_validity`、`parse_list_header`、`parse_dict_header`、`unquote_header_value`、`parse_header_links` |
| 判断编码、增量解码与切片 | `get_encoding_from_headers`、`guess_json_utf`、`stream_decode_response_unicode`、`iter_slices`、`to_native_string` |
| 转换 Cookie 和键值对 | `dict_from_cookiejar`、`add_dict_to_cookiejar`、`cookiejar_from_dict`、`dict_to_sequence`、`to_key_val_list`、`from_key_val_list` |
| 选择代理、判断是否绕过代理 | `get_environ_proxies`、`select_proxy`、`resolve_proxies`、`should_bypass_proxies`、`proxy_bypass`、`proxy_bypass_registry`（仅 Windows）、`set_environ` |
| 判断 IPv4 地址和网段 | `is_ipv4_address`、`is_valid_cidr`、`address_in_network`、`dotted_netmask` |
| 处理文件、长度与请求体回卷 | `guess_filename`、`super_len`、`rewind_body`、`extract_zipped_paths`、`atomic_open` |
| 已弃用的编码工具 | `get_encodings_from_content`、`get_unicode_from_response` |

## 其他子模块与扩展接口

| 模块 | 主要接口与用途 |
| --- | --- |
| [`requests.auth`](src/requests/auth.py) | `HTTPBasicAuth`、`HTTPDigestAuth`、`HTTPProxyAuth` 提供认证处理器。自定义认证可继承 `AuthBase` 并实现 `__call__()` |
| [`requests.cookies`](src/requests/cookies.py) | `RequestsCookieJar` 支持 `get()`、`set()`、`get_dict()` 和 `update()`。同名 Cookie 可用 `domain` 和 `path` 区分，匹配多个时可能抛出 `CookieConflictError`。可用 `create_cookie()`、`cookiejar_from_dict()`、`merge_cookies()` 创建或合并 |
| [`requests.hooks`](src/requests/hooks.py) | `default_hooks()`、`dispatch_hook()` 管理和执行回调。当前仅支持 `response` 事件 |
| [`requests.adapters`](src/requests/adapters.py) | `BaseAdapter` 定义 `send()` 和 `close()`。`HTTPAdapter` 用 urllib3 管理连接池，可配置 `pool_connections`、`pool_maxsize`、`pool_block` 和 `max_retries`，默认不重试失败的连接 |
| [`requests.structures`](src/requests/structures.py) | `CaseInsensitiveDict` 用于 HTTP 头，`LookupDict` 支持 [`codes`](src/requests/status_codes.py) 的名称查询 |
| [`requests.certs`](src/requests/certs.py) | `where()` 返回默认 CA 证书包路径 |

### 异常与警告

[`requests.exceptions`](src/requests/exceptions.py) 中的 `RequestException` 是请求异常基类，可携带 `request` 和 `response`。`Timeout` 覆盖 `ConnectTimeout` 和 `ReadTimeout`，其中 `ConnectTimeout` 也属于 `ConnectionError`。除顶层导出的异常外，该模块还提供以下类型。

- 代理和 TLS 错误包括 `ProxyError`、`SSLError`。
- 地址和请求头错误包括 `MissingSchema`、`InvalidSchema`、`InvalidURL`、`InvalidProxyURL`、`InvalidHeader`。
- 正文与重试错误包括 `InvalidJSONError`、`ChunkedEncodingError`、`ContentDecodingError`、`StreamConsumedError`、`UnrewindableBodyError`、`RetryError`。
- 警告基类为 `RequestsWarning`，子类有 `FileModeWarning` 和 `RequestsDependencyWarning`。

## 内部实现

从 [`Session.request()`](src/requests/sessions.py#L622) 开始读，可以看到请求分成两部分。方法、URL、请求头和正文等内容经过准备后保存在 `PreparedRequest` 中。超时、代理、证书校验和重定向等选项单独传给 `Session.send()`。因此，检查准备好的请求就能看到编码结果，发送时仍可调整超时。

### 会话如何合并配置

[`Session.prepare_request()`](src/requests/sessions.py#L511) 按数据类型分别处理配置。下面几种结构决定了查找和覆盖的规则。

| 数据 | 内部结构与读写规则 |
| --- | --- |
| 请求头和响应头 | [`CaseInsensitiveDict`](src/requests/structures.py#L47) 在 `OrderedDict` 中保存 `小写键 → (最后写入的原始键, 值)`。查找时把键转为小写，遍历时返回原始拼写 |
| Cookie | [`RequestsCookieJar`](src/requests/cookies.py#L191) 继承标准库的 `CookieJar` 并提供映射接口。会话和请求的 Cookie 先合入新容器，再按目标地址生成请求头。按名称[查找](src/requests/cookies.py#L423)最坏需遍历全部 Cookie，多个匹配项可能触发 `CookieConflictError` |
| 响应钩子 | [`hooks`](src/requests/hooks.py#L22) 把事件名映射到回调列表。请求回调列表为空时，`merge_hooks()` 保留会话回调。两边都有回调时，请求中的列表覆盖会话中的同名列表 |
| 状态码别名 | [`status_codes._init()`](src/requests/status_codes.py#L109) 把别名写成 `codes` 的属性。[`LookupDict.__getitem__()`](src/requests/structures.py#L118) 从实例属性字典取值，所以 `codes.ok` 和 `codes["ok"]` 都能取到 200 |

合并两个映射时，[`merge_setting()`](src/requests/sessions.py#L76) 先复制会话项，再用请求项覆盖，最后删除值为 `None` 的键。假设会话默认参数为 `{"page": 1, "size": 20}`，本次传入 `{"page": None, "q": "pen"}`，结果为 `{"size": 20, "q": "pen"}`。下次请求仍有默认的 `page=1`。

### 参数如何变成可发送的请求

[`PreparedRequest.prepare()`](src/requests/models.py#L425) 依次处理方法、URL、请求头、Cookie、正文、认证和钩子。认证处理器能看到已编码的正文，也可以注册响应钩子，所以用户提供的钩子在认证之后加入。

- [`prepare_url()`](src/requests/models.py#L484) 解析 HTTP 地址，检查协议与主机，处理国际化域名。[`_encode_params()`](src/requests/models.py#L151) 把列表值展开成同名键值对，跳过 `None`，保留空字符串和零，再交给 `urlencode()`。新参数追加到已有查询串后，由 [`requote_uri()`](src/requests/utils.py#L713) 规范转义。示例 03 中的空格编码为 `+`，字面量 `+` 编码为 `%2B`。
- [`prepare_body()`](src/requests/models.py#L577) 对普通表单复用键值对编码。单独传 `json` 时，判断条件是 `json is not None`，所以 `False` 和空列表也会序列化为 UTF-8 字节。`allow_nan=False` 使非有限浮点数触发 `InvalidJSONError`。
- [`_encode_files()`](src/requests/models.py#L221) 读取文件内容，用 urllib3 拼出完整的 multipart 正文。直接把生成器作为 `data` 时，Requests 保留可迭代对象，能算出正的剩余长度就设置 `Content-Length`，否则使用分块传输。流式正文与 `files` 互斥。

### 适配器如何交接请求和响应

[`Session.mount()`](src/requests/sessions.py#L888) 把适配器登记到有序字典，并将更短的前缀移到后面。[`get_adapter()`](src/requests/sessions.py#L870) 忽略大小写顺序扫描，遇到首个匹配即返回。因此可以给某个地址单独配置适配器，同时保留通用的 `https://` 处理方式。

默认的 [`HTTPAdapter`](src/requests/adapters.py#L455) 根据协议、主机、端口和 TLS 配置选取 urllib3 连接池。调用 [`urlopen()`](src/requests/adapters.py#L695) 时设置 `redirect=False` 和 `preload_content=False`，让 Requests 决定是否跳转、何时读取正文。随后 [`build_response()`](src/requests/adapters.py#L365) 填入状态码、响应头和编码，把底层响应保存在 `raw`。

控制权回到 [`Session.send()`](src/requests/sessions.py#L777) 后，会话记录耗时、依次运行响应钩子、尝试提取 Cookie，再处理重定向。每个钩子若返回非 `None` 值，该值就交给下一个钩子。示例 06 能离线验证钩子和重定向。它用 `BytesIO` 作为 `raw`，缺少底层 HTTP 响应对象，因此 [`extract_cookies_to_jar()`](src/requests/cookies.py#L135) 会直接返回。

### 重定向如何决定下一跳

[`resolve_redirects()`](src/requests/sessions.py#L186) 是生成器。遇到带有效 `Location` 的重定向时，它复制当前请求，读取中间响应体、检查跳转次数并释放连接，再把相对地址补全。接下来分别判断[是否改写方法](src/requests/sessions.py#L370)和[是否清空正文](src/requests/sessions.py#L247)。

| 状态码 | 下一跳方法 | 下一跳正文 |
| --- | --- | --- |
| 301 | 仅 POST 改为 GET，其他方法不变 | 清空 |
| 302、303 | HEAD 保留，其余改为 GET | 清空 |
| 307、308 | 保留原方法 | 保留，必要时尝试将文件流回卷到原位置 |

清空正文时还会删除 `Content-Length`、`Content-Type` 和 `Transfer-Encoding`。每次跳转都会重新生成 Cookie 头，并重新检查代理和认证配置。[`PreparedRequest.copy()`](src/requests/models.py#L457) 复制头和 Cookie 容器，同时沿用原来的钩子和正文对象。这解释了示例 06 的两次回调，也解释了重发文件流时为什么要记录读取位置。

自动跟随时，会话收集各跳响应，将最后一条作为结果，之前的响应按顺序放进 `history`。关闭跟随时，[`Session.send()`](src/requests/sessions.py#L817) 以 `yield_requests=True` 取出下一条准备好的请求，存入 `_next`，供 `Response.next` 读取。

### 响应体为什么有时只能读一次

[`Response`](src/requests/models.py#L766) 用 `_content` 保存缓存，用 `_content_consumed` 标记底层流是否读完。默认情况下，`Session.send()` 返回前会访问 `content`。设置 `stream=True` 后，调用者可以选择何时开始读取最终响应体。

| 读取方式 | 读完后的状态 | 再次读取 |
| --- | --- | --- |
| 先访问 [`content`](src/requests/models.py#L1036) | 将各块拼成字节串存入 `_content`，空正文为 `b""` | 可直接取缓存，`iter_content()` 也可对缓存重新切片 |
| 直接遍历未缓存的 [`iter_content()`](src/requests/models.py#L936) 直到结束 | `_content_consumed` 为真，`_content` 仍为初始标记 `False` | 再调用 `iter_content()` 抛出 `StreamConsumedError`，访问 `content` 抛出 `RuntimeError` |

示例 05 的 CSV 读取有两层缓冲。已指定编码且启用 `decode_unicode=True` 时，[`stream_decode_response_unicode()`](src/requests/utils.py#L603) 用增量解码器暂存跨块字符的部分字节。随后 [`iter_lines()`](src/requests/models.py#L1011) 把未结束的行保存在 `pending`，与下一块拼接，流结束时再交出最后一行。因此即使每次只读 8 字节，`csv.DictReader` 仍能读到完整的中文行。

## 常见坑

| 容易遇到的问题 | 原因与处理办法 |
| --- | --- |
| 关闭 `trust_env` 后仍可能联网（示例 01、04、06） | `trust_env=False` 只控制环境配置的使用。三个示例把 `https://` 挂载到内存适配器，且所有地址均为 HTTPS。改用 `http://` 时也要挂载对应的内存适配器 |
| 请求头或查询参数没有继承会话默认值（示例 02） | `Request.prepare()` 只使用请求自身的参数。需要合并会话设置时用 `session.prepare_request(request)` |
| 查询词里的加号变成空格（示例 03、07） | 给 `params` 传原始值。以 `C++` 为例，Requests 会生成 `C%2B%2B`。手动拼成 `?q=C++` 时，表单式查询解析会把两个 `+` 都当成空格 |
| 混用分页和重定向的 `next`（示例 04、06） | 分页从 `response.links.get("next", {}).get("url")` 取 URL，下一页用 `session.get()` 读取。关闭自动重定向后，`response.next` 可能是 `PreparedRequest`，先检查是否为 `None`，再交给 `session.send()` |
| `raise_for_status()` 通过后解析 JSON 仍然失败（示例 01、04、06） | 它只检查 4xx 和 5xx。示例 06 的 303 响应正文为空，脚本等到下一跳返回 200 和报告正文后才调用 `json()`。遇到空正文或无效 JSON 时，`json()` 会抛出 `requests.JSONDecodeError` |
| `decode_unicode=True` 仍然得到字节串（示例 05） | 当 `response.encoding` 为 `None` 时，流式解码会原样返回字节。示例 05 手动构造 `Response`，先从响应头提取编码并赋值，再把文本行交给 `csv.DictReader` |

## 示例 01 · 离线 GET 请求

[`examples_local/ex01_basic.py`](examples_local/ex01_basic.py) 从项目的 `src/` 导入 Requests。调用 `session.get()` 时，`params` 把搜索词中的空格编码为 `+`。示例用内存适配器返回固定的 200 响应和 JSON 正文，再用 `raise_for_status()` 检查状态，用 `json()` 读取搜索结果。

在项目根目录运行 `python3 -I -B examples_local/ex01_basic.py`，实际输出如下。

```text
请求方法 GET
请求地址 https://example.invalid/search?q=python+requests
状态码 200
内容类型 application/json
搜索结果 ['Requests']
```

## 示例 02 · 离线准备 POST 请求

[`examples_local/ex02_more.py`](examples_local/ex02_more.py) 用 `requests.Request` 描述一条创建任务的请求，调用 `prepare()` 生成 `PreparedRequest`，全程不发送请求。

- `params` 中的列表展开为两个同名查询参数 `field=id&field=title`。
- `headers` 中的 `Accept` 表示希望收到 JSON 响应。
- `json` 把字典序列化为请求正文，将 Python 的 `False` 转为 JSON 的 `false`，并自动设置请求头 `Content-Type` 为 `application/json`。

在项目根目录运行 `python3 -I -B examples_local/ex02_more.py`，请求方法、路径和查询串、两个请求头及正文的断言均通过。实际输出如下。

```text
请求方法 POST
请求地址 https://example.invalid/tasks?field=id&field=title
Accept application/json
Content-Type application/json
请求正文 {"title": "Learn Requests", "done": false}
```

## 示例 03 · 查询参数边界与输入错误

[`examples_local/ex03_edge.py`](examples_local/ex03_edge.py) 只调用 `Request.prepare()` 准备 GET 请求，通过 `path_url` 查看路径和查询串。以下五种情况都能在发送前验证。

- `params={}` 保持原地址，不追加 `?`。
- `{"q": "", "category": None, "page": 0}` 保留空字符串和数字零，省略值为 `None` 的字段。
- 查询词 `茶 & C++` 中的“茶”按 UTF-8 编码为 `%E8%8C%B6`，空格转为 `+`，原有的 `&` 和 `+` 分别转为 `%26` 和 `%2B`。
- 地址 `example.invalid/search` 缺少协议，抛出 `MissingSchema`。
- `Accept` 的值 `" text/plain"` 以空格开头，抛出 `InvalidHeader`。

在项目根目录运行 `python3 -I -B examples_local/ex03_edge.py`，三项断言通过，两种预期异常均已捕获。实际输出如下。

```text
空参数字典 /search
空字符串、None 和 0 /search?q=&page=0
特殊字符 /search?q=%E8%8C%B6+%26+C%2B%2B
URL 缺少协议 MissingSchema
请求头值以空格开头 InvalidHeader
```

## 示例 04 · 从分页库存生成补货清单

[`examples_local/ex04_real.py`](examples_local/ex04_real.py) 模拟文具店盘点库存。内存适配器 `InventoryAdapter` 提供两页虚构商品数据。脚本只打印补货建议，不发送网络请求或提交订单。

`fetch_inventory()` 复用同一个 `Session`，每页先用 `raise_for_status()` 检查状态，再用 `json()` 读取商品。第一页的 `Link` 响应头给出下一页地址，脚本通过 `response.links` 取得 `next` 链接，直到末页没有该链接为止。脚本传入了 `timeout=5`，内存适配器直接返回数据，未模拟网络超时。

每种商品的补货量按目标库存减去现有库存计算，只列出差额为正的商品。尺子刚好达标，胶带超过目标，都无需补货。

在项目根目录运行 `python3 -I -B examples_local/ex04_real.py`，实际输出如下。

```text
文具补货清单（已检查 4 种商品）
铅笔  库存 8  目标 20  补货 12 件
橡皮  库存 0  目标 6  补货 6 件
合计补货 18 件
```

## 示例 05 · 组合标准库计算补货预算

[`examples_local/ex05_compose.py`](examples_local/ex05_compose.py) 在脚本内的 `QUOTE_CSV` 中写入 12 件铅笔、6 件橡皮及虚构单价，计算每种商品的小计及总预算。数量与示例 04 的结果一致，两个脚本可独立运行。

1. 用 `io.BytesIO` 将 UTF-8 编码的 CSV 报价单作为 `Response.raw`，整个过程在内存中完成。
2. 用 `requests.utils.get_encoding_from_headers()` 从响应头获取编码，赋给 `response.encoding`，再用 `iter_lines(chunk_size=8, decode_unicode=True)` 分块解码并逐行返回文本。即使一个汉字跨越两个数据块，也能正确解码。
3. 将文本行直接交给 `csv.DictReader`，按列名读取数量和单价。用 `decimal.Decimal` 从单价字符串直接构造十进制数，避免计算金额时引入二进制浮点误差。

在项目根目录运行 `python3 -I -B examples_local/ex05_compose.py`，实际输出如下。

```text
铅笔  12 件 × 0.80 元 = 9.60 元
橡皮  6 件 × 1.30 元 = 7.80 元
补货预算合计 17.40 元
```

## 示例 06 · 用响应钩子观察并手动跟随重定向

[`examples_local/ex06_options.py`](examples_local/ex06_options.py) 用内存适配器模拟创建库存报告。提交 `POST /reports` 后，接口返回 303 和相对地址 `Location: /reports/1`。

- `hooks={"response": log_response}` 注册响应回调。回调接收响应和额外的关键字参数，打印请求方法、路径和状态码。它返回 `None`，Requests 会保留原响应。
- `allow_redirects=False` 让程序先拿到 303 响应。此时 `response.next` 是准备好的下一条请求，Requests 已将 POST 改为 GET，并把相对地址解析为完整 URL。
- 调用 `session.send()` 才会执行下一条请求。它沿用原请求的响应钩子，因此输出中能看到两次回调，中间是发送前打印的目标地址。

在项目根目录运行 `python3 -I -B examples_local/ex06_options.py`，实际输出如下。

```text
响应钩子  POST /reports → 303
待发送请求 GET https://example.invalid/reports/1
响应钩子  GET /reports/1 → 200
库存报告共计 4 种商品
```

## 示例 07 · 中文地址与响应正文的编码

[`examples_local/ex07_unicode.py`](examples_local/ex07_unicode.py) 用 `Request.prepare()` 准备中文搜索请求，并在内存中构造两份响应。示例不查询 DNS，也不发送请求。

- 域名 `例子.invalid` 经 IDNA 编码得到 `xn--fsqu00a.invalid`。路径 `/搜索` 和查询词 `蓝色 铅笔` 中的汉字先转为 UTF-8 字节，再用百分号转义。查询词中的空格编码为 `+`。脚本还原域名、路径和查询参数，逐项断言与原文一致。
- 两份响应都表示“蓝色铅笔库存 8 支”。`get_encoding_from_headers()` 读取 `Content-Type` 中的 `charset`，脚本将它赋给 `response.encoding`。两份 `response.content` 的字节数不同，`response.text` 解码出的文字相同。

在项目根目录运行 `python3 -I -B examples_local/ex07_unicode.py`，所有断言通过。实际输出如下。

```text
编码后的地址 https://xn--fsqu00a.invalid/%E6%90%9C%E7%B4%A2?q=%E8%93%9D%E8%89%B2+%E9%93%85%E7%AC%94
还原的搜索词 蓝色 铅笔
utf-8 24 字节 蓝色铅笔库存 8 支
gb18030 17 字节 蓝色铅笔库存 8 支
```
