# Starlette 源码阅读笔记

本文根据当前目录中的 `README.md` 和 `starlette/` 源码整理，目标是说明这个库解决的问题，并列出学习时最重要的公开 API。源码没有把这些对象统一重新导出到 `starlette` 顶层，使用时通常要从对应子模块导入。

## 解决的问题

Starlette 是一个轻量的 ASGI 框架与工具包，用来构建异步 Python Web 服务。它既可以作为完整框架接收 HTTP 和 WebSocket 请求，也可以把路由、请求对象、响应对象、中间件或测试客户端单独嵌入其他 ASGI 应用。

它把底层 ASGI 消息流整理成较容易使用的应用编程接口，覆盖以下常见需求。

- HTTP 路由、路径参数、主机路由、挂载子应用和反向 URL 生成
- WebSocket 连接、文本、字节和 JSON 消息
- 请求体、JSON、表单、上传文件、Cookie、查询参数和请求状态
- 文本、HTML、JSON、重定向、流式和文件响应
- 后台任务、应用生命周期、异常处理和自定义中间件
- CORS、GZip、HTTPS 重定向、受信任主机、会话、认证、静态文件和 WSGI 适配
- 基于 `httpx2` 的同步测试客户端，并兼容 asyncio 与 trio 后端

Starlette 本身不是网络服务器。应用仍然需要由 Uvicorn 等 ASGI 服务器运行。核心依赖是 AnyIO，表单解析、模板、测试客户端、会话、OpenTelemetry 和 OpenAPI 文档分别通过可选依赖提供。

## 整体工作方式

Starlette 应用最终是一个符合 ASGI 约定的异步可调用对象，接收 `scope`、`receive` 和 `send`。`Starlette` 创建 `Router`，并在路由外层自动安装 `ServerErrorMiddleware` 和 `ExceptionMiddleware`，用户添加的中间件位于二者之间。

HTTP 请求先由 `Router` 按路径、方法或主机选择 `Route`、`Mount`、`Host` 等对象，再由端点返回一个 `Response`。WebSocket 请求则由 `WebSocketRoute` 或 WebSocket 端点处理。生命周期消息由 `Router` 的 lifespan 上下文处理。同步端点和同步后台任务会通过 AnyIO 线程池执行，避免阻塞事件循环。

## 公开 API 清单

下面按源码模块归类。列出的名称是面向应用开发者的主要公开类、函数、常量和类型别名，以下划线开头的实现细节没有列入。

### 应用入口

应用入口负责组装路由、中间件、异常处理器和生命周期，并且本身就是 ASGI 应用。

- `starlette.applications.Starlette`
  - 构造参数包括 `debug`、`routes`、`middleware`、`exception_handlers`、`lifespan` 和可选的 `max_body_size`
  - `routes` 属性返回当前路由列表
  - `url_path_for()` 生成命名路由的相对路径
  - `mount()` 和 `host()` 添加挂载应用与主机路由
  - `add_middleware()`、`add_exception_handler()` 和 `add_route()` 动态注册组件
  - 实例可直接作为 ASGI `app(scope, receive, send)` 使用
- `starlette.types` 中的 `Scope`、`Message`、`Receive`、`Send`、`ASGIApp`、`Lifespan` 和 `ExceptionHandler` 为 ASGI 应用常用类型别名
- `starlette.__version__` 提供包版本号

### 路由

路由模块把路径或主机模式匹配转换为 ASGI 调用，并支持反向 URL、方法限制和生命周期。

- `Router` 管理路由列表，处理 HTTP、WebSocket 和 lifespan，支持斜杠重定向、自定义默认应用、中间件和请求体大小限制
- `BaseRoute` 是路由基类，定义 `matches()`、`url_path_for()` 和 `handle()` 接口
- `Route` 处理 HTTP 端点，函数端点默认只允许 `GET`，显式声明 `GET` 时自动允许 `HEAD`
- `WebSocketRoute` 处理 WebSocket 函数或 ASGI 类端点
- `Mount` 在路径前缀下挂载 ASGI 应用或另一组路由
- `Host` 按 `Host` 请求头挂载应用，支持主机参数
- `Match` 枚举包含 `NONE`、`PARTIAL` 和 `FULL`
- `NoMatchFound` 表示命名路由反向查找失败
- `request_response()` 将 `func(request)` 适配成 ASGI 应用
- `websocket_session()` 将 `func(websocket)` 适配成 ASGI 应用
- `compile_path()` 编译路径或主机模板，并返回正则表达式、格式字符串和转换器映射
- `get_name()`、`replace_params()` 是反向 URL 使用的辅助函数

路径参数支持 `str`、`path`、`int`、`float` 和 `uuid` 转换器。`starlette.convertors` 提供 `Convertor`、`StringConvertor`、`PathConvertor`、`IntegerConvertor`、`FloatConvertor`、`UUIDConvertor`、`CONVERTOR_TYPES` 和 `register_url_convertor()`，应用可以注册自定义转换器。

### 请求与连接

请求对象把 HTTP ASGI scope 和消息接收器包装成属性与异步方法，WebSocket 复用其中的连接信息。

- `HTTPConnection` 是 `Request` 和 `WebSocket` 的共同基类，提供 `scope` 映射、`app`、`url`、`base_url`、`headers`、`query_params`、`path_params`、`cookies`、`client`、`session`、`auth`、`user`、`state` 和 `url_for()`
- `Request` 提供 `method`、`receive`、`stream()`、`body()`、`json()`、`form()`、`close()`、`is_disconnected()`、`send_push_promise()` 和 `send_early_hints()`
- `cookie_parser()` 将 Cookie 请求头解析为字典
- `ClientDisconnect` 表示客户端在读取请求体时断开
- `empty_receive()` 和 `empty_send()` 是没有连接通道时使用的占位异步函数

### 响应

响应对象实现可调用的 ASGI 响应，并负责状态码、响应头、内容类型、Cookie 和后台任务。

- `Response` 是基础响应类，支持 `status_code`、`headers`、`media_type`、`background`、`render()`、`set_cookie()`、`delete_cookie()` 和 ASGI 调用
- `HTMLResponse` 返回 `text/html`
- `PlainTextResponse` 返回 `text/plain`
- `JSONResponse` 将对象编码为 JSON
- `RedirectResponse` 设置 `Location` 并支持自定义重定向状态码
- `StreamingResponse` 从同步或异步可迭代对象分块发送内容
- `FileResponse` 异步发送文件，支持 `HEAD`、范围请求、条件请求、文件名和 `http.response.pathsend`
- `MalformedRangeHeader` 和 `RangeNotSatisfiable` 是文件范围请求的异常类型
- `Content`、`SyncContentStream`、`AsyncContentStream` 和 `ContentStream` 是响应内容的类型别名

### WebSocket

WebSocket API 维护客户端和应用端的状态转换，并把常见消息编码操作封装成方法。

- `WebSocketState` 枚举包含 `CONNECTING`、`CONNECTED`、`DISCONNECTED` 和 `RESPONSE`
- `WebSocket` 提供 `receive()`、`send()`、`accept()`、`receive_text()`、`receive_bytes()`、`receive_json()`、`iter_text()`、`iter_bytes()`、`iter_json()`、`send_text()`、`send_bytes()`、`send_json()`、`close()` 和 `send_denial_response()`
- `WebSocketDisconnect` 表示收到断开消息，并带有关闭码和原因
- `WebSocketDisconnected` 表示在连接已经断开或尚未接受时继续操作
- `WebSocketClose` 是直接发送 WebSocket 关闭消息的 ASGI 应用

### 数据结构

`starlette.datastructures` 提供 URL、请求头、多值字典、上传文件和共享状态等基础对象。

- `Address` 表示主机和端口
- `URL` 解析和构造 URL，支持 `scheme`、`netloc`、`path`、`query`、`fragment`、认证信息、`replace()` 以及查询参数增删改
- `URLPath` 表示带有协议或主机信息的路由路径，并可通过 `make_absolute_url()` 生成绝对 URL
- `Secret` 保存字符串并在 `repr()` 中隐藏内容
- `CommaSeparatedStrings` 处理逗号分隔配置值
- `ImmutableMultiDict`、`MultiDict`、`QueryParams` 和 `FormData` 表示单值或多值映射
- `UploadFile` 包装上传文件，提供异步 `write()`、`read()`、`seek()` 和 `close()`
- `Headers` 提供大小写不敏感的不可变请求头视图
- `MutableHeaders` 提供可修改、可追加重复头部的响应头视图
- `State` 以属性或映射形式保存任意应用与请求状态

### 端点基类

端点基类适合把面向对象的处理逻辑写成路由端点。

- `HTTPEndpoint` 根据 HTTP 方法分派到 `get()`、`post()`、`put()`、`patch()`、`delete()`、`options()` 或 `query()`，未实现的方法进入 `method_not_allowed()`
- `WebSocketEndpoint` 通过 `on_connect()`、`on_receive()`、`on_disconnect()` 处理连接生命周期，可设置 `encoding` 为 `text`、`bytes` 或 `json`

### 后台任务与并发

这些 API 用于在响应发送完成后运行任务，或把同步代码安全地放入异步应用。

- `BackgroundTask` 包装一个同步或异步函数，并在响应结束后执行
- `BackgroundTasks` 按顺序保存并执行多个 `BackgroundTask`，可用 `add_task()` 添加任务
- `run_in_threadpool()` 在线程池中运行同步函数
- `iterate_in_threadpool()` 把同步可迭代对象转换为异步迭代器
- `run_until_first_complete()` 仍然存在，但源码标记为弃用

### 异常与认证

异常类用于让路由和中间件表达 HTTP 或 WebSocket 错误，认证 API 则把凭据和用户信息放入连接 scope。

- `HTTPException` 携带 `status_code`、`detail` 和响应头
- `WebSocketException` 携带关闭码和原因
- `StarletteDeprecationWarning` 是可见的弃用警告类型
- `AuthenticationError` 表示认证后端失败
- `AuthenticationBackend` 是实现 `authenticate(conn)` 的基类
- `AuthCredentials` 保存权限 scope
- `BaseUser` 是用户信息基类
- `SimpleUser` 表示已认证的简单用户名用户
- `UnauthenticatedUser` 表示未认证用户
- `has_required_scope()` 检查连接是否拥有全部所需 scope
- `requires()` 是按 scope 保护请求或 WebSocket 端点的装饰器，可返回 403、重定向或关闭 WebSocket

### 中间件

中间件以 ASGI 应用为输入输出，适合在应用、路由或单独挂载点周围组合请求处理能力。

- `starlette.middleware.Middleware` 保存中间件类、位置参数和关键字参数，供 `Starlette` 或 `Router` 构建栈
- `BaseHTTPMiddleware` 提供基于 `dispatch(request, call_next)` 的 HTTP 中间件写法
- `ServerErrorMiddleware` 捕获未处理异常，返回默认 500 响应或调试 traceback，并继续抛出异常供服务器记录
- `ExceptionMiddleware` 将 `HTTPException`、`WebSocketException` 和自定义异常映射到处理器
- `RequestBodyLimitMiddleware` 限制 HTTP 请求体总大小，超限返回 413
- `CORSMiddleware` 处理简单请求和预检请求的跨域头
- `GZipMiddleware` 按 `Accept-Encoding` 压缩足够大的响应，并排除不适合压缩的内容类型
- `HTTPSRedirectMiddleware` 将 HTTP 重定向到 HTTPS，将 WS 重定向到 WSS
- `TrustedHostMiddleware` 校验 Host 请求头并可处理 `www` 重定向
- `SessionMiddleware` 使用签名 Cookie 保存会话，公开 `Session` 字典类型
- `AuthenticationMiddleware` 调用 `AuthenticationBackend`，并设置连接的 `auth` 与 `user`
- `OpenTelemetryMiddleware` 创建 HTTP 服务端 span，需要 `opentelemetry-api`
- `WSGIMiddleware` 将 WSGI 应用适配到 ASGI，`starlette.middleware.wsgi` 在源码中已标记为弃用
- `build_environ()` 将 ASGI scope 和请求体转换为 WSGI environ

### 表单与文件解析

表单解析器由 `Request.form()` 使用，涉及 multipart 的能力需要安装 `python-multipart`。

- `FormParser` 解析 `application/x-www-form-urlencoded`
- `MultiPartParser` 解析 `multipart/form-data`，支持字段数、文件数和单个 part 大小限制
- `MultiPartException` 表示表单数据无效或超过限制
- `MultipartPart` 是 multipart 解析过程中的数据结构
- `FormMessage` 是已标记弃用的旧式枚举

### 静态文件、模板与 Schema

这些模块提供常见的内容服务能力，但模板和 Schema 生成功能依赖额外包。

- `StaticFiles` 从目录或 Python 包的静态目录提供 GET、HEAD 文件服务，支持目录索引、404 文件、符号链接策略和条件请求
- `NotModifiedResponse` 生成 304 响应
- `Jinja2Templates` 使用 Jinja2 环境加载模板，`get_template()` 获取模板，`TemplateResponse()` 返回渲染后的 HTML 响应，并支持 context processor
- `OpenAPIResponse` 将字典序列化为 YAML 响应，需要 `pyyaml`
- `EndpointInfo` 保存路径、HTTP 方法和端点函数
- `BaseSchemaGenerator` 提供端点收集、docstring YAML 解析和 OpenAPI 响应接口
- `SchemaGenerator` 根据基础 Schema 和端点 docstring 生成 OpenAPI `paths`

### 配置

配置 API 读取环境变量或 `.env` 文件，并在读取后阻止对同一环境键的修改，以减少初始化顺序错误。

- `Config` 支持环境变量前缀、文件值、默认值和类型转换，布尔值接受 `true`、`1`、`false`、`0`
- `Environ` 是带读取追踪的环境映射
- `environ` 是默认的进程环境映射实例
- `EnvironError` 表示修改已读取环境变量的错误

### 测试客户端

测试客户端把 ASGI 应用接到同步的 HTTPX 风格接口，并可通过上下文管理器驱动 lifespan。

- `TestClient` 支持 HTTP 请求、Cookie、重定向、请求状态、asyncio 或 trio 后端，以及 `raise_server_exceptions`、`root_path` 和客户端地址配置
- `websocket_connect()` 返回 `WebSocketTestSession`
- `WebSocketTestSession` 提供同步的 `send_text()`、`send_bytes()`、`send_json()`、`receive()`、`receive_text()`、`receive_bytes()`、`receive_json()` 和 `close()`
- `WebSocketDenialResponse` 在 WebSocket 尚未接受却返回 HTTP denial response 时同时表现为响应和断开异常
- `ASGI2App`、`ASGI3App`、`ASGIInstance` 是测试客户端使用的 ASGI 类型别名

### HTTP 与 WebSocket 状态码

`starlette.status` 提供按协议和语义命名的整数常量，避免在应用代码中直接散落数字。

- `HTTP_100_*` 至 `HTTP_511_*` 覆盖信息、成功、重定向、客户端错误和服务器错误状态码
- `WS_1000_*` 至 `WS_1015_*` 覆盖常见 WebSocket 关闭码
- 模块还兼容部分旧状态码名称，并通过属性访问发出弃用警告

## 可选依赖和边界

README 与源码共同表明，最小安装只需要 AnyIO。以下功能需要额外依赖。

| 功能 | 依赖 |
| --- | --- |
| `TestClient` | `httpx2`，源码也能回退到 `httpx` 并给出弃用警告 |
| `Jinja2Templates` | `jinja2` |
| `OpenTelemetryMiddleware` | `opentelemetry-api` |
| `Request.form()` 的表单解析 | `python-multipart` |
| `SessionMiddleware` | `itsdangerous` |
| `SchemaGenerator` 和 docstring Schema 解析 | `pyyaml` |

安装 `starlette[full]` 可以一次启用这些可选能力。Starlette 的设计重点是低复杂度和模块化，应用可以只使用其中需要的 ASGI 组件。

## 示例一 最基本的 Starlette 应用

`examples_local/ex01_basic.py` 展示了最小的路由应用。它定义一个返回 JSON 的异步端点，用 `Route` 注册到 `Starlette`，然后在脚本中直接驱动一次本地 ASGI HTTP 请求并收集响应消息。脚本为当前源码检出目录缺少构建生成的 `starlette._version.py` 提供内存占位模块，不会写入源码目录。

本次运行使用当前目录的 Starlette 源码，并使用工作区中已有的本地 AnyIO 源码满足依赖，没有联网。实际输出如下。

```text
status=200
body={"hello":"world"}
```

## 示例二 路径参数与方法限制

`examples_local/ex02_more.py` 组合使用 `Route` 的命名路由、`{user_id:int}` 路径转换器和 `methods=["GET"]` 参数。端点从 `request.path_params` 和 `request.query_params` 读取输入，并用 `request.url_for()` 生成自身 URL。脚本还发送一个不允许的 `POST` 请求，用来验证 Starlette 返回 405 和 `Allow` 响应头。

运行脚本后的实际输出如下。

```text
GET status=200
GET body={"user_id":42,"q":"learn","self_url":"http://testserver/users/42"}
POST status=405
POST body=Method Not Allowed
POST allow=GET, HEAD
```

## 示例三 边界输入

`examples_local/ex03_edge.py` 演示与请求解析和路由匹配有关的边界情况。重复查询参数通过 `getlist()` 保留为列表，Unicode 查询值和空查询值可以正常解析。空请求体交给 `Request.json()` 后由端点转换成 400，整数路径转换器收到非整数文本时则无法匹配路由并返回 404。

运行脚本后的实际输出如下。

```text
special status=200
special body={"item_id":7,"tags":["a","雪"],"empty":""}
empty-json status=400
empty-json body=JSON body is empty or invalid
invalid-path status=404
invalid-path body=Not Found
```

## 示例四 贴近实际的小型任务 API

`examples_local/ex04_real.py` 组合了一个内存任务 API 的常见部件。应用包含健康检查、创建任务和按整数 ID 查询任务的路由，创建接口读取并校验 JSON，异常处理器统一返回 JSON 错误，CORS 中间件允许指定前端来源，响应完成后用 `BackgroundTask` 写入审计记录。

运行脚本后的实际输出如下。

```text
create status=201
create cors=https://example.test
create body={"id":1,"title":"Write Starlette notes","done":false}
get status=200
get body={"id":1,"title":"Write Starlette notes","done":false}
invalid status=400
invalid body={"detail":"title is required"}
audit=['created:1']
```

## 本地单元测试

`test_local.py` 使用标准库 `unittest`，通过本地 ASGI scope、receive 和 send 回调测试基本应用与核心 API。测试覆盖 JSON 路由、`Request` 属性、路径转换器、反向 URL、405 方法限制、自定义 HTTP 异常处理、Cookie 与响应头、流式响应、异步后台任务以及 WebSocket 文本回显。

由于当前 Python 环境未安装 AnyIO，运行时把工作区已有的本地 AnyIO 源码加入 `PYTHONPATH`。命令为 `PYTHONPATH="$PWD:../oss-anyio/src" python3 -m unittest -v test_local.py`，实际结果共 9 项测试，全部通过。

```text
Ran 9 tests in 0.016s

OK
```

## 边界单元测试

在 `test_local.py` 中补充了边界测试，覆盖 `Response(None)`、`JSONResponse(None)`、204 无内容长度、NaN 和无穷大 JSON 数值、空查询值、大小写不敏感请求头、负整数路径参数、空 JSON 请求体，以及 `max_body_size=0` 的请求体限制。

重新运行完整本地测试集后，共 15 项测试，全部通过。

```text
Ran 15 tests in 0.033s

OK
```

## 错误路径单元测试

在 `test_local.py` 中补充了非法输入和状态错误测试，覆盖 malformed JSON、未知路由名、非法路由定义、不可序列化 JSON、非法 Cookie 属性、缺少 Router 的 `url_for()`、缺少配置键，以及 WebSocket 尚未连接时的错误接收消息。

重新运行完整测试集后，共 23 项测试，全部通过。

```text
Ran 23 tests in 0.033s

OK
```

## 示例五 与标准库组合

`examples_local/ex05_compose.py` 将 Starlette 与标准库 `sqlite3`、`dataclasses`、`json`、`hashlib` 和 `urllib.parse` 组合成一个内存分页 API。SQLite 负责查询，dataclass 负责记录建模，`urlencode()` 生成下一页链接，SHA-256 生成响应 ETag。示例同时展示了缺失记录和非法分页参数的错误响应。

运行脚本后的实际输出如下。

```text
page status=200
page etag="aa73455b4cbb160fbbc4a361ebb72a42a3fd4ee26ea7d226ef06cf054fea1387"
page body={"items":[{"item_id":1,"name":"Ada","url":"http://testserver/items/1"}],"next":"http://testserver/items?limit=1&offset=1"}
detail status=200
detail body={"item_id":2,"name":"Grace","url":"http://testserver/items/2"}
missing status=404
missing body=item not found
bad-limit status=400
bad-limit body=limit must be an integer
```

## 示例六 不常用选项

`examples_local/ex06_options.py` 直接配置 `Router` 的 `redirect_slashes=False` 和 `include_in_schema=False`，并通过 `Middleware` 传入 GZip 与 CORS 的非默认参数。示例还使用响应 Cookie 的 `max_age`、`domain`、`secure`、`httponly`、`samesite` 参数，以及 WebSocket `accept()` 的子协议和额外响应头。

运行脚本后的实际输出如下。

```text
gzip status=200
gzip encoding=gzip
gzip body=Hello, options!
cors origin=https://client.example
cookie=demo=yes; Domain=example.test; HttpOnly; Max-Age=60; Path=/; SameSite=strict; Secure
no-slash-redirect status=404
no-slash-redirect body=Not Found
preflight status=200
preflight max-age=60
preflight credentials=true
preflight body=OK
websocket subprotocol=chat
websocket header=x-mode:demo
websocket close=1000:done
```

## 示例五和示例六的单元测试

`test_local.py` 新增了 3 项组合测试。它们直接调用示例五的分页、详情、ETag 和错误参数逻辑，并验证示例六的 GZip 响应、CORS 预检、关闭斜杠重定向和 WebSocket 子协议选项。

重新运行完整测试集后，共 26 项测试，全部通过。

```text
Ran 26 tests in 0.047s

OK
```
