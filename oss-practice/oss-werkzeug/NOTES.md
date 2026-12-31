# Werkzeug 源码笔记与公开 API 清单

基于本地 [README](README.md) 和 [源码](src/werkzeug/)，版本为 [3.2.0.dev](pyproject.toml)。清单按应用开发时的导入路径组织，类下列出常用成员，已弃用的入口单列在末尾。

## 解决什么问题

WSGI 约定了 Python Web 服务器如何调用应用。服务器传入环境字典 `environ` 和回调 `start_response`，应用要从字典和输入流中解析请求，调用回调发送状态和响应头，再返回逐块产出字节串的可迭代对象。

Werkzeug 把这些工作封装成可组合的对象和函数。应用可以直接读取查询参数、表单和上传文件，按 URL 选择处理函数，再返回带状态、响应头和正文的响应。模板引擎、数据库和应用组织方式由开发者选择。Flask 就用 Werkzeug 处理底层 WSGI 和 HTTP 细节。

[包顶层](src/werkzeug/__init__.py)直接导出四个名字，分别是 `Request`、`Response`、`Client` 和 `run_simple`。路由等功能从对应子模块导入。

## 一次请求如何经过 Werkzeug

1. README 中的 `@Request.application` 把接收 `Request` 的函数包装成 WSGI 应用。它用 `environ` 创建请求对象，并在退出时关闭请求关联的上传文件。
2. 如需路由，应用可将路由表绑定到请求，再用适配器的 `match()` 得到端点和参数。端点是处理目标的标识，应用决定如何调用对应函数。
3. 处理函数返回 `Response`。如果它抛出 `HTTPException`，装饰器会调用异常的 `get_response()` 生成响应。
4. `Response` 本身可作为 WSGI 应用调用。它调用 `start_response(status, headers)`，并返回供服务器迭代的响应体。测试时可用 `Client` 在进程内完成相同的调用。

## 示例 01　最基本的请求与响应

[ex01_basic.py](examples_local/ex01_basic.py) 用 `Client` 在进程内发起两次 GET 请求，无需启动服务器。应用通过 `request.args.get("name", "World")` 读取查询参数。第一次省略参数，使用默认值 `World`，第二次传入 `Werkzeug`。客户端通过 `response.status` 和 `response.text` 读取状态与正文。

在项目根目录运行 `python3 -I -B examples_local/ex01_basic.py`。脚本优先导入本项目的 `src/werkzeug`。本次运行使用了相邻目录 `../oss-markupsafe/src` 中的 MarkupSafe 依赖。

### 实际输出

```text
GET / -> 200 OK
Hello, World!
GET /?name=Werkzeug -> 200 OK
Hello, Werkzeug!
```

## 示例 02　路由匹配与分页链接

[ex02_more.py](examples_local/ex02_more.py) 用 `Map` 注册一条图书路由 `Rule("/books/<int:id>", endpoint="book", methods=["GET"])`。同一条规则负责识别请求和生成下一页链接。

1. `routes.bind_to_request(request)` 创建适配器。访问 `/books/7?page=3` 时，`adapter.match()` 返回 `("book", {"id": 7})`，其中图书编号已转为整数。
2. `request.args.get("page", 1, type=int)` 单独读取查询参数。省略页码时从第 1 页开始。
3. `adapter.build(endpoint, {**values, "page": page + 1})` 把 `id` 填入路径，将多出的 `page` 放入查询串，生成 `/books/7?page=4`。

在项目根目录运行 `python3 -I -B examples_local/ex02_more.py`。四个进程内请求的断言均通过。编号 `abc` 无法匹配整数规则，得到 404。对有效路径发送 POST 得到 405，响应头 `Allow` 中的 HEAD 是 Werkzeug 为 GET 规则自动添加的。

### 实际输出

```text
GET /books/7 -> 200 OK
book=7 page=1 next=/books/7?page=2
GET /books/7?page=3 -> 200 OK
book=7 page=3 next=/books/7?page=4
GET /books/abc -> 404 Not Found
POST /books/7 -> 405 Method Not Allowed
Allow: GET, HEAD
```

## 示例 03　空值、特殊字符与 JSON 解析错误

在项目根目录运行 `python3 -I -B examples_local/ex03_edge.py`。[ex03_edge.py](examples_local/ex03_edge.py) 用本地 `Client` 发起 8 个请求，断言全部通过。

- `request.args.getlist("tag")` 能区分缺失的参数和空字符串。省略 `tag` 得到 `[]`，传入 `tag=` 得到 `['']`。
- 重复的 `tag` 按出现顺序保留。查询串中的 `+` 解码为空格，`%2B` 解码为加号，`%26` 解码为值中的 `&`。字节 `%FF` 无法按 UTF-8 解码，Werkzeug 保留其百分号编码。
- `request.get_json()` 能解析空对象 `{}`，示例应用在解析成功后返回 204。声明为 JSON 的空请求体和不完整的 `{` 都会触发 `BadRequest`（400）。相同的 `{}` 若以 `text/plain` 发送，则触发 `UnsupportedMediaType`（415）。`@Request.application` 将这两类异常转换为 HTTP 响应。

### 实际输出

```text
GET / -> []
GET /?tag= -> ['']
GET /?tag=C%2B%2B&tag=a+b&tag=x%26y -> ['C++', 'a b', 'x&y']
GET /?tag=%FF -> ['%FF']
POST application/json '{}' -> 204 No Content
POST application/json '' -> 400 Bad Request
POST application/json '{' -> 400 Bad Request
POST text/plain '{}' -> 415 Unsupported Media Type
```

## 示例 04　小型图书借还应用

[ex04_real.py](examples_local/ex04_real.py) 模拟图书角的借还登记。每个编号对应一本虚构的实体书。`create_app()` 用集合保存已借出的编号，重新创建应用时清空记录。

1. **查书**时，GET 请求访问 `/books/7`，查看《月球花园》当前是否可借。
2. **借还**时，向同一路径提交 POST 表单。应用读取 `request.form.get("action")`，根据 `borrow` 或 `return` 更新借出记录。
3. **提交成功**后，`redirect(adapter.build(endpoint, values), code=303)` 引导客户端用 GET 重新查看详情。此时刷新页面只会查询状态，避免重复提交。
4. **提交失败**时，重复借书或重复还书返回 409，未知操作返回 400。查询不存在的图书返回 404。

在项目根目录运行 `python3 -I -B examples_local/ex04_real.py`。测试客户端用 `follow_redirects=True` 跟随跳转，通过 `response.history` 检查中间的 303 响应和目标地址。7 个场景的断言均通过。

### 实际输出

```text
GET /books/7 -> 200 OK 《月球花园》可借
POST borrow -> 303 See Other -> GET /books/7 -> 200 OK 《月球花园》已借出
POST borrow -> 409 Conflict 这本书已借出
POST return -> 303 See Other -> GET /books/7 -> 200 OK 《月球花园》可借
POST return -> 409 Conflict 这本书尚未借出
POST unknown -> 400 Bad Request 请选择借书或还书
GET /books/99 -> 404 Not Found
```

## 示例 05　用 csv 和 io 导出图书清单

[ex05_compose.py](examples_local/ex05_compose.py) 用标准库 `csv`、`io` 和 Werkzeug 实现 CSV 下载。运行 `python3 -I -B examples_local/ex05_compose.py`，测试客户端会在进程内请求 `/books.csv`。整个过程在内存中完成，无需启动服务器或写入 CSV 文件。

1. `csv.writer` 把虚构的馆藏数据写入 `io.StringIO`。第二本书的书名含有英文逗号和双引号，写入时整个字段用双引号包裹，字段内部的双引号写成两个连续的双引号。
2. 将文本编码为 UTF-8 字节，放入 `io.BytesIO`。调用 `werkzeug.utils.send_file()` 时指定 `as_attachment=True` 和 `download_name="books.csv"`，让浏览器将响应作为附件下载。
3. `Client` 验证状态码、媒体类型、附件名和字节长度。用 `csv.reader` 重新解析响应正文后，表头和两行数据均与原始内容一致。

### 实际输出

```text
GET /books.csv -> 200 OK
Content-Type: text/csv; charset=utf-8
Content-Disposition: attachment; filename=books.csv
Content-Length: 85

编号,书名,状态
7,月球花园,可借
8,"云朵图鉴, ""春季版""",已借出
```

## 示例 06　图书封面链接的路由选项

[ex06_options.py](examples_local/ex06_options.py) 假设图书馆应用挂载在 `/library`，封面图片由独立的静态文件服务提供。应用只需生成封面链接，因此可以把封面路由设为 `build_only=True`。运行 `python3 -I -B examples_local/ex06_options.py` 即可在本地比较两种配置。示例只生成和匹配 URL，不会访问示例域名。

| 选项 | 在示例中的效果 |
| --- | --- |
| `Map.bind(..., script_name="/library")` | 生成的路径带有挂载前缀 `/library`，匹配时传入应用内路径 `/covers/7`。 |
| `Map(..., sort_parameters=True)` | 对查询参数排序，先传入的 `width` 排到 `format` 后面。 |
| `MapAdapter.build(..., append_unknown=False)` | 仅用 `id` 填充路径，省略规则未使用的 `width` 和 `format`。 |
| `MapAdapter.build(..., force_external=True, url_scheme="https")` | 生成带协议和主机名的 HTTPS 绝对地址。 |
| `Rule(..., build_only=True)` | 仍可用 `build()` 生成链接，`test("/covers/7")` 的结果从 `True` 变为 `False`。 |

### 实际输出

```text
默认顺序 -> /library/covers/7?width=240&format=webp
sort_parameters=True -> /library/covers/7?format=webp&width=240
append_unknown=False -> /library/covers/7
force_external=True, url_scheme=https -> https://example.test/library/covers/7?format=webp&width=240
build_only=False -> test('/covers/7') = True
build_only=True -> test('/covers/7') = False
```

## 示例 07　中文路径、查询参数与 UTF-8 响应

在项目根目录运行 `python3 -I -B examples_local/ex07_unicode.py`。[ex07_unicode.py](examples_local/ex07_unicode.py) 用本地测试客户端验证中文书名和两个同名标签在请求与响应中的表示。

1. `iri_to_uri()` 将路径和查询串中的中文、表情符号按 UTF-8 编码，再对字节进行百分号编码。例如 `🌙` 变成 `%F0%9F%8C%99`。本例用 `uri_to_iri()` 验证能还原原始地址。
2. `Client` 请求编码后的 URI。路由 `/books/<title>` 从解码后的路径中提取书名，`request.args.getlist("标签")` 按顺序取出 `科幻` 和 `🌙`。
3. `len(response.text)` 统计 Unicode 码点，`Content-Length` 统计响应体字节数。本例的 6 个汉字和 3 个中文标点各占 3 字节，空格占 1 字节，月亮符号占 4 字节，共 32 字节。

### 实际输出

```text
IRI -> /books/月球花园?标签=科幻&标签=🌙
URI -> /books/%E6%9C%88%E7%90%83%E8%8A%B1%E5%9B%AD?%E6%A0%87%E7%AD%BE=%E7%A7%91%E5%B9%BB&%E6%A0%87%E7%AD%BE=%F0%9F%8C%99
请求路径 -> /books/月球花园
标签 -> ['科幻', '🌙']
200 OK -> 《月球花园》 科幻、🌙
正文长度 -> 11 个字符，32 字节
```

## 核心 API

### [werkzeug.wrappers.Request](src/werkzeug/wrappers/request.py)

| 用途 | 入口与行为 |
| --- | --- |
| 创建请求 | `Request(environ)` 包装 WSGI 环境，`Request.from_values()` 从路径、方法等构造请求，`Request.application` 用作装饰器。 |
| 定位资源 | `method`、`scheme`、`host`、`root_path`、`path`、`query_string`、`url`、`base_url`、`remote_addr`。 |
| 参数与上传 | `args` 读查询参数，`form` 读表单字段，`files` 读上传的 `FileStorage` 对象。`values` 在 GET 请求中只含 `args`，其他方法下按 `args`、`form` 的顺序查找。 |
| 请求头 | `headers`、`cookies`、`content_type`、`mimetype`、`content_length`、`user_agent`、`authorization`、`accept_mimetypes`、`accept_languages`、`cache_control`、`if_none_match`、`range`。 |
| 请求体 | `stream` 可分块读取，`get_data()` 默认读取并缓存原始内容，`is_json`、`get_json()`、`json` 用于判断和解析 JSON。表单解析会消费输入流，需要原始内容时先调用 `get_data()`。 |
| 资源管理 | `max_content_length` 限制请求体总大小，`max_form_memory_size` 和 `max_form_parts` 限制 multipart 解析。`wrap_file()` 包装待发送的文件，`close()` 关闭上传文件。 |

### [werkzeug.routing](src/werkzeug/routing/__init__.py)

同一条规则既可以识别请求，也可以生成链接。下面用 `Request.from_values()` 构造一个示例请求。

```python
from werkzeug import Request
from werkzeug.routing import Map, Rule

routes = Map([Rule("/books/<int:id>", endpoint="book", methods=["GET"])])
request = Request.from_values("/books/7")
adapter = routes.bind_to_request(request)
```

| 方向 | 调用 | 结果 |
| --- | --- | --- |
| URL 匹配 | `adapter.match()` | `("book", {"id": 7})`，其中 `7` 已转换为整数 |
| URL 生成 | `adapter.build("book", {"id": 7})` | `"/books/7"` |

- **管理规则**时，用 `Map.add()` 注册 `Rule`，用 `iter_rules()` 遍历。`bind(server_name)` 或 `bind_to_request(request)` 返回 `MapAdapter`，可通过 `test()`、`allowed_methods()` 和 `dispatch()` 检查或分派请求。
- **内置转换器**包括 `string`（默认）、`path`、`any`、`int`、`float`、`uuid`，分别对应 `UnicodeConverter`、`PathConverter`、`AnyConverter`、`IntegerConverter`、`FloatConverter`、`UUIDConverter`。自定义转换器可继承 `BaseConverter`，实现 `to_python()` 和 `to_url()`，用 `ValidationError` 表示校验失败。
- **复用规则**时，可用 `RuleFactory`、`Submount`、`Subdomain`、`EndpointPrefix` 和 `RuleTemplate` 批量生成规则或添加前缀。
- **匹配异常**包括 `werkzeug.exceptions` 中的 `NotFound`（404）和 `MethodNotAllowed`（405），以及 `werkzeug.routing` 中的 `WebsocketMismatch` 和 `RequestRedirect`（如补齐尾斜杠时返回 308）。生成 URL 失败时可能抛出 `BuildError`，注册重复规则时可能抛出 `werkzeug.routing.exceptions.DuplicateRuleError`。

### [werkzeug.wrappers.Response](src/werkzeug/wrappers/response.py)

| 用途 | 入口与行为 |
| --- | --- |
| 构造响应 | `Response(response, status=..., headers=..., mimetype=...)` 接受文本、字节串或可迭代对象。默认状态码为 200，媒体类型为 `text/plain`。 |
| 状态与响应头 | `status`、`status_code`、`headers`、`content_type`、`content_length`、`location`、`set_cookie()`、`delete_cookie()`。修改 `cache_control` 等结构化属性会同步更新响应头。 |
| 正文与流式输出 | `set_data()`、`get_data()`、`data`、`text`、`get_json()`。传入生成器可流式输出，`is_streamed` 判断是否为流式响应，`iter_encoded()` 逐块产出字节串。读取完整正文会消耗并缓冲流。 |
| 缓存与范围 | `etag`、`add_etag()`、`last_modified`。先用 `apply_conditions(request)` 检查前置条件，再用 `apply_range(request)` 处理字节范围请求。 |
| WSGI 与清理 | `from_app()`、`force_type()` 可将其他 WSGI 应用转为响应。`get_wsgi_response(environ)` 返回正文迭代对象、状态和响应头。`call_on_close()` 注册清理函数，`close()` 执行清理。 |

两种包装器分别继承 [werkzeug.sansio.request.Request](src/werkzeug/sansio/request.py) 和 [werkzeug.sansio.response.Response](src/werkzeug/sansio/response.py)。这些基类处理无需读写流的 HTTP 信息，WSGI 包装器负责请求体和响应体的输入输出。以文件上传为例，[formparser](src/werkzeug/formparser.py) 中的 `MultiPartParser` 读取数据块，交给 [sansio.multipart](src/werkzeug/sansio/multipart.py) 中的 `MultipartDecoder` 识别字段和文件，最终由 `request.form` 和 `request.files` 提供给应用。

## 数据结构与 HTTP 工具

### [werkzeug.datastructures](src/werkzeug/datastructures/__init__.py)

| 分组 | 公开接口 |
| --- | --- |
| 一键多值 | `MultiMapping`、`MutableMultiMapping`、`MultiDict`、`CombinedMultiDict`、`iter_multi_items()`。例如查询串 `tag=a&tag=b` 对应的 `args.get("tag")` 返回 `"a"`，`args.getlist("tag")` 返回 `["a", "b"]`。 |
| 头字段与更新通知 | `Headers` 保留顺序和重复字段，`EnvironHeaders` 只读访问 WSGI 请求头。另有 `HeaderSet`、`ImmutableHeadersMixin`、`CallbackDict`。 |
| 内容协商与认证 | `Accept`、`MIMEAccept`、`LanguageAccept` 支持 `best_match()`。`Authorization` 和 `WWWAuthenticate` 分别表示请求和响应的认证头。 |
| 缓存、范围与策略 | `RequestCacheControl`、`ResponseCacheControl`、`ETag`、`ETagSet`、`IfRange`、`Range`、`ContentRange`、`ContentSecurityPolicy`。结构化头字段可用 `from_header()` 解析、`to_header()` 序列化。 |
| 文件 | `FileStorage` 提供 `filename`、`stream`、`save()`、`close()`。`FileMultiDict.add_file()` 可为测试请求添加文件。 |

### 其他模块

| 导入路径 | 公开接口与用途 |
| --- | --- |
| [werkzeug.http](src/werkzeug/http.py) | `parse_list_header()`、`parse_dict_header()`、`parse_options_header()`、`dump_header()`、`dump_options_header()`、`quote_header_value()`、`unquote_header_value()` 解析或生成头字段。`is_hop_by_hop_header()` 判断逐跳字段。 |
| `werkzeug.http` | `parse_date()`、`http_date()` 转换 HTTP 日期，`parse_cookie()`、`dump_cookie()` 处理 Cookie。跨源策略和请求来源枚举包括 `COEP`、`COOP`、`CORP`、`SecFetchSite`、`SecFetchMode`、`SecFetchDest`。 |
| [werkzeug.urls](src/werkzeug/urls.py) | `iri_to_uri()`、`uri_to_iri()` 在国际化地址与 URI 之间转换。 |
| [werkzeug.utils](src/werkzeug/utils.py) | `redirect()` 创建重定向响应（默认 303）。`send_file()` 发送可信路径指向的文件或二进制文件对象，`send_from_directory()` 在指定目录下查找文件，`secure_filename()` 规范化文件名。另有 `cached_property`、`import_string()`、`ImportStringError`、`find_modules()`。 |
| [werkzeug.security](src/werkzeug/security.py) | `safe_join()` 将相对路径拼接到可信目录，遇到不安全的路径返回 `None`。`generate_password_hash()`、`check_password_hash()` 用于生成和验证密码哈希。 |
| [werkzeug.local](src/werkzeug/local.py) | `Local`、`LocalStack` 和 `LocalProxy` 隔离并访问当前上下文的数据，`LocalManager`、`release_local()` 负责清理。 |
| [werkzeug.wsgi](src/werkzeug/wsgi.py) | `ClosingIterator` 为 WSGI 响应迭代对象添加关闭回调。 |

### [werkzeug.exceptions](src/werkzeug/exceptions.py)

`HTTPException` 是可转换为响应的异常基类。`abort(404)` 按 `default_exceptions` 中的映射抛出 `NotFound`，`Aborter` 允许定制映射。

| HTTP 状态 | 异常类 |
| --- | --- |
| 400 及其特例 | `BadRequest`、`BadRequestKeyError`、`ClientDisconnected`、`SecurityError`、`BadHost` |
| 401–410 | 401 `Unauthorized`、403 `Forbidden`、404 `NotFound`、405 `MethodNotAllowed`、406 `NotAcceptable`、408 `RequestTimeout`、409 `Conflict`、410 `Gone` |
| 411–418 | 411 `LengthRequired`、412 `PreconditionFailed`、413 `RequestEntityTooLarge`、414 `RequestURITooLarge`、415 `UnsupportedMediaType`、416 `RequestedRangeNotSatisfiable`、417 `ExpectationFailed`、418 `ImATeapot` |
| 421–451 | 421 `MisdirectedRequest`、422 `UnprocessableEntity`、423 `Locked`、424 `FailedDependency`、428 `PreconditionRequired`、429 `TooManyRequests`、431 `RequestHeaderFieldsTooLarge`、451 `UnavailableForLegalReasons` |
| 500–505 | 500 `InternalServerError`、501 `NotImplemented`、502 `BadGateway`、503 `ServiceUnavailable`、504 `GatewayTimeout`、505 `HTTPVersionNotSupported` |

## 中间件、开发与测试

[WSGI 中间件](src/werkzeug/middleware/)包装另一个应用，在调用前后处理请求或响应。各中间件从对应子模块导入。

| 导入路径 | 接口与用途 |
| --- | --- |
| `werkzeug.middleware.dispatcher` | `DispatcherMiddleware` 按路径前缀挂载多个 WSGI 应用。 |
| `werkzeug.middleware.proxy_fix` | `ProxyFix` 按配置的可信代理层数使用 `X-Forwarded-*` 头修正请求环境。 |
| `werkzeug.middleware.http_proxy` | `ProxyMiddleware` 在开发时按路径前缀转发 HTTP 请求。 |
| `werkzeug.middleware.shared_data` | `SharedDataMiddleware` 在开发时提供静态文件。 |
| `werkzeug.middleware.lint` | `LintMiddleware` 检查 WSGI 和 HTTP 使用是否符合规范。 |
| `werkzeug.middleware.profiler` | `ProfilerMiddleware` 统计每个请求的函数调用和耗时。 |
| [werkzeug.serving](src/werkzeug/serving.py) | `run_simple()` 启动开发服务器，`make_server()` 返回服务器对象，`is_running_from_reloader()` 检查重载状态，`make_ssl_devcert()` 用于本地 HTTPS 开发。 |
| [werkzeug.debug](src/werkzeug/debug/__init__.py) | `DebuggedApplication` 在浏览器显示异常堆栈，可启用交互式调试。开发服务器和交互式调试器仅用于本地开发。 |
| [werkzeug.test](src/werkzeug/test.py) | `Client(app)` 无需启动服务器。`open()`、`get()`、`post()` 等返回 `TestResponse`，可检查 `status_code`、`text`、`json`、`request` 和重定向 `history`。开启 `follow_redirects` 后遇到重定向循环会抛出 `ClientRedirectError`。 |
| `werkzeug.test` | 用 `EnvironBuilder`、`create_environ()` 构造环境，`run_wsgi_app()` 直接调用应用。测试客户端提供 `get_cookie()`、`set_cookie()` 和 `delete_cookie()`。 |

## 内部实现

沿着[示例 02](examples_local/ex02_more.py) 的 `GET /books/7?page=3` 看一次请求。`7` 和 `3` 都来自 URL，但走了不同的解析路径。路由转换器把路径中的 `7` 转成整数，应用调用 `request.args.get("page", 1, type=int)` 时才把查询参数 `"3"` 转成整数。

### 从 WSGI 环境到请求对象

[`Request.application`](src/werkzeug/wrappers/request.py#L200) 用 `with cls(environ) as request` 管理请求。包装器从 `PATH_INFO`、`QUERY_STRING` 等环境项中取值，交给 [Sans-IO 请求基类](src/werkzeug/sansio/request.py#L35) 处理路径、查询串和请求头。读取正文的逻辑留在 WSGI 包装器中。

第一次访问 [`request.args`](src/werkzeug/sansio/request.py#L159) 时，`parse_qsl(..., keep_blank_values=True)` 把查询串拆成键值对，保留重复键和空字符串。[`cached_property`](src/werkzeug/utils.py#L37) 把计算结果存入当前请求的 `__dict__`。再次访问会直接取出同一对象。

| 数据结构 | 内部表示 | 对读写行为的影响 |
| --- | --- | --- |
| [`MultiDict`](src/werkzeug/datastructures/multi.py#L190) | 字典的每个键对应一个值列表。 | `tag=a&tag=b` 在内部对应 `{"tag": ["a", "b"]}`。下标取首值，`getlist()` 返回列表副本。`add()` 追加值，直接赋值会替换整组值。 |
| [`CombinedMultiDict`](src/werkzeug/datastructures/multi.py#L669) | 保存多个映射的引用，按顺序查询。 | 非 GET 请求的 `values` 先查 `args` 再查 `form`。下标命中就返回，`getlist()` 拼接各来源的同名值。 |
| [`Headers`](src/werkzeug/datastructures/headers.py#L19) | 有序的 `(名称, 值)` 列表。 | 保留重复字段和原始顺序。按名称读取时忽略大小写，单值查找遇到首个匹配就停止，`getlist()` 扫描整个列表。 |
| [`EnvironHeaders`](src/werkzeug/datastructures/headers.py#L624) | WSGI 环境字典的只读视图。 | 读取 `User-Agent` 时查询 `HTTP_USER_AGENT`，而 `Content-Type` 和 `Content-Length` 直接对应 `CONTENT_TYPE` 和 `CONTENT_LENGTH`。 |

响应头还可以通过属性更新。例如读取 `response.cache_control` 时，[`structure_property`](src/werkzeug/_header_property.py#L172) 调用 `from_header()` 解析当前头字段，并给返回对象注册回调。执行 `response.cache_control.max_age = 60` 后，回调用 `to_header()` 把结果写回 `Cache-Control`。如果所有指令都已删除，回调也会移除这个头字段。

### 请求体的读取顺序与分块解析

[`Request.stream`](src/werkzeug/wrappers/request.py#L504) 根据已知长度、服务器能否标记输入结束以及 `max_content_length` 选择读取方式。已知长度超过上限时抛出 `RequestEntityTooLarge`（413）。需要限制读取量时，[`_LimitedStream`](src/werkzeug/wsgi.py#L434) 用 `limit - _pos` 计算还能读取的字节数。没有已知长度且服务器未提供 `wsgi.input_terminated` 时，包装器返回空流。

输入流通常只能顺序读取一次。先调用 [`get_data()`](src/werkzeug/wrappers/request.py#L628) 会默认把原始字节存入 `_cached_data`，之后表单解析可从 `BytesIO` 重读这份缓存。先访问 `form` 或 `files` 时，[`_load_form_data()`](src/werkzeug/wrappers/request.py#L393) 一次解析并缓存两者。若表单已读完输入流且没有原始字节缓存，再调用 `get_data()` 就会读到 `b""`。

两种常见表单采用不同的算法。

- [URL 编码表单](src/werkzeug/formparser.py#L310) 一次读完输入流，再用 `parse_qsl` 拆分字段。[示例 04](examples_local/ex04_real.py) 中的 `action=borrow` 由此进入 `request.form`。
- [`MultiPartParser`](src/werkzeug/formparser.py#L413) 分块读取 multipart 表单，把字节交给 [`MultipartDecoder`](src/werkzeug/sansio/multipart.py#L77)。解码器用 `bytearray` 暂存数据，依次识别起始边界、各部分的头和正文。遇到跨块的边界标记时，它保留可能属于边界的末尾字节，等下一块到达后再判断。

解码器产生 `Field` 或 `File` 事件后，再用 `Data` 事件交付内容。解析器将文本块合并、解码，将文件块写入默认的 `SpooledTemporaryFile`，超过阈值后转存磁盘。文件接收完成时先回到流开头，再包装成 `FileStorage`。请求上下文退出时关闭上传文件。

[`get_json()`](src/werkzeug/wrappers/request.py#L847) 还维护一个双元素元组 `_cached_json`，分别缓存普通模式和 `silent=True` 的结果。初值 `Ellipsis` 表示尚未解析，因为合法 JSON `null` 的结果就是 `None`。无效 JSON 在静默模式下只缓存该模式的 `None`，因此随后按普通模式读取仍会抛出 `BadRequest`。

### 路由注册与匹配

[`Map.add()`](src/werkzeug/routing/map.py#L191) 将规则绑定到路由表。[`Rule.compile()`](src/werkzeug/routing/rules.py#L698) 解析域名和路径，把匹配用的片段存入 `_parts`，把变量名与转换器的对应关系存入 `_converters`，并在 `_trace` 中记录生成 URL 所需的静态文本和变量顺序。

每条规则都会加入按端点分组的 `_rules_by_endpoint`，只有允许匹配的规则才加入 `_matcher`。这解释了[示例 06](examples_local/ex06_options.py) 中的 `build_only=True` 为何能生成链接，却无法匹配同一路径。注册后 `_remap` 被标为真，下次匹配或生成链接前，[`Map.update()`](src/werkzeug/routing/map.py#L441) 在锁内整理规则顺序并清除标记。

[`StateMachineMatcher`](src/werkzeug/routing/matcher.py#L34) 让公共前缀共享状态。每个 `State` 有三个容器，`static` 字典按固定文本索引下一状态，`dynamic` 列表保存按权重排序的动态分支，`rules` 列表保存能在此结束的规则。

1. 匹配器依次处理域名部分和按斜杠切分的路径。每步优先查静态分支，递归查找未成功时再依次尝试动态分支的正则表达式。普通变量匹配一段，`<path:...>` 可以跨越斜杠。
2. 到达末端后检查 HTTP 方法和 WebSocket 标志。选中规则后才调用转换器的 `to_python()`，将捕获的文本变成 Python 值。因此示例 02 的结果为 `("book", {"id": 7})`，查询串不参与路径匹配。
3. 路径匹配但方法不符时，匹配器会累计允许的方法。若最终没有选中规则，[`MapAdapter.match()`](src/werkzeug/routing/map.py#L573) 据此区分 405 和 404。需要补齐尾斜杠等情况则通过 `RequestRedirect` 返回 308。

### 从端点反向生成 URL

[`MapAdapter.build()`](src/werkzeug/routing/map.py#L914) 先从普通字典中去掉值为 `None` 的参数，按端点找到候选规则，再依据方法、必填参数和默认值筛选。没有可用规则时抛出 `BuildError`。

绑定规则时，[`_compile_builder()`](src/werkzeug/routing/rules.py#L739) 根据 `_trace` 构造 Python 抽象语法树（AST），合并相邻常量，编译出两个可重复调用的函数。它们都用转换器的 `to_url()` 填充变量，区别在于是否把多余参数编码成查询串。这样，重复生成链接时可以复用已编译的规则。

以 `build("book", {"id": 7, "page": 4})` 为例，`id` 填入路径，`page` 默认追加为 `?page=4`。启用 `sort_parameters` 时，查询参数在编码前排序。适配器最后加上挂载前缀，并按主机和 `force_external` 决定是否补全协议与主机名。

### 条件请求、字节范围与响应输出

[`send_file()`](src/werkzeug/utils.py#L309) 默认先调用 `apply_conditions()`，再调用 `apply_range()`。这个顺序决定了一个同时带缓存条件和字节范围的请求会收到什么。

1. [`ETagSet`](src/werkzeug/datastructures/etag.py#L106) 用两个 `frozenset` 分别保存强、弱标签。[`apply_conditions()`](src/werkzeug/wrappers/response.py#L883) 对 `If-Match` 做强比较，失败时抛出 `PreconditionFailed`（412）。对 `If-None-Match` 做弱比较，命中时 GET 和 HEAD 返回 304，其他方法触发 412。各组缺少标签条件时才检查对应的日期条件。
2. [`apply_range()`](src/werkzeug/wrappers/response.py#L949) 只在响应仍为 200、请求为 GET、内容长度已知且非零等条件满足时处理字节范围。[`Range`](src/werkzeug/datastructures/range.py#L92) 把 HTTP 的闭区间转换成 Python 的左闭右开区间，并将终点限制在内容长度内。例如对 `b"abcd"` 请求 `bytes=3-99`，实际区间是 `[3, 4)`，返回 206 和 `b"d"`。请求 `bytes=4-` 则触发 416。
3. [`Response.__call__()`](src/werkzeug/wrappers/response.py#L801) 取得正文迭代对象、状态与响应头，调用 `start_response`，再返回迭代对象。[`apply_status()`](src/werkzeug/wrappers/response.py#L739) 会清空 204、304 等状态的正文并移除 `Content-Length`。普通 200 响应遇到 HEAD 时只将输出迭代对象换成空序列，可以保留原始长度。

常规响应通过 `iter_encoded()` 逐块编码文本，并用 [`ClosingIterator`](src/werkzeug/wsgi.py#L234) 在关闭时调用 `Response.close()`。读取完整的 `response.text` 会把普通生成器的内容收集到内存中。[示例 05](examples_local/ex05_compose.py) 则先在内存中生成完整 CSV，再由 `send_file()` 将文件包装器以 `direct_passthrough=True` 交给 WSGI 服务器或测试客户端迭代。

### 测试客户端怎样模拟服务器

[`Client.open()`](src/werkzeug/test.py#L1035) 借助 `EnvironBuilder` 构造请求。[`run_wsgi_app()`](src/werkzeug/test.py#L1196) 复制环境字典，定义接收状态和响应头的 `start_response`，直接调用 WSGI 应用。默认的非缓冲模式会先迭代到取得响应头，再用 `itertools.chain` 将已读出的块接回剩余迭代器，保留流式读取能力。

示例 04 设定了 `follow_redirects=True`。客户端收到 POST 的 303 响应后，清除请求体并改用 GET 访问目标地址。它用列表按顺序保存中间响应，最终将历史记录转成元组放入 `response.history`。另一个集合记录已见的 `(Location, 状态码)` 组合，重复时抛出 `ClientRedirectError`。

## 阅读旧示例时的版本差异

当前源码已将下列入口标记为弃用，详见 [3.2 变更记录](CHANGES.rst)。

| 旧入口 | 当前推荐用法 |
| --- | --- |
| `Map.bind_to_environ()` | `Map.bind_to_request(request)` |
| `werkzeug.formparser.parse_form_data()`、`FormDataParser` | `request.form`、`request.files` |
| `werkzeug.wsgi.get_input_stream()`、`get_current_url()`、`wrap_file()` | `request.stream`、`request.url`、`request.wrap_file()` |
| `werkzeug.http.parse_accept_header()`、`parse_etags()` | `Accept.from_header()`、`ETagSet.from_header()` |
| `Response.make_conditional()` | 依次调用 `apply_conditions(request)` 和 `apply_range(request)`。 |
| `Response.stream` | 该属性提供 `werkzeug.wrappers.ResponseStream`。流式输出可直接将生成器传给 `Response`。 |
