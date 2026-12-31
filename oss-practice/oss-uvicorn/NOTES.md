# Uvicorn 源码阅读笔记

## 项目解决的问题

Uvicorn 是 Python 的 ASGI Web 服务器。README 说明它填补了异步框架与底层网络服务器之间的低层接口缺口。ASGI 把应用和服务器解耦，让不同的异步 Web 框架可以共用同一套服务器工具。

源码把一个 ASGI 3 应用调用约定

```python
async def app(scope, receive, send): ...
```

接到 asyncio 事件循环和网络连接上，并负责以下工作

- 解析 HTTP/1.1 和 HTTP/2 请求，处理请求体、响应体、Keep-Alive、流水线、背压和连接断开。
- 处理 WebSocket 握手、收发消息、关闭握手、心跳和消息大小限制。
- 发送 ASGI lifespan startup 和 shutdown 事件，让应用管理自己的启动与清理资源。
- 提供 TCP、Unix domain socket、已有文件描述符和 TLS 监听方式。
- 统一访问日志、错误日志、彩色输出、默认 `Date` 与 `Server` 响应头。
- 支持代理头、`root_path`、并发限制、请求数限制、优雅关闭和长连接最大存活时间。
- 在开发环境中监视文件并重载，在生产环境中启动多个工作进程并进行健康检查。
- 通过可选依赖选择事件循环、HTTP 解析器和 WebSocket 实现。

README 列出的协议能力是 HTTP/1.1、HTTP/2 和 WebSockets。当前源码中 HTTP/2 路径由 `zttp` 提供，`Config(http2=True)` 要求同时选择 `http="zttp"`。没有可选协议库时，HTTP 自动选择会回退到 `h11`，WebSocket 自动选择会回退到 `wsproto`，两者都缺少时则不启用 WebSocket。

源码仍保留 WSGI 适配层，`interface="wsgi"` 会把 WSGI 应用包装成 ASGI 应用。原生 WSGI 实现和 `uvicorn.workers` 中的 Gunicorn worker 都发出弃用警告，源码建议分别迁移到 `a2wsgi` 和 `uvicorn-worker`。

## 一次请求的主要路径

1. `uvicorn.run()` 创建 `Config`。
2. `Config.load()` 解析应用导入字符串，选择事件循环、HTTP、WebSocket 和 lifespan 实现，创建 TLS 上下文，并按配置包裹应用。
3. `Server(config).run()` 通过 `Config.get_loop_factory()` 启动事件循环。
4. `Server.startup()` 启动 lifespan，建立监听器并创建协议对象。
5. HTTP 或 WebSocket 协议把网络数据转换成 ASGI `scope`、`receive` 事件和 `send` 回调，然后调度应用任务。
6. 信号、请求上限、重载或工作进程管理器触发退出时，`Server.shutdown()` 停止接收连接，等待连接和后台任务，再发送 lifespan shutdown。

应用可以用导入字符串传给命令行和重载模式，例如 `example:app`。启用 `reload` 或多个 `workers` 时，源码要求 `app` 是导入字符串。应用工厂模式通过 `factory=True` 把导入的对象调用一次得到 ASGI 应用。

## 顶层公开 API

`uvicorn/__init__.py` 的 `__all__` 只有下面四项。模块还重新导出 `__version__`。

| 名称 | 作用 |
| --- | --- |
| `uvicorn.run` | 阻塞式的程序化启动函数。它创建配置和服务器，按需进入重载或多进程管理器，服务器结束后返回。 |
| `uvicorn.Config` | 保存监听地址、协议、日志、TLS、重载、并发、超时和应用加载设置的配置对象。 |
| `uvicorn.Server` | 使用 `Config` 实际运行 ASGI 服务器的对象。 |
| `uvicorn.main` | Click 命令对象，也是 `python -m uvicorn` 使用的入口。 |
| `uvicorn.__version__` | 包版本字符串。 |

### `uvicorn.run`

函数接受 `app` 和一组关键字选项，默认监听 `127.0.0.1:8000`。完整选项按功能分组如下，名称与源码保持一致。

- 监听与应用 `host`、`port`、`uds`、`fd`、`app_dir`、`factory`
- 事件循环和协议 `loop`、`http`、`http2`、`ws`、`lifespan`、`interface`
- WebSocket `ws_max_size`、`ws_max_queue`、`ws_ping_interval`、`ws_ping_timeout`、`ws_per_message_deflate`
- 开发与进程 `reload`、`reload_dirs`、`reload_includes`、`reload_excludes`、`reload_delay`、`workers`
- 环境和日志 `env_file`、`log_config`、`log_level`、`access_log`、`use_colors`
- 代理与响应头 `proxy_headers`、`server_header`、`date_header`、`forwarded_allow_ips`、`root_path`、`headers`
- 资源和关闭 `limit_concurrency`、`backlog`、`limit_max_requests`、`limit_max_requests_jitter`、`limit_connection_max_age`、`timeout_keep_alive`、`timeout_graceful_shutdown`、`timeout_lame_duck`、`timeout_worker_healthcheck`
- TLS `ssl_keyfile`、`ssl_certfile`、`ssl_keyfile_password`、`ssl_version`、`ssl_cert_reqs`、`ssl_ca_certs`、`ssl_ciphers`、`ssl_context_factory`
- 其他 `h11_max_incomplete_event_size`、`reset_contextvars`

`run()` 会同步等待服务器运行。`app_dir` 会插入 `sys.path` 的首位。应用加载或启动失败时，源码使用状态码 `3` 结束进程。

### `uvicorn.Config`

构造函数的核心签名是 `Config(app, host="127.0.0.1", port=8000, ...)`。它覆盖 `run()` 的大多数选项，并额外接受 `callback_notify`。主要属性和方法如下。

| 成员 | 作用 |
| --- | --- |
| `asgi_version` | 返回 `"3.0"`。 |
| `is_ssl` | 根据证书文件或 `ssl_context_factory` 判断是否启用 TLS。 |
| `use_subprocess` | 在重载或多工作进程时返回真值。 |
| `should_reload` | 仅当应用是导入字符串且 `reload=True` 时返回真值。 |
| `configure_logging()` | 注册 TRACE 级别并应用字典、JSON、YAML 或 INI 日志配置。 |
| `load_app()` | 用 `module:attribute` 形式导入应用，失败时记录日志并退出。 |
| `load()` | 解析并保存协议类、TLS 上下文、lifespan 类和加载后的应用。它还处理应用工厂、WSGI、TRACE 消息日志和代理头包装。 |
| `get_loop_factory()` | 返回所选事件循环工厂。`auto` 会优先尝试 `zuvloop`，再尝试 `uvloop`，最后使用 asyncio。 |
| `bind_socket()` | 绑定 TCP、Unix domain socket 或已有文件描述符，并返回可继承的 socket。 |
| `setup_event_loop()` | 保留的旧方法，调用时会抛出 `AttributeError`，源码要求使用 `get_loop_factory()`。 |

### `uvicorn.Server`

构造形式是 `Server(config)`。常用成员如下。

| 成员 | 作用 |
| --- | --- |
| `run(sockets=None)` | 使用配置的事件循环工厂运行异步服务器。 |
| `serve(sockets=None)` | 异步入口，并包裹信号捕获。 |
| `startup(sockets=None)` | 启动 lifespan，创建监听器并标记服务器已启动。 |
| `main_loop()` | 周期性检查退出标志、请求数上限和通知回调。 |
| `on_tick(counter)` | 执行一次周期检查并返回是否应该退出。 |
| `shutdown(sockets=None)` | 进入可选的 lame-duck 阶段，停止监听，等待连接和任务，再关闭 lifespan。 |
| `capture_signals()` | 临时安装并恢复 `SIGINT`、`SIGTERM`，Windows 还包括 `SIGBREAK`。 |
| `handle_exit(sig, frame)` | 设置优雅退出或二次 `SIGINT` 的强制退出标志。 |
| `started`、`should_exit`、`force_exit` | 服务器状态标志。 |

`ServerState` 位于 `uvicorn.server`，由协议实例共享，保存 `total_requests`、连接集合、任务集合、默认响应头和 lame-duck 状态。`uvicorn.main.ServerState` 仍可访问，但会发出弃用警告。

## 命令行公开入口

安装后的 `uvicorn` 命令由 `uvicorn.main:main` 提供，`python -m uvicorn` 也调用同一个命令。命令的必需位置参数是 `APP`，格式为 `module:attribute`。Click 配置了 `UVICORN_` 环境变量前缀。

命令行选项与 `run()` 基本对应，另外提供 `--version`、`--app-dir`、重复使用的 `--reload-dir`、`--reload-include`、`--reload-exclude`，以及 `--header Name:Value`。源码中 `main()` 只是把解析结果传给 `run()`。

## 模块级可访问 API

下面这些名称可以从对应模块直接访问。它们没有集中导出到 `uvicorn.__all__`，适合需要替换协议或集成服务器时参考源码。

### 应用加载、日志和中间件

- `uvicorn.importer.import_from_string()` 和 `ImportFromStringError` 负责解析 `module:attribute`，属性支持点号链。
- `uvicorn.logging.ColourizedFormatter`、`DefaultFormatter`、`AccessFormatter` 和 `TRACE_LOG_LEVEL` 提供 Uvicorn 默认日志格式。
- `uvicorn.middleware.proxy_headers.ProxyHeadersMiddleware` 根据受信任代理列表处理 `X-Forwarded-Proto` 和 `X-Forwarded-For`。
- `uvicorn.middleware.message_logger.MessageLoggerMiddleware` 在 TRACE 级别记录 ASGI scope、收发事件和异常，`message_with_placeholders()` 会隐藏消息正文内容。
- `uvicorn.middleware.wsgi.WSGIMiddleware`、`WSGIResponder` 和 `build_environ()` 提供 WSGI 兼容路径。原生适配器已弃用。

### 事件循环、重载和进程

- `uvicorn.loops.auto_loop_factory()`、`asyncio_loop_factory()`、`uvloop_loop_factory()`、`zuvloop_loop_factory()` 返回事件循环工厂。
- `uvicorn.supervisors.Multiprocess` 管理多个子进程，`Process` 负责健康检查、启动、终止和重启。
- `uvicorn.supervisors.ChangeReload` 是 `WatchFilesReload` 或 `StatReload` 的条件别名，`BaseReload` 提供重载父进程的公共骨架。
- `uvicorn.workers.UvicornWorker` 和 `UvicornH11Worker` 供 Gunicorn 集成使用，整个模块已弃用。

### HTTP 和 WebSocket 协议类

- HTTP 类包括 `AutoHTTPProtocol`、`H11Protocol`、`HttpToolsProtocol`、`ZttpProtocol`、`ZttpH2Protocol` 和用于 TLS/明文协议探测的 `AutoZttpProtocol`。
- WebSocket 类包括 `WebSocketsSansIOProtocol`、`WSProtocol` 和旧版 `WebSocketProtocol`。`AutoWebSocketsProtocol` 会根据已安装的库选择实现。
- `FlowControl`、`service_unavailable()`、`ClientDisconnected` 和 `get_remote_addr()` 等名称是协议实现的辅助 API。

这些协议类直接实现 asyncio `Protocol`，构造函数依赖 `Config`、`ServerState` 和 lifespan 状态。它们属于服务器内部的可替换实现点，使用时应同时遵守 ASGI 事件格式和当前源码的生命周期约定。

## ASGI 约定要点

- HTTP scope 包含 `method`、`scheme`、`path`、`raw_path`、`query_string`、`headers`、`client`、`server`、`root_path` 和 ASGI 版本信息。
- WebSocket scope 额外包含 `subprotocols`，应用可以发送 `websocket.accept`、`websocket.send`、`websocket.close`，也可以用 `websocket.http.response.*` 返回握手前的 HTTP 响应。
- HTTP 应用通常接收 `http.request` 和 `http.disconnect`，发送 `http.response.start`、`http.response.body`，HTTP/2 还支持早期提示和 trailers 扩展。
- lifespan 使用 `lifespan.startup`、`lifespan.startup.complete`、`lifespan.shutdown` 和 `lifespan.shutdown.complete` 等事件。`lifespan="auto"` 会把不支持该协议的应用视为可运行，`lifespan="on"` 会把错误视为启动或关闭失败。

## 阅读时的边界判断

项目的正式顶层 API 是 `uvicorn.__all__` 中的 `run`、`Config`、`Server` 和 `main`。带下划线的 `_types`、`_compat`、`_subprocess`、`_ansi` 模块承载类型或实现辅助代码，虽然源码内部会使用其中的名称，但不应当当作稳定的用户 API。模块级协议类和管理器是可见的扩展点，具体行为随可选依赖和版本变化。
