# six 1.16.0 阅读笔记

## 历史背景

Python 3 于 2008 年发布，改变了文本与字节的表示方式、字典的遍历接口和部分标准库的组织方式。在 Python 2 和 Python 3 并行使用的年代，库的维护者需要让同一份源码在两代解释器上运行。six 的名字取自 2 × 3 = 6，它把常见的版本判断集中在一个 `six.py` 文件里。

例如，Python 2 的 `str` 存放字节，Python 3 的 `str` 表示文本。调用方用 `six.text_type` 表达“文本类型”，就能在两个版本中保留相同的含义。Python 2 于 2020 年结束官方支持，如今仍可在维护旧项目和阅读迁移代码时见到这些接口。

## 公开 API 分类

### 版本判断与类型别名

`six.PY2`、`six.PY3` 判断主版本，`six.PY34` 表示版本至少为 3.4。`six.MAXSIZE` 表示容器长度可表示的最大值。

| 接口 | Python 2 | Python 3 |
| --- | --- | --- |
| `six.text_type` | `unicode` | `str` |
| `six.binary_type` | `str` | `bytes` |
| `six.string_types` | `(basestring,)` | `(str,)` |
| `six.integer_types` | `(int, long)` | `(int,)` |
| `six.class_types` | `(type, types.ClassType)` | `(type,)` |

后三项是类型元组，可直接传给 `isinstance`。例如，`isinstance(value, six.string_types)` 在 Python 2 中接受字节串和 Unicode 文本，在 Python 3 中只接受文本。

#### 示例 01：查看类型别名

在项目根目录用 Python 3.12.3 运行 `python3 -I -B -S examples_local/ex01_types.py`，输出如下。

```text
six.string_types = (<class 'str'>,)
six.integer_types = (<class 'int'>,)
six.text_type = <class 'str'>
six.binary_type = <class 'bytes'>
```

前两行括号内的逗号表示这是单元素元组。后两行直接给出文本类型 `str` 和字节类型 `bytes`。

### 迭代器与字典

- `six.iterkeys`、`six.itervalues`、`six.iteritems` 分别返回键、值、键值对的迭代器。以 `six.iteritems(d)` 为例，Python 2 调用 `d.iteritems()`，Python 3 调用 `iter(d.items())`。
- `six.viewkeys`、`six.viewvalues`、`six.viewitems` 返回可重复遍历、能反映字典变化的视图。`six.iterlists` 适用于提供 `iterlists()` 或 `lists()` 的多值映射。
- `six.next` 与 `six.advance_iterator` 取出下一项。继承 `six.Iterator` 的类可统一实现 `__next__()`，由 six 在 Python 2 上提供 `next()` 转发。

#### 示例 02：遍历字典并逐项取值

在项目根目录用 Python 3.12.3 运行 `python3 -I -B -S examples_local/ex02_iter.py`，输出如下。

```text
list(six.iteritems(data)) = [('a', 10), ('b', 20), ('c', 30)]
list(six.iterkeys(data)) = ['a', 'b', 'c']
list(six.itervalues(data)) = [10, 20, 30]
six.next(items) = ('a', 10)
next(items) = ('b', 20)
list(items) = [('c', 30)]
```

前三行用 `list()` 展示各迭代器的完整内容。后三行共用一个新建的键值对迭代器。`six.next(items)` 和内置的 `next(items)` 各取走一项，所以最后只剩 `('c', 30)`。

跨版本取值可写成 `six.next(items)`。它优先使用内置的 `next()`，在没有该内置函数的早期 Python 2 版本中则调用 `items.next()`。本次输出遵循字典的插入顺序，Python 2 的普通字典不保证这一顺序。

### 模块重命名与对象迁移

`six.moves` 为改名或迁移的模块、函数和类提供统一导入路径。它按需解析并缓存目标对象。下表列出常用映射。

| 统一入口 | Python 2 | Python 3 |
| --- | --- | --- |
| `six.moves.queue` | `Queue` | `queue` |
| `six.moves.configparser` | `ConfigParser` | `configparser` |
| `six.moves.http_client` | `httplib` | `http.client` |
| `six.moves.urllib.parse.urlparse` | `urlparse.urlparse` | `urllib.parse.urlparse` |
| `six.moves.input` | `raw_input` | `input` |
| `six.moves.range` | `xrange` | `range` |
| `six.moves.zip` | `itertools.izip` | `zip` |
| `six.moves.map` | `itertools.imap` | `map` |

例如，`from six.moves import map` 让两个版本都能按需生成结果。`filter` 和 `zip` 也采用相同策略。自定义映射可用 `six.MovedModule` 或 `six.MovedAttribute` 描述，再用 `six.add_move` 注册、`six.remove_move` 移除。

#### 示例 03：用 six.moves 解析并编号

在项目根目录用 Python 3.12.3 运行 `python3 -I -B -S examples_local/ex03_moves.py`，输出如下。

```text
path = /books
tags = ['python', 'six']
range = [1, 2]
zip = [(1, 'python'), (2, 'six')]
```

示例从 `six.moves.urllib.parse` 导入 `urlparse` 和 `parse_qs`，在本地解析字符串 `/books?tag=python&tag=six`，提取路径和两个同名的 `tag` 参数值。随后用 `six.moves.range` 生成从 1 开始的编号，用 `six.moves.zip` 把编号和标签逐一配对。`list()` 将结果展开，便于查看。

### 文本、字节与内存流

- `six.ensure_text`、`six.ensure_binary`、`six.ensure_str` 分别得到 Unicode 文本、字节串和当前版本的原生 `str`。需要编解码时默认使用 UTF-8，遇到错误会抛出异常。
- `six.b`、`six.u` 辅助书写字节和文本字面量。`six.unichr` 将 Unicode 码点转换为字符。
- `six.int2byte` 把整数转换成单字节串，`six.byte2int` 读取首字节的整数值。`six.indexbytes`、`six.iterbytes` 统一按整数读取和遍历字节。
- `six.StringIO` 和 `six.BytesIO` 分别提供文本与字节的内存流接口。

#### 示例 07：读写内存流与 cStringIO 兼容别名

在项目根目录用 Python 3.12.3 运行 `python3 -I -B -S examples_local/ex07_stringio.py`，输出如下。

```text
six.StringIO = 'café'
six.BytesIO = b'caf\xc3\xa9'
cStringIO = 'six'
cStringIO is six.StringIO = True
```

示例写入数据后用 `seek(0)` 回到流的开头，再用 `read()` 读回内容。在 Python 3 中，`six.StringIO` 读写 `str`，`six.BytesIO` 读写 `bytes`。字符 `é` 经 UTF-8 编码后占两个字节，显示为 `\xc3\xa9`。

兼容别名通过 `from six.moves import cStringIO` 导入。它在 Python 2 中指向 `cStringIO.StringIO`，在 Python 3 中与 `six.StringIO` 指向同一个 `io.StringIO` 类。

### 其他兼容工具

以下名称均位于 `six` 顶层。

| 类别 | 代表接口与用途 |
| --- | --- |
| 语法与异常 | `print_`、`exec_` 提供函数式调用。`reraise` 可携带原回溯重新抛出异常。`raise_from` 在 Python 3 上设置异常原因，在 Python 2 上只抛出新异常。 |
| 函数与方法 | `callable` 判断可调用性。`get_method_self`、`get_method_function`、`get_function_code` 等统一读取属性。`create_bound_method` 和 `create_unbound_method` 处理方法绑定。 |
| 类与装饰器 | `with_metaclass` 和 `add_metaclass` 分别通过临时基类和类装饰器指定元类。`wraps` 保留被包装函数的元数据。`python_2_unicode_compatible` 为返回文本的 `__str__` 适配 Python 2。 |
| 单元测试 | `assertCountEqual`、`assertRaisesRegex`、`assertRegex`、`assertNotRegex` 统一调用不同版本的 `unittest` 断言方法。 |

#### 示例 04：用两种方式指定元类

示例中的元类 `LabelMeta` 在 `__new__` 中将类名转为小写，写入类属性 `label`。

- `class Book(six.with_metaclass(LabelMeta, Item)):` 通过临时基类指定元类。创建完成后，`Book` 的直接基类是 `Item`。
- 在 `class Movie(Item):` 上方加 `@six.add_metaclass(LabelMeta)`。装饰器用原类的名称、基类和属性调用 `LabelMeta`，重新创建并返回类。

在项目根目录用 Python 3.12.3 运行 `python3 -I -B -S examples_local/ex04_metaclass.py`，输出如下。

```text
Book: metaclass=LabelMeta, base=Item, label=book
Movie: metaclass=LabelMeta, base=Item, label=movie
```

#### 示例 05：控制 six.print_ 的输出

在项目根目录用 Python 3.12.3 运行 `python3 -I -B -S examples_local/ex05_print.py`，输出如下。

```text
buffer = 'apples=3, pears=2\n'
```

两次调用都用 `file=buffer` 将内容写入同一个 `six.StringIO()` 内存流，用 `sep="="` 连接水果名和数量。第一次用 `end=", "` 让下一次输出接在同一行。第二次省略 `end`，使用默认换行符。最后用 `repr(buffer.getvalue())` 让末尾的 `\n` 可见。

#### 示例 06：按编号打印菜单

菜单中有两种名称格式，`café` 存为 UTF-8 字节串，`绿茶` 存为 Unicode 文本。示例用 `six.iteritems(menu)` 遍历键值对，按编号排序后用 `six.ensure_text(name)` 统一为文本，再用 `six.print_` 输出。

在项目根目录用 Python 3.12.3 运行 `python3 -I -B -S examples_local/ex06_compat_code.py`，输出如下。

```text
1 · café
2 · 绿茶
```

只支持现代 Python 3 时，可以直接用 `dict.items()`、内置 `print()` 和 f 字符串。对于本例的混合输入，只需对 `bytes` 做 UTF-8 解码。

```python
def print_menu(menu):
    for number, name in sorted(menu.items()):
        if isinstance(name, bytes):
            name = name.decode("utf-8")
        print(f"{number} · {name}")


print_menu({2: "绿茶", 1: b"caf\xc3\xa9"})
```

如果在读取数据时就已将名称统一为 `str`，还可以省去循环中的类型判断和解码。

## 内部实现

### `six.moves` 如何注册名称

导入 `six` 时，`_moved_attributes` 中的每一项根据 Python 版本选好目标名称。注册循环把这些对象挂到 `_MovedItems` 类上，再创建该类的实例 `six.moves`。这个类通过 `_LazyModule` 继承自 `types.ModuleType`，因此实例可以像模块一样使用（`six.py` 第 129–141、245–337 行）。

两种映射都继承了描述符 `_LazyDescr`，区别在于首次读取时如何解析目标（第 85–166 行）。

| 映射类型 | 示例 | `_resolve()` 在 Python 3 上的行为 |
| --- | --- | --- |
| `MovedModule` | `six.moves.queue` | 导入并返回 `queue` 模块 |
| `MovedAttribute` | `six.moves.range` | 导入 `builtins`，再用 `getattr` 取出 `range` |

### `_LazyDescr` 如何缓存首次访问的结果

以 `six.moves.range` 为例，第一次读取时，实例中还没有 `range`，Python 会调用类上描述符的 `__get__`（第 91–105 行）。

1. `self._resolve()` 取得当前版本的目标对象。Python 3 对应 `builtins.range`，Python 2 对应 `__builtin__.xrange`。
2. `setattr(obj, self.name, result)` 把结果写进 `six.moves` 实例。随后 `delattr(obj.__class__, self.name)` 尝试删除类上的同名描述符。
3. 再次读取时，Python 直接返回实例中缓存的对象。如果第一步解析失败，写入和删除都不会执行，后续访问仍可重试。

在全新的 Python 3.12.3 进程中，用 `vars()` 查看类和实例的属性字典，观察到以下变化。

| 检查位置 | 首次读取前 | 首次读取后 |
| --- | --- | --- |
| `vars(type(six.moves))` 中的 `range` | `MovedAttribute` 描述符 | 无此项 |
| `vars(six.moves)` 中的 `range` | 无此项 | 内置类型 `range` |

`dir(six.moves)` 在两次检查中都能列出 `range`。因为 `_LazyModule.__dir__` 直接从映射列表收集名称，列出名称不会触发逐项加载。

### 单文件如何支持子模块导入

`six.py` 在末尾设置 `__path__` 等包属性，并将 `_SixMetaPathImporter` 注册到 `sys.meta_path`。导入器用 `known_modules` 保存完整模块名与映射对象的关系。现代 Python 通过 `find_spec()` 查找已登记的名称，再由 `create_module()` 调用 `load_module()`，按完整模块名在 `sys.modules` 中复用或缓存模块（第 169–242、976–998 行）。

本地验证了两种访问路径。

- **读取属性和导入模块使用不同的缓存**。读取 `six.moves.queue` 后，`sys.modules` 中已有 `queue`，还没有 `six.moves.queue`。执行 `import six.moves.queue` 后，两个键指向同一个标准库模块。
- **嵌套模块也能按需加载**。导入 `six.moves.urllib.parse` 时，导入器先返回预先创建的兼容模块。此时测试进程尚未加载标准库的 `urllib.parse`。执行 `from six.moves.urllib.parse import urlparse` 后，兼容模块上的描述符才加载标准库模块并缓存 `urlparse` 函数（第 340–379、493–507 行）。

## 现代项目是否还需要 six

**只支持现代 Python 3 的新项目通常无需引入 six。** 这七个示例涉及的功能都可以用 Python 3 内置语法和标准库实现。对仍需同时支持 Python 2 和 Python 3 的旧项目，保留 six 可以减少重复的版本判断，等到结束 Python 2 支持后再逐步迁移。

| 示例 | 现代 Python 3 写法 | 迁移时要保留的行为 |
| --- | --- | --- |
| 01 类型别名 | 直接用 `str`、`bytes`、`int` 做类型判断 | 文本和字节分开处理 |
| 02 字典迭代 | 循环用 `d.items()`、`d.keys()`、`d.values()` | 若要连续调用 `next()`，先用 `it = iter(d.items())` 创建迭代器 |
| 03 导入路径 | 从 `urllib.parse` 导入解析函数，直接用内置 `range` 和 `zip` | `zip` 返回迭代器，需要列表时再调用 `list()` |
| 04 元类 | 用 `class Book(Item, metaclass=LabelMeta):` 指定元类 | 确认直接基类和元类添加的 `label` 属性符合预期 |
| 05 输出 | 直接用 `print()` | 保留 `file`、`sep`、`end` 参数，检查末尾换行 |
| 06 混合输入 | 对 `bytes` 调用 `.decode("utf-8")`，原样保留 `str` | `str(b"abc")` 得到的是 `"b'abc'"`，不会解码成 `"abc"` |
| 07 内存流 | 文本用 `io.StringIO`，字节用 `io.BytesIO` | 示例中的 `cStringIO` 在 Python 3 上对应文本流 |

已有项目移除 six 前，先核对支持的最低 Python 版本和直接导入位置，再用测试确认替换前后的行为一致。若只有第三方依赖仍在使用 six，让依赖管理工具按需安装即可。本学习项目保留本地 `six.py`，便于对照兼容写法与 Python 3 原生写法。

## 学习总结

six 将 Python 2 和 Python 3 的差异集中在一个模块中。阅读源码和迁移旧代码时，可以从三个问题入手。

- **名称对应什么对象？** `six.text_type` 始终代表文本类型。对 `six.moves.range` 这类按需解析的名称，先查版本映射，再看描述符如何缓存实际对象。
- **调用方依赖什么行为？** 示例 02 连续调用 `next()`，因此需要同一个迭代器。示例 06 只遍历并排序键值对，直接传入 `menu.items()` 就够了。
- **哪些边界值得测试？** 处理混合输入时，既要验证非 ASCII 文本能正确往返，也要检查无效字节如何处理。重新抛出异常时，还要确认原始回溯和异常链是否保留。

这些例子说明，迁移到现代 Python 3 时，应先确认输入类型、返回值和异常行为，再选择对应的内置语法或标准库接口。

### 本地测试与示例运行汇总

以下结果来自 Python 3.12.3 和本地 six 1.16.0 的离线运行。Python 2 的行为说明依据源码分支整理，未在 Python 2 上实测。

| 检查项 | 运行方式 | 结果 |
| --- | --- | --- |
| 全部单元测试 | `python3 -E -B -S -m unittest discover -v` | 25/25 通过，无失败、错误或跳过，耗时 0.006 秒 |
| 全部示例 | 对 `examples_local/` 中的 ex01 至 ex07 逐个执行 `python3 -I -B -S <脚本路径>` | 7/7 正常退出，标准错误均为空，标准输出与各节记录逐字节一致 |

未发现需要修复的问题。`six.py`、测试和示例文件均未修改。
