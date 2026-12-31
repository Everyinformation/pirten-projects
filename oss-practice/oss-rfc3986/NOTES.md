# rfc3986 学习笔记

## 解决什么问题

`rfc3986` 按 RFC 3986 拆解、校验、规范化和构建 URI，也能根据基准 URI 解析相对引用。对于含国际化域名的 IRI，它支持按 RFC 3987 转为 URI。

**解析和校验是两个步骤。** 例如，`../guide` 可以解析为相对引用。如果应用只接受带主机名的 HTTPS 地址，需要要求 `scheme` 和 `host` 存在，限制 `scheme` 的取值，并额外检查主机名非空。校验只检查组件和配置的规则，不会访问目标地址。

## 包顶层 API

按 [`rfc3986.__all__`](src/rfc3986/__init__.py) 列出 5 个函数和 3 个结果类，省略包元数据。以下[函数](src/rfc3986/api.py)都接受 `str` 或 `bytes`，默认编码为 UTF-8。

| 函数 | 返回值 | 用途 |
| --- | --- | --- |
| `uri_reference(uri)` | `URIReference` | 解析 URI 或相对引用，按需对路径、查询和片段做百分号编码。 |
| `iri_reference(iri)` | `IRIReference` | 解析国际化资源标识符，支持 Unicode 主机名。 |
| `urlparse(uri)` | `ParseResult` | 提供类似 `urllib.parse.urlparse` 的接口，调用 `ParseResult.from_string(..., strict=False)`。 |
| `normalize_uri(uri)` | `str` | 等价于 `uri_reference(uri).normalize().unsplit()`。 |
| `is_valid_uri(uri, **kwargs)` | `bool` | README 中的简便校验入口，支持 `require_scheme`、`require_authority`、`require_path`、`require_query`、`require_fragment`。 |

### 结果对象

- [`URIReference`](src/rfc3986/uri.py) 和 [`IRIReference`](src/rfc3986/iri.py) 都是不可变的五元组，字段为 `scheme`、`authority`、`path`、`query`、`fragment`。可用 `from_string()` 创建，用 `copy_with()` 替换组件并得到新对象，用 `unsplit()` 拼回字符串。
- `authority_info()` 将 `authority` 拆成 `userinfo`、`host`、`port` 并返回字典，格式错误时抛出 `InvalidAuthority`。也可直接读取同名属性，端口为字符串或 `None`。
- `URIReference.is_absolute()` 判断是否为绝对 URI。`relative.resolve_with(base_uri)` 用基准 URI 解析相对引用。`normalize()` 返回新对象，将方案名和域名转为小写、处理路径中的 `.` 和 `..`，并统一百分号编码的十六进制字母为大写。`==` 比较时也会考虑规范化后的等价性。
- `IRIReference.encode()` 返回 `URIReference`。存在 `authority` 时，默认使用可选依赖 `idna`，也可以传入 `idna_encoder`。
- [`ParseResult`](src/rfc3986/parseresult.py) 将 `userinfo`、`host`、`port` 分列，解析出的端口为整数或 `None`。支持 `from_string()`、`from_parts()`、`copy_with()`、`geturl()` 和 `unsplit()`。`encode()` 返回子模块中的 `parseresult.ParseResultBytes`。

## 其他公开 API

### 校验规则 · [`rfc3986.validators.Validator`](src/rfc3986/validators.py)

[README](README.rst) 的 `is_valid_uri()` 调用了已弃用的 `is_valid()`。源码也将引用对象上的各个 `*_is_valid()` 方法标为弃用。新代码推荐使用 `Validator`，默认没有必填组件，也不会自动检查所有组件的格式。

| 方法 | 作用 |
| --- | --- |
| `require_presence_of(*components)` | 指定必须存在的组件。 |
| `check_validity_of(*components)` | 检查指定组件的格式，可与必填规则组合。 |
| `allow_schemes()`、`allow_hosts()`、`allow_ports()` | 限制已出现的组件取值。端口参数用字符串，如 `"443"`。 |
| `forbid_use_of_password()`、`allow_use_of_password()` | 禁止或允许在用户信息中包含密码。 |
| `validate(ref)` | 执行已配置的规则。通过时返回 `None`，失败时抛出 `ValidationError` 的子类。 |

组件名可选 `scheme`、`userinfo`、`host`、`port`、`path`、`query`、`fragment`。其中 `authority` 要按子组件指定。

```python
from rfc3986 import uri_reference
from rfc3986.validators import Validator

ref = uri_reference("https://example.org/docs/../Guide")
rules = (
    Validator()
    .require_presence_of("scheme", "host")
    .check_validity_of("host", "port", "path")
    .allow_schemes("https")
)
rules.validate(ref)
assert ref.normalize().unsplit() == "https://example.org/Guide"
```

### 构建与异常

- [`rfc3986.builder.URIBuilder`](src/rfc3986/builder.py) 可从空对象或 `from_uri()` 开始。用 `add_scheme()`、`add_credentials()`、`add_host()`、`add_port()`、`add_path()`、`add_query()`、`add_query_from()`、`add_fragment()` 设置组件，用 `extend_path()`、`extend_query_with()` 追加内容。每步返回新构建器。`finalize()` 返回 `URIReference`，`geturl()` 返回字符串。
- [`rfc3986.exceptions`](src/rfc3986/exceptions.py) 的异常基类为 `RFC3986Exception`。可用 `ValidationError` 统一捕获 `MissingComponentError`、`InvalidComponentsError`、`UnpermittedComponentError` 和 `PasswordForbidden`。其他异常包括 `InvalidAuthority`、`InvalidPort`、`ResolutionError` 和 `MissingDependencyError`。

## 示例 01 · 拆解并重组 URI

[`ex01_basic.py`](examples_local/ex01_basic.py) 用 `uri_reference()` 解析一个 HTTPS 地址。输出中的 `authority` 包含主机名和端口，可以分别用 `host` 和 `port` 读取。最后用 `unsplit()` 拼回完整地址。

在项目根目录运行

```bash
python3 -I -B -S examples_local/ex01_basic.py
```

实际输出

```text
scheme = https
authority = example.org:8443
host = example.org
port = 8443
path = /docs/start
query = lang=zh
fragment = intro
unsplit() = https://example.org:8443/docs/start?lang=zh#intro
```

## 示例 02 · 组合 URI 校验规则

[`ex02_more.py`](examples_local/ex02_more.py) 用同一个 `Validator` 检查六个地址。`require_presence_of("scheme", "host")` 要求这两个属性的值都不能是 `None`。`allow_schemes("https")` 要求输入的方案名匹配小写的 `https`。`check_validity_of("host", "port")` 检查主机格式和端口范围。端口可以省略，显式指定时受 `allow_ports("443", "8443")` 限制。

在项目根目录运行

```bash
python3 -I -B -S examples_local/ex02_more.py
```

实际输出

```text
https://example.org/docs -> 通过
https://example.org:8443/docs -> 通过
//example.org/docs -> MissingComponentError
http://example.org/docs -> UnpermittedComponentError
https://example.org:8080/docs -> UnpermittedComponentError
https://example.org:70000/docs -> InvalidComponentsError
```

`//example.org/docs` 缺少必填的 `scheme`。末两行展示了两种不同的端口错误。虽然 `8080` 是合法端口，但它不在允许列表中。`70000` 超过端口上限 `65535`，在检查允许列表之前就触发了 `InvalidComponentsError`。

## 示例 03 · 空引用、特殊字符与无效端口

在项目根目录运行 [`ex03_edge.py`](examples_local/ex03_edge.py)

```bash
python3 -I -B -S examples_local/ex03_edge.py
```

实际输出

```text
'' -> query=None, fragment=None, unsplit()=''
'?#' -> query='', fragment='', unsplit()='?#'
'/a b?q=雪' -> '/a%20b?q=%E9%9B%AA'
'/a%20b' -> '/a%20b'
'/100%' -> '/100%25'
'https://example.org:abc/docs' -> authority='example.org:abc'
authority_info() -> InvalidAuthority
urlparse() -> InvalidPort
```

- 空输入的查询和片段都缺失，值为 `None`。`?#` 显式给出了两个空组件，值为 `''`，所以 `unsplit()` 会保留两个分隔符。
- 空格编码为 `%20`，`雪` 按 UTF-8 编码为 `%E9%9B%AA`。`/a%20b` 中的转义序列保持原样，`/100%` 末尾单独的 `%` 则编码为 `%25`。
- 端口写成 `abc` 时，`uri_reference()` 仍能提取整个 `authority`。`authority_info()` 进一步拆分时抛出 `InvalidAuthority`。`urlparse()` 会改用分隔符拆分，发现 `abc` 不符合 ASCII 数字要求后抛出 `InvalidPort`。

## 示例 04 · 生成文档站内页面检查清单

发布文档前，可以先整理需要检查的页面，避免重复检查同一页的多个锚点。[`ex04_real.py`](examples_local/ex04_real.py) 使用模拟的 `href` 列表，全程离线，只生成清单，不检查页面是否可访问。

`collect_pages()` 用 `resolve_with(base, strict=True)` 将相对链接转为绝对地址，再用 `normalize()` 规范化。示例只保留规范化后 `scheme` 和 `authority` 都与当前页相同的链接。随后用 `copy_with(fragment=None).unsplit()` 去掉锚点并保留查询参数，跳过当前页，按首次出现的顺序去重。

在项目根目录运行

```bash
python3 -I -B -S examples_local/ex04_real.py
```

实际输出

```text
当前页 https://docs.example.org/guide/start.html
从 8 个链接中整理出 4 个待检查页面
1. https://docs.example.org/install.html
2. https://docs.example.org/guide/next.html
3. https://docs.example.org/guide/start.html?lang=zh
4. https://docs.example.org/search?q=quick%20start
```

两个安装指南链接分别指向 `#linux` 和 `#windows`，合并为第 1 项。`#contents` 只指向当前页的锚点，已跳过。`?lang=zh` 可能改变页面内容，因此保留为第 3 项。另有两个链接分别因主机名和协议不同被过滤。

## 示例 05 · 用 `urllib.parse` 和 `rfc3986` 生成分页链接

[`ex05_compose.py`](examples_local/ex05_compose.py) 模拟文档搜索翻页。`uri_reference()` 拆出查询字符串，标准库的 `parse_qsl(..., keep_blank_values=True)` 将它解析为有序的键值对列表，保留两个 `tag` 和空值 `lang=`。移除旧页码并追加新页码后，用 `urlencode()` 重新编码参数，再用 `copy_with(query=...).unsplit()` 拼回完整地址。

在项目根目录运行

```bash
python3 -I -B -S examples_local/ex05_compose.py
```

实际输出

```text
原始链接 https://docs.example.org/search?q=URI%20guide&tag=python&tag=web&lang=&page=1#results
第 2 页 https://docs.example.org/search?q=URI+guide&tag=python&tag=web&lang=&page=2#results
```

页码从 `1` 变为 `2`，片段 `#results` 保留。`urlencode()` 默认按表单规则把空格编码为 `+`，因此 `URI%20guide` 变为 `URI+guide`，两者用 `parse_qsl()` 解码后都是 `URI guide`。

## 示例 06 · 规范化时机与同方案引用的解析

[`ex06_options.py`](examples_local/ex06_options.py) 对比两个选项的默认值和另一种设置。每组都先展示默认值的效果。

在项目根目录运行

```bash
python3 -I -B -S examples_local/ex06_options.py
```

实际输出

```text
基准 URI HTTPS://DOCS.EXAMPLE.ORG/guide/./start.html?q=%2f
lazy_normalize=True -> HTTPS://DOCS.EXAMPLE.ORG/guide/./start.html?q=%2f
lazy_normalize=False -> https://docs.example.org/guide/start.html?q=%2F
待解析的引用 https:next.html
strict=False -> https://docs.example.org/guide/next.html
strict=True -> https:next.html
```

- `ParseResult.from_string()` 默认使用 `lazy_normalize=True`，本例中拼回的字符串保留了原始写法。设为 `False` 后，解析时立即规范化，方案名和域名转为小写，路径中的 `./` 被移除，`%2f` 变为 `%2F`。
- `resolve_with()` 会先规范化基准 URI。`https:next.html` 的方案名与规范化后的基准方案名相同，因此默认的 `strict=False` 会忽略引用中的 `https:`，把 `next.html` 拼到基准目录。设为 `True` 后，引用保留自己的方案名，不继承基准主机和目录。

## 示例 07 · 将中文 IRI 转为 ASCII URI

[`ex07_unicode.py`](examples_local/ex07_unicode.py) 用中文搜索链接演示两种编码。`iri_reference()` 保留中文域名，并对路径、查询和片段按 UTF-8 字节做百分号编码。随后，`iri.encode(idna_encoder=lambda label: label.encode("idna"))` 显式使用 Python 内置的 IDNA 编码器，将域名中的每个标签转为 ASCII，无需安装额外依赖。

在项目根目录运行

```bash
python3 -I -B -S examples_local/ex07_unicode.py
```

实际输出

```text
原始 IRI https://例子.测试/搜索?q=雪#结果
解析后的域名 例子.测试
解析后的路径 /%E6%90%9C%E7%B4%A2
ASCII 域名 xn--fsqu00a.xn--0zwm56d
完整 URI https://xn--fsqu00a.xn--0zwm56d/%E6%90%9C%E7%B4%A2?q=%E9%9B%AA#%E7%BB%93%E6%9E%9C
解码后的路径 /搜索
解码后的搜索词 雪
解码后的片段 结果
```

例如，搜索词 `雪` 的 UTF-8 字节为 `E9 9B AA`，所以查询字符串是 `q=%E9%9B%AA`。示例用 `parse_qs()` 取回搜索词，用 `unquote()` 分别还原路径和片段。

## 常见坑

| 示例 | 容易忽略的行为 | 处理方法 |
| --- | --- | --- |
| 01 · 端口类型 | 打印结果都是 `8443`，但 `uri_reference()` 的端口是字符串，`urlparse()` 的端口是整数。 | 用 `repr(ref.port)` 查看差异。给 `allow_ports()` 传字符串，如 `"8443"`。 |
| 02 · 空主机名 | `https://:443/docs` 的 `host` 是空串，能通过示例中的必填和格式检查。 | 如果主机名必须非空，再用 `if not ref.host` 拒绝这类输入。 |
| 02 · 方案名大小写 | `HTTPS://example.org/docs` 会触发 `UnpermittedComponentError`。校验器会把允许列表中的方案名转为小写，但保留输入的原始大小写。 | 若要忽略大小写，可先用 `if ref.scheme` 判断方案是否存在，再用 `ref.copy_with(scheme=ref.scheme.lower())` 更新待校验的引用。 |
| 03 · 空查询 | `/docs` 的 `query` 是 `None`，`/docs?` 的 `query` 是 `''`。两者在布尔判断中都为假。 | 用 `ref.query is None` 判断查询是否缺失。片段也一样。 |
| 04 · 站内链接 | `normalize()` 保留显式端口。基准地址省略端口时，示例会过滤同一域名下显式带 `:443` 的 HTTPS 链接。 | 若希望两种写法视为同站，比较方案、主机和端口时，为省略端口的 HTTPS 地址补上默认值 `"443"`。 |
| 05 · 查询中的加号 | `parse_qsl()` 按表单规则把 `+` 解成空格，`q=C++` 会丢失两个加号。 | 用 `urlencode({"q": "C++"})` 生成 `q=C%2B%2B`。保留重复键时使用键值对列表。 |
| 06 · 两个 `strict` | `ParseResult.from_string()` 默认严格拆分 `authority`，`resolve_with()` 默认允许忽略与基准相同的方案名。 | 解析引用时若要保留显式写出的方案名，调用 `ref.resolve_with(base, strict=True)`。 |
| 07 · 可选依赖 | 按笔记中的命令运行时，`-S` 跳过 `site` 初始化。如果无法导入 `idna`，对含域名的 IRI 直接调用 `iri.encode()` 会抛出 `MissingDependencyError`。 | 保留示例中显式传入的 `idna_encoder`。 |

## 内部实现

### 从字符串到五元组

将字符串 `HTTPS://EXAMPLE.ORG:8443/a/../Guide book?q=%2f#` 传给 `uri_reference()`，把返回值记作 `ref`。下表展示解析、拆分和规范化的结果。

| 阶段 | 实际结果 |
| --- | --- |
| `tuple(ref)` | `('HTTPS', 'EXAMPLE.ORG:8443', '/a/../Guide%20book', 'q=%2f', '')` |
| `ref.authority_info()` | `{'userinfo': None, 'host': 'EXAMPLE.ORG', 'port': '8443'}` |
| `ref.normalize().unsplit()` | `https://example.org:8443/Guide%20book?q=%2F#` |

1. [`api.py`](src/rfc3986/api.py) 的 `uri_reference()` 把输入交给 [`URIReference.from_string()`](src/rfc3986/uri.py)。`compat.to_str()` 先按指定编码将字节串解码为文本。
2. [`abnf_regexp.py`](src/rfc3986/abnf_regexp.py) 将 RFC 的 ABNF 语法规则组合成带命名分组的正则表达式。`misc.py` 在模块加载时编译好 `URI_MATCHER`，解析时用 `match().groupdict()` 取出五个组件，再分别编码路径、查询和片段。
3. [`misc.URIReferenceBase`](src/rfc3986/misc.py) 是一个 `NamedTuple`，依次存放 `scheme`、`authority`、`path`、`query`、`fragment`。`URIReference` 和 [`IRIReference`](src/rfc3986/iri.py) 都继承这个结构，通过 `URIMixin` 共享组件操作，另用 `encoding` 属性记录编码。

构造时，前三个字段的空串会转成 `None`，查询和片段则保留空串。`unsplit()` 用 `is not None` 判断是否追加 `?` 和 `#`，所以上例末尾的 `#` 得以保留。`copy_with()` 用哨兵对象 `misc.UseExisting` 区分省略参数和显式传入 `None`，再调用元组的 `_replace()` 生成副本。例如 `ref.copy_with(fragment=None)` 会移除这个片段及其分隔符。

### 按需拆分 authority

[`URIMixin.authority_info()`](src/rfc3986/_mixin.py) 对完整的 `authority` 做第二次匹配，返回包含 `userinfo`、`host`、`port` 的字典。若主机形似 IPv4，还会逐段检查数值是否在 0～255 之间。匹配或范围检查失败时抛出 `InvalidAuthority`。直接读取 `ref.host` 等属性时，属性方法会捕获这个异常并返回 `None`，因此需要区分缺失和格式错误时应调用 `authority_info()`。

- [`ParseResult`](src/rfc3986/parseresult.py) 将三个子组件分别存入七元组，并通过 `reference` 保留底层引用。上例的端口从字符串 `'8443'` 转成整数 `8443`。`urlparse()` 使用 `strict=False`，遇到 `InvalidAuthority` 时会尝试按分隔符拆分，非数字端口仍会触发 `InvalidPort`。
- `IRIReference` 重写了 `_match_subauthority()`，用 `ISUBAUTHORITY_MATCHER` 识别 Unicode 主机名。`encode()` 按点拆分主机名，逐个标签调用 IDNA 编码器，再组装为 `URIReference`。
- [`URIBuilder`](src/rfc3986/builder.py) 分开保存 `userinfo`、`host` 和 `port`。每次调用 `add_*` 方法都会返回新构建器，`finalize()` 再将三个子组件合成 `authority` 并构造五元组。

### 百分号编码与路径规范化

上例中的空格在解析后就变成了 `%20`，而 `%2f` 到规范化时才变为 `%2F`。这两次转换分别调用了 [`normalizers.py`](src/rfc3986/normalizers.py) 中不同的函数。

- **解析时**，`encode_component()` 逐字节处理组件，将允许的 ASCII 字符直接写入 `bytearray`，其余字节编码为 `%HH`。百分号有一条特殊规则。只有合法转义序列的数量等于百分号总数时，才保留原有的百分号。只要有一个不合法，该组件内的所有百分号都会编码为 `%25`。例如 `/a%20b%` 会变成 `/a%2520b%25`。
- **规范化时**，`normalize()` 将方案名和域名转为小写。`normalize_percent_characters()` 把转义序列中的十六进制字母转为大写，保留转义形式，因此 `%2f` 不会变成路径分隔符 `/`。
- **处理路径时**，`remove_dot_segments()` 按 `/` 切分路径，用列表作栈。普通段入栈，跳过 `.`，遇到 `..` 且栈非空时弹出上一段。最后处理开头的斜杠和末尾的 `/.`、`/..`，再用 `/` 拼接。上例中 `..` 弹出了 `a`，留下 `/Guide%20book`。

`URIReference.__eq__()` 先比较原始五元组，若不同，再比较双方规范化后的五元组。仅方案名和域名大小写不同的 URI 因此可以相等。

### 校验规则如何存储和执行

[`Validator`](src/rfc3986/validators.py) 用两个字典 `required_components` 和 `validated_components` 分别记录哪些组件必填、哪些需要检查格式。键是组件名，值是布尔值。方案、主机、端口的允许值分别存入集合。配置方法更新同一个校验器并返回 `self`，因此多次调用 `allow_hosts()` 会累积允许的主机名。

`validate()` 按固定顺序执行已启用的规则，某一阶段失败就抛出异常。

| 顺序 | 检查方式 | 失败时抛出 |
| --- | --- | --- |
| 1 | 禁止密码时检查 `userinfo` 中是否有冒号 | `PasswordForbidden` |
| 2 | 用 `getattr()` 收集所有值为 `None` 的必填组件 | `MissingComponentError` |
| 3 | 按组件名选择校验函数，汇总格式或范围不合法的组件 | `InvalidComponentsError` |
| 4 | 依次检查已出现的方案、主机和端口是否属于对应的非空允许集合 | `UnpermittedComponentError` |

这解释了示例 02 中的两种端口错误。正则 `[0-9]{1,5}` 可以匹配 `70000`，但第 3 步会发现它超过 65535。`8080` 能通过范围检查，到第 4 步才因不在允许集合中被拒绝。

### 相对引用如何继承基准 URI 的组件

[`resolve_with()`](src/rfc3986/_mixin.py) 用缓存的校验器要求基准 URI 具有 `scheme`，缺失时抛出 `ResolutionError`。随后规范化基准 URI，并按示例 06 的 `strict` 选项处理同方案引用。若引用仍有自己的方案，就使用它自己的组件并规范化路径。否则，按下表决定继承哪些组件。

以 `https://example.org/a/b?old=1#top` 为基准，结果中的片段始终来自新引用。

| 新引用 | 处理过程 | 结果 |
| --- | --- | --- |
| `//cdn.example.org/book` | 有自己的 `authority`，只继承方案 | `https://cdn.example.org/book` |
| `/c` | 继承方案和 `authority`，替换整个路径 | `https://example.org/c` |
| `../c` | `misc.merge_paths()` 先合成 `/a/../c`，再移除点段 | `https://example.org/c` |
| `?` | 继承路径，显式空查询覆盖原查询 | `https://example.org/a/b?` |
| `#new` | 路径和查询都缺失，继承两者 | `https://example.org/a/b?old=1#new` |
| 空串 | 继承路径和查询，丢弃原片段 | `https://example.org/a/b?old=1` |

## 本地测试与示例运行汇总

使用 Python 3.12.3 离线运行，导入当前项目的 `src/rfc3986/`。

| 检查范围 | 结果 |
| --- | --- |
| [`test_local.py`](test_local.py) | 44 个测试方法全部通过，0 失败、0 错误、0 跳过。 |
| [`examples_local/`](examples_local/) | 示例 01～07 全部正常退出，退出码均为 0，标准错误输出均为空。 |
| 示例输出核对 | 7 个脚本共输出 44 行，与各节记录的实际输出逐字一致。 |

示例 02 和 03 打印的异常名称来自脚本主动捕获的预期异常。本次没有需要修复的失败项。

在项目根目录重新运行全部本地测试和示例

```bash
python3 -I -B -S test_local.py -v
for script in examples_local/ex*.py; do
    python3 -I -B -S "$script"
done
```
