# zipp.Path 源码笔记

在 [第二步的示例](examples/read_zip.py) 中，我们只写了三个文件，为什么
`root / 'docs'` 能找到目录，`root.iterdir()` 又只返回两项？

**zipp 从 ZIP 的条目名称中推导目录层级。**
`joinpath()` 用名称集合判断是否要补上 `/`，`iterdir()` 按名称列表的顺序筛选直接子项。
两者都不需要解压文件内容。

## 1. 从三个文件到五个名称

以下例子沿用第二步的文件名。可以在仓库根目录运行 `python3 -m doctest -v NOTES.md`
验证文中的交互示例。

```pycon
>>> from io import BytesIO
>>> from zipfile import ZipFile
>>> from zipp import Path
>>> data = BytesIO()
>>> with ZipFile(data, 'w') as zf:
...     zf.writestr('hello.txt', '你好，zipp！')
...     zf.writestr('docs/intro.txt', '这是子目录中的文件。')
...     zf.writestr('docs/data/sample.bin', b'\x00\x01\xff')
>>> with ZipFile(data) as zf:
...     print(zf.namelist())
...     root = Path(zf)
...     print(root.root.namelist())
['hello.txt', 'docs/intro.txt', 'docs/data/sample.bin']
['hello.txt', 'docs/intro.txt', 'docs/data/sample.bin', 'docs/', 'docs/data/']

```

[`Path.__init__`](zipp/__init__.py#L303-L314) 保存两个值。这里 `root.root` 是包装后的
`ZipFile` 对象，`root.at` 是包内路径，根目录用空字符串 `''` 表示。
传入已有的普通 `ZipFile` 时，[`FastLookup.make`](zipp/__init__.py#L145-L159)
会原地更改它的类，因而 `root.root is zf` 成立。

[`CompleteDirs.namelist()`](zipp/__init__.py#L111-L122) 先取出 ZIP 原有的名称，再追加隐含目录。
例如 [`_parents()`](zipp/__init__.py#L25-L68) 从 `docs/data/sample.bin` 依次推导出
`docs/data` 和 `docs`。补上 `/` 后，排除已有的显式目录，再按首次出现的顺序去重。
由于 `docs/intro.txt` 更早引出了 `docs/`，列表末尾依次是 `docs/` 和 `docs/data/`。
这个过程不会向 ZIP 写入目录条目。

## 2. joinpath() 如何识别目录

[`__truediv__ = joinpath`](zipp/__init__.py#L434-L438) 让 `/` 和 `joinpath()` 共用实现。
以 `root / 'docs'` 为例，调用分三步。

1. `posixpath.join('', 'docs')` 得到 `'docs'`。包内用 `/` 分隔路径，反斜杠是普通字符。
2. [`resolve_dir()`](zipp/__init__.py#L124-L132) 在名称集合中查找。仅当 `'docs'` 不存在且
   `'docs/'` 存在时才补斜杠。如果同名文件和目录共存，`root / 'docs'` 选中文件，
   `root / 'docs/'` 明确选中目录。
3. [`_next()`](zipp/__init__.py#L383-L384) 调用 `self.__class__(self.root, at)`，
   返回新路径，保留子类并复用同一个 ZIP 对象。原路径的 `at` 不变。

```pycon
>>> with ZipFile(data) as zf:
...     root = Path(zf)
...     docs = root / 'docs'
...     print(repr(root.at), repr(docs.at), docs.root is root.root)
...     sample = root.joinpath('docs', 'data', 'sample.bin')
...     print(sample == docs / 'data' / 'sample.bin')
...     print(sample.read_bytes())
'' 'docs/' True
True
b'\x00\x01\xff'

```

多参数 `joinpath()` 只对最终结果调用一次 `resolve_dir()`，连续使用 `/` 则每一步都调用。
拼接允许目标不存在，也不会消去 `..`。例如 `(docs / '..' / 'hello.txt').at`
保留为 `'docs/../hello.txt'`。要回到上一级，可以用 `docs.parent`。

## 3. iterdir() 如何筛选直接子项

[`iterdir()`](zipp/__init__.py#L395-L399) 先调用 `is_dir()`，失败时立即抛出
`NotADirectoryError`。通过检查后执行两行代码。

```python
subs = map(self._next, self.root.namelist())
return filter(self._is_child, subs)
```

调用时就会取得名称列表。取下一个结果时，`map` 才逐个构造候选路径，`filter` 再用
[`_is_child()`](zipp/__init__.py#L380-L381) 判断
`posixpath.dirname(path.at.rstrip('/')) == self.at.rstrip('/')`。
先去掉末尾的斜杠，才能正确求出目录条目的父级。例如 `dirname('docs/data/')`
得到 `'docs/data'`，而 `dirname('docs/data')` 才得到 `'docs'`。

| 候选名称 | 去掉末尾斜杠后求出的父级 | 哪次迭代会返回它 |
| --- | --- | --- |
| `hello.txt` | `''` | `root.iterdir()` |
| `docs/intro.txt` | `'docs'` | `docs.iterdir()` |
| `docs/data/sample.bin` | `'docs/data'` | `(docs / 'data').iterdir()` |
| `docs/` | `''` | `root.iterdir()` |
| `docs/data/` | `'docs'` | `docs.iterdir()` |

```pycon
>>> with ZipFile(data) as zf:
...     root = Path(zf)
...     children = root.iterdir()
...     print(next(children).at)
...     print([p.at for p in children])
...     print([p.at for p in (root / 'docs').iterdir()])
hello.txt
['docs/']
['docs/intro.txt', 'docs/data/']

```

`next(children)` 已经取走了第一项，继续遍历同一个迭代器时就只剩下 `docs/`。
`Path` 本身没有实现 `__iter__`。用 `for child in root.iterdir()` 遍历一层，
需要递归时，对遇到的目录再次调用 `iterdir()`，见 [`show_files()`](examples/read_zip.py#L13-L20)。

### 为什么 is_dir() 和 exists() 可能不同

[`is_dir()`](zipp/__init__.py#L386-L393) 只判断 `at` 为空或以 `/` 结尾，
`exists()` 则检查名称集合。下面是同一份示例 ZIP 的结果。

| 表达式 | `at` | `is_dir()` | `exists()` | `iterdir()` 的结果 |
| --- | --- | --- | --- | --- |
| `root` | `''` | True | False | 两个直接子项 |
| `root / 'docs'` | `'docs/'` | True | True | 两个直接子项 |
| `Path(zf, 'docs')` | `'docs'` | False | False | 抛出 `NotADirectoryError` |
| `root / 'hello.txt'` | `'hello.txt'` | False | True | 抛出 `NotADirectoryError` |
| `root / 'missing/'` | `'missing/'` | True | False | 空迭代器 |

直接传给构造函数的 `at` 会原样保存。想让 zipp 自动识别目录，可以从根路径用 `/` 拼接。

## 4. 缓存和遍历成本

- **只读 ZIP** 使用 [`FastLookup`](zipp/__init__.py#L172-L190)。首次使用时分别缓存名称列表和集合。
  缓存就绪后，`resolve_dir()` 的集合查询平均为 O(1)，路径拼接和字符串哈希仍与名称长度有关。
- **可写 ZIP** 使用 `CompleteDirs`，每次查询重新构造相应的列表或集合。
  写入新文件后，再次调用 `iterdir()` 能看到变化。此前已创建的迭代器仍使用原来的名称列表。
- **完整遍历** 时，设补全后的名称数为 N，访问的目录数为 D（含根目录）。
  每次遍历完 `iterdir()` 返回的迭代器都要检查 N 个候选项，递归遍历共检查 D × N 个。
  上例有 5 个名称和 3 个目录，跟踪 `_next()` 可以看到 15 次候选路径构造。
  如果只需要读取已知文件，直接 `root.joinpath('docs', 'intro.txt')` 就能省去逐层扫描。

## 5. 对照现有测试

| 源码问题 | 对应测试 |
| --- | --- |
| 显式目录和隐含目录能否按相同方式遍历？ | [两组测试数据](tests/test_path.py#L72-L77) 和 [目录迭代测试](tests/test_path.py#L90-L124) |
| 多段拼接和连续使用 `/` 能否读到同一文件？ | [三种拼接方式](tests/test_path.py#L242-L263) |
| 写入后再次遍历能否看到新条目？ | [`test_mutability`](tests/test_path.py#L296-L309) |
| 大量条目下如何验证拼接？ | [`test_joinpath_constant_time`](tests/test_path.py#L311-L331) 遍历 8192 项并断言计数，未直接测量耗时。 |

## 6. 哪些 pathlib 代码能直接复用？

**遍历目录、按名称找文件、读取内容**的代码通常可以同时接收 `pathlib.Path` 和 `zipp.Path`。
两者都满足 [`importlib.resources.abc.Traversable`](tests/test_path.py#L689-L694) 协议。
只使用 `/`、`joinpath()`、`name`、`iterdir()`、`is_dir()`、`is_file()` 和读取方法时，
函数参数可以标注为 `Traversable`。`exists()` 和 `glob()` 虽然两边都有，却不在该协议内。
下文对照的是本仓库的 `zipp.Path`（`dc7de0b`）和 Linux 上 CPython 3.12.3 的 `pathlib.Path`。

### 用同一段代码读取磁盘和 ZIP

沿用第 1 节的 `data` 和 `Path`（即 `zipp.Path`），把 `pathlib.Path` 命名为 `DiskPath`。
为了比较两者，先把自建的 ZIP 解压到临时目录。直接从 ZIP 读取时可以省去这一步。

```pycon
>>> import os
>>> from importlib.resources.abc import Traversable
>>> from pathlib import Path as DiskPath
>>> from tempfile import TemporaryDirectory
>>> def read_intro(root: Traversable) -> str:
...     return (root / 'docs' / 'intro.txt').read_text(encoding='utf-8')
>>> with TemporaryDirectory() as tmp, ZipFile(data) as zf:
...     disk = DiskPath(tmp)
...     zf.extractall(disk)
...     packed = Path(zf)
...     for label, base in [('磁盘', disk), ('ZIP', packed)]:
...         intro = base.joinpath('docs', 'intro.txt')
...         print(label, read_intro(base))
...         print('PathLike', isinstance(intro, os.PathLike))
...         print('relative_to 返回字符串', isinstance(intro.relative_to(base), str))
...         print('rglob', sorted(p.name for p in base.rglob('*.txt')))
磁盘 这是子目录中的文件。
PathLike True
relative_to 返回字符串 False
rglob ['hello.txt', 'intro.txt']
ZIP 这是子目录中的文件。
PathLike False
relative_to 返回字符串 True
rglob ['intro.txt']

```

### 同名接口的行为差异

| 操作 | `pathlib.Path` | `zipp.Path` |
| --- | --- | --- |
| 用 `'demo.zip'` 构造路径 | 表示磁盘上的 ZIP 文件，构造时无需文件存在 | 打开归档并表示包内根目录。用 `with ZipFile(...)` 管理归档时，可直接传入已打开的对象 |
| `/`、`joinpath()` | 按宿主系统的路径规则拼接 | 固定用 `/`，并查询 ZIP 名称集合来补目录末尾的 `/` |
| `name`、`stem`、`suffix`、`suffixes` | 从本地路径解析 | [包内条目使用 `PurePosixPath`](zipp/__init__.py#L348-L369)，普通文件名的结果相同 |
| `root` | 路径的根分隔符，例如 `'/'` 或 `''` | 底层 `ZipFile` 对象，包内位置保存在 `at` |
| [`parent`](zipp/__init__.py#L440-L447) | 返回本地路径 | 包内返回 `zipp.Path`。有文件名的 ZIP 根路径返回归档所在目录的 `pathlib.Path`。匿名内存 ZIP 的根路径访问 `parent` 或 `name` 会抛出 `TypeError` |
| [`relative_to(base)`](zipp/__init__.py#L424-L425) | 返回路径对象。默认要求当前路径位于 `base` 下，否则抛出 `ValueError` | 用 `posixpath.relpath()` 返回字符串。从 `docs/` 到 `hello.txt` 会得到 `'../hello.txt'` |
| `iterdir()` | 列出直接子项，顺序未指定 | 依照补全后的名称列表筛选直接子项。需要稳定顺序时，两边都可按 `p.name` 排序 |
| 缺失的 `missing/` | `exists()` 和 `is_dir()` 都为假，遍历抛出 `FileNotFoundError` | `exists()` 为假，`is_dir()` 为真，遍历为空。去掉末尾的 `/` 后遍历会抛出 `NotADirectoryError` |
| [`is_symlink()`](zipp/__init__.py#L404-L410) | 查询文件系统，路径缺失时返回假 | 检查 ZIP 条目的外部属性，条目缺失时 `getinfo()` 抛出 `KeyError` |
| [路径相等性](zipp/__init__.py#L316-L326) | 同平台按路径值比较，无需打开文件 | 要求类型相同，且 `(root, at)` 相等。分两次打开同一 ZIP 得到的同名路径不相等 |

### 为什么递归查找少了 hello.txt？

两边的 `glob('*.txt')` 都能找到当前层的 `hello.txt`。`pathlib` 的 `rglob('*.txt')`
允许匹配零层子目录，因此还会保留这个文件。当前 [`zipp.Path.rglob()`](zipp/__init__.py#L412-L422)
调用 `glob('**/*.txt')`，[`Translator`](zipp/glob.py#L93-L103) 把 `**` 翻译成 `.*`，
后面的 `/` 仍必须匹配，因而只找到 `docs/intro.txt`。要让两边都覆盖当前层和所有子目录，
可以沿用 [`show_files()`](examples/read_zip.py#L13-L20) 的递归遍历方式，按文件名筛选。

### 写通用代码时的选择

- **读文件**用 `entry.open('rb')`、`read_bytes()` 或 `read_text(encoding='utf-8')`。
  [`zipp.Path.open()`](zipp/__init__.py#L328-L346) 的第二个位置参数在文本模式下表示编码，
  `pathlib.Path.open()` 的第二个位置参数表示缓冲大小。显式写 `encoding=` 可避免歧义。
- **传递参数**时留意版本差异。此版本的 `zipp.Path` 不接受 `glob()`、`rglob()`、`match()`
  的 `case_sensitive=`，也不接受 `exists()` 的 `follow_symlinks=`。
- **写入 ZIP** 时，先以可写模式打开 `ZipFile`，再用 `entry.open('w', encoding='utf-8')`
  或 `entry.open('wb')` [写入新条目](tests/test_path.py#L195-L205)。`zipp.Path` 没有
  `write_text()`、`write_bytes()`、`mkdir()`、`rename()`、`unlink()` 等方法。
- **只处理包内名称**时，用 `pathlib.PurePosixPath(entry.at)` 获取 `parts` 或调用
  `with_suffix()`。转换后的对象只做路径运算，读取内容仍需用原来的 `zipp.Path`。
- **调用本地文件接口**时，`zipp.Path` 没有实现 `__fspath__`，`os.fspath(entry)`
  和内置 `open(entry)` 会抛出 `TypeError`。即使 `str(entry)` 看起来像磁盘路径，
  包内文件也未落盘。若下游需要真实路径，参考 [第五步的提取示例](examples/extract_file.py#L43-L63)，
  从 ZIP 读取字节，用 `pathlib.Path` 创建目录并保存文件。

## 7. 遍历大 ZIP 要多久？

在这次测试中，**10 万个文件的首次完整遍历，平铺耗时 148 毫秒，分布在两层子目录中耗时 1.91 秒**。
两者的文件数和名称长度相同。嵌套布局需要访问更多目录，每次 `iterdir()` 都会重新扫描名称列表。

在仓库根目录运行 [遍历脚本](examples/benchmark_walk.py) 即可复测。归档创建在临时目录中，结束后自动清理。

```bash
python3 -m examples.benchmark_walk --files 1000 10000 100000 --repeat 5
```

### 本机结果

Linux，CPython 3.12.3，AMD EPYC 9D64，仓库版本 `dc7de0b`。每列耗时单位为毫秒，取 5 轮中位数。

| 文件数 | 布局 | 访问目录数（含根） | 打开归档 | 首次遍历 | 再次遍历 |
| ---: | --- | ---: | ---: | ---: | ---: |
| 1,000 | 平铺 | 1 | 3.17 | 1.49 | 0.76 |
| 1,000 | 嵌套 | 21 | 3.20 | 19.28 | 17.26 |
| 10,000 | 平铺 | 1 | 34.70 | 15.13 | 7.67 |
| 10,000 | 嵌套 | 21 | 32.06 | 187.71 | 166.85 |
| 100,000 | 平铺 | 1 | 476.35 | 148.48 | 76.88 |
| 100,000 | 嵌套 | 21 | 471.40 | 1,906.07 | 1,679.36 |

### 计时范围与解读

- [生成归档](examples/benchmark_walk.py#L18-L25)时只写空文件。嵌套布局形如 `g0/d0/file000000.txt`，
  有 4 个一级目录和 16 个二级目录。平铺布局把 `/` 换成 `-`。生成过程不计时。
- [每轮计时](examples/benchmark_walk.py#L28-L49)先只读打开 ZIP 并构造 `zipp.Path`，
  再在同一对象上递归遍历两次。两次都用 `is_dir()` 区分目录与文件，核对文件总数，不读取文件内容。
  首次遍历包含推导隐含目录和建立名称列表的时间，再次遍历复用这份列表。
- 按第 4 节的计算，10 万文件的嵌套布局每次要检查 `21 × (100000 + 20) = 2100420` 个候选项。
  名称列表缓存省去了重复构建列表的工作，逐目录扫描仍需执行。这解释了再次遍历时两种布局仍有约 22 倍的耗时差距。

这里的“大”指条目多。实际耗时随机器负载、目录数和路径长度变化，表中数据不能用来估算读取或解压大文件的速度。

## 8. zip_tree 为什么能打印出没有写入 ZIP 的目录？

[目录树工具](examples/zip_tree.py#L16-L39) 用 `root.glob('**')` 取出文件和目录，按
`entry.parent.at` 分组，再按目录优先、名称升序打印。[`Path.glob()`](zipp/__init__.py#L412-L419)
从 `self.root.namelist()` 取得候选名称。在分组之前，zipp 已经补齐了缺少的父目录。
这样只需扫描一次名称列表，代价是要在内存里保存分组结果。

## 9. 名称补全的内部实现

当前版本（`dc7de0b`）没有名为 `complete_names` 的方法。要追踪名称补全，从
[`CompleteDirs.namelist()`](zipp/__init__.py#L111-L122) 入手。它先调用
`super().namelist()` 取得归档原有的名称，再将 `_implied_dirs(names)` 推导出的目录追加到末尾。
[包的 `__all__`](zipp/__init__.py#L22) 只列出 `Path`，下文直接调用内部函数是为了观察实现。

### 一个共享父目录的例子

两个文件共用 `docs/api/`，归档里已有 `docs/`。另一个文件位于 `img/raw/`，两级目录都缺失。

```pycon
>>> import zipp
>>> names = ['docs/api/a.txt', 'docs/api/b.txt', 'docs/', 'img/raw/c.bin']
>>> list(zipp._ancestry(names[0]))
['docs/api/a.txt', 'docs/api', 'docs']
>>> list(zipp._parents(names[0]))
['docs/api', 'docs']
>>> list(zipp.CompleteDirs._implied_dirs(names))
['docs/api/', 'img/raw/', 'img/']

```

1. [`_ancestry()` 和 `_parents()`](zipp/__init__.py#L25-L68) 从当前路径向上逐级拆分。
   `_parents()` 用 `islice` 跳过第一项，所以文件本身不会被当成目录。
2. `_implied_dirs()` 用 `chain.from_iterable` 串起各条路径的父级，逐项加上 `/`。
   前两个文件各产生一次 `docs/api/` 和 `docs/`。
3. [`_difference()`](zipp/__init__.py#L75-L80) 把原始名称放进集合，过滤掉已经显式写入的
   `docs/`，保留两次出现的 `docs/api/`。即使显式目录排在文件后面，也能正确过滤。
4. [`_dedupe`](zipp/__init__.py#L71-L72) 是 `dict.fromkeys` 的别名，按首次出现的顺序去重。
   `list(...)` 取出字典的键，所以 `docs/api/` 只补一次，`img/raw/` 排在 `img/` 前面。
   去重只作用于新推导的目录，原始条目顺序和重复项都保留。

### 为什么 namelist() 有七项，infolist() 只有四项？

下面沿用第 1 节的 `BytesIO`、`ZipFile` 和 `Path`，重新创建一个内存 ZIP。

```pycon
>>> archive = BytesIO()
>>> with ZipFile(archive, 'w') as zf:
...     for name in names:
...         zf.writestr(name, b'')
>>> with ZipFile(archive) as zf:
...     root = Path(zf)
...     print(type(root.root).__name__, len(zf.namelist()), len(zf.infolist()))
...     print(zf.getinfo('docs/api/').is_dir())
...     print([p.at for p in root.glob('**') if p.is_dir()])
FastLookup 7 4
True
['docs/', 'docs/api/', 'img/raw/', 'img/']

```

`infolist()` 仍然列出 ZIP 中实际存储的四条记录。三个隐含目录只出现在补全后的名称列表中。
[`getinfo()`](zipp/__init__.py#L134-L143) 先查原始记录，查不到时，仅对名称集合中以
`/` 结尾的目录临时构造 `ZipInfo`。查询 `'docs/api'` 或 `'missing/'` 仍会抛出 `KeyError`。
而 `root / 'docs/api'` 会先经 [`resolve_dir()`](zipp/__init__.py#L124-L132) 补上末尾的 `/`。

### 哪些查询会用到缓存？

[`Path.__init__()`](zipp/__init__.py#L303-L314) 调用 [`FastLookup.make()`](zipp/__init__.py#L145-L159)。
传入普通只读 `ZipFile` 时，它将该对象的类改为 [`FastLookup`](zipp/__init__.py#L172-L190)。
两个 `cached_property` 各自按需计算。

| 操作 | 需要的数据 | 首次调用时的工作 |
| --- | --- | --- |
| `iterdir()`、`glob()` | `_namelist` | 补全并缓存有序名称列表 |
| `exists()`、`joinpath()` 中的 `resolve_dir()` | `_name_set_prop` | 由补全后的列表建集合，列表尚未缓存时先计算列表 |

只读模式下，多次调用 `namelist()` 返回同一个列表。若只想对显示结果排序，用
`sorted(zf.namelist())` 可保留缓存顺序。普通可写 `ZipFile` 经包装后使用 `CompleteDirs`，
每次重新计算，因而能看到[后续写入的条目](tests/test_path.py#L296-L309)。

### 什么时候会真的写入目录？

[`CompleteDirs.inject()`](zipp/__init__.py#L161-L169) 会用 `writestr(name, b'')` 写入缺失目录。
如果需要这些记录，调用顺序很重要。下面从同一份归档复制两份，写入后都用标准库重新打开核对。

```pycon
>>> def stored_dirs(wrap_first):
...     copy = BytesIO(archive.getvalue())
...     with ZipFile(copy, 'a') as zf:
...         if wrap_first:
...             Path(zf)
...         zipp.CompleteDirs.inject(zf)
...     with ZipFile(copy) as zf:
...         return [info.filename for info in zf.infolist() if info.is_dir()]
>>> stored_dirs(wrap_first=False)
['docs/', 'docs/api/', 'img/raw/', 'img/']
>>> stored_dirs(wrap_first=True)
['docs/']

```

`inject()` 以传入对象的 `namelist()` 为输入。先调用 `Path(zf)` 会让同一个 `zf` 返回补全后的列表，
此时再次推导就找不到缺失目录了。[项目的测试数据](tests/test_path.py#L72-L77) 在包装前调用
`inject()`，用来比较显式目录与隐含目录的行为。只想浏览或打印目录树时，用 `Path` 即可。

## 10. 中文文件名与内容解码

[中文路径测试](test_path_edges.py#L49-L72)分别检查条目名称和读取结果。能找到 `说明.txt`
只说明名称匹配成功。文件内容的编码由写入方决定，[`read_text()`](zipp/__init__.py#L371-L378)
会按指定编码解码。示例中的 `legacy.txt` 用 GBK 写入，按 UTF-8 读取会抛出
`UnicodeDecodeError`。已知原编码时可按 GBK 重读。编码未知时先用 `read_bytes()` 保留原始字节。

## 11. 打包校验失败时如何处理输出文件？

[打包示例](examples/pack_and_verify.py#L55-L77) 用 `archive.open('xb')` 创建输出。
若文件已存在，`FileExistsError` 在进入清理逻辑前就会抛出，原文件得以保留。
创建成功后，[校验函数](examples/pack_and_verify.py#L35-L52) 通过 `zipp.Path` 对比名称和内容，
不一致时抛出 `ValueError`。打包或校验中途失败会删除本次创建的 ZIP，再用 `raise` 将原异常交给调用方。
这里捕获 `BaseException` 是为了在用户中断时也执行清理。

## 12. zipp.Path 的异常处理与错误场景

在仓库根目录运行 `python3 -m examples.error_handling`。脚本在临时目录中构造归档，
演示 12 种错误，结束后自动清理。以下行为在 CPython 3.12.3 和本仓库版本上验证过。

### 同一个 FileNotFoundError，应该在哪里捕获？

打开磁盘上的 ZIP 和读取包内文件都可能抛出 `FileNotFoundError`。
假设 `config.txt` 可以缺省，但 ZIP 必须存在，就把 `try` 限制在读取条目的那一行。
[`read_optional_text()`](examples/error_handling.py#L11-L21) 只在包内文件缺失时返回
`None`。调用方用 `is None` 判断是否采用默认值，从而保留用户明确写入的空字符串。

```pycon
>>> from examples.error_handling import read_optional_text
>>> from pathlib import Path as DiskPath
>>> from tempfile import TemporaryDirectory
>>> from zipfile import ZipFile
>>> with TemporaryDirectory() as tmp:
...     archive = DiskPath(tmp) / 'demo.zip'
...     try:
...         read_optional_text(archive, 'config.txt')
...     except FileNotFoundError:
...         print('请先创建归档')
...     with ZipFile(archive, 'w') as zf:
...         zf.writestr('empty.txt', b'')
...     print(read_optional_text(archive, 'config.txt') is None)
...     print(repr(read_optional_text(archive, 'empty.txt')))
请先创建归档
True
''

```

### 按失败的操作定位问题

| 触发操作 | 异常 | 原因与处理 |
| --- | --- | --- |
| 打开缺失的归档 | `FileNotFoundError` | 检查磁盘路径。先成功打开 ZIP，再处理包内路径 |
| 将普通文本当作 ZIP 打开 | `zipfile.BadZipFile` | 由标准库识别归档格式。它不属于 `OSError`，需要单独捕获 |
| 读取缺失的包内文件 | `FileNotFoundError` | 拼接路径可以成功，[`Path.open()`](zipp/__init__.py#L328-L339) 在读模式下才检查存在性 |
| 对缺失条目调用 `is_symlink()` | `KeyError` | [底层查询](zipp/__init__.py#L404-L410) 调用 `getinfo()`，可以先检查 `exists()` |
| 对目录调用 `read_bytes()` | `IsADirectoryError` | `open()` 优先判断目录。即使 `missing/` 不存在，读取它也会触发这个异常 |
| 对普通文件调用 `iterdir()` | `NotADirectoryError` | [调用时就检查目录类型](zipp/__init__.py#L395-L399)。遍历前用 `is_dir()` 区分 |
| `open('rb', encoding='utf-8')` | `ValueError` | [二进制模式](zipp/__init__.py#L339-L346) 不接受编码参数。直接用 `read_bytes()` 或改为文本模式 |
| 将 GBK 示例文件按 UTF-8 读取 | `UnicodeDecodeError` | 错误发生在解码时。它是 `ValueError` 的子类，要单独处理时先捕获它 |
| `glob('')` 或 `glob('docs/**.txt')` | `ValueError` | [模式不能为空](zipp/__init__.py#L412-L419)，[`**` 必须独占路径段](zipp/glob.py#L105-L117)。只匹配一层用 `docs/*.txt` |
| 向只读归档写入或在归档关闭后读取 | `ValueError` | 由底层 `ZipFile` 抛出。按用途选择打开模式，并在 `with` 块内完成读写 |

### 容易误判的正常返回

合法的匹配模式没有命中时，`glob()` 返回空迭代器。路径以 `/` 结尾时，
`iterdir()` 也可能对缺失目录返回空迭代器。需要区分“空目录”和“目录缺失”时，
先检查包内目录的 `exists()`。根目录的 `at` 为空，应单独处理，见第 3 节。

```pycon
>>> from io import BytesIO
>>> import zipp
>>> data = BytesIO()
>>> with ZipFile(data, 'w') as zf:
...     zf.writestr('empty/', b'')
>>> with ZipFile(data) as zf:
...     root = zipp.Path(zf)
...     print(list(root.glob('*.csv')))
...     for folder in (root / 'empty', root / 'missing/'):
...         print(folder.at, folder.exists(), list(folder.iterdir()))
[]
empty/ True []
missing/ False []

```
