# pycparser 3.12 学习笔记

## 解决什么问题

pycparser 用纯 Python 把一个 C 翻译单元解析成抽象语法树（AST）。例如，要列出文件中有函数体的函数，可以直接查找 `FuncDef` 节点，跳过函数原型和调用。其他用途包括提取 C 接口声明、静态检查和源码转换。

词法分析器把文本切分为记号，递归下降解析器按语法构建 AST。解析器跟踪作用域中的 `typedef` 名，以区分类型名和普通标识符。它不做完整的类型检查，也不编译或执行 C 代码。

根据 [README](README.rst)，项目以 C11 及更早版本（如 C99）为目标，支持少量 GCC 扩展。默认方言为 `"legacy"`，用 `CParser(dialect="c23")` 可启用 `bool`、`nullptr`、`typeof` 等 C23 特性。

## 公开 API

### 解析文件或字符串

可用 `from pycparser import CParser, parse_file, preprocess_file` 显式导入。[包入口](pycparser/__init__.py) 中的 `CParser` 是 `c_parser.CParser` 的别名，`__all__` 仅列出 `c_ast`、`c_lexer`、`c_parser` 三个模块。

| 接口 | 用途与返回值 |
| --- | --- |
| `parse_file(filename, use_cpp=False, cpp_path="cpp", cpp_args="", parser=None, encoding=None)` | 默认按 `encoding` 直接读文件。设置 `use_cpp=True` 时先预处理。再用传入的解析器或默认的 `CParser()` 解析，返回 `c_ast.FileAST`。 |
| `preprocess_file(filename, cpp_path="cpp", cpp_args="")` | 调用外部预处理器，返回文本。多个参数用字符串列表传入，单个字符串会作为一个参数传递。 |
| `CParser()` | 创建解析器。常用关键字参数为 `lexer=CLexer` 和 `dialect="legacy"`。旧版 PLY 的优化、调试和分析表参数仅为兼容保留。 |
| `parser.parse(text, filename="", debug=False)` | 解析 C 源码字符串，返回 `c_ast.FileAST`。每次调用重置作用域。`filename` 用于定位，`debug` 已弃用。 |
| `c_parser.ParseError` | 解析时遇到词法或语法错误可捕获此异常。 |
| `c_parser.Coord(file, line, column=None)` | 表示源码位置，可从节点的 `coord` 读取。部分节点的 `coord` 为 `None`。 |

含有 `#include`、`#define` 或注释的源码通常需要先预处理。可用 `cpp`，或指定 `cpp_path="gcc", cpp_args=["-E"]`。解析器的 `dialect` 不会设置预处理器的语言模式。仓库的 [精简标准头文件](utils/fake_libc_include/) 可在预处理时通过 `-I` 引入，安装包不包含这些文件。

### 查看与遍历 AST

- `c_ast.FileAST.ext` 按源码顺序保存顶层节点。函数原型对应 `Decl`，其 `type` 为 `FuncDecl`。函数定义对应 `FuncDef`，可从 `decl.name` 读函数名，从 `body.block_items` 读函数体中的声明和语句。空函数体的 `block_items` 可为 `None`。
- `c_ast.Node` 是节点基类。`node.attr_names` 列出普通属性名。`node.children()` 返回由直接子节点的 `(字段名, 节点)` 对组成的元组，跳过缺失的子节点，列表元素的字段名形如 `ext[0]`。直接迭代 `for child in node` 只得到子节点。
- `node.show()` 递归打印子树。可用 `buf` 指定输出流，用 `attrnames=True`、`nodenames=True`、`showcoord=True` 显示属性名、子节点字段名和源码位置。
- 继承 `c_ast.NodeVisitor`，调用 `visit(node)` 会按类名分派到 `visit_类名`。未定义对应方法时，`generic_visit(node)` 自动遍历子节点。自定义方法中若要继续向下遍历，需显式调用 `self.generic_visit(node)`。

下面的例子只输出一次 `inc`，因为第一行是函数原型，第二行才是定义。

```python
from pycparser import CParser, c_ast

class FunctionNames(c_ast.NodeVisitor):
    def visit_FuncDef(self, node):
        print(node.decl.name)

source = "int inc(int x);\nint inc(int x) { return x + 1; }"
tree = CParser().parse(source, filename="example.c")
FunctionNames().visit(tree)
```

### 词法分析与 C 代码生成

- [`c_lexer.CLexer(error_func, *, dialect="legacy")`](pycparser/c_lexer.py) 可独立分词。调用 `input(text, filename="")` 后反复调用 `token()`，依次得到 `Token(type, value, lineno, column, filename)`，输入结束时返回 `None`。词法错误交给 `error_func(msg, line, column)`。
- [`c_generator.CGenerator(reduce_parentheses=False)`](pycparser/c_generator.py) 的 `visit(node)` 返回 C 代码字符串。设为 `True` 可减少二元运算中多余的括号。生成的代码会重新排版，无法还原预处理时去掉的注释和宏定义。

## AST 节点清单

以下 60 个具体类均位于 [`pycparser.c_ast`](pycparser/c_ast.py)。可在 [`_c_ast.cfg`](pycparser/_c_ast.cfg) 查各类字段。无星号表示普通属性，`*` 表示单个子节点，`**` 表示子节点序列。

| 用途 | 节点类 |
| --- | --- |
| 翻译单元与函数定义 | `FileAST`、`FuncDef` |
| 声明与参数 | `Decl`、`DeclList`、`Typedef`、`FuncDecl`、`ParamList`、`EllipsisParam` |
| 类型与声明符 | `TypeDecl`、`Typename`、`IdentifierType`、`PtrDecl`、`ArrayDecl`、`Alignas`、`BitIntType`、`TypeOf`、`InferredType` |
| 结构体、联合体与枚举 | `Struct`、`Union`、`Enum`、`EnumeratorList`、`Enumerator` |
| 标识符、常量与运算 | `ID`、`Constant`、`UnaryOp`、`BinaryOp`、`TernaryOp`、`Assignment`、`Cast`、`ExprList` |
| 调用、访问与泛型选择 | `FuncCall`、`ArrayRef`、`StructRef`、`GenericSelection`、`GenericAssociation` |
| 初始化与复合字面量 | `InitList`、`NamedInitializer`、`ArrayDesignator`、`CompoundLiteral` |
| 语句块、分支与循环 | `Compound`、`EmptyStatement`、`If`、`Switch`、`Case`、`Default`、`For`、`While`、`DoWhile` |
| 标签与跳转 | `Label`、`Goto`、`Break`、`Continue`、`Return` |
| 静态断言与编译指示 | `StaticAssert`、`Pragma` |
| C23 属性 | `Attribute`、`AttributeSpecifier`、`AttributeDeclaration`、`AttributedStatement`、`AttributedType` |

## 示例 01 · 解析一个 C 函数

[`ex01_basic.py`](examples_local/ex01_basic.py) 用 `CParser().parse()` 解析字符串 `int inc(int x) { return x + 1; }`，再用 `tree.show(attrnames=True, showemptyattrs=False, showcoord=True)` 打印 AST。输出显示属性名和源码位置，省略空属性。`example.c` 是标注源码位置用的文件名，无需创建该文件。

在仓库根目录运行 `python3 -B examples_local/ex01_basic.py`，实际输出如下。

```text
FileAST:  (at None)
  FuncDef:  (at example.c:1:5)
    Decl: name=inc (at example.c:1:5)
      FuncDecl:  (at example.c:1:5)
        ParamList:  (at example.c:1:13)
          Decl: name=x (at example.c:1:13)
            TypeDecl: declname=x (at example.c:1:13)
              IdentifierType: names=['int'] (at example.c:1:9)
        TypeDecl: declname=inc (at example.c:1:5)
          IdentifierType: names=['int'] (at example.c:1:1)
    Compound:  (at example.c:1:16)
      Return:  (at example.c:1:18)
        BinaryOp: op=+ (at example.c:1:25)
          ID: name=x (at example.c:1:25)
          Constant: type=int, value=1 (at example.c:1:29)
```

沿着 `FuncDef → Compound → Return` 可以找到返回表达式。`BinaryOp` 的运算符是 `+`，左侧的 `ID` 表示参数 `x`，右侧的 `Constant` 表示整数 `1`。

## 示例 02 · 用 parse_file 解析 C23 文件

[`ex02_more.py`](examples_local/ex02_more.py) 将 `bool enabled = true;` 写入临时文件 `flags.c`，用 `parse_file()` 读取并解析。退出 `with` 块后临时文件自动删除，仍可通过 `tree.ext[0]` 查看第一条声明。

- `parser=CParser(dialect="c23")` 让解析器直接识别类型关键字 `bool` 和预定义常量 `true`。
- `use_cpp=False` 跳过外部预处理器。这段代码没有头文件、宏或注释，可以直接解析。
- `encoding="utf-8"` 指定读取文件时使用与写入时相同的编码。

在仓库根目录运行 `python3 -B examples_local/ex02_more.py`，实际输出如下。

```text
Decl: name=enabled
  TypeDecl: declname=enabled
    IdentifierType: names=['bool']
  Constant: type=bool, value=true
```

脚本调用 `declaration.show(attrnames=True, showemptyattrs=False)`，只打印这一条声明的子树。`declaration.type.type.names` 为 `['bool']`。初始值是 C 的布尔常量 `true`，`declaration.init.value` 用 Python 字符串 `"true"` 保存它的源码写法。

## 示例 03 · 空输入、转义字符与解析错误

[`ex03_edge.py`](examples_local/ex03_edge.py) 用同一个 `CParser` 解析四段独立输入。两个错误示例分别捕获 `pycparser.c_parser.ParseError`，因此第一个错误不会中断后续示例。

在仓库根目录运行 `python3 -B examples_local/ex03_edge.py`，实际输出如下。

```text
空输入的顶层节点数 0
相邻字符串 string "\x41" "B"
ParseError octal.c:1:9: Invalid octal constant
ParseError paren.c:1:15: before: ;
```

| 输入 | 观察结果 |
| --- | --- |
| 空字符串 `""` | 解析成功，返回的 `FileAST.ext` 是空列表。 |
| `const char *s = "\x41" "B";` | 两段字面量对应一个 `Constant` 节点。`B` 也是十六进制数字，直接拼成 `"\x41B"` 会改变转义值，因此 `value` 保留引号边界。 |
| `int n = 09;` | 词法错误。前导零表示八进制，数字 `9` 超出范围。第 9 列是该常量的起点。 |
| `int x = (1 + 2;` | 语法错误。解析器在第 15 列遇到分号，此处还缺右括号 `)`。 |

## 示例 04 · 查找 C 函数调用点

修改一个函数的参数前，可以先查找需要一起更新的调用点。[`ex04_real.py`](examples_local/ex04_real.py) 默认分析内置的电量显示代码，逐行列出源码位置、调用方和被调用的名称。也可以传入一个已预处理的 UTF-8 C 文件作为参数。

在仓库根目录运行 `python3 -B examples_local/ex04_real.py`，实际输出如下。

```text
battery.c:6:5  update_display -> show_percent
battery.c:8:9  update_display -> warn_low
battery.c:13:5  refresh -> update_display
battery.c:13:20  refresh -> read_percent
```

脚本从 `FileAST.ext` 中选出 `FuncDef`，用 `NodeVisitor` 遍历每个函数体。第 13 行的 `update_display(read_percent())` 包含两个调用。`visit_FuncCall` 打印外层调用后，用 `generic_visit` 继续遍历实参，因此也能找到第 20 列的 `read_percent`。输出顺序反映 AST 遍历顺序。

脚本只列出被调用表达式为 `ID` 的调用点。它会跳过 `obj.callback()` 这样的成员调用。遇到 `fp()` 时，脚本记录名称 `fp`。如果 `fp` 是函数指针，实际目标仍然未知。

## 示例 05 · 用 Counter 统计调用点并输出 JSON

[`ex05_compose.py`](examples_local/ex05_compose.py) 解析电量显示模块的初始化和刷新函数。`NodeVisitor` 每遇到一个以标识符为被调用方的 `FuncCall`，就用标准库的 `collections.Counter` 给对应名称加一。`Counter.total()` 汇总调用点数，`json.dumps()` 将计数器和总数一起格式化为 JSON。

在仓库根目录运行 `python3 -B examples_local/ex05_compose.py`，实际输出如下。

```json
{
  "by_name": {
    "read_percent": 2,
    "show_percent": 2,
    "warn_low": 1
  },
  "total_sites": 5
}
```

示例 04 和 05 使用了不同的内置 C 代码。示例 04 的 `update_display` 和 `refresh` 各有 2 个调用点，共 4 个。本例的 `init_display` 中有嵌套调用 `show_percent(read_percent())`，计为 2 个调用点，`refresh` 中另有 3 个，共 5 个。报告统计源码中的静态调用点，所以即使低电量分支从未执行，`warn_low` 仍计为 1。

## 示例 06 · 控制生成代码的括号和 AST 的显示方式

[`ex06_options.py`](examples_local/ex06_options.py) 对同一棵 AST 分别使用 `CGenerator(reduce_parentheses=False)`（默认值）和 `CGenerator(reduce_parentheses=True)` 生成 C 代码，再用 `show()` 查看初始化表达式。

在仓库根目录运行 `python3 -B examples_local/ex06_options.py`，实际输出如下。

```text
reduce_parentheses=False
int result = (2 * 3) - (8 - 5);
reduce_parentheses=True
int result = 2 * 3 - (8 - 5);
初始化表达式
  BinaryOp: op=-
    BinaryOp <left>: op=*
      Constant <left>: type=int, value=2
      Constant <right>: type=int, value=3
    BinaryOp <right>: op=-
      Constant <left>: type=int, value=8
      Constant <right>: type=int, value=5
```

乘法的优先级高于减法，所以开启 `reduce_parentheses` 后可以省略 `2 * 3` 外的括号。减法按左结合解析，若去掉 `8 - 5` 外的括号，结果会从 `3` 变成 `-7`，因此生成器保留了这对括号。

`show(nodenames=True, attrnames=True, offset=2)` 中，`nodenames` 显示 `<left>` 和 `<right>` 等字段名，`attrnames` 显示 `op`、`value` 等属性名，`offset` 让整棵子树多缩进两个空格。根节点的右子树是一个完整的减法表达式 `8 - 5`。

## 示例 07 · 中文字符串、Unicode 转义与标识符

[`ex07_unicode.py`](examples_local/ex07_unicode.py) 用两种写法表示“你好”。第一条声明直接写中文，第二条用 C 的通用字符名 `\u4F60\u597D`。示例用 Python 原始字符串 `r'''...'''` 保留反斜杠，避免 Python 在解析 C 代码之前就把转义替换成汉字。

在仓库根目录运行 `python3 -B examples_local/ex07_unicode.py`，实际输出如下。

```text
AST 中的字符串
direct  string  u8"你好"
escaped  string  u8"\u4F60\u597D"
重新生成的 C 代码
const char *direct = u8"你好";
const char *escaped = u8"\u4F60\u597D";
中文标识符
ParseError identifier.c:1:5: Illegal character '温'
```

两个初始化式的 `Constant.type` 都是 `string`。`Constant.value` 保留了 `u8` 前缀、引号和各自的字符写法，`CGenerator` 也按原样输出这两个字面量。

最后一行是示例捕获的预期异常。本版本的[标识符规则](pycparser/c_lexer.py#L604) 允许 ASCII 字母、下划线和 `$` 开头，后续还可含数字。因此 `int 温度 = 25;` 在第 5 列的“温”处触发 `ParseError`。

## 常见坑

| 现象 | 原因与处理 |
| --- | --- |
| `print(tree.show())` 在树末尾多打印一行 `None`（示例 01） | `show()` 直接写入输出流，返回值为 `None`。直接调用 `tree.show()` 即可。要取得文本，可传入 `io.StringIO()` 作为 `buf`，再调用缓冲区的 `getvalue()`。 |
| 读入文件后在 `#include`、`#define` 或注释处报错（示例 02、04） | `parse_file()` 默认关闭预处理。传入已预处理的文件，或在有本地预处理器时设置 `use_cpp=True`。示例 04 的文件模式固定使用 `use_cpp=False`。 |
| `bool enabled = true;` 在默认模式下解析失败（示例 02） | 示例显式传入 `parser=CParser(dialect="c23")`。若同时使用外部预处理器，还需通过 `cpp_args` 单独配置其语言模式。 |
| 直接访问 `tree.ext[0]` 或遍历空函数体时报错（示例 01、03） | 空输入返回 `FileAST([])`，索引前先检查 `tree.ext`。空函数体的 `block_items` 可能为 `None`，可用 `for item in func.body.block_items or []:` 遍历。 |
| 统计时漏掉嵌套调用（示例 04、05） | 实现 `visit_FuncCall` 后，在方法中调用 `self.generic_visit(node)` 继续访问实参。即使外层调用不计数，也要继续遍历。 |
| AST 中的转义序列变成了字符（示例 03、07） | Python 普通字符串会先处理 `\x41`、`\u4F60` 等转义。用原始字符串传入 C 源码，例如 `r'const char *s = "\u4F60";'`。 |

## 内部实现

### 从源码到 FileAST

[`parse_file()`](pycparser/__init__.py) 负责读取文件或调用外部预处理器，然后把文本和文件名交给 [`CParser.parse()`](pycparser/c_parser.py#L98)。当前版本使用手写的递归下降解析器。每次调用 `parse()` 都会重置作用域栈、词法分析器的输入和记号流。

以示例 01 的 `int inc(int x) { return x + 1; }` 为例，[`_parse_translation_unit()`](pycparser/c_parser.py#L826) 循环调用 `_parse_external_declaration()`。读完函数声明符后遇到 `{`，解析器进入 `_parse_function_definition()`，将形参名加入作用域，再递归解析函数体。返回的 `FuncDef` 放入 `FileAST.ext`，其中 `body.block_items[0]` 是 `Return`，其 `expr` 是表示加法的 `BinaryOp`。

### 词法分析、前瞻与回退

- [`CLexer.token()`](pycparser/c_lexer.py#L86) 按需返回 `Token(type, value, lineno, column, filename)`，输入结束时返回 `None`。扫描器跟踪当前位置、行首和行号。`#line` 会更新后续记号的来源位置，解析器用这些信息构造 `Coord` 并报告错误。
- [`_match_token()`](pycparser/c_lexer.py#L152) 用正则表达式识别标识符和字面量。固定运算符、标点按首字符分组，组内按长度降序匹配，所以 `>>=` 优先于 `>>`。当两类规则都适用时，比较候选长度，例如 `.123` 会被识别为一个浮点常量。
- [`_TokenStream`](pycparser/c_parser.py#L2762) 用列表 `_buffer` 保存已读记号，用 `_index` 指向下一个记号。`peek(k)` 向前看但不推进游标，`next()` 取出记号并推进。解析器探查声明符中的名字时，先用 `mark()` 记住下标，试读后再用 `reset()` 恢复下标。这样可以复用已分出的记号。缓冲区保留已消费的记号，空间随已读记号数线性增长。

### 同一段文本为什么能有两种语法

```c
typedef int T;
void f(void) {
    T *x;
    {
        int T = 2, x = 3;
        T *x;
    }
    T *y;
}
```

词法分析器先把普通标识符标为 `ID`。解析器用 [`_scope_stack`](pycparser/c_parser.py#L92) 保存各层的名字绑定，每层是一个字典。`True` 表示 `typedef` 类型名，`False` 表示普通标识符。[`_classify_identifier()`](pycparser/c_parser.py#L536) 调用 `_is_type_in_scope()` 从内向外查找，遇到第一个绑定就停止，据此将记号归为 `TYPEID` 或 `ID`。

| 位置 | 当前可见的 `T` | 解析结果 |
| --- | --- | --- |
| 外层的 `T *x;` | 全局类型名 | `Decl`，变量 `x` 的类型是指向 `T` 的指针 |
| 内层的 `T *x;` | 局部变量，遮蔽全局类型名 | `BinaryOp`，运算符为 `*`，两侧分别是 `ID(T)` 和 `ID(x)` |
| 离开内层后的 `T *y;` | 全局类型名重新可见 | `Decl`，变量 `y` 的类型是指向 `T` 的指针 |

普通声明的声明符一旦读完，`_add_declarator_name()` 就登记名字，让初始化式和同一声明中的后续部分能看到它。解析器用 `_typedef_checked_token` 缓存最近检查的记号。登记名字或弹出含绑定的作用域时会清空缓存，避免前瞻时得到的分类过期。

### 声明符如何组成类型

[`_DeclSpec` 和 `_DeclInfo`](pycparser/c_parser.py#L2818) 分别记录一组声明共享的说明符和各个声明符自己的信息。前者包括类型、限定符和存储类别，后者包括声明符、可选的初始值和位域宽度。

解析器先把名字存入 `TypeDecl.declname`。[`_type_modify_decl()`](pycparser/c_parser.py#L225) 把指针、数组和函数修饰节点插到已有类型链的 `TypeDecl` 之前。括号改变递归解析的顺序，因而也改变链中节点的顺序。

| C 声明 | 从 `Decl.type` 沿 `.type` 读取 | 含义 |
| --- | --- | --- |
| `int *a[3];` | `ArrayDecl → PtrDecl → TypeDecl → IdentifierType` | 有 3 个元素的数组，每个元素是指向 `int` 的指针 |
| `int (*p)[3];` | `PtrDecl → ArrayDecl → TypeDecl → IdentifierType` | 指针，指向含 3 个 `int` 的数组 |

[`_build_declarations()`](pycparser/c_parser.py#L380) 调用 `_fix_decl_name_type()` 补齐名字和基础类型。`int a, *b;` 会生成两个 `Decl`，各有自己的 `TypeDecl`，但共享同一个 `IdentifierType` 对象。生成 C 代码时，[`_coalesce_declarations()`](pycparser/c_generator.py#L299) 检查相邻声明的说明符是否一致、基础类型对象是否相同，从而保留原来的声明分组。

### 表达式的优先级与结合性

[`_parse_binary_expression()`](pycparser/c_parser.py#L2064) 使用优先级爬升算法。`_BINARY_PRECEDENCE` 给运算符分级，数字越大，结合越紧。遇到低于当前门槛 `min_prec` 的运算符时，函数返回上层。读完右操作数后，只有下一个运算符的优先级更高，才递归扩展右子树。

- `x + y * z` 中乘法优先级更高，先构建 `y * z`，再把它作为加法的右子树。
- `a - b - c` 中两次减法同级，循环先构建 `a - b`，再与 `c` 组合，得到左结合的 `(a - b) - c`。
- 赋值由 `_parse_assignment_expression()` 单独处理。它递归解析等号右侧，因此 `a = b = c` 按 `a = (b = c)` 分组。

示例 06 展示了反向生成代码时的对应规则。开启 `reduce_parentheses` 后，[`visit_BinaryOp()`](pycparser/c_generator.py#L152) 对二元左子树用 `>=` 比较优先级，对二元右子树用 `>`。同级的右子树仍需括号来保留原有分组。

### AST 节点的生成、整理与遍历

1. **生成节点类。** [`_ast_gen.py`](pycparser/_ast_gen.py#L64) 读取 [`_c_ast.cfg`](pycparser/_c_ast.cfg)，预先生成 `c_ast.py` 中的节点类。以 `BinaryOp` 为例，`__slots__` 固定实例字段，`attr_names` 记录普通属性 `op`，`children()` 暴露 `left` 和 `right` 两个子节点。
2. **整理局部结构。** 解析器在构造节点时调用 [`ast_transforms.py`](pycparser/ast_transforms.py) 中的辅助函数。`fix_switch_cases()` 将连续的 `case` 标签展开为同级节点，把后续语句归到最近的标签下。`fix_atomic_specifiers()` 将 `_Atomic` 放到它修饰的类型层，例如 `_Atomic(int *) p;` 的限定符落在 `PtrDecl` 上。
3. **按节点类型访问。** [`NodeVisitor.visit()`](pycparser/c_ast.py#L186) 根据类名查找 `visit_类名`，在访问者实例的 `_method_cache` 中缓存对应方法，找不到时使用 `generic_visit()`。后者沿 `children()` 深度优先递归。示例 05 的 `visit_FuncCall()` 在计数后显式调用它，才能继续访问实参中的嵌套调用。

## 测试与示例运行汇总

在仓库根目录使用 Python 3.12.3 离线运行，已确认导入的是当前仓库的 pycparser 3.12。

| 检查范围 | 运行方式 | 结果 |
| --- | --- | --- |
| 本地单元测试 | `python3 -B -m unittest test_local` | 40/40 通过 |
| 完整测试套件（含上述 40 项） | `python3 -B -m unittest discover` | 525/525 通过，无跳过 |
| `examples_local/` 下的示例 01 至 07 | 按各节命令逐个运行，不传额外参数 | 7/7 正常退出，标准错误均为空，标准输出与各节记录逐字一致 |

示例 03 捕获了非法八进制常量和缺失右括号引发的两次 `ParseError`，示例 07 捕获了中文标识符引发的 `ParseError`。这三条诊断均为预期输出。本次没有失败项，无需修复。
