# Jinja 学习笔记 · 第 1 步

## Jinja 解决什么问题

当多个页面共用布局、只有数据和局部内容不同时，在 Python 里逐段拼接 HTML 会让业务逻辑和排版混在一起。Jinja 是一个 Python 模板引擎。应用准备数据，模板描述如何展示，渲染后得到 HTML 或其他文本。

[README](README.md) 中的成员列表页用 `extends` 继承基础布局，用 `block` 填入标题和正文，再用 `for` 遍历列表。模板还可以用 `include` 复用片段，用 `macro` 和 `import` 定义并复用带参数的组件。

默认语法中，`{{ ... }}` 输出表达式，`{% ... %}` 写控制语句，`{# ... #}` 写注释。过滤器处理值，如 `{{ title|upper }}`。测试判断条件，如 `{% if title is defined %}`。

## 从环境到渲染结果

`Environment` 保存共享配置并负责加载、编译模板。`Template` 是编译好的模板，同一个实例可以用不同数据多次渲染。

```python
from jinja2 import DictLoader, Environment, select_autoescape

env = Environment(
    loader=DictLoader({"title.html": "<h1>{{ title }}</h1>"}),
    autoescape=select_autoescape(),
)
template = env.get_template("title.html")
assert template.render(title="A & B") == "<h1>A &amp; B</h1>"
```

普通环境默认关闭自动转义。上例的 `select_autoescape()` 默认对 `.html`、`.htm`、`.xml` 文件及无名字符串模板启用转义，因此标题中的 `&` 会变成 `&amp;`。自动转义处理插入的数据。若模板本身来自不可信来源，可用沙箱限制它能访问的属性和调用的函数。

## 顶层公开 API

按 [`src/jinja2/__init__.py`](src/jinja2/__init__.py) 显式重导出的 31 个名称整理，均可通过 `from jinja2 import ...` 导入。

| 用途 | 名称 | 作用 |
| --- | --- | --- |
| 核心对象 | `Environment`、`Template` | 管理环境，创建和渲染模板 |
| 自定义加载器 | `BaseLoader` | 实现 `get_source()`，返回源码、文件名和更新检查函数 |
| 文件与包 | `FileSystemLoader`、`PackageLoader` | 从文件系统目录或 Python 包中查找模板 |
| 内存与回调 | `DictLoader`、`FunctionLoader` | 从名称到源码的映射或自定义函数读取模板 |
| 组合加载器 | `ChoiceLoader`、`PrefixLoader` | 按顺序尝试多个加载器，或按模板名前缀选择加载器 |
| 预编译模板 | `ModuleLoader` | 加载 `Environment.compile_templates()` 生成的模块 |
| 字节码缓存 | `BytecodeCache`、`FileSystemBytecodeCache`、`MemcachedBytecodeCache` | 缓存基类及文件系统、Memcached 实现，用于复用编译结果 |
| 缺失变量 | `Undefined`、`StrictUndefined` | 默认类型打印为空串、布尔值为假，严格类型在打印、迭代或判断真假时抛错 |
| 调试与链式访问 | `DebugUndefined`、`ChainableUndefined` | 前者打印调试提示，后者允许继续取属性或下标 |
| 未定义值工具 | `make_logging_undefined`、`is_undefined` | 创建带日志的未定义值类，或检查对象是否为未定义值 |
| 装饰器 | `pass_context`、`pass_eval_context`、`pass_environment` | 调用函数、过滤器或测试时，将渲染上下文、求值上下文或环境作为首个参数传入 |
| 转义策略 | `select_autoescape` | 生成按模板名决定是否自动转义的函数 |
| 缓存清理 | `clear_caches` | 清理直接构造模板时的共享环境缓存和词法分析器缓存，保留各环境的模板缓存和外部字节码缓存 |
| 异常基类 | `TemplateError` | 所有 Jinja 模板异常的共同基类 |
| 查找失败 | `TemplateNotFound`、`TemplatesNotFound` | 指定模板不存在，或所有候选模板均未找到 |
| 解析与编译失败 | `TemplateSyntaxError`、`TemplateAssertionError` | 语法错误或编译期检查失败，可查看模板名和行号 |
| 运行失败 | `TemplateRuntimeError`、`UndefinedError` | 渲染期间的错误，包括对未定义值执行不支持的操作 |

## 核心对象的常用接口

两个类都定义在 [`environment.py`](src/jinja2/environment.py)。建议在加载第一个模板前完成环境配置。

创建 `Environment` 时，可用 `undefined=StrictUndefined` 让缺失变量在输出时报错。按名称加载模板时，`cache_size` 控制内存中缓存的模板数量（默认 400），`auto_reload` 控制是否检查源文件更新（默认开启），`bytecode_cache` 可另行配置以复用字节码。

| 对象 | 接口 | 用法 |
| --- | --- | --- |
| `Environment` | `from_string(source)`、`get_template(name)` | 从字符串编译，或通过配置的 `loader` 按名称加载，均返回 `Template` |
| `Environment` | `select_template(names)`、`get_or_select_template(...)`、`list_templates()` | 按顺序选取首个可用模板、兼容单名和候选列表、列举加载器支持的模板 |
| `Environment` | `filters`、`tests`、`globals`、`policies` | 注册过滤器、测试和全局对象，调整运行策略 |
| `Environment` | `add_extension()`、`overlay()` | 添加扩展，或创建覆盖部分设置且具有独立模板缓存的环境 |
| `Environment` | `lex()`、`parse()`、`compile()` | 分别获取词法单元、抽象语法树和 Python 代码对象。调用 `env.compile(source, raw=True)` 可查看生成的 Python 源码 |
| `Environment` | `compile_expression()`、`compile_templates()` | 将单个表达式编译为可调用对象，或批量预编译模板到目录或 ZIP 文件 |
| `Template` | `Template(source)`、`render(...)` | 可直接从字符串创建模板，内部会复用同配置的临时环境。渲染时传入字典或关键字参数，返回完整字符串 |
| `Template` | `generate(...)`、`stream(...)` | 前者逐段产出字符串，后者返回支持缓冲和 `dump()` 的模板流 |
| `Template` | `render_async(...)`、`generate_async(...)` | 设置 `enable_async=True` 后，用 `await` 获取完整结果，或用 `async for` 逐段读取 |
| `Template` | `module`、`make_module()`、`make_module_async()` | 从 Python 访问模板导出的宏和变量。`module` 缓存结果且仅支持同步模式，后两个方法每次重新求值 |

## 常用子模块入口

| 模块 | 接口 | 用途 |
| --- | --- | --- |
| [`jinja2.sandbox`](src/jinja2/sandbox.py) | `SandboxedEnvironment`、`ImmutableSandboxedEnvironment` | 限制属性访问与调用，后者还限制修改常见可变容器 |
| [`jinja2.nativetypes`](src/jinja2/nativetypes.py) | `NativeEnvironment`、`NativeTemplate` | 渲染结果可保留为数字、列表等 Python 原生值 |
| [`jinja2.ext`](src/jinja2/ext.py) | `Extension`、`i18n`、`do`、`loopcontrols`、`debug` | 自定义标签，或启用国际化、表达式语句、循环控制、调试扩展 |
| [`jinja2.meta`](src/jinja2/meta.py) | `find_undeclared_variables()`、`find_referenced_templates()` | 分析 `env.parse(source)` 返回的语法树，查找可能从上下文读取的变量及引用的模板 |
| [`jinja2.exceptions`](src/jinja2/exceptions.py) | `SecurityError`、`FilterArgumentError` | 分别表示沙箱限制和过滤器参数错误 |

## 第 2 步 · 最基本的模板渲染

[`examples_local/ex01_basic.py`](examples_local/ex01_basic.py) 用 `Template("Hello, {{ name }}!")` 创建模板，再用 `render(name="Jinja")` 将变量 `name` 替换为传入的值。

在项目根目录运行 `python3 -B examples_local/ex01_basic.py`。本次运行使用当前项目的 `src/jinja2/` 和同级项目的 `../oss-markupsafe/src/markupsafe/`。

实际输出

```text
Hello, Jinja!
```

## 第 3 步 · 按模板名选择自动转义策略

[`examples_local/ex02_more.py`](examples_local/ex02_more.py) 用 `Environment(loader=DictLoader(templates), autoescape=...)` 管理两个内存模板。通过 `env.get_template(name)` 按名称加载模板，再把同一个字符串 `A & B <C>` 传给 `render(message=...)`。

`select_autoescape(enabled_extensions=("html",), default=False)` 对以 `.html` 结尾的模板开启自动转义，其他具名模板默认关闭。HTML 模板保留了自身的 `<p>` 标签，只转义插入值中的 `&`、`<` 和 `>`。纯文本模板原样输出该值。

在项目根目录运行 `python3 -B examples_local/ex02_more.py`，两项输出断言均通过。

实际输出

```text
note.html -> <p>A &amp; B &lt;C&gt;</p>
note.txt  -> A & B <C>
```

## 第 4 步 · 空输入、缺失变量与语法错误

[`examples_local/ex03_edge.py`](examples_local/ex03_edge.py) 用 `!r` 显示字符串的引号，让空字符串 `''` 在输出中清晰可见。

- 空模板渲染为 `''`。默认环境下，直接输出未提供的变量 `{{ item }}` 也得到 `''`。
- 设置 `undefined=StrictUndefined` 后，`render(item="")` 仍然成功。省略 `item` 时，`render()` 在输出该变量时抛出 `UndefinedError`。
- 第二行的 `{{ item` 缺少结束符 `}}`，`from_string()` 在创建模板时就抛出 `TemplateSyntaxError`。异常的 `lineno` 指向第 2 行。

在项目根目录运行 `python3 -B examples_local/ex03_edge.py`，五种情况均符合预期。

实际输出

```text
空模板 -> ''
默认模式，缺少 item -> ''
严格模式，item 为空字符串 -> ''
严格模式，缺少 item -> UndefinedError: 'item' is undefined
表达式未闭合 -> TemplateSyntaxError（第 2 行）: unexpected end of template, expected 'end of print statement'.
```

## 第 5 步 · 生成文具补货报告

[`examples_local/ex04_real.py`](examples_local/ex04_real.py) 根据虚构库存生成可嵌入网页的 HTML 片段。Python 函数 `restock_rows()` 筛出库存低于目标的商品，并用目标库存减去现有库存。中性笔需补 8 件，文件夹需补 3 件，便签纸已达目标，跳过。

模板用 `for` 展示明细，用 `length` 和 `sum(attribute="quantity")` 汇总种类与件数。清单为空时，`for` 的 `else` 分支显示“库存充足，无需补货。”，`if rows` 隐藏汇总。环境启用 `autoescape=True`，商品名中的 `&` 自动转义为 `&amp;`。

在项目根目录运行 `python3 -B examples_local/ex04_real.py`，商品筛选、字符转义、数量汇总和空清单提示四项断言均通过。

实际输出

```html
<section>
  <h2>文具补货清单</h2>
  <ul>
    <li>蓝色中性笔：库存 4 件，需补 8 件</li>
    <li>文件夹（黑 &amp; 白）：库存 2 件，需补 3 件</li>
  </ul>
  <p>共 2 种，合计补货 11 件。</p>
</section>
```

## 第 9 步 · 用标准库和 Jinja 生成补货单

[`examples_local/ex05_compose.py`](examples_local/ex05_compose.py) 用 `io.StringIO` 将虚构的 CSV 文本交给 `csv.DictReader` 逐行读取。带引号的商品名 `"文件夹, A4"` 含有逗号，解析后仍是一个字段。

Python 按库存缺口计算补货量，跳过库存充足的商品，并用 `decimal.Decimal` 从单价字符串直接计算小计。Jinja 用 `loop.index` 编号，用 `sum(attribute="subtotal")` 汇总金额，自定义过滤器 `money` 统一显示两位小数。

在项目根目录运行 `python3 -B examples_local/ex05_compose.py`，商品筛选、含逗号的商品明细和总金额三项断言均通过。

实际输出

```text
文具补货单
1. 蓝色中性笔 × 8 件，小计 20.00 元
2. 文件夹, A4 × 3 件，小计 12.60 元
合计 32.60 元
```

## 第 10 步 · 控制模板缩进与换行

[`examples_local/ex06_options.py`](examples_local/ex06_options.py) 用 `Environment.overlay()` 逐次创建新环境。每行输出中的 `+` 表示在上一组配置上再改一个选项。用 `!r` 显示渲染结果，方便看清空格和换行符。

| 选项 | 本例中的效果 |
| --- | --- |
| `lstrip_blocks=True` | 去掉 `{% if %}` 和 `{% endif %}` 前的两个空格，保留空行和清单项的缩进。 |
| `trim_blocks=True` | 去掉每个控制标签后紧跟的第一个换行，消除标签所在的空行。 |
| `keep_trailing_newline=True` | 保留模板原有的末尾换行，默认会去掉一个。 |
| `newline_sequence="\r\n"` | 将模板中的换行统一为 CRLF，包括刚保留的末尾换行。 |

在项目根目录运行 `python3 -B examples_local/ex06_options.py`，五组输出均通过逐字符比对。

实际输出

```text
默认 -> '清单\n  \n  - 铅笔\n  \n结束'
+ lstrip_blocks -> '清单\n\n  - 铅笔\n\n结束'
+ trim_blocks -> '清单\n  - 铅笔\n结束'
+ keep_trailing_newline -> '清单\n  - 铅笔\n结束\n'
+ newline_sequence=CRLF -> '清单\r\n  - 铅笔\r\n结束\r\n'
```

## 内部实现

Jinja 把模板编译成 Python 函数。模板结构固定的部分可以在编译时算好，每次渲染只需创建新的上下文，再执行这些函数。下面沿着普通同步环境中的一次 `get_template("item.html")` 和 `render(item="a & b")` 看这个过程。模板由 `DictLoader` 提供，环境用 `select_autoescape()` 开启 HTML 转义。

```jinja
<p>{{ item|upper }} × {{ 2 + 3 * 4 }}</p>
```

### 1. 加载模板与复用编译结果

[`Environment._load_template()`](src/jinja2/environment.py#L956) 先查内存中的模板对象。需要重新加载时，[`BaseLoader.load()`](src/jinja2/loaders.py#L108) 调用 `get_source()` 取得源码、文件名和更新检查函数，再尝试读取可选的字节码缓存。

| 缓存 | 保存的数据 | 复用条件 |
| --- | --- | --- |
| 环境的模板缓存 | 以 `(weakref.ref(loader), name)` 为键，保存可直接渲染的 `Template` | 命中后，若开启了自动重载，还需确认 `template.is_up_to_date` 为真 |
| [字节码缓存](src/jinja2/bccache.py#L44) | `Bucket` 保存缓存键、源码校验值和 Python 代码对象 | 按模板名和可选文件名定位缓存，读取时检查版本标记与源码校验值。有效时跳过解析和编译 |

正数容量的 [`LRUCache`](src/jinja2/utils.py#L432) 用字典保存对象，用双端队列 `deque` 记录访问顺序。命中时把键移到队尾，满容量插入新键时从队首淘汰最久未用的键。字典查找平均为 O(1)，从队列中间移除旧键最坏为 O(n)，其中 n 是缓存中的键数。

本地验证中，连续两次按名称加载返回同一个模板对象。修改 [`DictLoader`](src/jinja2/loaders.py#L432) 字典中的源码后，默认开启的自动重载会在下次加载时检测到变化。[`from_string()`](src/jinja2/environment.py#L1089) 直接编译传入的源码，每次都创建新模板。

### 2. 从字符到抽象语法树

1. **分词**时，[`Environment._tokenize()`](src/jinja2/environment.py#L660) 先让扩展预处理源码，再由 [`Lexer.tokeniter()`](src/jinja2/lexer.py#L669) 按当前状态的正则规则扫描。状态栈区分普通文本、变量和语句块，另一个栈记录待闭合的括号，避免把表达式里的右括号误当作标签结尾。第 10 步的缩进与换行选项也在词法分析阶段生效。
2. **构造词法单元流**时，`Lexer.wrap()` 跳过注释等内容，转换数字等字面量，生成 `Token(lineno, type, value)`。[`TokenStream`](src/jinja2/lexer.py#L319) 用 `current` 保存当前词法单元，用 `deque` 暂存回退的单元，使解析器可以预看下一项。扩展还可以用 `filter_stream()` 处理这个流。
3. 解析器采用**递归下降**算法。[`Parser.subparse()`](src/jinja2/parser.py#L990) 把连续文本和输出表达式收进同一个 `Output` 节点。遇到 `if`、`for` 等语句时，解析器递归读取子块，直到相应的结束标签。表达式按优先级分层解析，乘法比加法结合得更紧。

对上面的模板调用 `env.parse(source)`，得到的 [`nodes.Template`](src/jinja2/nodes.py#L294) 是语法树根节点。省略行号等字段后，结构如下。

```text
Template
└─ Output
   ├─ TemplateData("<p>")
   ├─ Filter(node=Name("item"), name="upper")
   ├─ TemplateData(" × ")
   ├─ Add(Const(2), Mul(Const(3), Const(4)))
   └─ TemplateData("</p>")
```

### 3. 分析作用域并生成 Python 代码

[`CodeGenerator`](src/jinja2/compiler.py#L298) 通过 [`NodeVisitor`](src/jinja2/visitor.py#L16) 按节点类型调用 `visit_Template()`、`visit_Output()` 等方法。编译器用 `Frame` 保存当前作用域的求值设置、符号表和输出缓冲信息。[`Symbols`](src/jinja2/idtracking.py#L33) 用三个容器跟踪名字。

| 字段 | 用途 |
| --- | --- |
| `refs` 字典 | 将模板变量映射到带作用域层级的 Python 局部名，如 `item` 对应 `l_0_item` |
| `loads` 字典 | 记录局部名如何取得初值，如从上下文查找、引用外层变量或接收参数 |
| `stores` 集合 | 记录当前作用域写入的名字，供分支合并和收集局部变量使用 |

[`Optimizer`](src/jinja2/optimizer.py#L27) 尝试把可预先求值的表达式替换成常量节点。生成输出时，[`visit_Output()`](src/jinja2/compiler.py#L1497) 还会尝试直接求出每个子节点的常量值，并合并相邻的静态片段。这里算式得到 `14`，与前后的文本合并，而 `item` 要等渲染时才能确定。

用 `env.compile(source, name="item.html", raw=True)` 可查看生成的 Python 源码。下面摘录本地生成的 `root` 函数中的三条输出语句，其中 `t_1` 指向 `environment.filters["upper"]`。

```python
yield '<p>'
yield escape(t_1((undefined(name='item') if l_0_item is missing else l_0_item)))
yield ' × 14</p>'
```

默认情况下，[`Environment.compile()`](src/jinja2/environment.py#L731) 继续调用 Python 内置的 `compile()` 得到代码对象。[`Template.from_code()`](src/jinja2/environment.py#L1214) 在独立的命名空间里执行该对象，取出 `root` 作为 `root_render_func`，同时保存块函数表 `blocks` 和行号映射 `debug_info`。

### 4. 运行时查找变量、选择块并输出

- 每次渲染都创建新的上下文，用于**查找变量**。[`new_context()`](src/jinja2/runtime.py#L93) 将全局变量和本次渲染参数合入 `Context.parent`，同名时渲染参数优先。`resolve_or_missing()` 先查 `Context.vars`，再查 `parent`。两处都没有才返回哨兵对象 `missing`。生成的代码据此创建环境指定的未定义值，因此能区分缺失变量和显式传入的 `None`。
- **模板继承**依靠块函数的排列顺序。[`Context.blocks`](src/jinja2/runtime.py#L184) 将块名映射到函数列表。遇到 [`extends`](src/jinja2/compiler.py#L994) 时，将父模板的同名块函数追加到列表末尾，再由父模板的根函数生成布局。渲染块时先调用列表首项，`super()` 沿列表找到下一层实现。
- 第 9 步的**循环**使用了 `loop.index`，编译器会生成 [`LoopContext`](src/jinja2/runtime.py#L394) 来跟踪迭代位置。`loop.last` 只需向前看一项并缓存它。对没有长度的生成器，读取 `loop.length` 则会把剩余元素收集成列表，占用额外内存。
- 生成**输出**时，上例中的 `upper` 先将商品名转成大写，`escape` 再转义其中的 `&`。[`generate()`](src/jinja2/environment.py#L1323) 逐段交付结果，[`render()`](src/jinja2/environment.py#L1272) 用 `environment.concat` 拼接所有片段。发生运行时异常时，[`debug.py`](src/jinja2/debug.py#L14) 利用行号映射把生成代码的位置还原为模板中的位置。

本地运行 `template.render(item="a & b")` 得到 `<p>A &amp; B × 14</p>`。三个片段中，只有中间一段依赖本次传入的商品名。

## 第 13 步 · 中文变量名与 Unicode 长度

[`examples_local/ex07_unicode.py`](examples_local/ex07_unicode.py) 用 `render(文本=text)` 传入字符串。模板用 `{% set 规范文本 = 文本|nfc %}` 保存规范化结果。这里的 `nfc` 是自定义过滤器，调用标准库的 `unicodedata.normalize("NFC", text)`。

Jinja 的 [`length` 过滤器](src/jinja2/filters.py#L1834) 直接调用 Python 的 `len()`。对字符串，它统计 Unicode 码位数，和屏幕上看到的字符数可能不同。箭头左右分别显示 NFC 规范化前后的文本和码位数。

- `👩‍💻` 通常显示为一个表情，由 `👩`、零宽连接符（U+200D）和 `💻` 三个码位组成。NFC 保留这三个码位。
- `e\u0301` 由字母 `e` 和组合重音符（U+0301）组成。NFC 将它们合成为 `é`（U+00E9），长度从 2 变为 1。

在项目根目录运行 `python3 -B examples_local/ex07_unicode.py`，四组断言均通过。

实际输出

```text
中文：铅笔（2）→ 铅笔（2）
单个表情：📚（1）→ 📚（1）
组合表情：👩‍💻（3）→ 👩‍💻（3）
组合重音：é（2）→ é（1）
```
