# exceptiongroup 学习笔记

## 解决什么问题

多个并发任务可能各自失败。调用方需要一次抛出所有异常，保留它们的分组和回溯，还能按类型只处理其中一部分。例如，一组任务同时抛出 `ValueError` 和 `OSError` 时，可以处理输入错误，让 I/O 错误继续向外传播。

`exceptiongroup` 将 Python 3.11 的异常组机制（PEP 654）移植到旧版 Python。没有 `except*` 语法时，可以用 `with catch(...)` 处理嵌套在组内的异常。

## 公开 API

根据 [包入口](src/exceptiongroup/__init__.py) 的 `__all__`，以下 8 项均可从 `exceptiongroup` 直接导入。

| API | 用途 |
| --- | --- |
| `BaseExceptionGroup(message, exceptions)` | 接受字符串消息和非空的 `BaseException` 实例序列，可包含 `KeyboardInterrupt` 等异常。若成员全是 `Exception` 实例，构造时自动返回 `ExceptionGroup`。 |
| `ExceptionGroup(message, exceptions)` | 同时继承 `BaseExceptionGroup` 和 `Exception`，只接受 `Exception` 实例作为成员。可用 `except Exception` 捕获整组。 |
| `catch(handlers)` | 上下文管理器。按映射顺序将匹配的子组交给对应的同步处理函数，未处理的异常继续传播。 |
| `suppress(*exceptions)` | 上下文管理器。忽略指定类型的异常，包括组内的匹配项。若组内还有其他异常，重新抛出剩余子组。 |
| `format_exception(exc, ...)` | 返回包含回溯和异常组层级的字符串列表。 |
| `format_exception_only(exc, ...)` | 返回异常类型、消息及附注等信息组成的字符串列表，省略调用栈。 |
| `print_exception(exc, ...)` | 打印指定异常及其回溯，默认写入标准错误流。 |
| `print_exc(...)` | 打印当前正在处理的异常及其回溯，常用于 `except` 块。 |

### 异常组的属性和方法

- `message` 是组消息，`exceptions` 是直接成员组成的元组，成员本身也可以是异常组。
- `subgroup(condition)` 返回匹配的子组，保留原有嵌套结构。没有匹配项时返回 `None`。
- `split(condition)` 返回 `(匹配子组, 剩余子组)`，任一侧为空时用 `None` 表示。它和 `subgroup()` 都接受异常类型、异常类型元组或判断函数。
- `derive(excs)` 用原消息和新的异常序列构造异常组。自定义子类可重写此方法。
- `add_note(note)` 为异常组追加一条字符串附注。

### 如何使用 catch

[示例 02](examples_local/ex02_more.py) 用 `with catch(handlers):` 注册两条规则。`(ValueError, TypeError)` 对应 `handle_input`，`OSError` 对应 `handle_file`。每条规则有匹配项时，处理函数会收到一个保留层级的子组，每条规则最多调用一次。即使只抛出一个普通异常，匹配的处理函数收到的也是异常组。

## 常见坑

- **捕获整组和处理成员用法不同。** `except ValueError` 无法直接捕获组里的 `ValueError`。处理组内成员可用 `catch()` 或 Python 3.11 起的 `except*`。捕获整组可像 [示例 01](examples_local/ex01_basic.py) 一样用 `except ExceptionGroup`。把异常组类或其子类作为 `catch()` 的键会触发 `TypeError`。
- **没有错误时不能构造空组。** [示例 03](examples_local/ex03_edge.py) 中的空列表会触发 `ValueError`。批量收集错误时，先判断列表非空再构造异常组。拆分后也要先检查 `matched` 和 `rest` 是否为 `None`，再访问成员。
- **直接成员数可能小于错误总数。** [示例 04](examples_local/ex04_real.py) 中 `len(batch.exceptions)` 是 2，表示有两行未入库。遍历这两个行组才能看到全部 3 个错误。
- **匹配顺序会影响分类。** [示例 05](examples_local/ex05_compose.py) 把 `json.JSONDecodeError` 放在 `ValueError` 前面。顺序颠倒时，第一条规则会取走全部 3 个错误，语法错误的处理函数就不会被调用。
- **回溯帧数和异常链分别控制。** [示例 06](examples_local/ex06_options.py) 中 `limit=0` 仍会显示原始转换错误。要隐藏它，可设置 `chain=False`。
- **全角和半角不会自动等同。** [示例 07](examples_local/ex07_unicode.py) 先按中文冒号 `：` 提取编码，再对编码做 NFKC 规范化。若输入还允许英文冒号 `:`，也要在分隔字段时处理它。

## 版本差异

- Python 3.11 之前使用库内的异常组和回溯实现。导入时通常会修补 `traceback.TracebackException` 并安装异常钩子。设置 `EXCEPTIONGROUP_NO_PATCH=1` 可禁用自动修补，仍可显式调用上表中的格式化和打印函数。
- Python 3.11 起直接使用内置异常组和标准库 `traceback` 的四个函数，不安装补丁或钩子。
- Python 3.12.1 起直接使用 `contextlib.suppress`，此前使用库内支持异常组的实现。

## 内部实现

[包入口](src/exceptiongroup/__init__.py) 按 Python 版本选择实现。本项目示例使用的 Python 3.12.3 直接调用内置异常组、`traceback` 和 `contextlib.suppress`。各版本的 `catch()` 都由本库实现。下面对异常组、回溯和 `suppress` 的分析针对仓库中的兼容实现。

### 异常组如何保存成员

在 [`_exceptions.py`](src/exceptiongroup/_exceptions.py) 中，`BaseExceptionGroup.__new__()` 先检查消息是否为字符串、成员序列是否非空，以及每项是否为 `BaseException` 实例。直接构造 `BaseExceptionGroup` 时，若每项都是 `Exception` 实例，就改用 `ExceptionGroup` 创建对象。这一步放在 `__new__()` 中，便于在分配对象前决定实际类型。

`message` 读取 `args[0]`。构造时，`tuple(exceptions)` 把直接成员的引用按顺序保存在 `_exceptions` 中，`exceptions` 属性对外提供这个元组。修改传入列表不会改变组内成员。成员可以继续引用子组，因此可以按树遍历，普通异常是叶子，组消息则能标明批次、行号等层级信息。

### 如何递归拆分并保留层级

`subgroup()` 和 `split()` 都先用 `get_condition_filter()` 统一匹配条件。对于异常类或类元组，匹配函数沿实际类型的方法解析顺序（MRO）查找目标类，因此也能命中子类。传入判断函数时，库直接调用它。

1. 先检查当前组本身。若命中，`subgroup()` 直接返回当前组，`split()` 返回 `(self, None)`，跳过整个分支的后续遍历。
2. 若当前组未命中，按原顺序遍历成员。遇到子组就递归处理，遇到普通异常就测试条件。`subgroup()` 只收集匹配项，`split()` 在同一遍遍历中用两个列表分别收集匹配项和剩余项。
3. 递归返回时，每一侧的空分支用 `None` 表示，父组跳过它。非空分支经 `_derive_and_copy_attributes()` 调用 `derive()` 重建，复用原来的叶子异常，保留组消息、回溯、原因和上下文。已有的 `__notes__` 会复制到新列表，给子组追加附注不会影响原组。

[示例 05](examples_local/ex05_compose.py) 中，`catch()` 将第一个键转换为单元素元组，第一轮调用 `split((json.JSONDecodeError,))`。下图用方括号表示组的直接成员。

```text
原组    入库数据错误 [第 2 条 [ValueError], 第 3 条 [JSONDecodeError], 第 4 条 [ValueError]]
匹配    入库数据错误 [第 3 条 [JSONDecodeError]]
剩余    入库数据错误 [第 2 条 [ValueError], 第 4 条 [ValueError]]
```

两侧都保留记录编号，剩余两条也保持原顺序。假设单次匹配成本固定，使用默认的 `derive()`，忽略附注复制成本，遍历含 `n` 个节点、深度为 `h` 的异常树，单次拆分最坏耗时 `O(n)`，递归栈占用 `O(h)`。

### catch 和 suppress 如何处理剩余异常

[`_catch.py`](src/exceptiongroup/_catch.py) 中的 `catch()` 校验映射，把每个键统一为异常类型元组，并按映射顺序将 `(类型元组, 处理函数)` 存进 `_Catcher._handler_entries`。退出 `with` 块时，`__exit__()` 将异常交给 `handle_exception()`。

- 普通异常先包成单成员组。每轮执行 `matched, excgroup = excgroup.split(exc_types)`，只把剩余组交给下一轮。示例 05 如果先匹配 `ValueError`，其子类 `JSONDecodeError` 也会在第一轮被取走。
- 有匹配项时，库在内部抛出并捕获匹配子组，再调用处理函数。这样处理函数中的裸 `raise` 可以重新抛出该子组。处理函数抛出的异常暂存到 `new_exceptions`，后续规则继续处理原组的剩余部分。
- 全部处理成功时，`__exit__()` 返回 `True`。若只处理了部分成员，剩余子组继续向外传播。单独抛出且未匹配的普通异常会按原对象继续传播。
- 若处理函数抛出新异常，且原组仍有未处理的成员，库会把剩余子组追加到新异常列表末尾。列表只有一项就直接抛出，多项则合成新组。重新抛出时会恢复 `__context__`，保留原有异常链。

[`_suppress.py`](src/exceptiongroup/_suppress.py) 的 `suppress.__exit__()` 先用 `issubclass()` 判断当前异常能否整体忽略。若未命中且异常是组，就调用一次 `split()`，丢弃匹配部分。剩余部分为 `None` 时返回 `True`，否则抛出剩余子组。

### 回溯如何生成

[`_formatting.py`](src/exceptiongroup/_formatting.py) 将回溯信息的收集和文本输出分成两步。

1. `PatchedTracebackException.__init__()` 用 `StackSummary.extract()` 提取栈帧，`limit` 在这里生效。列表 `queue` 通过 `pop()` 从末尾取出待处理项，逐个记录异常的原因、上下文和子异常。集合 `_seen` 保存对象 ID，防止沿原因或上下文链反复访问同一异常。
2. `format()` 在 `chain=True` 时优先追溯显式原因 `__cause__`，其次考虑未被抑制的 `__context__`，再按从起因到当前异常的顺序输出。它递归格式化每个组成员，由 `_ExceptionPrintContext` 管理缩进和分支边框。默认每组最多展开 15 个成员，组嵌套深度超过 10 时显示省略提示。

这也解释了 [示例 06](examples_local/ex06_options.py) 中的区别。`limit=-1` 为每段回溯保留最后一帧，`chain=False` 则跳过原因和上下文，组内的两个成员仍会显示。

## 示例 01：抛出并捕获异常组

[ex01_basic.py](examples_local/ex01_basic.py) 将两个异常放进同一个 `ExceptionGroup`，用 `except ExceptionGroup` 捕获整组，再读取 `message` 并遍历 `exceptions`。

在项目根目录用 Python 3.12.3 运行 `python3 -I -B -S examples_local/ex01_basic.py`，实际输出如下。

```text
批量导入失败（共 2 个异常）
- ValueError: 第 2 行数量无效
- OSError: 无法读取附件
```

本页 7 个示例都从本项目的 `src/` 导入。由于源码中缺少构建时生成的 `_version.py`，脚本仅在当前进程中提供临时版本号 `0+local`。

## 示例 02：用 catch() 按类型分组处理

[ex02_more.py](examples_local/ex02_more.py) 传给 `catch()` 的 `handlers` 映射使用两种键。

- `(ValueError, TypeError)` 把两种输入错误合并到一个子组，`handle_input` 只调用一次。
- `OSError` 也能匹配它的子类 `FileNotFoundError`，由 `handle_file` 单独处理。

原组中的文件错误夹在两条输入错误之间。输出按映射顺序分组，三条异常都处理完后，程序继续执行 `with` 块之后的语句。

在项目根目录用 Python 3.12.3 运行 `python3 -I -B -S examples_local/ex02_more.py`，实际输出如下。

```text
输入错误（2 项）
- ValueError: 第 2 行数量不能为负数
- TypeError: 第 3 行数量必须是整数
文件错误（1 项）
- FileNotFoundError: 找不到附件
所有异常已处理，继续执行。
```

## 示例 03：异常组的构造边界

[ex03_edge.py](examples_local/ex03_edge.py) 验证了三种无效输入。空列表和混入字符串的列表都会让 `ExceptionGroup` 抛出 `ValueError`。第二条报错中的 `Item 1` 指下标为 1 的字符串，也就是列表的第二项。

`KeyboardInterrupt` 直接继承 `BaseException`，不属于 `Exception`。因此同一组 `ValueError` 和 `KeyboardInterrupt` 实例传给 `ExceptionGroup` 会触发 `TypeError`，传给 `BaseExceptionGroup` 则能保留两个成员及其顺序。示例只构造中断异常实例，不会中断程序。

在项目根目录用 Python 3.12.3 运行 `python3 -I -B -S examples_local/ex03_edge.py`，实际输出如下。

```text
ExceptionGroup（空列表）→ ValueError: second argument (exceptions) must be a non-empty sequence
ExceptionGroup（混入字符串）→ ValueError: Item 1 of second argument (exceptions) is not an exception
ExceptionGroup（包含 KeyboardInterrupt）→ TypeError: Cannot nest BaseExceptions in an ExceptionGroup
BaseExceptionGroup 接受的成员：ValueError, KeyboardInterrupt
```

## 示例 04：批量导入入库单

[ex04_real.py](examples_local/ex04_real.py) 从内存中的模拟 CSV 读取 5 条入库记录。每行都要有商品编码，数量必须是正整数。有效行立即累加到库存中，同一商品可以多次入库。

程序把同一行的所有校验错误放进一个 `ExceptionGroup`，读完整批后再把这些行组放进外层 `ExceptionGroup` 一次抛出。捕获外层异常组后，就能按行列出所有修改建议。行号从表头算起，第 3 行有两个问题，第 4 行有一个问题。其余 3 行均已入库，其中 A001 的两笔数量相加得到 15 件。

在项目根目录用 Python 3.12.3 运行 `python3 -I -B -S examples_local/ex04_real.py`，实际输出如下。

```text
未入库的记录（共 2 行）
- 第 3 行：商品编码不能为空、数量必须大于 0
- 第 4 行：数量必须是整数
入库后库存
- A001：15 件
- C003：8 件
```

## 示例 05：用线程池校验 JSON 入库记录

[ex05_compose.py](examples_local/ex05_compose.py) 用 `concurrent.futures.ThreadPoolExecutor` 并发处理 5 条模拟记录。每个任务用 `json.loads()` 解析一条记录，检查数量是否为正整数。主线程按提交顺序调用 `Future.result()`，保留有效数量，只将 `ValueError` 及其子类的实例放入带记录编号的子组。收集到错误时，主线程把这些子组合成一个异常组抛出。其他类型的异常会从 `Future.result()` 直接向外传播。

`json.JSONDecodeError` 是 `ValueError` 的子类。传给 `catch()` 的映射先匹配 `JSONDecodeError`，再用 `ValueError` 处理剩余的数量错误。这样第 3 条的语法错误就能单独列出，两个处理函数都能从子组中读到原始记录编号。

在项目根目录用 Python 3.12.3 运行 `python3 -I -B -S examples_local/ex05_compose.py`，实际输出如下。

```text
JSON 语法错误（1 条）
- 第 3 条：Expecting value: line 1 column 14 (char 13)
数量校验错误（2 条）
- 第 2 条：数量必须是正整数，收到 -2
- 第 4 条：数量必须是正整数，收到 '5'
有效记录 2 条，合计入库 20 件。
```

## 示例 06：控制异常组的回溯长度和异常链

[ex06_options.py](examples_local/ex06_options.py) 对同一个异常组调用三次 `format_exception()`。第一个成员用 `raise ... from cause` 保留了 `int("abc")` 转换失败的原因，第二个成员是独立的 `KeyError`。

- `limit=0, chain=True` 省略调用栈，保留原始异常和转换后的错误提示。
- `limit=-1, chain=True` 为每段回溯保留最后一帧，因此能同时看到转换失败和抛出新 `ValueError` 的位置。
- `limit=-1, chain=False` 隐藏原始异常，只显示抛出新 `ValueError` 的位置。两个组成员仍然可见。

在项目根目录用 Python 3.12.3 运行 `python3 -I -B -S examples_local/ex06_options.py`。示例将回溯中的文件路径简化为脚本名，实际输出如下。

```text
limit=0, chain=True
  | ExceptionGroup: 导入失败 (2 sub-exceptions)
  +-+---------------- 1 ----------------
    | ValueError: invalid literal for int() with base 10: 'abc'
    |
    | The above exception was the direct cause of the following exception:
    |
    | ValueError: 第 2 行数量必须是整数
    +---------------- 2 ----------------
    | KeyError: 'sku'
    +------------------------------------
limit=-1, chain=True
  | ExceptionGroup: 导入失败 (2 sub-exceptions)
  +-+---------------- 1 ----------------
    | Traceback (most recent call last):
    |   File "ex06_options.py", line 10, in parse_quantity
    |     return int(text)
    |            ^^^^^^^^^
    | ValueError: invalid literal for int() with base 10: 'abc'
    |
    | The above exception was the direct cause of the following exception:
    |
    | Traceback (most recent call last):
    |   File "ex06_options.py", line 12, in parse_quantity
    |     raise ValueError("第 2 行数量必须是整数") from cause
    | ValueError: 第 2 行数量必须是整数
    +---------------- 2 ----------------
    | KeyError: 'sku'
    +------------------------------------
limit=-1, chain=False
  | ExceptionGroup: 导入失败 (2 sub-exceptions)
  +-+---------------- 1 ----------------
    | Traceback (most recent call last):
    |   File "ex06_options.py", line 12, in parse_quantity
    |     raise ValueError("第 2 行数量必须是整数") from cause
    | ValueError: 第 2 行数量必须是整数
    +---------------- 2 ----------------
    | KeyError: 'sku'
    +------------------------------------
```

## 示例 07：按全角和半角商品编码拆分异常组

[ex07_unicode.py](examples_local/ex07_unicode.py) 把判断函数 `matches_a01` 传给 `split()`。函数从每条 `ValueError` 消息中取出中文冒号前的商品编码，只在比较时调用 `unicodedata.normalize("NFKC", code)`。这样全角 `Ａ０１` 和半角 `A01` 都能匹配，`Ｂ０２` 留在另一组。原始消息仍保留各自的写法。

两个子组都保留了中文组名和带 📦 的批次附注。拆分后给匹配组追加的 🔎 附注只出现在该组的格式化输出中。

在项目根目录用 Python 3.12.3 运行 `python3 -I -B -S examples_local/ex07_unicode.py`，实际输出如下。

```text
匹配 A01
  | ExceptionGroup: 入库校验失败 (2 sub-exceptions)
  | 📦 批次：春季入库
  | 🔎 请核对商品 A01
  +-+---------------- 1 ----------------
    | ValueError: Ａ０１：数量必须大于零
    +---------------- 2 ----------------
    | ValueError: A01：缺少单位
    +------------------------------------
其他商品
  | ExceptionGroup: 入库校验失败 (1 sub-exception)
  | 📦 批次：春季入库
  +-+---------------- 1 ----------------
    | ValueError: Ｂ０２：缺少商品名称
    +------------------------------------
```

## 总结与适用场景

当多个操作可以独立失败，调用方又需要知道每个错误来自哪里时，可以用异常组按来源组织错误，再按类型处理。组消息标明批次或记录，叶子异常保留各自的类型和回溯。即使同一批错误需要交给不同的处理函数，拆分后的子组也能保留来源信息。

| 场景 | 如何使用 | 示例 |
| --- | --- | --- |
| 批量校验，需要一次列出所有问题 | 每行建一个子组，整批读完再抛出外层组。示例中两行共有三个错误，有效行仍然入库。 | [CSV 入库](examples_local/ex04_real.py) |
| 并发任务失败，需要分类处理 | 逐个读取任务结果，把预期异常按记录编号分组。用 `catch()` 先处理具体的 JSON 语法错误，再处理其他校验错误。 | [线程池与 JSON](examples_local/ex05_compose.py) |
| 只处理某个商品的错误 | 用 `split(判断函数)` 同时取得匹配组和剩余组。对匹配组追加附注，保留剩余组供后续处理。 | [Unicode 商品编码](examples_local/ex07_unicode.py) |
| 记录故障，需要控制日志篇幅 | 用 `format_exception()` 保留分组。用 `limit` 限制每段回溯的帧数，用 `chain` 决定是否展示异常链。 | [回溯选项](examples_local/ex06_options.py) |

**选择处理方式时，先决定剩余错误该去哪里。** 只需查看匹配项可用 `subgroup()`。需要自行处理两部分时用 `split()`。希望未匹配的错误自动向外传播时用 `catch()`，只需忽略指定类型时用 `suppress()`。如果第一次失败就必须停止整个操作，普通的 `try/except` 通常已经足够。

**异常组不会自动回滚已完成的操作。** 示例 04 在抛出异常组前已经更新库存。若业务要求整批成功才能入库，应先校验整批记录，确认没有错误后再统一更新库存。

## 本地测试与示例运行汇总

在项目根目录使用 Python 3.12.3 离线运行，已确认测试和全部示例均从本项目的 `src/exceptiongroup/` 导入。

| 检查范围 | 结果 |
| --- | --- |
| [test_local.py](test_local.py) | 49 个测试方法全部通过，0 失败、0 错误、0 跳过。参数化子用例计入所属方法。 |
| `examples_local/` 下的示例 01 至 07 | 7 个脚本退出码均为 0，标准错误流为空，标准输出均与上文对应记录逐字节一致。 |

本次没有需要修复的失败。运行环境未安装 `pytest`，仓库自带的 `tests/` 测试套件未运行。

可在项目根目录执行以下命令重新运行测试和示例。

```bash
python3 -I -B -S -W error test_local.py -v
for script in examples_local/*.py; do
    python3 -I -B -S -W error "$script"
done
```
