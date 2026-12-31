# `__html__` 如何与模板引擎协作

以 Jinja 的 HTML 模板为例，模板引擎决定何时启用自动转义，MarkupSafe 的
`escape` 决定如何处理每个值。对象可以实现无参数的 `__html__()` 方法，
提供可直接插入 HTML 正文的片段，无需继承特定基类。

**`escape` 信任 `__html__()` 的返回值。** 组件作者负责转义片段中的用户输入。
即使模板开启了自动转义，模板引擎也不会再检查片段内部的动态字段。

## 从模板变量到 HTML

假设 Jinja 使用 `Environment(autoescape=True)`，模板只有一个插值。

```jinja2
<p>{{ value }}</p>
```

引擎先从上下文取出 `value`，把原始对象交给 `escape`，再将结果与模板中的
`<p>` 和 `</p>` 合并。下面用仓库里的 MarkupSafe 演示这一步，省略模板解析和变量查找。

```python
from markupsafe import Markup, escape


class Badge:
    def __init__(self, label: str) -> None:
        self.label = label

    def __str__(self) -> str:
        return self.label

    def __html__(self) -> Markup:
        return Markup('<span class="badge">{}</span>').format(self.label)


def render_paragraph(value: object) -> str:
    return "<p>" + str(escape(value)) + "</p>"


label = "A & B"
assert render_paragraph(label) == "<p>A &amp; B</p>"
assert render_paragraph(escape(label)) == "<p>A &amp; B</p>"
assert render_paragraph(Badge(label)) == '<p><span class="badge">A &amp; B</span></p>'
```

同一个标签文本经过三条路径，`&` 都只转义一次。第三次渲染时，`Badge` 用可信的
`Markup` 模板包住普通字符串，`.format()` 转义标签文本，外层 `escape` 保留整个
`<span>`。如果关闭 Jinja 的自动转义，直接插值通常走 `str(value)`，这里会得到
`A & B`，也就没有徽章标签。Python 的 `str()` 本身不会调用 `__html__()`。

## `escape` 如何选择表示

[源码中的 `escape`](src/markupsafe/__init__.py#L24) 按下表顺序判断，成功时均返回 `Markup`。

| 输入 | 处理方式 |
| --- | --- |
| `type(value) is str` | 直接转义 `&`、`<`、`>`、`'` 和 `"` |
| 拥有 `__html__` 的对象 | 调用 `value.__html__()`，用 `Markup` 包装返回值，不再转义 |
| 其他对象 | 先调用 `str(value)`，再转义 |

第一步只匹配原生 `str`，所以 `str` 的子类 `Markup` 可以进入第二步。
[`Markup.__html__()`](src/markupsafe/__init__.py#L157) 返回自身，已经转义的实体
便能原样保留。如果自定义 `__html__()` 抛出异常，`escape` 会向上传播异常，
不会改用 `__str__()`。

## `markupsafe.escape` 与标准库 `html.escape`

对普通字符串，两者默认都转义 `&`、`<`、`>`、单引号和双引号。引号的实体写法
不同，浏览器显示的字符相同。选用哪个函数，主要看结果是否还要参与后续的
HTML 拼接或自动转义。

| 对比项 | `html.escape(s, quote=True)` | `markupsafe.escape(s)` |
| --- | --- | --- |
| 普通字符串的返回类型 | `str` | `Markup`，是 `str` 的子类，带有安全标记 |
| 单引号、双引号 | 分别为 `&#x27;`、`&quot;`，可用 `quote=False` 保留两种引号 | 分别为 `&#39;`、`&#34;`，没有 `quote` 开关 |
| 输入 `42` 或 `None` | 直接调用输入的 `.replace()`，这两种输入都抛出 `AttributeError` | 先转成文本，得到 `Markup('42')` 或 `Markup('None')` |
| 对象提供 `__html__()` | 不调用这个方法 | 信任方法返回的 HTML，直接包装成 `Markup` |
| 再次处理自己的返回值 | 普通字符串中已有实体的 `&` 会再次转义 | 通过 `Markup.__html__()` 保留原内容 |

下面的例子用同一段文本比较两种返回值。第一次转义后，两者的文本相等，
继续拼接普通字符串时就能看到类型的影响。

```python
import html
from markupsafe import Markup, escape

text = "A & B"
plain = html.escape(text)
marked = escape(text)
assert plain == marked == "A &amp; B"
assert type(plain) is str and isinstance(marked, Markup)
assert plain + " <x>" == "A &amp; B <x>"
assert marked + " <x>" == "A &amp; B &lt;x&gt;"

assert html.escape(plain) == "A &amp;amp; B"
assert escape(plain) == "A &amp;amp; B"
assert escape(marked) == "A &amp; B"
```

**混用时要注意调用顺序。** 上例中，`escape(plain)` 收到的是普通字符串，
无法知道它已经转义过。反过来，将 `Markup` 传给 `html.escape` 也有一个细节。
在本次实测的 CPython 3.12.3 中，标准库调用输入对象的 `.replace()`，会进入
[`Markup.replace`](src/markupsafe/__init__.py#L291)。它会先转义替换文本，
因此用于替换 `<` 的 `&lt;` 变成了 `&amp;lt;`。

```python
import html
from markupsafe import Markup, escape

tag = Markup("<b>")
assert escape(tag) == "<b>"
assert html.escape(tag) == "&amp;lt;b&amp;gt;"
assert html.escape(str(tag)) == "&lt;b&gt;"
```

一次性把普通文本写入 HTML 正文时，用标准库即可。需要继续拼接
可信片段和普通文本时，用 `Markup` 和 `markupsafe.escape`。如果模板引擎已开启
自动转义，直接传入原始文本即可，提前调用 `html.escape` 容易造成重复转义。

## `soft_str` 的作用与弃用情况

**当前仓库的 [MarkupSafe 3.1.0.dev](pyproject.toml#L3) 仍支持 `soft_str`，未将它标为弃用。**
它仍列在[公开 API 文档](docs/escaping.rst#L29)中，并有
[`test_soft_str`](tests/test_markupsafe.py#L205) 覆盖返回类型。

旧名称 `soft_unicode` 曾被弃用，随后在 [2.1.0（2022-02-17）](CHANGES.rst#L125)
中移除。迁移旧代码时，把导入改为 `from markupsafe import soft_str`，并将
`soft_unicode(value)` 改为 `soft_str(value)`。如果导入错误来自第三方依赖，
应更新该依赖到支持新名称的版本。

### 为什么模板过滤器要保留字符串子类

[`soft_str`](src/markupsafe/__init__.py#L64) 用 `isinstance(value, str)` 判断输入。
普通字符串和 `Markup` 等字符串子类都会原样返回，其他对象才调用 `str(value)`。
它本身不做 HTML 转义，也不会把普通文本标为可信。

前面的 `render_paragraph` 在输出最终文本时才调用 `str()`。如果中间的过滤器
提前把 `Markup` 转为普通 `str`，字符内容虽然相同，后续自动转义却会把实体中的
`&` 再转义一次。

```python
from markupsafe import Markup, escape, soft_str

text = "<用户>"
assert soft_str(text) is text
assert soft_str(42) == "42"
assert soft_str(None) == "None"

value = escape(text)
assert soft_str(value) is value
assert type(str(value)) is str
assert escape(str(value)) == "&amp;lt;用户&amp;gt;"
assert escape(soft_str(value)) == "&lt;用户&gt;"
assert Markup("<p>") + value + " & 访客" + Markup("</p>") == (
    "<p>&lt;用户&gt; &amp; 访客</p>"
)
```

`soft_str` 不主动调用 `__html__()`。对前面的 `Badge("A & B")` 调用
`soft_str` 会得到普通文本 `"A & B"`。要保留徽章标签，直接把对象传给
`escape`。如果希望 `None` 在页面上显示为空字符串，可以用 `escape_silent(None)`。

## `Markup.__mod__` 如何处理百分号格式化

执行 `Markup("<p>%s</p>") % name` 时，左侧模板的类型决定使用
[`Markup.__mod__`](src/markupsafe/__init__.py#L178)。模板中的 `<p>` 原样保留。
这个方法先把参数和 `self.escape` 交给
[`_MarkupEscapeHelper`](src/markupsafe/__init__.py#L391) 包装，
再由 `str.__mod__` 解析占位符。直到占位符需要具体值时，包装对象才执行转换。

| 右侧参数 | 包装方式 |
| --- | --- |
| 元组 | 逐项包装，按位置提供给 `%s` 等占位符 |
| 字典等支持 `__getitem__` 的非字符串对象（元组已先处理） | 整体包装，遇到 `%(name)s` 时按键取值并包装取出的值 |
| 其他单值（含字符串） | 包装后放入单元素元组 |

占位符决定包装对象调用哪个方法。

| 占位符 | 转换过程 |
| --- | --- |
| `%s` | `__str__` 调用 `self.escape(obj)`，保留 `Markup` 和 `__html__()` 提供的 HTML |
| `%r` | `__repr__` 先取 `repr(obj)`，再转义这段表示中的引号、尖括号等字符 |
| `%d`、`%.2f` | `__int__` 和 `__float__` 分别转为数字，交给 Python 处理宽度和精度 |

最后，`self.__class__(...)` 把结果包装为模板所属的类型。运行
[`python3 example_mod.py`](example_mod.py) 可以对照普通字符串模板，
并验证单值、元组、字典、自定义对象和数字的输出。

## `Markup.format` 与模板插值的区别

Jinja 中的普通 `{{ value }}` 插值和 Python 中的 `Markup("{}").format(value)`
走不同的调用路径。后者与 `format_map` 共用
[`EscapeFormatter.format_field`](src/markupsafe/__init__.py#L373)。

1. 对象有 `__html_format__` 时，调用它并传入格式说明符，默认传入空字符串。
2. 对象只有 `__html__` 时，空说明符会调用它，非空说明符会引发 `ValueError`。
3. 其他对象使用 Python 的默认格式化。

以上分支得到的结果都会再经过 `escape`。因此，若 `__html__()` 返回普通
`str`，直接调用 `escape(obj)` 会保留标签，`Markup.format` 则会转义这些标签。

```python
from markupsafe import Markup, escape


class Icon:
    def __html__(self) -> str:
        return "<b>OK</b>"


assert escape(Icon()) == "<b>OK</b>"
assert Markup("%s") % Icon() == "<b>OK</b>"
assert Markup("{}").format(Icon()) == "&lt;b&gt;OK&lt;/b&gt;"
```

想让组件在两条路径中都保留标签，可以像前面的 `Badge` 一样返回构造好的
`Markup`。需要支持 `{user:link}` 一类的格式说明符时，再实现
`__html_format__(self, spec)`，参见[项目中的用户链接示例](docs/formatting.rst)。

## 使用边界

- `Markup(text)` 直接声明内容可信，构造函数不做转义。只用它包装可信片段。
  在 `__html__` 中用 `Markup("<span>{}</span>").format(label)` 处理普通文本，
  避免先用 f-string 插入用户输入再包装成 `Markup`。
- 这些示例针对 HTML 正文。完整的 HTML 片段不能随意放进属性值。
  URL 需要校验允许的协议，JavaScript 和 CSS 需要各自适用的编码方式。

项目中的[协议文档](docs/html.rst)、[互操作与格式化测试](tests/test_markupsafe.py)
和[异常传播测试](tests/test_exception_custom_html.py)提供了更多例子。
