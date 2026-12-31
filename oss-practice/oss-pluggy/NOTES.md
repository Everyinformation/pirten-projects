# pluggy 学习笔记（17/17）

## 解决什么问题

宿主程序想让多个插件参与同一个处理步骤，又不想在主流程中逐个导入、调用插件。pluggy 用**钩子（hook）**定义这样的扩展点。宿主声明钩子的名称和参数，插件各自提供实现，宿主只调用一次，由 pluggy 校验参数、安排执行顺序并收集结果。pytest、tox 和 devpi 都使用了这套机制。

### README 中的 `myhook` 为什么返回 `[-1, 3]`？

1. 宿主用 `HookspecMarker("myproject")` 标记 `MySpec.myhook(self, arg1, arg2)`，两个插件用 `HookimplMarker("myproject")` 标记同名实现。
2. 宿主创建 `pm = pluggy.PluginManager("myproject")`，用 `pm.add_hookspecs(MySpec)` 加入规范，再依次注册做加法的 `Plugin_1()` 和做减法的 `Plugin_2()`。管理器和两个标记器使用相同的项目名，才能识别彼此的标记。
3. 宿主调用 `pm.hook.myhook(arg1=1, arg2=2)`。普通实现默认按注册顺序的逆序执行，所以先得到 `1 - 2 = -1`，再得到 `1 + 2 = 3`。默认返回按执行顺序收集的列表，跳过 `None`。

## 公开 API 清单

以下 14 个名称均由 [`pluggy.__all__`](src/pluggy/__init__.py) 导出。表中省略 `pluggy.` 前缀。

| 名称 | 用途 |
| --- | --- |
| `PluginManager` | 管理一个项目的钩子规范和插件，提供调用入口 `pm.hook`。 |
| `HookspecMarker` | 创建宿主使用的装饰器 `@hookspec`，标记钩子规范。 |
| `HookimplMarker` | 创建插件使用的装饰器 `@hookimpl`，标记钩子实现。 |
| `HookspecOpts` | 描述规范选项的 `TypedDict`。 |
| `HookimplOpts` | 描述实现选项的 `TypedDict`。 |
| `HookRelay` | `pm.hook` 的类型，按属性名查找对应的钩子调用器。 |
| `HookCaller` | 单个钩子的调用器，如 `pm.hook.myhook`。直接调用时只接受关键字参数。 |
| `HookImpl` | 记录单个实现的函数、所属插件、参数名和选项。 |
| `Result` | 封装调用结果或异常，供旧式包装器和调用监控使用。`get_result()` 取值或重新抛出异常，`force_result()` 和 `force_exception()` 可改写结果。 |
| `PluginValidationError` | 插件校验失败，例如实现要求规范中没有的必填参数。`.plugin` 指向该插件。 |
| `HookCallError` | 调用出错，例如缺少某个实现需要的必填参数。 |
| `PluggyWarning` | pluggy 自定义警告的基类。 |
| `PluggyTeardownRaisedWarning` | 旧式包装器在 `yield` 后的收尾阶段抛出异常时发出的警告。 |
| `__version__` | 访问时从发行包元数据读取的版本号。 |

### PluginManager 方法速查

| 操作 | 方法 |
| --- | --- |
| 添加规范、检查仍未匹配规范的实现 | `add_hookspecs()`、`check_pending()` |
| 注册与注销插件 | `register()`、`unregister()` |
| 按名称禁用、查询与解除禁用 | `set_blocked()`、`is_blocked()`、`unblock()` |
| 查找插件、检查注册状态 | `get_plugin()`、`get_plugins()`、`has_plugin()`、`is_registered()` |
| 查询默认名称、实际注册名和名称与插件的对应关系 | `get_canonical_name()`、`get_name()`、`list_name_plugin()` |
| 从已安装包的入口点加载插件、查询发行包信息 | `load_setuptools_entrypoints()`、`list_plugin_distributions()`、`list_plugin_distinfo()` |
| 查看插件参与的钩子、取得排除指定插件的调用器 | `get_hookcallers()`、`subset_hook_caller()` |
| 解析标记选项，可在子类中重写 | `parse_hookspec_opts()`、`parse_hookimpl_opts()` |
| 监控与追踪调用 | `add_hookcall_monitoring()`、`enable_tracing()`，两者都返回撤销函数 |

### 标记选项与调用方式

- **规范**　`firstresult=True` 在第一个非 `None` 的结果出现时停止，返回该值，若没有则返回 `None`。`historic=True` 用 `HookCaller.call_historic()` 记录调用，给后来注册的实现重放，可用 `result_callback` 接收每个非 `None` 结果。两者互斥。`warn_on_impl` 和 `warn_on_impl_args` 分别针对整个实现和指定参数发出警告。
- **匹配与顺序**　实现默认按函数名匹配规范，`specname` 可指定其他名称。`optionalhook=True` 允许实现没有对应规范。`tryfirst`、`trylast` 让实现尽量提前或推后执行。
- **包装器**　`wrapper=True` 和旧式的 `hookwrapper=True` 都要求生成器恰好 `yield` 一次，在普通实现执行前后运行代码。前者在 `yield` 处接收返回值或抛出异常，后者接收 `Result`。两者互斥，历史钩子也不能使用包装器。
- **查看与临时调用**　`HookCaller.get_hookimpls()` 返回实现列表的副本，`is_historic()` 判断是否为历史钩子，`call_extra()` 让额外函数只参与当次普通调用。

源码中的 `HookSpec` 用来保存规范，`_multicall` 负责执行多个实现。它们属于内部实现，均未列入包顶层的 `__all__`。

## 第 2 步 · 最基本的钩子调用

[`examples_local/ex01_basic.py`](examples_local/ex01_basic.py) 从本仓库的 `src/` 导入 pluggy。`GreetingSpec` 声明 `greet` 钩子，`GreetingPlugin` 实现它。注册插件后，宿主调用 `pm.hook.greet(name="pluggy")`。

在仓库根目录运行 `python3 -B examples_local/ex01_basic.py`，实际输出如下。

```text
['你好，pluggy！']
```

这里只有一个插件返回问候语，默认调用仍会把结果收集到列表里，所以输出带有方括号。

## 第 3 步 · 优先查询自定义设置

[`examples_local/ex02_more.py`](examples_local/ex02_more.py) 先注册 `Overrides`，再注册 `Defaults`。宿主调用 `pm.hook.get_setting(key=key)` 时，`Overrides` 凭借 `@hookimpl(tryfirst=True)` 优先执行。规范上的 `@hookspec(firstresult=True)` 让调用在遇到第一个非 `None` 的结果时停止，直接返回该值。

在仓库根目录运行 `python3 -B examples_local/ex02_more.py`，实际输出如下。

```text
查询自定义设置 retries
retries = 0
查询自定义设置 timeout
查询默认设置 timeout
timeout = 30
查询自定义设置 color
查询默认设置 color
color = None
```

- `retries` 的自定义值是 `0`。虽然 `0` 在布尔判断中为假，它仍是有效结果，因此没有查询默认值 `3`。
- `timeout` 没有自定义值，继续查询默认设置，得到 `30`。
- `color` 在两个插件中都找不到，最终返回 `None`。

## 第 4 步 · 钩子调用的边界情况

[`examples_local/ex03_edge.py`](examples_local/ex03_edge.py) 添加规范后，用 `echo = pm.hook.echo` 取得调用器，先执行 `echo(text="pluggy")`，再注册原样返回 `text` 的插件。后续调用仍使用同一个调用器。

在仓库根目录运行 `python3 -B examples_local/ex03_edge.py`，实际输出如下。

```text
未注册插件 -> []
text='' -> ['']
text='你好，pluggy！\n第二行' -> ['你好，pluggy！\n第二行']
text=None -> []
UserWarning: Argument(s) 'text' which are declared in the hookspec cannot be found in this hook call
HookCallError: hook call must provide argument 'text'
```

- 只有规范、没有实现时，普通钩子返回空列表 `[]`。
- 注册插件后，空字符串会保留在结果列表中。中文、标点和换行也原样传递，输出中的 `\n` 表示换行符。
- 显式传入 `text=None` 时，插件会执行并返回 `None`。pluggy 收集结果时跳过 `None`，因此也得到 `[]`。
- 省略 `text` 时，pluggy 先因缺少规范中的必填参数发出 `UserWarning`。由于这个实现也需要 `text`，准备调用参数时又抛出 `HookCallError`。示例捕获并打印了两者。

## 第 5 步 · Markdown 文档发布前检查

[`examples_local/ex04_real.py`](examples_local/ex04_real.py) 用两个插件检查三篇内置的示例文档。`TitleCheck` 要求首行以井号加空格（`"# "`）开头，且标题去掉首尾空白后仍有内容。`TodoCheck` 列出所有包含大写 `TODO` 的行号。

宿主对每篇文档调用一次 `pm.hook.check_document(text=text)`。每个插件发现问题就返回提示，通过则返回 `None`。pluggy 默认收集所有非 `None` 的结果，因此宿主可以一次列出全部问题。以后增加检查规则，只需实现并注册新插件，汇总代码可以保持不变。

在仓库根目录运行 `python3 -B examples_local/ex04_real.py`，实际输出如下。

```text
[通过] guide.md
[需修改] install.md
  - 第 3 行仍有 TODO
[需修改] faq.md
  - 首行缺少一级标题
  - 第 2、4 行仍有 TODO
共检查 3 篇，2 篇需修改。
```

`faq.md` 同时触发两条规则。汇总按文档计数，所以它只算一篇需修改的文档。

## 第 9 步 · 用标准库和 pluggy 检查 CSV 库存表

[`examples_local/ex05_compose.py`](examples_local/ex05_compose.py) 用 `io.StringIO` 把内置的 CSV 文本当作文件读取。`csv.DictReader` 按表头将每行解析为字典，能正确保留带引号的商品名 `"便签,黄色"` 中的逗号。

宿主逐行把库存量和补货线转成整数，调用 `pm.hook.check_stock(quantity=int(row["quantity"]), minimum=int(row["minimum"]))`。

`NegativeStock` 用 `tryfirst=True` 优先检查负数。遇到负库存时，它返回字符串 `"数量异常"`，触发 `firstresult=True` 提前结束调用。其余商品由 `LowStock` 检查，只有库存量严格低于补货线才返回 `"需要补货"`。直尺的库存量正好等于补货线，两个插件都返回 `None`，宿主就标记为库存正常。最后用 `collections.Counter` 统计每种状态的商品数。

在仓库根目录运行 `python3 -B examples_local/ex05_compose.py`，实际输出如下。

```text
铅笔 -> 库存正常
便签,黄色 -> 需要补货
橡皮 -> 数量异常
直尺 -> 库存正常
汇总 库存正常 2 项，需要补货 1 项，数量异常 1 项
```

## 第 10 步 · 让晚注册的插件补收通知

[`examples_local/ex06_options.py`](examples_local/ex06_options.py) 模拟构建过程。编译和测试完成后，宿主才注册日志插件。下面三个选项让插件能补记前两个阶段，再接收打包通知。

- `@hookspec(historic=True)` 让 `stage_finished` 保存调用历史。宿主用 `finished = pm.hook.stage_finished` 取得调用器，再用 `finished.call_historic(kwargs={"stage": stage}, result_callback=entries.append)` 发送通知。注册新实现时，pluggy 按原顺序重放通知。
- `@hookimpl(specname="stage_finished")` 把插件方法 `format_entry` 绑定到 `stage_finished` 钩子。
- `result_callback=entries.append` 把每个非 `None` 返回值追加到日志列表，重放时也会调用这个回调。`call_historic()` 本身返回 `None`。

在仓库根目录运行 `python3 -B examples_local/ex06_options.py`，实际输出如下。

```text
插件注册前 []
插件注册后 ['编译完成', '测试完成']
收到新通知后 ['编译完成', '测试完成', '打包完成']
```

前两次打印之间只执行了 `pm.register(BuildLog())`。此时日志已有两条，说明插件注册时就收到了历史通知。

## 内部实现

在 [ex05](examples_local/ex05_compose.py) 中，`pm.hook.check_stock(quantity=-1, minimum=3)` 为什么只返回“数量异常”？**注册时，pluggy 已经为每个钩子排好了实现顺序。调用时，它只遍历这个钩子的实现，按需传参，并根据返回值决定是否继续。**

### 关键数据结构

| 对象或字段 | 保存的内容 | 在调用中的作用 |
| --- | --- | --- |
| [`PluginManager._name2plugin`](src/pluggy/_manager.py#L158) | 注册名到插件对象的字典。值为 `None` 表示名称已被禁用。 | 管理注册、查重和注销。按名称查找用字典，按对象反查名称要遍历字典。 |
| [`HookRelay`](src/pluggy/_caller.py#L33) | `pm.hook` 的实例字典按钩子名保存 `HookCaller`。 | 访问 `pm.hook.check_stock` 就能取到对应的调用器。 |
| [`HookCaller`](src/pluggy/_caller.py#L56) | 每个钩子有一份可选的 `spec`、一个有序列表 `_hookimpls` 和可选的 `_call_history`。 | 同一钩子的实现共享规范和调用策略。 |
| [`HookSpec`](src/pluggy/_decorators.py#L332) | 规范函数、参数名、默认值映射 `kwargdefaults` 和规范选项。 | 用于校验实现、补齐默认值和选择返回方式。 |
| [`HookImpl`](src/pluggy/_impl.py#L26) | 单个实现的可调用对象、所属插件、参数名和优先级等选项。 | 执行时直接取出函数和所需参数，省去重复解析签名的工作。 |

### 从装饰器到注册表

1. [两个标记器](src/pluggy/_decorators.py) 用 `setattr` 把选项字典挂到函数上，再返回原函数。以项目名 `inventory` 为例，属性名分别是 `inventory_spec` 和 `inventory_impl`。
2. [`add_hookspecs()`](src/pluggy/_manager.py#L355) 和 [`register()`](src/pluggy/_manager.py#L183) 用 `dir()` 枚举属性名。默认的 [`_static_hook_attr()`](src/pluggy/_manager.py#L64) 通过静态查找跳过 `property` 等描述符，避免扫描时执行属性代码。实现优先按 `specname` 匹配，否则用属性名。
3. `register()` 先收集候选实现，针对已有规范调用 [`_verify_hook()`](src/pluggy/_manager.py#L442)。它用集合差检查实现的必填参数名是否都在规范的必填或带默认值的参数名中。因此 `NegativeStock` 可以只接收 `quantity`。若多要求一个规范中没有的必填参数，就会在写入注册表前抛出 `PluginValidationError`。
4. 检查通过后，管理器写入注册表，再把每个实现加入对应的调用器。也可以先注册实现，后添加规范，此时 `add_hookspecs()` 会补做校验。`check_pending()` 用来找出仍无规范且未标记 `optionalhook` 的公开钩子实现。

### 实现顺序如何确定

[`_add_hookimpl()`](src/pluggy/_caller.py#L127) 找到第一个包装器的位置，把列表分成普通实现和包装器两段。每段内，`trylast` 插到段首，`tryfirst` 插到段尾，默认实现插到该段已有的 `tryfirst` 实现之前。执行时从右向左遍历。

```text
列表从左到右    普通实现 [trylast, 默认, tryfirst]    包装器 [trylast, 默认, tryfirst]
进入顺序        包装器   [tryfirst, 默认, trylast]    普通实现 [tryfirst, 默认, trylast]
```

因此，同一段中多个默认实现或多个 `tryfirst` 实现都按注册逆序进入，多个 `trylast` 实现则按注册顺序进入。ex05 先注册 `NegativeStock`，再注册 `LowStock`，实际存储顺序是 `[LowStock, NegativeStock]`，执行时先检查负数。

### 一次调用怎样得到结果

普通调用沿着 [`HookCaller.__call__()`](src/pluggy/_caller.py#L181) → [`PluginManager._hookexec()`](src/pluggy/_manager.py#L172) → [`_multicall()`](src/pluggy/_execution.py#L89) 执行。`_hookexec()` 转发给 `_inner_hookexec`，默认指向 `_multicall`。调用监控可以在这里加入前后回调。

- **准备参数和实现列表。** 调用器先合并规范默认值与调用方的关键字参数，显式传入的值优先。缺少规范中的必填参数会发出警告。调用器还会浅拷贝 `_hookimpls`，保证本轮遍历的成员固定，插件在执行中注册的新实现从下次普通调用开始参与。
- **按实现取参。** [`varnames()`](src/pluggy/_decorators.py#L248) 预先从函数代码对象和默认值中提取参数名，去掉已绑定的首参，忽略仅限关键字的参数。`_multicall()` 按 `argnames` 的顺序组装位置参数，缺值时抛出 `HookCallError`。对带默认值的 `kwargnames`，只把调用参数中存在的项作为关键字参数传给实现。
- **收集结果。** 普通实现返回的值只要满足 `res is not None` 就会加入结果列表，`0` 和空字符串也会保留。启用 `firstresult` 时，找到第一个这样的值便停止执行后续普通实现，返回单值，全部未命中则返回 `None`。

| ex05 的输入 `(quantity, minimum)` | `NegativeStock` | `LowStock` | 钩子返回值 |
| --- | --- | --- | --- |
| `(-1, 3)` | 数量异常 | 跳过 | `"数量异常"` |
| `(2, 5)` | `None` | 需要补货 | `"需要补货"` |
| `(4, 4)` | `None` | `None` | `None`，由宿主显示为“库存正常” |

### 包装器如何处理结果和异常

`_multicall()` 用列表 `teardowns` 作为栈。每个包装器先用 `next()` 执行到第一次 `yield`，再入栈。即使普通实现提前返回或抛出异常，`finally` 也会按进入的逆序恢复已暂停的包装器。

```text
外层进入 → 内层进入 → 普通实现 → 内层收尾 → 外层收尾
```

新式包装器通过 `send(result)` 收到结果，或通过 `throw(exception)` 在暂停处收到异常。生成器的返回值会成为传给外层的新结果。旧式包装器由 [`run_old_style_hookwrapper()`](src/pluggy/_execution.py#L27) 适配，收到封装结果或异常及回溯信息的 [`Result`](src/pluggy/_result.py#L25)。收尾结束后，仍未处理的异常会向调用方抛出。

### 历史调用为什么能重放

在 [ex06](examples_local/ex06_options.py) 中，`historic=True` 让调用器把 `_call_history` 从 `None` 初始化为空列表。[`call_historic()`](src/pluggy/_caller.py#L201) 先追加 `(kwargs, result_callback)`，再调用已有实现。注册新实现时，[`_maybe_apply_history()`](src/pluggy/_caller.py#L264) 按记录顺序逐条执行，每次只传入新实现，并把非 `None` 结果交给该条记录的回调。已有插件不会重复收到旧通知。

这也解释了两处开销。一个钩子有 `n` 个实现时，插入单个实现最坏需要 O(n) 时间，普通调用即使提前结束也要花 O(n) 时间和空间复制引用。若历史钩子已记录 `h` 次调用，新增一个实现会触发 `h` 次重放，历史列表还会持续持有参数和回调的引用。

## 第 13 步 · 中文钩子与 Unicode 文本

[`examples_local/ex07_unicode.py`](examples_local/ex07_unicode.py) 使用中文项目名 `文本预览`，通过 `pm.hook.预览(文本=sample)` 把同一段字符串传给两个插件。`OriginalText` 通过 `tryfirst=True` 先返回 `("原文", 文本)`，`NormalizedText` 返回 `("NFC", unicodedata.normalize("NFC", 文本))`。宿主遍历钩子返回的列表，将每个元组解包为 `label` 和 `text`，再打印文本和码位。

在仓库根目录运行 `python3 -B examples_local/ex07_unicode.py`，实际输出如下。

```text
原文（11 个码位）你好，𠮷🌏 Café
U+4F60 U+597D U+FF0C U+20BB7 U+1F30F U+0020 U+0043 U+0061 U+0066 U+0065 U+0301
NFC（10 个码位）你好，𠮷🌏 Café
U+4F60 U+597D U+FF0C U+20BB7 U+1F30F U+0020 U+0043 U+0061 U+0066 U+00E9
```

两行文本看起来一样，但原文末尾的 `e`（U+0065）和组合重音符（U+0301）占两个码位。NFC 将它们合成 `é`（U+00E9），所以 `len()` 从 11 变为 10。生僻字 `𠮷`（U+20BB7）和表情符号 `🌏`（U+1F30F）在两份结果中都保持不变。pluggy 原样传递字符串，是否规范化由插件决定。

## 常见坑

| 现象 | 原因与处理 |
| --- | --- |
| 插件注册成功，调用时却没有结果 | 像 [ex01](examples_local/ex01_basic.py) 一样给管理器和两个标记器传入同一个 `PROJECT`。用 `pm.hook.greet.get_hookimpls()` 查看实际匹配的实现。若实现名与规范名不同，像 [ex06](examples_local/ex06_options.py) 一样设置 `specname`。 |
| 自定义值 `0` 被默认值覆盖 | [ex02](examples_local/ex02_more.py) 的 `firstresult=True` 会保留 `0`。宿主判断是否需要回退时用 `value is None`，用 `value or default` 会误丢 `0`、`False` 和空字符串。 |
| 调用钩子时报参数错误 | [ex03](examples_local/ex03_edge.py) 应写 `echo(text="x")`。传位置参数 `echo("x")` 会触发 `TypeError`。省略参数 `echo()` 会先警告，再因实现需要 `text` 而抛出 `HookCallError`。显式传入 `text=None` 则会执行插件。 |
| 预期收到多条提示，却只收到一条 | [ex04](examples_local/ex04_real.py) 用默认模式收集全部非 `None` 结果。[ex05](examples_local/ex05_compose.py) 用 `firstresult=True` 选出单个状态。需要完整报告时保留默认模式。 |
| 负库存被标成“需要补货” | [ex05](examples_local/ex05_compose.py) 的两项规则都能匹配负数。普通实现默认后注册先执行，所以要给负数检查加 `tryfirst=True`，让它先返回“数量异常”。 |
| 历史钩子返回 `None`，日志却有内容 | [ex06](examples_local/ex06_options.py) 的 `call_historic()` 通过 `result_callback` 交付结果。晚注册时也会调用原回调，避免在 `register()` 后手动补发相同通知。 |
| 文本看起来相同，比较却不相等 | [ex07](examples_local/ex07_unicode.py) 中的 `"e\u0301"` 和 `"é"` 码位不同。需要按 Unicode 规范等价性比较时，先对两边做 NFC 规范化。 |

## 第 16 步 · 本地测试与示例运行汇总

使用 Python 3.12.3 离线运行，已确认测试和示例均从本仓库的 `src/pluggy/` 导入。**41 个本地测试和 7 个示例全部通过，无需修复。**

| 范围 | 结果 | 核对内容 |
| --- | --- | --- |
| [`test_local.py`](test_local.py) | 41/41 通过 | 0 失败、0 错误、0 跳过。按 `unittest` 测试方法计数，包含参数化子用例。 |
| [`examples_local/`](examples_local/) 中的 ex01 至 ex07 | 7/7 通过 | 每个示例退出码均为 0，标准错误为空，标准输出与上文对应记录逐字节一致。 |

ex03 会主动省略必填参数，捕获并打印 `UserWarning` 和 `HookCallError`。这两行是预期输出。

在仓库根目录可用以下命令复跑。

```bash
python3 -I -B -S -m unittest discover -v
for example in examples_local/*.py; do
    python3 -I -B -S "$example" || exit 1
done
```

## 总结与适用场景

**当主流程稳定、扩展规则经常增减时，pluggy 能让宿主只维护一套调用约定。** 以 [文档检查器](examples_local/ex04_real.py) 为例，宿主负责遍历文档和汇总问题。要增加“检查失效的文内链接”这条规则，只需实现并注册另一个 `check_document(text)` 插件，原有的检查和汇总代码都可以保留。

### 按宿主需要的结果选择钩子

| 适用场景 | 选择 | 设计要点 |
| --- | --- | --- |
| 文档校验、生成多种文本预览 | 默认钩子，见 [ex04](examples_local/ex04_real.py) 和 [ex07](examples_local/ex07_unicode.py) | 每个实现独立处理同一份输入。宿主收到所有非 `None` 结果组成的列表，约定好每项的结构。 |
| 分层读取配置、为商品选定一个库存状态 | `firstresult=True`，见 [ex02](examples_local/ex02_more.py) 和 [ex05](examples_local/ex05_compose.py) | 先明确哪条规则优先。实现返回 `None` 让后续规则继续，宿主负责处理所有规则都未命中的情况。 |
| 日志插件需要补收启动或构建通知 | `historic=True`，见 [ex06](examples_local/ex06_options.py) | 用 `call_historic()` 发送通知。历史记录会保留参数和回调，适合数量有限的事件。 |
| 统计一次钩子调用的总耗时、统一处理结果 | 普通钩子上的 `wrapper=True` | 在 `yield` 前开始计时，在 `finally` 中记录耗时。只做计时时，记得返回 `yield` 收到的结果。 |

### 选用前要确认的边界

- **步骤之间是否依赖前一步的输出？** pluggy 不会自动把一个实现的返回值传给下一个实现。像“解析 → 转换 → 写出”这样的固定流程，用宿主函数显式串联更清楚。
- **插件失败后是否必须继续？** 普通实现抛出异常会中断后续实现。像 ex04 这样需要收集全部问题时，把预期的校验问题作为返回值，给执行故障保留异常通道。
- **插件是否可信？** 插件与宿主在同一进程内执行。若需要隔离不受信任的代码或限制资源使用，还需要独立的隔离机制。

### 最终测试结果

使用本仓库的 `src/pluggy/` 复跑 [本地测试](test_local.py)，41 个测试全部通过，0 失败、0 错误、0 跳过。离线环境未安装 `pytest`，[仓库自带的测试](testing/) 未能运行，未计入上述总数。
