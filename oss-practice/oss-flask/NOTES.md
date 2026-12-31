# Flask 源码笔记

## 第 1 步 · 源码与公开 API

### Flask 解决什么问题

Flask 是轻量级的 Python Web 应用框架，遵循 WSGI（Web 服务器网关接口）规范。开发者只需为 URL 编写视图函数，Flask 就能根据路径和 HTTP 方法找到对应函数，准备请求数据，再把函数的返回值转换成 HTTP 响应。

Flask 使用 Werkzeug 处理路由、请求和响应，使用 Jinja 渲染模板。项目可以从一个文件起步，按需引入蓝图和扩展。开发者可以自行选择项目结构和数据库等工具。

### 从一条路由看公开 API

在 [README 的示例](README.md#a-simple-example) 中，`Flask` 从包顶层导入，`route` 通过应用实例 `app` 调用。沿用这个应用，`app.test_client()` 可以在进程内验证路由。

1. `app = Flask(__name__)` 创建 WSGI 应用。Flask 根据模块名定位模板、静态文件等资源。
2. `@app.route("/")` 把路径 `/` 注册给视图函数 `hello`。默认端点名是函数名 `hello`，可在请求中用 `url_for("hello")` 生成路径 `/`。
3. `client = app.test_client()` 创建测试客户端。`response = client.get("/")` 在当前进程内调用应用，无需启动服务器或监听端口。
4. 视图返回字符串 `"Hello, World!"`。预期 `response.status_code == 200`，且 `response.get_data(as_text=True) == "Hello, World!"`。

### 包顶层公开 API

下表按用途列出本地 [src/flask/__init__.py](src/flask/__init__.py) 显式导出的全部名称，可通过 `from flask import ...` 导入。

| 用途 | 名称 | 作用 |
| --- | --- | --- |
| 应用与组织 | `Flask`、`Blueprint`、`Config` | 创建应用、分组注册路由和回调、管理配置。 |
| 请求与响应 | `Request`、`Response`、`make_response` | 前两者是请求和响应类。可用 `make_response` 把视图返回值转成响应，再设置响应头。 |
| 应用上下文 | `current_app`、`g`、`has_app_context` | 访问当前应用、暂存本次上下文的数据、判断应用上下文是否存在。 |
| 请求上下文 | `request`、`session`、`has_request_context` | 访问当前请求和跨请求的会话数据，判断当前上下文是否带有请求。常用 `request.args`、`request.form`、`request.get_json()` 读取输入。 |
| 上下文辅助 | `after_this_request`、`copy_current_request_context`、`stream_with_context` | 为本次请求注册响应回调、在复制的上下文中调用函数、让流式生成器保留上下文。 |
| URL 与错误 | `url_for`、`redirect`、`abort` | 按端点生成 URL、返回重定向响应、抛出 HTTP 异常。 |
| JSON | `json`、`jsonify` | `json.dumps` 和 `json.loads` 在 Python 数据与 JSON 文本之间转换。`jsonify` 直接生成 JSON 响应。 |
| 模板 | `render_template`、`render_template_string`、`get_template_attribute` | 按模板名或源码字符串渲染，读取模板导出的宏或变量。 |
| 流式模板 | `stream_template`、`stream_template_string` | 按模板名或源码字符串逐段生成内容。 |
| 文件 | `send_file`、`send_from_directory` | 发送可信路径或文件对象的内容，或在指定目录内按相对路径提供文件。 |
| 消息提示 | `flash`、`get_flashed_messages` | 把提示存入会话，在后续请求中取出。 |
| 请求信号 | `request_started`、`request_finished`、`request_tearing_down`、`got_request_exception` | 观察请求开始、响应处理完成、请求清理及未处理异常。 |
| 应用上下文信号 | `appcontext_pushed`、`appcontext_tearing_down`、`appcontext_popped` | 观察上下文进入、清理和退出。 |
| 模板与消息信号 | `before_render_template`、`template_rendered`、`message_flashed` | 观察模板渲染前后和消息写入。 |

### 常用实例方法与子模块 API

| 用途 | 入口与用法 |
| --- | --- |
| 注册路由 | `app.route(rule, methods=...)` 默认使用 GET，GET 自动支持 HEAD，默认还会自动处理 OPTIONS。也可用 `app.add_url_rule` 显式注册，用 `app.endpoint` 将端点绑定到视图。 |
| 指定 HTTP 方法 | `app.get`、`app.query`、`app.post`、`app.put`、`app.patch`、`app.delete` 是路由装饰器。这里的 `query` 对应 HTTP QUERY 方法。 |
| 蓝图与类视图 | `bp = Blueprint("api", __name__)` 可先通过 `bp.route` 声明路由，再用 `app.register_blueprint(bp, url_prefix="/api")` 挂载。`flask.views.View` 和 `MethodView` 可通过 `as_view` 转成视图函数。 |
| 配置与日志 | `app.config` 是 `Config` 实例，支持字典操作，也可用 `from_mapping`、`from_object`、`from_file` 加载配置。`app.testing` 控制测试模式，`app.logger` 记录日志。 |
| 请求钩子 | `app.before_request` 可提前返回响应。`app.after_request` 可修改并返回响应。`app.teardown_request` 和 `app.teardown_appcontext` 在退出相应上下文时清理资源。 |
| 错误处理 | `app.errorhandler` 和 `app.register_error_handler` 按 HTTP 状态码或异常类注册处理函数。 |
| 模板扩展 | `app.context_processor` 为模板提供变量。`app.template_filter`、`app.template_test`、`app.template_global` 注册 Jinja 过滤器、测试和全局对象。 |
| 手动创建上下文 | `with app.app_context():` 可访问 `current_app` 和 `g`。`with app.test_request_context("/"):` 还可访问 `request` 和 `session`，进入该上下文不会自动调用视图。 |
| 测试请求 | `app.test_client()` 默认返回 `flask.testing.FlaskClient`。用 `client.get`、`client.post` 或 `client.open` 走完整请求流程。视图直接返回字典或列表时，Flask 自动生成 JSON 响应，可用 `response.get_json()` 检查。 |
| 命令行 | `app.cli.command` 注册命令，`app.test_cli_runner().invoke` 在进程内测试命令。 |

### 源码阅读索引

- **注册阶段**的入口是 [Scaffold.route](src/flask/sansio/scaffold.py)。它调用 [App.add_url_rule](src/flask/sansio/app.py)，把规则加入 `url_map`，并在 `view_functions` 中记录端点与视图函数的对应关系。
- **请求阶段**从 [Flask.wsgi_app](src/flask/app.py) 进入。[AppContext.push](src/flask/ctx.py) 激活上下文并匹配路由，`full_dispatch_request` 执行预处理和视图分派，随后 `make_response` 与 `process_response` 生成并处理响应。退出上下文时执行清理回调。
- **离线测试**可从 [FlaskClient.open](src/flask/testing.py) 读起。它构造测试请求，再交给 Werkzeug 测试客户端调用同一个 WSGI 应用。

## 第 2 步 · 最基本用法

[ex01_basic.py](examples_local/ex01_basic.py) 从本项目的 `src/flask/` 导入 Flask，用 `@app.route("/")` 注册首页，再用 `app.test_client()` 在进程内发起 `GET /`。示例依次打印 HTTP 状态和响应正文，无需启动服务器。

依赖已安装时，在项目根目录运行 `python3 -B examples_local/ex01_basic.py`。本次离线运行的实际标准输出如下。

```text
200 OK
Hello, World!
```

<details>
<summary>在本机缺少已安装依赖时复现这次离线运行</summary>

本次使用同级目录中的六个依赖源码包。Flask 测试客户端会查询 Werkzeug 的安装版本，因此从其项目配置生成临时包元数据，运行结束后自动清理。

```bash
python3 -I -B - <<'PY'
import subprocess
import sys
import tomllib
from pathlib import Path
from tempfile import TemporaryDirectory
from setuptools import Distribution

packages = ("werkzeug", "blinker", "click", "itsdangerous", "jinja", "markupsafe")
paths = [Path("..") / f"oss-{name}" / "src" for name in packages]
project = tomllib.loads((paths[0].parent / "pyproject.toml").read_text())["project"]
with TemporaryDirectory() as tmp:
    info = Path(tmp) / "werkzeug.egg-info"
    info.mkdir()
    dist = Distribution({key: project[key] for key in ("name", "version")})
    dist.metadata.write_pkg_info(str(info))
    subprocess.run(
        [sys.executable, "-B", "-s", "examples_local/ex01_basic.py"],
        env={"PYTHONPATH": ":".join(map(str, [tmp, *paths]))},
        check=True,
    )
PY
```

</details>

## 第 3 步 · POST 路由、路径参数与 JSON

[ex02_more.py](examples_local/ex02_more.py) 用 `@app.route("/multiply/<int:factor>", methods=["POST"])` 注册乘法接口。请求 `POST /multiply/3` 时，Flask 把路径中的 `3` 转为整数并传给视图的 `factor` 参数。

测试客户端用 `client.post(path, json={"number": 7})` 发送 JSON。视图用 `request.get_json()` 读取请求体，再用 `jsonify` 返回乘积。脚本断言响应状态码为 200、格式为 JSON、结果为 21，并验证同一路径的 GET 请求返回 405。

依赖已安装时，在项目根目录运行 `python3 -B examples_local/ex02_more.py`。本次沿用第 2 步的离线命令，将脚本名换成 `ex02_more.py`，所有断言均通过。实际标准输出如下。

```text
POST 200 OK
{"result":21}
GET 405 Method Not Allowed
```

## 第 4 步 · 查询参数的边界情况

[ex03_edge.py](examples_local/ex03_edge.py) 用测试客户端请求 `GET /echo`，比较四种输入。

- **缺少参数与空值**。访问 `/echo` 时，视图用 `request.args["q"]` 读取缺失的键，Flask 默认返回 400。访问 `/echo?q=` 时，键存在，值为空字符串，响应为 200。
- **特殊字符**。通过 `query_string` 传值，测试客户端负责 URL 编码。视图读到的中文、空格、`+`、`&` 和 `%` 都与原始输入一致。
- **同名多值**。访问 `/echo?q=red&q=blue` 时，`request.args["q"]` 取第一个值，`request.args.getlist("q")` 按顺序取出两个值。

依赖已安装时，在项目根目录运行 `python3 -B examples_local/ex03_edge.py`。本次沿用第 2 步的离线命令，将脚本名换成 `ex03_edge.py`。四种情况的断言均通过。以下为实际标准输出，成功响应的 JSON 已由 `response.get_json()` 解析为 Python 字典。

```text
缺少 q 400 Bad Request
空值 200 OK {'first': '', 'values': ['']}
特殊字符 200 OK {'first': '茶 + 咖啡 & 50%', 'values': ['茶 + 咖啡 & 50%']}
同名多值 200 OK {'first': 'red', 'values': ['red', 'blue']}
```

## 第 5 步 · 文具店库存预留

[ex04_real.py](examples_local/ex04_real.py) 用 `create_app()` 创建 Flask 应用，库存和预留单保存在内存中。每次创建应用都会重置数据，示例仅演示单进程内的顺序请求。

1. `GET /stock/notebook` 查询笔记本库存，初始可用量为 5 本。
2. `POST /stock/notebook/reservations` 提交 `{"quantity": 3}`。应用扣减库存并创建预留单，返回 201。响应头 `Location` 中的查询地址由 `url_for` 生成。
3. 测试客户端读取 `Location`，请求 `GET /reservations/1`，核对预留单与创建时返回的记录一致。
4. 再申请 4 本时，库存只剩 2 本，应用返回 409。重新查询确认失败的请求没有扣减库存。

依赖已安装时，在项目根目录运行 `python3 -B examples_local/ex04_real.py`。本次沿用第 2 步的离线命令，将脚本名换成 `ex04_real.py`。所有断言均通过，实际标准输出如下。

```text
初始库存 200 OK {'available': 5, 'sku': 'notebook'}
预留 3 本 201 Created /reservations/1
查询预留单 200 OK {'id': 1, 'quantity': 3, 'sku': 'notebook'}
再预留 4 本 409 Conflict {'available': 2, 'error': 'insufficient_stock'}
剩余库存 200 OK {'available': 2, 'sku': 'notebook'}
```

## 第 9 步 · 用 Flask、csv 和 io 导出库存报表

[ex05_compose.py](examples_local/ex05_compose.py) 用两条模拟库存记录演示 CSV 下载。请求 `GET /reports/stock.csv` 时，视图用标准库 `csv.writer` 将表头和数据写入 `io.StringIO`，再把文本编码为 UTF-8 字节，交给 `io.BytesIO`。Flask 的 `send_file` 将其作为附件 `stock.csv` 返回。整个过程在内存中完成，无需启动服务或保存 CSV 文件。

测试客户端核对了状态码、媒体类型和附件名，并用 `csv.reader` 读回报表，逐行比对原始数据。商品名 `笔记本, A5` 含有英文逗号，写入时会自动加上双引号，读回时仍是一个字段。

依赖已安装时，在项目根目录运行 `python3 -B examples_local/ex05_compose.py`。本次沿用第 2 步的离线命令，将脚本名换成 `ex05_compose.py`。所有断言均通过，实际标准输出如下。

```text
200 OK
text/csv
attachment; filename=stock.csv
sku,name,available
notebook,"笔记本, A5",5
pen,黑色签字笔,12
```

## 第 10 步 · 控制 OPTIONS 请求的处理方式

[ex06_options.py](examples_local/ex06_options.py) 用三个路径指向同一个库存查询视图，比较路由参数 `provide_automatic_options` 对 HTTP `OPTIONS` 请求的影响。客户端可用 `OPTIONS` 查询某个路径支持哪些方法。

| 路径 | 路由设置 | OPTIONS 响应 |
| --- | --- | --- |
| `/auto` | 采用默认配置 | Flask 自动返回 200，并在 `Allow` 中列出允许的方法。 |
| `/disabled` | 在 GET 路由上设置 `provide_automatic_options=False` | 该路径没有其他 OPTIONS 处理函数，因此返回 405。GET 和 HEAD 仍可用。 |
| `/custom` | 关闭 GET 路由的自动处理，另用 `methods=["OPTIONS"]` 注册视图 | 自定义视图返回 204，并设置 `Allow` 和 `X-API-Version` 响应头。 |

依赖已安装时，在项目根目录运行 `python3 -B examples_local/ex06_options.py`。本次沿用第 2 步的离线命令，将脚本名换成 `ex06_options.py`。测试客户端核对了 GET 返回值、OPTIONS 状态码和响应头，全部断言通过。脚本对 `Allow` 中的方法排序后打印，实际标准输出如下。

```text
OPTIONS /auto 200 OK
  Allow: GET, HEAD, OPTIONS
OPTIONS /disabled 405 Method Not Allowed
  Allow: GET, HEAD
OPTIONS /custom 204 No Content
  Allow: GET, HEAD, OPTIONS
  X-API-Version: 1
```

## 第 12 步 · 内部实现

以 [ex04 的库存预留](examples_local/ex04_real.py) 为例，跟踪一次 `POST /stock/notebook/reservations` 请求。关键是分清两类数据的生命周期。应用创建时登记路由、视图和回调，处理每次请求时再保存匹配结果和临时数据。

### 1. 注册路由时保存了什么

应用和蓝图共用 [Scaffold.route](src/flask/sansio/scaffold.py#L344)。`@app.post(...)` 将方法限定为 POST，再通过 `route` 调用 [App.add_url_rule](src/flask/sansio/app.py#L606)。装饰器在定义视图时完成注册，并返回原函数。请求到来时才执行视图。

| 数据结构 | 组织方式 | 用途 |
| --- | --- | --- |
| `app.url_map` | Werkzeug 的 `Map`，保存 `Rule` 对象 | 每条规则关联路径模式、允许的方法和端点名，供请求匹配及 URL 生成使用。 |
| `app.view_functions` | 端点名到视图函数的字典 | 匹配到端点 `reserve` 后，通过 `view_functions["reserve"]` 取出函数。多条规则可以共用同一视图。 |
| `before_request_funcs`、`after_request_funcs`、`teardown_request_funcs` | 各自是 `defaultdict(list)` | 按作用域保存有序回调列表。键 `None` 代表整个应用，字符串代表蓝图的注册名。 |
| `app.error_handler_spec` | 三层映射，依次按作用域、状态码、异常类索引 | 最内层的值是错误处理函数。状态码键为 `None` 时，表示按异常类型处理。 |

[蓝图的 add_url_rule](src/flask/sansio/blueprints.py#L413) 先把注册操作存入 `deferred_functions` 列表。[注册蓝图](src/flask/sansio/blueprints.py#L273) 时，Flask 合并回调表，按顺序执行延迟操作。例如蓝图名为 `api`、前缀为 `/v1` 时，视图 `status` 的规则 `/status` 变为 `/v1/status`，端点名变为 `api.status`。

### 2. 一次请求如何找到视图

1. [Flask.wsgi_app](src/flask/app.py#L1627) 从 WSGI 环境构造带请求信息的 `AppContext`。本版本由同一个上下文对象保存应用、`g`、请求、会话和 URL 适配器。[globals.py](src/flask/globals.py#L40) 用 `ContextVar` 保存当前上下文，`current_app`、`g`、`request` 和 `session` 都通过 `LocalProxy` 访问其中的对象。
2. [AppContext.push](src/flask/ctx.py#L416) 激活上下文，准备会话，再调用 `match_request()`。Werkzeug 的 `url_adapter.match(return_rule=True)` 返回匹配规则和路径参数，分别写入 `request.url_rule` 和 `request.view_args`。本例的端点是 `reserve`，路径参数是 `{"sku": "notebook"}`。
3. [preprocess_request](src/flask/app.py#L1409) 先执行全部 URL 参数预处理器，再执行 `before_request`。两轮都从应用到外层蓝图，再到内层蓝图，同一作用域内按注册顺序执行。任一 `before_request` 返回非 `None` 值，就跳过剩余预处理和视图，直接处理该返回值。
4. [dispatch_request](src/flask/app.py#L993) 用 `rule.endpoint` 查找视图，经 `ensure_sync` 适配后传入 `**view_args`，本例相当于调用 `reserve(sku="notebook")`。预留数量来自视图读取的 JSON 请求体。

反向生成 URL 时，[Flask.url_for](src/flask/app.py#L1145) 先补充默认参数，再调用 `url_adapter.build`。例如 `url_for("get_reservation", reservation_id=1)` 根据另一条规则生成 `/reservations/1`，供预留成功后的 `Location` 响应头使用。

### 3. 路由失败与错误处理器的查找顺序

如果匹配产生 404 或 405，[match_request](src/flask/ctx.py#L405) 会把异常存入 `request.routing_exception`。若预处理没有提前返回，分派阶段才抛出该异常。

在 [ex06](examples_local/ex06_options.py) 中，只有 `OPTIONS /disabled` 走这条错误路径。该路径存在，但没有允许 OPTIONS 的规则，因此返回 405。`OPTIONS /auto` 和 `OPTIONS /custom` 都能匹配规则。前者有 `provide_automatic_options` 标记，Flask 自动填充 `Allow` 并返回 200。后者调用自定义视图，返回 204。

预处理或分派抛出异常后，[full_dispatch_request](src/flask/app.py#L1023) 将其交给 `handle_user_exception`。查找已注册的处理器时，[App._find_error_handler](src/flask/sansio/app.py#L869) 按以下三层顺序搜索，首次命中就返回。

1. 有 HTTP **状态码**时先查该码，再查 `None`。普通异常只查 `None`。
2. 对每个候选状态码，按**作用域**从当前蓝图逐层查到父蓝图，最后查应用。路由未匹配时没有当前蓝图，因此路由产生的 404 由应用层处理。
3. 在每个作用域内，按**异常类型**的继承顺序 `__mro__` 从具体类型向基类查找。

默认情况下，没有自定义处理器的 HTTP 异常保留原有状态码。未处理的普通异常由 [handle_exception](src/flask/app.py#L916) 转成 500。若未显式配置 `PROPAGATE_EXCEPTIONS`，测试或调试模式会重新抛出异常，因此单元测试能直接断言异常类型。

### 4. 返回值如何变成响应，资源何时清理

[make_response](src/flask/app.py#L1267) 先拆分返回元组，再按正文类型构造响应。例如预留成功时，`(record, 201, {"Location": location})` 中的字典由 `app.json.response` 转为 JSON 响应，随后设置状态码和响应头。二元组的第二项若为 `Headers`、字典、元组或列表，就按响应头处理，否则按状态码处理。视图直接返回 `None` 会触发 `TypeError`。

[process_response](src/flask/app.py#L1441) 先按登记顺序运行本次请求的 `after_this_request`，再从内层蓝图到外层蓝图、最后到应用执行 `after_request`。每个作用域内按注册逆序执行，前一个回调返回的响应会传给下一个。随后 Flask 按需保存会话。

`wsgi_app` 在 `finally` 中调用 [AppContext.pop](src/flask/ctx.py#L446)。同一上下文多次进入时，只有 `_push_count` 降到零才执行清理。带请求的上下文依次运行 `teardown_request`、关闭请求、运行 `teardown_appcontext`，再恢复先前的上下文。[_CollectErrors](src/flask/helpers.py#L654) 收集清理期间的异常，让后续清理仍能执行，最后统一抛出异常组。

## 第 13 步 · Unicode 与中文 JSON

[ex07_unicode.py](examples_local/ex07_unicode.py) 用测试客户端向 `POST /echo` 发送包含中文、茶杯表情和组合字符的 JSON。视图通过 `request.get_json()` 取出文本，再用 `jsonify` 原样返回。

Flask 默认的 `app.json.ensure_ascii=True` 会把非 ASCII 字符写成 JSON 转义序列。设为 `False` 时，响应正文直接包含这些字符的 UTF-8 字节。两次调用 `response.get_json()` 得到的文本都与输入逐码点相同。

原文末尾看起来像一个 `é`，实际由 `e`（U+0065）和组合重音符（U+0301）组成。原文共 10 个 Unicode 码点，编码成 UTF-8 后占 18 字节。这里统计的范围仅为原文字段的值。

依赖已安装时，在项目根目录运行 `python3 -B examples_local/ex07_unicode.py`。本次沿用第 2 步的离线命令，将脚本名换成 `ex07_unicode.py`。所有断言均通过，实际标准输出如下。

```text
ensure_ascii=True  {"text":"\u4e2d\u6587 \ud83c\udf75 Cafe\u0301"}
ensure_ascii=False  {"text":"中文 🍵 Café"}
原文码点数 10
原文 UTF-8 字节数 18
```
