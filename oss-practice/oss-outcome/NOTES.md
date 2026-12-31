# outcome 学习笔记

## 解决什么问题

Python 函数可能返回一个值，也可能抛出异常。如果执行函数的代码和处理结果的代码分处两处，就需要把这两种结果都传给接收方。源自 Trio 的 `outcome` 将返回值包装成 `Value`，将抛出的异常包装成 `Error`。接收方可以稍后调用 `unwrap()`，在接收处取出返回值或重新抛出异常。

例如，`capture(int, "42")` 得到 `Value(42)`，而 `capture(int, "abc")` 得到一个保存了 `ValueError` 的 `Error`。对后者调用 `unwrap()` 时才会重新抛出该异常。

## 公开 API

`src/outcome/__init__.py` 的 `__all__` 列出了以下七项。

| 名称 | 用途 |
| --- | --- |
| `Outcome[T]` | 表示计算结果的抽象基类，定义了 `unwrap()`、`send()` 和 `asend()`。 |
| `Value(value)` | 表示正常返回，通过 `.value` 读取返回值。 |
| `Error(error)` | 表示抛出了异常，通过 `.error` 读取保存的 `BaseException` 实例。 |
| `Maybe[T]` | 类型别名，等价于 `Union[Value[T], Error]`。 |
| `capture(sync_fn, *args, **kwargs)` | 调用同步函数，返回 `Value` 或 `Error`。 |
| `await acapture(async_fn, *args, **kwargs)` | 调用异步函数并等待结果，返回 `Value` 或 `Error`。 |
| `AlreadyUsedError` | 重复使用同一个结果时抛出的异常，继承自 `RuntimeError`。 |

两个捕获函数都捕获 `BaseException`，范围包括 `KeyboardInterrupt` 和 `SystemExit`。包还提供版本字符串 `outcome.__version__`，它未列入 `__all__`。

## 如何使用结果

| 操作 | 对 `Value` 的行为 | 对 `Error` 的行为 |
| --- | --- | --- |
| `result.unwrap()` | 返回保存的值 | 重新抛出保存的异常 |
| `result.send(gen)` | 调用 `gen.send(value)` | 调用 `gen.throw(error)` |
| `await result.asend(agen)` | 执行 `await agen.asend(value)` | 执行 `await agen.athrow(error)` |

**同一个结果只能使用一次。** 这三个方法共用一次使用机会，即使第一次操作抛出异常，再调用其中任意一个也会抛出 `AlreadyUsedError`。直接读取 `.value` 或 `.error` 不消耗这次机会。

### 常见坑

- **过早调用目标函数。** 写成 `capture(int("abc"))` 时，Python 会先求值，`ValueError` 在进入 `capture` 前就抛出了。[示例 01](examples_local/ex01_basic.py) 用 `capture(int, "abc")` 把函数和参数分开传入。
- **用同步接口捕获协程。** `capture(parse_number, "2A", base=16)` 会把协程对象包装进 `Value`，此时还没执行解析。按[示例 02](examples_local/ex02_more.py) 写成 `await acapture(parse_number, "2A", base=16)` 才能捕获异步执行的结果。
- **用真假判断成功。** `if result:` 对 `Value("")` 和 `Error(ValueError())` 都成立。用 `isinstance(result, Value)` 区分结果类型。[示例 03](examples_local/ex03_edge.py) 中空字节串解码成功，返回值是空字符串。
- **先解包再发送。** 调用 `result.unwrap()` 后再执行 `result.send(gen)` 会抛出 `AlreadyUsedError`。如果只是想先查看内容，可以按类型读取 `result.value` 或 `result.error`，把唯一一次使用机会留给发送操作。
- **跳过所有错误。** 捕获范围包含 `KeyboardInterrupt` 和 `SystemExit`。像[示例 05](examples_local/ex05_compose.py) 那样只跳过预期的 `JSONDecodeError`，对其余结果调用 `unwrap()`，让意外异常继续传播。
- **忘记启动生成器。** 向刚创建的生成器发送非 `None` 值会触发 `TypeError`，这次发送也会消耗结果。[示例 06](examples_local/ex06_options.py) 先用 `next(receiver)` 让生成器停在第一个 `yield`，再调用 `result.send(gen=receiver)`。

## 内部实现

### 结果对象保存了什么

[`_impl.py`](src/outcome/_impl.py#L109) 用 `attrs` 定义了三个带 `slots` 的类。抽象基类 `Outcome[T]` 保存每个实例的使用状态，两个子类各增加一个字段。接收方可以通过对象的类型区分成功与失败，因此 `None` 也能作为正常结果传递。

| 类 | 字段 | 实现细节 |
| --- | --- | --- |
| `Outcome[T]` | `_unwrapped` | 初始值为 `False`。`init=False` 使它不出现在构造参数中，`eq=False` 使它不参与相等比较。 |
| `Value[T]` | `value` | 直接保存返回对象的引用。即使返回的是异常实例，正常返回时也会得到 `Value`。 |
| `Error` | `error` | 构造时用 `attr.validators.instance_of(BaseException)` 校验。传入 `ValueError()` 合法，传入类 `ValueError` 会触发 `TypeError`。 |

两个子类都设置了 `frozen=True`，阻止常规字段赋值。冻结只作用于包装对象，例如 `Value` 中的列表仍可修改。比较同类结果时，`attrs` 比较它们保存的对象。只要内容可哈希，结果也可哈希，解包不会改变它的哈希值。

### 如何捕获调用结果

[`capture`](src/outcome/_impl.py#L55) 和 [`acapture`](src/outcome/_impl.py#L91) 都在 `try` 中把 `*args` 和 `**kwargs` 转发给目标函数。同步版本直接取返回值，异步版本先 `await` 调用结果。正常完成时构造 `Value`，捕获到 `BaseException` 时先整理回溯，再构造 `Error`。

这个 `try` 的位置决定了哪些错误能被包装。例如，`capture()` 缺少必需参数，Python 在进入函数体前就抛出 `TypeError`。`capture(None)` 则在函数体内尝试调用 `None`，因此返回包含 `TypeError` 的 `Error`。

类型检查器通过 `ParamSpec` 跟踪目标函数的参数，通过 `@overload` 推断捕获结果。一般情况下结果为 `Maybe[T]`，即 `Value[T]` 或 `Error`。当目标函数的返回类型标为 `NoReturn` 时，捕获操作如果能返回，结果只能是 `Error`。

### 为什么只能使用一次

[`_set_unwrapped()`](src/outcome/_impl.py#L127) 是 `unwrap()`、`send()` 和 `asend()` 共用的检查。方法体开始执行时先检查 `_unwrapped`。如果已经为 `True`，就抛出 `AlreadyUsedError`。首次使用时，内部通过 `object.__setattr__` 将这个字段改为 `True`，随后才取值、抛出异常或调用生成器。后续操作即使失败，标记也不会重置。

以示例 06 为例，空列表未指定默认值时，`max` 抛出的 `ValueError` 被保存到 `Error` 中。调用 `result.send(gen=receiver)` 会先标记结果已使用，再调用 `receiver.throw(result.error)`。生成器在暂停的 `yield` 处接到异常，捕获后产出提示文字，调用方拿到的就是这段文字。异步版本同样先标记，再等待 `agen.asend()` 或 `agen.athrow()`。

### 异常回溯与引用环

捕获时，[`remove_tb_frames(exc, 1)`](src/outcome/_util.py#L28) 从 `exc.__traceback__` 沿 `tb_next` 前进一步，用 `exc.with_traceback(tb)` 把剩余回溯挂回原异常。这样会去掉 `capture` 或 `acapture` 自身的一帧，保留目标函数内部的出错位置。

重新抛出时，[`Error.unwrap()`](src/outcome/_impl.py#L207) 用局部变量 `captured_error` 保存原异常并执行 `raise`。新的回溯会引用 `unwrap` 的栈帧，而栈帧里的 `captured_error` 和 `self.error` 又指向该异常。为切断这两条引用路径，`finally` 中执行 `del captured_error, self`。这只清理当前栈帧里的局部引用，调用方仍能通过 `result.error` 访问原异常。

## 示例 01：捕获整数转换的结果

在项目根目录运行 `python3 -B examples_local/ex01_basic.py`。示例从本项目的 `src` 目录导入 `outcome`。以下是 Python 3.12.3 的实际输出。

```text
capture(int, '42') -> Value(42)
unwrap() 返回 42
capture(int, 'abc') -> Error(ValueError("invalid literal for int() with base 10: 'abc'"))
unwrap() 抛出 ValueError: invalid literal for int() with base 10: 'abc'
```

## 示例 02：用 acapture 传递位置参数和关键字参数

`await acapture(parse_number, "2A", base=16)` 将位置参数 `"2A"` 和关键字参数 `base=16` 传给异步函数 `parse_number(text, *, base)`，并等待它执行完毕。`*` 表示 `base` 只能按关键字传入。

同一个字符串 `"2A"` 按十六进制解析时，`await acapture(...)` 得到 `Value(42)`。按十进制解析时，`int` 因字母 `A` 抛出 `ValueError`，`acapture` 将它保存到 `Error` 中。示例直接检查 `hexadecimal.value` 和 `decimal.error`，没有调用 `unwrap()`。

在项目根目录运行 `python3 -B examples_local/ex02_more.py`，实际输出如下。

```text
base=16 -> Value(42)
base=10 -> Error(ValueError("invalid literal for int() with base 10: '2A'"))
```

## 示例 03：空输入、特殊字符与重复解包

`capture(bytes.decode, data, "utf-8")` 将空字节串解码得到的空字符串包装为 `Value`。汉字、换行符和空字符也能正常解码，示例用 `repr` 显示换行符 `\n` 和空字符 `\x00`。

非法字节 `0xff` 会让解码器抛出 `UnicodeDecodeError`，由 `capture` 保存到 `Error` 中。第一次 `unwrap()` 重新抛出原异常。三种情况下，第二次调用同一结果的 `unwrap()` 都会抛出 `AlreadyUsedError`。

在项目根目录运行 `python3 -B examples_local/ex03_edge.py`，实际输出如下。

```text
输入 b'' -> Value
  首次解包返回 ''
  再次解包抛出 AlreadyUsedError
输入 b'\xe9\x9b\xaa\n\x00' -> Value
  首次解包返回 '雪\n\x00'
  再次解包抛出 AlreadyUsedError
输入 b'\xff' -> Error
  首次解包抛出 UnicodeDecodeError
  再次解包抛出 AlreadyUsedError
```

## 示例 04：批量核算订单

示例用四笔虚构订单模拟批量核算。先用 `capture(order_total, price, quantity)` 逐笔计算，将每个结果和订单号一起保存。汇总时逐个调用 `unwrap()`，只捕获订单校验产生的 `ValueError`，将订单号和原因列入待更正清单。其他异常会继续向外抛出。

金额按整数分计算。中间两笔订单校验失败，最后一笔仍计入合计。A001 的 2500 分加上 A004 的 1197 分，共 36.97 元。

在项目根目录运行 `python3 -B examples_local/ex04_real.py`，实际输出如下。

```text
有效订单 2 笔，合计 36.97 元
待更正订单 2 笔
  A002  数量必须大于零
  A003  单价不能为负数
```

## 示例 05：用 json 和 Counter 统计日志事件

示例用 `capture(json.loads, line)` 逐行解析六条模拟日志。第 2 行的 JSON 语法有误，程序确认 `result` 是 `Error` 且 `result.error` 是 `json.JSONDecodeError` 后，读取 `result.error.colno` 报告出错列号。第 4 行能正常解包，但缺少 `event` 字段，因此也跳过。

其余四条记录由 `collections.Counter` 按事件名计数，再用 `most_common()` 按出现次数从多到少输出。两条 `retry` 都计入了统计。

在项目根目录运行 `python3 -B examples_local/ex05_compose.py`，实际输出如下。

```text
跳过第 2 行：JSON 语法错误（第 11 列）
跳过第 4 行：缺少有效的 event 字段
有效事件共 4 条
  retry: 2
  start: 1
  finish: 1
```

## 示例 06：转发可选参数并用 send 传递结果

`capture(max, words, key=len, **options)` 每次都向 `max` 传入 `key=len`，按长度选词。第一组选中较长的 `'apple'`。后两组的候选词列表都为空，只有第二组通过 `options` 传入 `default="备用词"`，得到 `Value('备用词')`。第三组省略了 `default`，得到包装 `ValueError` 的 `Error`。

`result.send(gen=receiver)` 中的 `gen` 是接收结果的生成器。先调用 `next(receiver)` 让它停在第一个 `yield`。随后 `Value.send()` 传入选中的词，`Error.send()` 在同一位置抛入异常。两种情况下，`send()` 都返回生成器下一次产出的提示文字。

在项目根目录运行 `python3 -B examples_local/ex06_options.py`，实际输出如下。

```text
候选词 ['zoo', 'apple']，额外参数 {} -> Value -> 选中 'apple'
候选词 []，额外参数 {'default': '备用词'} -> Value -> 选中 '备用词'
候选词 []，额外参数 {} -> Error -> 没有候选词，也没有提供默认值
```

## 示例 07：中文和表情符号的编码与解码

示例用 `capture(text.encode, encoding)` 尝试将同一段文本编码为字节串。原文有 6 个 Unicode 码点，UTF-8 编码占 19 字节，GB18030 编码占 14 字节。两次编码都返回 `Value`。示例再用 `capture(data.decode, encoding).unwrap()` 按原编码解码，并断言结果与原文相同。

GBK 可以表示前面的汉字和全角逗号，但无法表示 `🌏`。`capture` 将 `UnicodeEncodeError` 保存到 `Error` 中。调用 `unwrap()` 重新抛出异常后，示例用 `exc.object[exc.start:exc.end]` 找出出错的字符，再继续尝试 GB18030。索引从 0 开始，因此索引 5 对应原文的第 6 个码点。

在项目根目录运行 `python3 -B examples_local/ex07_unicode.py`，实际输出如下。

```text
原文：你好，世界🌏（6 个 Unicode 码点）
utf-8 -> Value：19 字节，解码得到 你好，世界🌏
gbk -> Error：UnicodeEncodeError，索引 5 处的 '🌏' 无法编码
gb18030 -> Value：14 字节，解码得到 你好，世界🌏
```

## 第 16 步：本地测试与示例运行汇总

在项目根目录使用 Python 3.12.3 离线运行，已核实测试和示例均从本项目的 `src/outcome` 导入。

| 检查范围 | 运行结果 |
| --- | --- |
| `python3 -B -W error -m unittest -v test_local` | 40 个测试全部通过，0 失败、0 错误、0 跳过。 |
| `examples_local/` 下的 ex01 至 ex07 | 按各节命令逐个运行，7 个脚本退出码均为 0，标准错误输出为空。共 32 行标准输出，与上文记录逐行一致。 |

仓库原有的 10 个测试函数单独计数。由于环境中未安装 `pytest` 和 `pytest-asyncio`，本次在内存中临时适配了 `pytest.raises` 和异步标记，通过 `unittest` 和 `asyncio` 执行了 7 个同步测试函数和 3 个异步测试函数，全部通过。原生 pytest 运行流程未经验证。

示例中显示的 `Error` 和异常信息均符合预期。本次未发现需要修复的失败项。

## 总结与适用场景

选择 `outcome` 时，可以先问一句：**执行函数的代码和决定如何处理结果的代码，是否需要分开？** 如果能在调用处直接处理异常，普通的 `try/except` 就足够了。如果需要把结果交给另一段代码，`capture()` 和 `await acapture()` 可以把一次调用的返回值或异常保存下来，由接收方决定何时处理。

| 场景 | 怎样使用 | 示例 |
| --- | --- | --- |
| 批量处理相互独立的记录 | 保存每笔订单的编号和结果。汇总时逐个解包，让一笔订单的校验失败不影响后续订单。 | [订单核算](examples_local/ex04_real.py) |
| 区分预期错误与意外异常 | 确认结果是 `Error` 后检查 `result.error`，或在解包时只捕获预期异常。例如，跳过损坏的 JSON 行，或在编码失败后尝试下一种编码。 | [日志统计](examples_local/ex05_compose.py)、[中文编码](examples_local/ex07_unicode.py) |
| 收集异步操作的结果 | 用 `await acapture(...)` 等待一次调用，把得到的 `Value` 或 `Error` 交给汇总逻辑。并发调度仍由调用方负责。 | [异步解析](examples_local/ex02_more.py) |
| 恢复暂停的生成器 | 用 `send()` 或 `await asend()` 把值或异常送到暂停的 `yield` 处，让生成器自己处理。 | [候选词选择](examples_local/ex06_options.py) |

实际使用时，先约定由谁解包或发送结果。同一结果只能使用一次，多个地方需要同一个值时，可以解包一次再共享取出的值。捕获范围包含 `BaseException`，因此只应跳过明确允许忽略的异常，避免丢失中断或取消信号。
