# pathspec 学习笔记

## 解决什么问题

`pathspec` 用一组有顺序的规则筛选文件路径。比如备份项目时，可以跳过日志和构建目录，同时保留指定的日志。规则只需编译一次，就能反复检查单条路径、过滤已有的路径列表，或遍历磁盘上的目录树。

内置规则采用 `.gitignore` 语法。普通规则选中路径，行首的 `!` 表示取消选中，空行和以 `#` 开头的注释不参与匹配。**把规则当作忽略清单时，匹配成功表示应忽略该路径。** 要列出应保留的文件，可在批量匹配时传入 `negate=True`。

```python
from pathspec import GitIgnoreSpec

spec = GitIgnoreSpec.from_lines(["*.log", "!keep.log", "build/"])
files = ["app.log", "keep.log", "build/out.txt", "main.py"]

assert spec.match_file("app.log")
assert list(spec.match_files(files)) == ["app.log", "build/out.txt"]
assert list(spec.match_files(files, negate=True)) == ["keep.log", "main.py"]
assert spec.check_file("keep.log").index == 1
```

## 公开 API

### 创建规则集

| 入口 | 用途 |
| --- | --- |
| `PathSpec(patterns)` | 用已编译的 `Pattern` 对象创建规则集。最后一条匹配的有效规则决定结果。 |
| `PathSpec.from_lines(pattern_factory, lines)` | 逐行编译规则。工厂可以是注册名（如 `"gitignore"`）、模式类或返回 `Pattern` 的函数。 |
| `GitIgnoreSpec.from_lines(lines)` | 创建 `PathSpec` 的子类实例。默认使用 `GitIgnoreSpecPattern`，还会检查祖先目录是否被忽略。 |

`lines` 可传规则列表、`text.splitlines()` 的结果或打开的文本文件。两种规则集都支持关键字参数 `backend`，默认按 `"best"` 自动选择，候选依次为 `"re2"`、`"hyperscan"` 和内置的 `"simple"`。用 `spec.patterns` 查看编译后的规则，用 `len(spec)` 计数，用 `+` 或 `+=` 按顺序合并规则集。

两种入口的区别可以用下面的例子看出。只给子文件写例外规则时，`GitIgnoreSpec` 仍会忽略整个 `build/` 目录下的文件。

```python
from pathspec import GitIgnoreSpec, PathSpec

rules = ["build/", "!build/keep.txt"]
assert not PathSpec.from_lines("gitignore", rules).match_file("build/keep.txt")
assert GitIgnoreSpec.from_lines(rules).match_file("build/keep.txt")
```

### 匹配路径与查询原因

两种规则集共用以下实例方法。批量方法都返回迭代器。

| 方法 | 返回内容 |
| --- | --- |
| `match_file(file)` | 单条路径的布尔结果。 |
| `match_files(files)` | 筛选后的原始路径对象，保留输入顺序。 |
| `match_entries(entries)` | 筛选后的 `TreeEntry` 对象，匹配时自动为目录补上分隔符。 |
| `match_tree_files(root)` | 遍历目录树，给出匹配文件相对于 `root` 的路径字符串。 |
| `match_tree_entries(root)` | 遍历目录树，给出匹配的文件和目录条目。 |
| `check_file(file)` | 一个 `pathspec.util.CheckResult`，记录原路径、匹配结论和规则下标。 |
| `check_files(files)` | 每条输入路径的检查结果，包括未匹配的路径。 |
| `check_tree_files(root)` | 目录树中每个文件的检查结果。 |

`CheckResult.file` 保存原路径。`include` 为 `True` 表示选中，`False` 表示被否定规则取消，`None` 表示没有规则命中。后两种情况在 `match_file()` 中都返回 `False`。`index` 是决定结果的规则在 `spec.patterns` 中从 0 开始的下标，未命中时为 `None`。

- `match_file()` 接受单个字符串或路径对象。`match_files()` 接受由这些路径组成的可迭代对象。两者都只检查传入的路径，不查询文件系统。
- 四个批量 `match_*` 方法支持 `negate=True`。目录树方法还支持 `on_error` 错误回调和 `follow_links`，默认跟随符号链接。检测到目录循环时会抛出 `pathspec.RecursivePathError`。

### 单条规则与辅助接口

| 接口 | 用途 |
| --- | --- |
| `pathspec.Pattern`、`pathspec.RegexPattern` | 单条规则的基类和正则实现。`Pattern.match_file()` 返回匹配对象或 `None`。`RegexPattern.pattern_to_regex()` 返回正则表达式和 `include` 标志。 |
| `pathspec.lookup_pattern(name)`、`pathspec.util.register_pattern(name, pattern_factory)` | 查询和注册规则工厂。`"gitignore"` 默认注册为 `GitIgnoreBasicPattern`。 |
| `pathspec.patterns.gitignore.basic.GitIgnoreBasicPattern`、`pathspec.patterns.gitignore.spec.GitIgnoreSpecPattern` | 分别实现基础规则和更贴近 Git 行为的规则。都提供 `escape()` 转义文件名，严格模式 `errors="raise"` 下的语法错误会触发 `pathspec.patterns.gitignore.GitIgnorePatternError`。 |
| `pathspec.util.normalize_file()`、`append_dir_sep()` | 前者统一路径分隔符并清理冗余路径片段，后者检查磁盘上的 `Path`，为目录补上末尾分隔符。 |
| `pathspec.util.iter_tree_files()`、`iter_tree_entries()` | 遍历目录树，分别产生相对路径和 `TreeEntry`。条目提供 `name`、`path`、`is_dir()`、`is_file()`、`is_symlink()` 和 `stat()`。 |
| `pathspec.util.match_file()`、`check_match_file()`、`detailed_match_files()` | 直接用已编译规则检查规范化路径，分别返回布尔值、结论与下标、路径到 `MatchDetail` 的映射。 |

旧接口中，`PathSpec.match_tree()` 已由 `match_tree_files()` 取代，旧模式名 `"gitwildmatch"` 已弃用。包级函数 `pathspec.match_files()` 也已弃用，实例方法 `spec.match_files()` 仍是推荐用法。

## 示例 01 · 基本用法

[ex01_basic.py](examples_local/ex01_basic.py) 用 `PathSpec.from_lines("gitignore", ["*.py", "!test_*.py"])` 编译两条规则。第一条选中各级目录中的 Python 文件，第二条排除文件名以 `test_` 开头的文件。

在项目根目录运行 `python3 -B examples_local/ex01_basic.py`，实际输出如下。

```text
match_file('main.py') = True
match_file('src/utils.py') = True
match_file('tests/test_utils.py') = False
match_file('README.md') = False
match_files(files) = ['main.py', 'src/utils.py']
```

`match_file()` 逐条给出判断，`match_files()` 按输入顺序返回匹配的路径。示例用 `list()` 展开迭代器，方便直接查看结果。

## 示例 02 · 筛选要保留的文件并查看原因

[ex02_more.py](examples_local/ex02_more.py) 用 `GitIgnoreSpec.from_lines(["*.zip", "!sample.zip", "dist/"])` 创建忽略清单。`match_files(files)` 列出应忽略的文件，加上 `negate=True` 则列出应保留的文件。用 `check_file()` 可以查看每条路径的判断依据。

在项目根目录运行 `python3 -B examples_local/ex02_more.py`，实际输出如下。

```text
match_files(files) = ['archive.zip', 'dist/sample.zip']
match_files(files, negate=True) = ['fixtures/sample.zip', 'README.md']
CheckResult(file='archive.zip', include=True, index=0)
CheckResult(file='fixtures/sample.zip', include=False, index=1)
CheckResult(file='dist/sample.zip', include=True, index=2)
CheckResult(file='README.md', include=None, index=None)
```

- `fixtures/sample.zip` 命中例外规则 `!sample.zip`（`index=1`），因此保留。另一个同名文件 `dist/sample.zip` 因父目录被 `dist/`（`index=2`）忽略而跳过。
- `README.md` 没有命中任何规则，`include` 和 `index` 都是 `None`。可见 `negate=True` 同时保留了命中例外规则的文件和未命中规则的文件。

## 示例 03 · 空输入、特殊字符与无效规则

在项目根目录运行 [ex03_edge.py](examples_local/ex03_edge.py)（`python3 -B examples_local/ex03_edge.py`），实际输出如下。

```text
empty rules = CheckResult(file='notes.txt', include=None, index=None)
empty files = []
unescaped = False
escaped pattern = \#draft\[1\].txt
escaped matches = ['#draft[1].txt']
default = CheckResult(file='report[.txt', include=None, index=None)
strict = GitIgnorePatternError(Invalid git pattern: 'report[.txt')
```

- **空输入**　规则列表为空时，`check_file("notes.txt")` 仍返回检查结果，`include` 和 `index` 都是 `None`。路径列表为空时，`match_files([])` 不产生任何结果。
- **特殊字符**　把 `#draft[1].txt` 直接当作规则会被解析为注释。`GitIgnoreSpecPattern.escape()` 转义了行首的 `#` 和方括号，使规则只匹配带有字面量 `[1]` 的文件名。
- **无效规则**　`report[.txt` 中的方括号没有闭合。`GitIgnoreSpec` 默认忽略这条规则。若要在编译时发现错误，可用 `GitIgnoreSpecPattern(invalid, errors="raise")` 并捕获 `GitIgnorePatternError`。

## 示例 04 · 预览项目备份清单

[ex04_real.py](examples_local/ex04_real.py) 在临时目录中创建模拟项目，显式打开其中的 `.backupignore` 读取规则，按相对路径排序后列出备份清单和跳过文件的原因。脚本只做预览，运行结束后自动清理临时目录。

在项目根目录运行 `python3 -B examples_local/ex04_real.py`，实际输出如下。

```text
备份  .backupignore
备份  README.md
跳过  build/app.zip（规则 build/）
跳过  logs/debug.log（规则 *.log）
跳过  src/__pycache__/app.pyc（规则 __pycache__/）
备份  src/app.py
备份  tests/fixtures/sample.log
共 7 个文件，计划备份 4 个，跳过 3 个。
```

`GitIgnoreSpec.from_lines(rules)` 直接读取打开的规则文件。`check_tree_files(root, follow_links=False)` 逐个检查目录树中的文件。对需要跳过的文件，脚本通过 `spec.patterns[result.index]` 找到生效的规则。

两份日志的处理结果不同。`*.log` 让脚本跳过调试日志，而 `!tests/fixtures/sample.log` 保留了测试所需的样例日志。

## 示例 05 · 用 pathspec 和 zipfile 打包发布文档

[ex05_compose.py](examples_local/ex05_compose.py) 用字典模拟项目文件，键是相对路径，值是正文。`build_docs_zip(files)` 先创建 `PathSpec` 实例，再用 `sorted(spec.match_files(files))` 筛选字典的键并排序。`docs/**/*.md` 选中 `docs/` 及其子目录中的 Markdown 文件，`!docs/drafts/` 再排除草稿。

在项目根目录运行 `python3 -B examples_local/ex05_compose.py`，实际输出如下。

```text
5 个候选文件，ZIP 中有 2 个文件。
docs/guide/start.md  # 快速入门
docs/index.md  # 文档首页
```

`zipfile.ZipFile.writestr()` 将选中的路径和正文写入 `io.BytesIO` 中的 ZIP。脚本重新打开压缩包，用 `namelist()` 列出路径，再用 `read()` 读出正文并显示首行标题。整个过程都在内存中完成，不会在磁盘上留下压缩包。

## 示例 06 · 自定义路径分隔符和规则错误处理

[ex06_options.py](examples_local/ex06_options.py) 用 `backend="simple"` 指定内置匹配后端，分别对比匹配时的 `separators` 和编译规则时的 `errors`。

在项目根目录运行 `python3 -B examples_local/ex06_options.py`，实际输出如下。

```text
separators=() -> ['src/main.py']
separators=('\\',) -> ['src/main.py', 'src\\pkg\\utils.py']
errors='legacy' -> ['draft[.txt', 'README.md']
errors='null' -> ['README.md']
errors='raise' -> GitIgnorePatternError(Invalid git pattern: 'draft[.txt')
```

- `separators=()` 关闭分隔符替换。`separators=("\\",)` 让反斜杠也按 `/` 处理，因此 `src/**/*.py` 能匹配两种写法。`match_files()` 返回原始路径，列表中显示的 `\\` 代表一个反斜杠。
- `functools.partial` 把 `errors` 传给 `GitIgnoreBasicPattern`。对于 `draft[.txt` 中未闭合的方括号，`"legacy"` 按普通字符匹配，`"null"` 跳过这条规则并继续处理 `*.md`，`"raise"` 在编译时抛出 `GitIgnorePatternError`。

## 示例 07 · 中文路径、emoji 与 Unicode 规范化

[ex07_unicode.py](examples_local/ex07_unicode.py) 用 `backend="simple"` 比较规则 `笔记/?.md` 对不同文件名的匹配结果，再用固定规则 `资料/café.txt` 检查同一个重音字母的两种 Unicode 写法。

在项目根目录运行 `python3 -B examples_local/ex07_unicode.py`，实际输出如下。

```text
笔记/春.md（春 占 1 个码点） -> True
笔记/春天.md（春天 占 2 个码点） -> False
笔记/🌸.md（🌸 占 1 个码点） -> True
笔记/👍🏽.md（👍🏽 占 2 个码点） -> False
NFC 路径直接匹配 -> True
NFD 路径直接匹配 -> False
NFD 路径转回 NFC 后匹配 -> True
```

- `?` 匹配一个非斜杠的 Unicode 码点。`春` 和 `🌸` 各占一个码点。`👍🏽` 看起来是一个图形，却由 `👍` 和肤色修饰符两个码点组成，所以单个 `?` 无法匹配它。
- `é` 在 NFC 中是 `U+00E9`，在 NFD 中是 `e`（`U+0065`）加组合重音符（`U+0301`）。`pathspec` 不会自动统一这两种写法。需要把它们视为相同名称时，可在编译规则和匹配路径前分别调用 `unicodedata.normalize("NFC", text)`。

## 常见坑

| 遇到的现象 | 原因和处理方法 |
| --- | --- |
| 只传一条规则或路径却遇到 `TypeError` | `from_lines()` 需要逐行输入，单条规则也要写成 `["*.py"]`。检查一个文件用 `spec.match_file("main.py")`，批量接口用 `spec.match_files(["main.py"])`。 |
| 想保留的文件反而被过滤掉 | 像示例 02 那样使用忽略清单时，`True` 表示应忽略。用 `spec.match_files(files, negate=True)` 取出保留项。示例 01 和 05 用规则选取目标文件，直接取匹配项即可。 |
| `!build/keep.txt` 没能保留文件 | 在 `GitIgnoreSpec` 中，`build/` 会忽略父目录本身。若只想保留该目录下的 `keep.txt`，可用 `["build/*", "!build/keep.txt"]`，让父目录仍可参与匹配。 |
| `build/` 匹配不到 `Path("build/")` | `Path` 会去掉末尾的斜杠。已知是目录时传 `str(path) + "/"`，遍历磁盘时也可以用 `match_tree_entries()` 自动识别目录。 |
| 同一批结果第二次遍历为空 | `match_files()` 和 `check_files()` 返回的迭代器只能消费一次。需要重复使用时，像示例 01 那样用 `list()` 收集并保存结果。 |
| 同样缺少右方括号，示例 03 和 06 的行为不同 | 示例 03 用 `GitIgnoreSpec`，默认跳过该规则。示例 06 用 `GitIgnoreBasicPattern`，其默认模式 `"legacy"` 把未闭合的 `[` 当普通字符。要严格检查，给模式类传 `errors="raise"`。 |
| 文件名看起来相同却匹配失败 | 示例 07 中的 `é` 有两种码点组合。先把规则和待匹配路径统一为 NFC，保留原路径供后续读写文件。 |

## 内部实现

`pathspec` 把规则编译和路径匹配分成两个阶段。创建规则集时，`from_lines()` 把规则编译成有序的模式对象，并构建匹配后端。每次查询时，规则集只需把路径规范化，交给后端，再按调用者需要返回布尔值、原路径或检查结果。

### 规则如何存储和编译

| 数据结构 | 保存的内容 | 用途 |
| --- | --- | --- |
| [`util._registered_patterns`](pathspec/util.py) | 注册名到规则工厂的字典 | `PathSpec.from_lines("gitignore", lines)` 据此找到 `GitIgnoreBasicPattern`。[`GitIgnoreSpec.from_lines()`](pathspec/gitignore.py) 默认直接选用 `GitIgnoreSpecPattern`。 |
| [`RegexPattern`](pathspec/pattern.py) | 原始规则 `pattern`、编译后的 `regex`、标志 `include` | `True` 表示选中，`False` 表示取消选中，`None` 表示该规则不参与匹配。 |
| [`PathSpec.patterns`](pathspec/pathspec.py) | 按输入顺序保存的模式对象序列 | 后端通过下标关联原规则。`+=` 合并规则集时会重建后端，直接修改序列可能导致查询结果与序列不一致。 |
| [`CheckResult`](pathspec/util.py) | 不可变的 `file`、`include`、`index` 三个字段 | `check_file()` 把原路径和后端返回的 `(include, index)` 放在一起，方便追查决定结果的规则。 |

内置的 [基础模式](pathspec/patterns/gitignore/basic.py) 和 [GitIgnoreSpec 模式](pathspec/patterns/gitignore/spec.py) 都通过 `pattern_to_regex()` 翻译规则，共用 [base.py](pathspec/patterns/gitignore/base.py) 中的解析函数。

1. 去掉行尾换行和未转义的尾部空格，识别注释、空白规则和行首的 `!`。
2. 按 `/` 切分路径段，跳过完整方括号表达式内部的斜杠。记录末尾的目录标记，合并相邻的 `**` 段。例如，`*.log` 会补上前导 `**` 段，以匹配任意层级的文件名。
3. 逐段生成正则表达式。以 `src/**/*.py` 为例，`src` 从根目录开始匹配，中间的 `**` 允许零层或多层目录，`*.py` 中的 `*` 只能在同一段内匹配。最后由 `RegexPattern` 调用 `re.compile()`，后续查询复用编译结果。

在 Python 3.11 及以上版本，遇到多个通配符可能引起大量回溯时，`_atomize_stars()` 和 `_atomize_globstars()` 会用正则原子组固定部分已经匹配的片段，减少失败后反复尝试的次数。

### 一条路径如何得到匹配结果

[`normalize_file()`](pathspec/util.py) 用 `os.fspath()` 读取路径，把指定的分隔符换成 `/`，合并 `//` 和 `/./`，再去掉开头的 `./` 或 `/`。例如 `./out//./keep.log` 送入后端时是 `out/keep.log`，而 `CheckResult.file` 仍保留原始输入。

以 `lines = ["", "# logs", "*.log", "build/", "!keep.log"]` 为例。`from_lines()` 跳过空字符串，注释仍占据 `patterns[0]`。后端先为规则编号，再过滤掉 `include=None` 的规则，所以 `index` 对应 `spec.patterns` 的下标，不能直接当作输入文件的行号。

下表列出本地 `simple` 后端对同一组规则返回的 `(include, index)`。

| 输入路径 | `PathSpec` | `GitIgnoreSpec` |
| --- | --- | --- |
| `src/run.log` | `(True, 1)` | `(True, 1)` |
| `./out//./keep.log` | `(False, 3)` | `(False, 3)` |
| `build/keep.log` | `(False, 3)` | `(True, 2)` |
| `README.md` | `(None, None)` | `(None, None)` |

- [`SimplePsBackend`](pathspec/_backends/simple/pathspec.py) 将有效规则按逆序存为 `(index, include, regex, pattern)` 元组列表。通常直接调用 `regex.search()`，自定义匹配逻辑则调用 `pattern.match_file()`。第一次命中就返回，因此 `build/keep.log` 由下标 3 的 `!keep.log` 决定。
- [`SimpleGiBackend`](pathspec/_backends/simple/gitignore.py) 利用正则捕获组 `ps_d` 标记的斜杠位置，区分路径本身和祖先目录的匹配。发现匹配后，`_match_ancestor()` 从外到内检查各级目录，遇到第一个被忽略的目录就返回其规则下标。这里 `build/` 被下标 2 的规则忽略，因此子文件的例外规则无法生效。

检查某一级祖先时会传入 `check_ancestors=False`，避免重复检查更外层的目录。若有 `P` 条有效规则、`D` 级祖先目录，`simple` 后端对普通规则集最多检查 `P` 条规则，对 `GitIgnoreSpec` 最多检查 `(D + 1) × P` 次。这里统计规则检查次数，单次正则搜索的耗时还取决于表达式和路径长度。

`match_file()` 返回 `bool(include)`，因此否定规则命中和没有规则命中都会得到 `False`。`match_files()` 用生成器逐条筛选原始路径，传入 `negate=True` 时对最终的 `include` 取反，两种情况都会被保留。

### 可选后端如何保持规则优先级

[`_backends/agg.py`](pathspec/_backends/agg.py) 在 `backend="best"` 时按 `re2`、`hyperscan`、`simple` 的顺序选择可用后端。若有规则重写了 `match_file()`，或正则编译标志无法转换，自动选择会回到 `simple`。

[RE2](pathspec/_backends/re2/pathspec.py) 一次查询正则集合，得到命中的表达式编号。[Hyperscan](pathspec/_backends/hyperscan/pathspec.py) 扫描路径时通过回调报告命中。两者都用编号查回原规则下标，并在直接命中的规则中选下标最大的一条，从而消除引擎报告顺序的影响。`GitIgnoreSpec` 还会单独检查祖先目录。

### 目录树如何遍历

[`iter_tree_files()` 和 `iter_tree_entries()`](pathspec/util.py) 用 `os.scandir()` 做深度优先遍历，按需产出相对路径或 `TreeEntry`。后者缓存文件状态，`match_entries()` 据此识别目录，只在用于匹配的字符串末尾补 `/`，保留原来的 `entry.path`。遍历与匹配各自独立，所以忽略某个目录仍可能扫描其中的文件。

递归期间，`memo` 字典把当前分支中每个目录的真实路径映射到相对路径。进入目录时若真实路径已在字典中，就抛出 `RecursivePathError`。退出目录时删除对应记录，其他分支通过符号链接再次访问同一目录不会被误判为循环。

## 本地测试与示例运行汇总

使用 Python 3.12.3 在项目根目录运行，导入当前目录的 `pathspec/` 包。

| 检查范围 | 运行方式 | 结果 |
| --- | --- | --- |
| 本地测试 | `python3 -B -m unittest test_local` | 47 个测试方法全部通过，无跳过 |
| 全部示例 | 对 `examples_local/` 下的 ex01 至 ex07 逐个运行 `python3 -B` 加脚本路径 | 7 个脚本均正常退出，标准输出共 41 行，与各示例记录逐行一致 |
| 项目全量测试（含上述本地测试） | `python3 -B -m unittest discover` | 共 404 个测试方法，0 失败、0 错误，跳过 3 个测试方法和 1700 个子测试 |

全量测试中，缺少可选模块 `re2` 和 `hyperscan` 导致 2 个测试方法和 1700 个子测试跳过。另有 1 个测试要求路径不区分大小写，当前平台不满足该条件。本轮没有需要修复的失败项。
