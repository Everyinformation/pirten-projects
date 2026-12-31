# charset-normalizer 源码学习笔记

## 1. 解决的问题

`charset-normalizer` 处理来源编码未知的原始字节，尝试找出可用的字符集，并把内容解码成 Python `str`。它定位为 Chardet 的替代方案，重点包括完整载荷验证、避免把触发 `UnicodeDecodeError` 的候选当作结果，以及在解码后依据字符频率推测语言。

库使用 Python 标准库提供的编码器。源码从 `encodings.aliases` 构造支持的编码名，同时保留少量额外的代码页名称。Python 运行时注册的自定义 codec 也可以参与解码。源码版本为 `3.5.3`。

它解决的是“原始文件字节采用什么编码”的问题。已经成为 Unicode 字符串后的乱码修复属于其他工具的职责，README 以 ftfy 作为区分示例。

## 2. README 中的主要用法和能力

- `from_bytes`、`from_fp`、`from_path` 接收字节、二进制文件指针或路径，返回候选结果集合。
- 结果可以通过 `best()` 取最佳候选，再用 `str(result)` 得到 Unicode 文本。
- `CharsetMatch.output()` 可以把解码结果重新编码，默认目标编码为 UTF-8。
- `detect` 提供接近 Chardet 的字典接口，方便迁移旧代码。
- 命令行程序名为 `normalizer`，也可以运行 `python -m charset_normalizer`。它能输出 JSON 检测结果，并可选择把文件规范化为 Unicode 文件。
- README 声明所有 Python 核心库提供 codec 的 IANA 字符集名称都可用，也支持注册自定义 codec。

## 3. 检测流程

主要实现位于 `src/charset_normalizer/api.py` 的 `from_bytes`。

1. 输入必须是 `bytes` 或 `bytearray`。空输入会返回一个空文本的 UTF-8 结果。
2. 库先查看开头的 SIG/BOM，也会在前 8192 个字节中寻找 `encoding`、`charset` 或 `coding` 声明。声明的编码会被优先尝试。
3. 检测器按多字节编码优先的顺序遍历候选编码。`cp_isolation` 可以限制候选集合，`cp_exclusion` 可以排除候选。
4. 载荷按若干块取样。默认 `steps=5`、`chunk_size=512`，候选在超过默认 `threshold=0.2` 的混乱度后会提前淘汰。对大载荷使用延迟解码和额外的完整性检查。
5. `md.py` 的 `mess_ratio` 计算解码文本的混乱度，也称 chaos。检测器会综合不可打印字符、异常符号或标点、过多重音、可疑 Unicode 区段、异常单词、CJK 字符、片假名、大小写模式和阿拉伯文孤立形等信号。
6. 通过混乱度初筛的文本进入 `cd.py`。它按 Unicode 区段分层，比较字符出现顺序与内置语言频率表，得到 coherence 以及可能的语言列表。`language_threshold` 控制语言匹配门槛。
7. 结果按混乱度、coherence 和多字节使用情况排序。产生相同解码文本的编码会被合并为一个主结果及其 `submatch`。若没有普通结果且 `enable_fallback=True`，ASCII、UTF-8 或声明的编码可能作为保守回退。
8. 检测到 SIG/BOM 时，结果会记录 `bom=True`。一般情况下签名会从输出文本中剥离，UTF-16 和 UTF-32 保留解码所需的 BOM 语义。

Cython 文件 `cd.pyx` 和 `md.pyx` 是语言一致性与混乱度检测的加速实现，和同名 `.py` 模块提供相同的主要算法。`_cython_compat.pxd`、`md.pxd` 为编译声明。

## 4. 顶层公开 API

以下名称由 `src/charset_normalizer/__init__.py` 的 `__all__` 导出。

| API | 作用和返回值 |
| --- | --- |
| `from_bytes(sequences, steps=5, chunk_size=512, threshold=0.2, cp_isolation=None, cp_exclusion=None, preemptive_behaviour=True, explain=False, language_threshold=0.1, enable_fallback=True)` | 检测 `bytes` 或 `bytearray`，返回 `CharsetMatches`。`explain=True` 会为检测过程临时启用详细日志。 |
| `from_fp(fp, steps=5, chunk_size=512, threshold=0.20, cp_isolation=None, cp_exclusion=None, preemptive_behaviour=True, explain=False, language_threshold=0.1, enable_fallback=True)` | 读取已有二进制文件指针并调用 `from_bytes`，不会关闭文件指针。返回 `CharsetMatches`。 |
| `from_path(path, steps=5, chunk_size=512, threshold=0.20, cp_isolation=None, cp_exclusion=None, preemptive_behaviour=True, explain=False, language_threshold=0.1, enable_fallback=True)` | 以二进制模式打开路径，调用 `from_fp`，返回 `CharsetMatches`。文件打开错误会向调用方传播。 |
| `is_binary(fp_or_path_or_payload, steps=5, chunk_size=512, threshold=0.20, cp_isolation=None, cp_exclusion=None, preemptive_behaviour=True, explain=False, language_threshold=0.1, enable_fallback=False)` | 接受路径、二进制文件指针、`bytes` 或 `bytearray`。当检测不到候选时返回 `True`。默认关闭回退，使判断更严格。 |
| `detect(byte_str, should_rename_legacy=False, **kwargs)` | 兼容 Chardet 的迁移接口，返回包含 `encoding`、`language`、`confidence` 的字典。额外关键字会发出警告并被忽略，接口已标记为弃用但源码暂未计划移除。 |
| `CharsetMatch` | 单个编码候选及其解码、混乱度、语言和字母表信息。 |
| `CharsetMatches` | 按可信程度排序的候选集合，支持迭代、长度、布尔判断、整数索引和编码名索引。 |
| `set_logging_handler(name="charset_normalizer", level=logging.INFO, format_string="%(asctime)s \| %(levelname)s \| %(message)s")` | 给指定日志记录器添加流处理器并设置日志级别。 |
| `__version__`、`VERSION` | 版本字符串 `"3.5.3"` 和由点分割得到的版本列表。 |

### 模块级检测接口和工具

这些名称可以从对应子模块导入。顶层检测接口受到向后兼容承诺，工具函数主要服务于复用和实现分析，兼容性承诺较弱。

- `charset_normalizer.md.mess_ratio(decoded_sequence, maximum_threshold=0.2, debug=False)` 返回解码文本的混乱度浮点数。
- `charset_normalizer.cd.coherence_ratio(decoded_sequence, threshold=0.1, lg_inclusion=None)` 返回按语言和比例组成的列表。
- `charset_normalizer.utils.is_accentuated`
- `charset_normalizer.utils.remove_accent`
- `charset_normalizer.utils.unicode_range`
- `charset_normalizer.utils.is_latin`
- `charset_normalizer.utils.is_punctuation`
- `charset_normalizer.utils.is_symbol`
- `charset_normalizer.utils.is_emoticon`
- `charset_normalizer.utils.is_separator`
- `charset_normalizer.utils.is_case_variable`
- `charset_normalizer.utils.is_cjk`
- `charset_normalizer.utils.is_hiragana`
- `charset_normalizer.utils.is_katakana`
- `charset_normalizer.utils.is_hangul`
- `charset_normalizer.utils.is_thai`
- `charset_normalizer.utils.is_unicode_range_secondary`
- `charset_normalizer.utils.any_specified_encoding`
- `charset_normalizer.utils.is_multi_byte_encoding`
- `charset_normalizer.utils.identify_sig_or_bom`
- `charset_normalizer.utils.should_strip_sig_or_bom`
- `charset_normalizer.utils.iana_name`
- `charset_normalizer.utils.is_cp_similar`

### `CharsetMatch` 的主要属性和方法

- `encoding` 返回规范化的 Python 编码名。
- `encoding_aliases` 返回 Python 编码别名。
- `bom` 与 `byte_order_mark` 表示是否检测到 SIG/BOM。
- `language` 返回最可能的语言，无法推断时为 `"Unknown"`。`languages` 返回完整候选语言名列表。
- `chaos` 和 `coherence` 返回 0 到 1 范围内的原始比例。`percent_chaos` 和 `percent_coherence` 返回四舍五入后的百分数。
- `raw` 返回原始字节。`alphabets` 返回解码文本使用的 Unicode 区段名。
- `could_be_from_charset` 列出能产生相同文本的主编码和子匹配编码。
- `submatch` 与 `has_submatch` 用于查看等价编码的合并结果。
- `fingerprint` 是解码文本的哈希值，用于去重。
- `output(encoding="utf_8")` 返回按目标编码重新编码的字节。
- `str(match)` 触发或复用解码，并返回 Unicode 文本。`repr(match)` 提供编码和指纹摘要。

### `CharsetMatches` 的主要操作

- `matches.best()` 返回排序后的第一项，没有结果时返回 `None`。
- `matches.first()` 是为兼容旧代码保留的 `best()` 别名。
- `matches[0]` 按位置取结果，`matches["cp1252"]` 也可以按编码名或别名查找。
- `append(match)` 会保持排序，并在文本指纹和混乱度相同的情况下合并为 `submatch`。

## 5. 兼容接口 `detect`

`detect` 内部调用 `from_bytes(...).best()`，再把结果映射成 Chardet 风格的字典。`confidence` 基于 `1 - chaos`，未知语言在该字典中表现为空字符串。UTF-8 的 BOM 结果会改写为 `utf_8_sig`。对于小于 32 字节、非 ASCII/UTF-8 且没有 BOM 的样本，源码会额外降低高置信度，提醒调用方样本可能不足。`should_rename_legacy=True` 时会保留库的现代编码名称，否则尽量使用 Chardet 习惯的旧名称。

## 6. 命令行接口

`normalizer` 和 `python -m charset_normalizer` 接受一个或多个文件。README 展示的选项包括 `-v/--verbose`、`-a/--with-alternative`、`-n/--normalize`、`-m/--minimal`、`-r/--replace`、`-f/--force`、`-t/--threshold`。源码还提供 `-i/--no-preemptive`，用于忽略文件中的编码声明。

默认输出 JSON。每个 CLI 结果包含路径、编码、别名、替代编码、语言、字母表、BOM 标志、百分比形式的 chaos 和 coherence、规范化后路径以及是否为首选结果。规范化操作写出 UTF-8，`--replace` 用于原地写回，未指定时会生成带原编码后缀的新文件名。

## 7. 限制和使用注意

- 任何字符集检测都依赖足够的文本。极短输入通常只能得到有限证据。
- 多种语言共用相同字母时，语言判断可能不可靠。HTML 标签和其他语言内容混在一起就是 README 提到的例子。
- 检测器从字节候选中选择最合理的解码结果，结果仍属于启发式判断。需要确定来源时应结合文件格式、协议或元数据。
- `is_binary` 的判断基于同一套解码和混乱度启发式。没有候选通常强烈提示输入是二进制或无法识别的文本。

## 8. 示例 01：最基本用法

示例文件为 `examples_local/ex01_basic.py`。它把项目的 `src` 目录置于导入路径首位，用 `from_bytes` 检测一段 UTF-8 字节，再用 `best()` 和 `str()` 读取最佳结果。

在项目根目录运行：

```bash
python3 examples_local/ex01_basic.py
```

实际输出：

```text
encoding=utf_8
language=Unknown
text=你好，世界！ Hello
```

## 9. 示例 02：`from_path` 与参数组合

示例文件为 `examples_local/ex02_more.py`。它读取项目内的 `README.md`，通过 `cp_isolation=["utf_8"]` 只测试 UTF-8，使用 `threshold=0.3` 放宽混乱度上限，并用 `preemptive_behaviour=False` 忽略文本中的编码声明预判。

在项目根目录运行：

```bash
python3 examples_local/ex02_more.py
```

实际输出：

```text
encoding=utf_8
candidate_count=1
chaos=5.06%
text_prefix='<h1 align="center">Charset Detection, fo'
```

## 10. 示例 03：边界情况

示例文件为 `examples_local/ex03_edge.py`，覆盖空输入、UTF-8 BOM 与重音字符、明显的二进制字节，以及把字符串误传给 `from_bytes` 的异常情况。

在项目根目录运行：

```bash
python3 examples_local/ex03_edge.py
```

实际输出：

```text
empty_encoding=utf_8
empty_text=''
bom_encoding=utf_8
bom_detected=True
bom_text='café'
binary_is_binary=True
invalid_type_error=TypeError
```

## 11. 示例 04：真实场景中的旧编码转换

示例文件为 `examples_local/ex04_real.py`。它把仓库中的 `data/sample-french-1.txt` 当作收到的旧编码文本文件，使用 `from_path(...).best()` 识别编码，再调用 `CharsetMatch.output("utf_8")` 写入临时 UTF-8 文件，最后重新检测输出文件进行验证。选择较长的真实样本可以减少短文本在相近代码页之间产生的歧义。

在项目根目录运行：

```bash
python3 examples_local/ex04_real.py
```

实际输出：

```text
source_file=sample-french-1.txt
source_encoding=cp1252
source_language=French
normalized_encoding=utf_8
normalized_first_line='JEAN-BAPTISTE POQUELIN MOLIÈRE'
```

## 12. 本地 unittest

测试文件为 `test_local.py`，使用 `unittest` 覆盖基本 `from_bytes`、文件路径和文件指针入口、`is_binary`、兼容接口 `detect`，以及 `CharsetMatches` 的索引和 `CharsetMatch.output()`。

在项目根目录运行：

```bash
python3 test_local.py
```

实际输出：

```text
test_detect_legacy_shape (__main__.CharsetNormalizerLocalTests.test_detect_legacy_shape) ... ok
test_from_bytes_basic (__main__.CharsetNormalizerLocalTests.test_from_bytes_basic) ... ok
test_from_path_and_from_fp (__main__.CharsetNormalizerLocalTests.test_from_path_and_from_fp) ... ok
test_is_binary (__main__.CharsetNormalizerLocalTests.test_is_binary) ... ok
test_result_collection_and_output (__main__.CharsetNormalizerLocalTests.test_result_collection_and_output) ... ok

----------------------------------------------------------------------
Ran 5 tests in 0.044s

OK
```

首轮用很短的中文样本测试 `detect` 时得到过 `johab`，因此测试改用足够长的 ASCII 文本来稳定验证兼容接口的返回结构。这也与前文记录的短样本启发式局限相符。

## 13. 边界测试扩展

在 `test_local.py` 中新增了边界用例，覆盖空 `bytes`、空 `bytearray`、`None` 类型错误、空 `CharsetMatches` 容器，以及 `steps=999`、`chunk_size=1`、`threshold=1.0` 和 `language_threshold=1.0` 的参数组合。

运行完整测试：

```bash
python3 test_local.py
```

实际结果为 **7 个测试全部通过**：

```text
test_detect_legacy_shape (__main__.CharsetNormalizerLocalTests.test_detect_legacy_shape) ... ok
test_empty_and_invalid_inputs (__main__.CharsetNormalizerLocalTests.test_empty_and_invalid_inputs) ... ok
test_extreme_parameters_and_empty_collection (__main__.CharsetNormalizerLocalTests.test_extreme_parameters_and_empty_collection) ... ok
test_from_bytes_basic (__main__.CharsetNormalizerLocalTests.test_from_bytes_basic) ... ok
test_from_path_and_from_fp (__main__.CharsetNormalizerLocalTests.test_from_path_and_from_fp) ... ok
test_is_binary (__main__.CharsetNormalizerLocalTests.test_is_binary) ... ok
test_result_collection_and_output (__main__.CharsetNormalizerLocalTests.test_result_collection_and_output) ... ok

----------------------------------------------------------------------
Ran 7 tests in 0.034s

OK
```

## 14. 错误路径测试

在 `test_local.py` 中新增错误路径用例，覆盖不存在的文件路径、未知输出编码、向 `CharsetMatch` 添加自身、向 `CharsetMatches` 添加非法对象，以及 `cp_isolation` 仅包含不存在编码时返回空集合的情况。

运行完整测试：

```bash
python3 test_local.py
```

实际结果为 **8 个测试全部通过**：

```text
test_detect_legacy_shape (__main__.CharsetNormalizerLocalTests.test_detect_legacy_shape) ... ok
test_empty_and_invalid_inputs (__main__.CharsetNormalizerLocalTests.test_empty_and_invalid_inputs) ... ok
test_error_paths (__main__.CharsetNormalizerLocalTests.test_error_paths) ... ok
test_extreme_parameters_and_empty_collection (__main__.CharsetNormalizerLocalTests.test_extreme_parameters_and_empty_collection) ... ok
test_from_bytes_basic (__main__.CharsetNormalizerLocalTests.test_from_bytes_basic) ... ok
test_from_path_and_from_fp (__main__.CharsetNormalizerLocalTests.test_from_path_and_from_fp) ... ok
test_is_binary (__main__.CharsetNormalizerLocalTests.test_is_binary) ... ok
test_result_collection_and_output (__main__.CharsetNormalizerLocalTests.test_result_collection_and_output) ... ok

----------------------------------------------------------------------
Ran 8 tests in 0.035s

OK
```

## 15. 示例 05：组合标准库生成 JSON 报告

示例文件为 `examples_local/ex05_compose.py`。它使用 `pathlib.Path` 管理路径，使用 `tempfile.TemporaryDirectory` 建立隔离工作区，使用 `shutil.copyfile` 准备两份本地样本，再调用 `from_path` 扫描文件并用 `json.dumps` 生成编码报告。

在项目根目录运行：

```bash
python3 examples_local/ex05_compose.py
```

实际输出：

```json
[
  {
    "file": "legacy_french.txt",
    "encoding": "cp1252",
    "language": "French",
    "chaos": 0.083
  },
  {
    "file": "unicode_french.txt",
    "encoding": "utf_8",
    "language": "French",
    "chaos": 0.1
  }
]
```

## 16. 示例 06：不常用参数组合

示例文件为 `examples_local/ex06_options.py`。它固定候选为 UTF-8，设置 `steps=5`、`chunk_size=512`、`threshold=0.2`，关闭编码声明预判和回退，并比较 `language_threshold=1.0` 与 `language_threshold=0.01` 的语言判断结果。示例还把 UTF-8 同时放入 `cp_isolation` 和 `cp_exclusion`，观察排除后得到的空结果集合。

在项目根目录运行：

```bash
python3 examples_local/ex06_options.py
```

实际输出：

```text
strict_language=Unknown
strict_coherence=0.0%
relaxed_language=French
relaxed_coherence=82.71%
excluded_count=0
```

## 17. 为示例补充单元测试

在 `test_local.py` 中新增了两个测试。`test_composed_json_report` 覆盖 `ex05_compose.py` 的临时目录、批量 `from_path` 检测和 JSON 序列化。`test_uncommon_option_combinations` 覆盖 `ex06_options.py` 的严格与宽松 `language_threshold`，以及 `cp_exclusion` 造成空结果的情况。

运行完整测试：

```bash
python3 test_local.py
```

实际结果为 **10 个测试全部通过**：

```text
test_composed_json_report (__main__.CharsetNormalizerLocalTests.test_composed_json_report) ... ok
test_detect_legacy_shape (__main__.CharsetNormalizerLocalTests.test_detect_legacy_shape) ... ok
test_empty_and_invalid_inputs (__main__.CharsetNormalizerLocalTests.test_empty_and_invalid_inputs) ... ok
test_error_paths (__main__.CharsetNormalizerLocalTests.test_error_paths) ... ok
test_extreme_parameters_and_empty_collection (__main__.CharsetNormalizerLocalTests.test_extreme_parameters_and_empty_collection) ... ok
test_from_bytes_basic (__main__.CharsetNormalizerLocalTests.test_from_bytes_basic) ... ok
test_from_path_and_from_fp (__main__.CharsetNormalizerLocalTests.test_from_path_and_from_fp) ... ok
test_is_binary (__main__.CharsetNormalizerLocalTests.test_is_binary) ... ok
test_result_collection_and_output (__main__.CharsetNormalizerLocalTests.test_result_collection_and_output) ... ok
test_uncommon_option_combinations (__main__.CharsetNormalizerLocalTests.test_uncommon_option_combinations) ... ok

----------------------------------------------------------------------
Ran 10 tests in 0.153s

OK
```

## 18. 内部实现

### 编码表和共享数据

- `constant.py` 集中保存 SIG/BOM 字节序列、Unicode 区段、语言字符频率和代码页集合。`IANA_SUPPORTED` 由 Python `encodings.aliases` 的别名值与少量额外代码页组成，`_IANA_NAMES` 把别名规范化到 Python codec 名称。
- `_SINGLE_BYTE_DECODERS` 用于识别每个字节独立解码的编码。`_KNOWN_MB_DECODERS`、`_CJK_DECODERS` 记录已知多字节及 CJK 编码，检测器据此安排顺序和执行优化。
- `IANA_SUPPORTED_SIMILAR` 是预计算的相似单字节编码图。某编码的混乱度初筛失败后，和它相似的编码可以直接跳过。
- `FREQUENCIES` 保存语言的字符频率顺序。`_FREQUENCIES_RANK` 和 `_FREQUENCIES_SET` 是导入时建立的排名字典与集合，避免在热路径中反复线性查找或构造集合。

### `from_bytes` 的候选流水线

1. 函数先校验输入类型，处理 `explain` 日志设置和空输入特例。SIG/BOM 与前 8192 字节中的 `encoding`、`charset`、`coding` 声明会进入优先队列，随后加入 ASCII 和 UTF-8。
2. 候选按多字节编码优先的 `IANA_SUPPORTED_MB_FIRST` 遍历。`cp_isolation` 和 `cp_exclusion` 在解码前筛选候选，已测试集合防止重复工作。
3. 每个候选先尝试严格解码。普通大小的单字节编码可以延迟完整解码，先对原始字节切片进行混乱度探测。超大载荷只解码前段并在通过初筛后检查剩余部分。
4. `cut_sequence_chunks` 负责取样。单字节编码可以直接按字节切片。UTF-8 及其他多字节编码会处理字符边界，状态型编码、UTF-7 或未知多字节 codec 会按已解码文本的比例位置取样，并在必要时回退搜索相邻对齐点。
5. 每个样本调用 `mess_ratio`。均值达到 `threshold` 或失败块达到上限时淘汰候选，并更新相似编码跳过集合。通过初筛的候选再运行语言一致性检测，形成 `CharsetMatch` 加入 `CharsetMatches`。
6. 在 ASCII 和 UTF-8 已测试、某个单字节候选的一致性达到门槛时，检测器会进入定性剪枝模式，跳过目标语言族完全不相交的编码。强 CJK 多字节结果还可以跳过后续单字节编码。没有普通结果时，按声明编码、UTF-8、ASCII 的顺序使用可用回退项。

### 混乱度检测 `md.py`

`CharInfo` 为单个 Unicode 字符缓存可打印性、字母、大小写、重音、Latin/CJK/Arabic 等标志、Unicode 区段和符号类别。ASCII 字符使用导入时创建的 128 项表，其他字符使用无限大小的 `_char_info` LRU 缓存。

`mess_ratio` 让多个 `MessDetectorPlugin` 共享每个字符的 `CharInfo`。当前插件包括过多符号或标点、过多重音、不可打印字符、重复重音、可疑 Unicode 区段、异常单词、少见 CJK、可疑片假名、异常大小写交替和阿拉伯文孤立形。各插件维护计数器并返回独立比例，函数把比例相加后四舍五入。达到最大阈值会提前停止扫描，ASCII 纯文本会跳过对非 ASCII 才有意义的检测器。

### 语言一致性 `cd.py`

`alpha_unicode_split` 先丢弃非字母字符，再依据 Unicode 区段和兼容区段把文本分成多个层。每层统计字符出现次数并形成从高到低的字符顺序。`alphabet_languages` 用字符集合覆盖率筛选可能语言，`characters_popularity_compare` 再比较文本排名和语言频率排名，得到 0 到 1 的比例。

`coherence_ratio` 对每层应用语言门槛，保留达到门槛的语言和比例，并过滤带 em dash 的替代语言标签。多块样本的结果由 `merge_coherence_ratios` 按语言求平均后重新排序。单字节编码的目标语言来自其解码后 Unicode 区段，多字节 CJK 编码则由内置的日文、中文和韩文集合提供提示。

### 结果对象和排序

`CharsetMatch` 保存原始载荷、编码名、混乱度、BOM 标志、语言列表和可选的已解码文本。文本采用惰性解码，`str(match)` 首次访问时才生成并缓存。相同解码文本的指纹是 `hash(str(match))`，短于大载荷阈值且指纹与混乱度相同的编码会合并成 `submatch`。

`CharsetMatch.__lt__` 先比较混乱度。混乱度差小于 0.005 时，一致性差距较大则优先一致性更高者，双方都接近时再依据多字节使用率或混乱度决定。`CharsetMatches` 延迟排序并保持候选集合的有序状态，既支持位置索引，也支持编码名或别名索引。

### 辅助和加速实现

`utils.py` 提供编码别名归一化、SIG/BOM 识别、声明编码提取、代码页相似度、日志处理器和分块解码。`is_binary` 根据输入类型调用相应入口，最后以结果集合是否为空判断，并默认关闭回退以保持严格性。

`cd.pyx` 和 `md.pyx` 使用 Cython 重写语言排名、Unicode 层和字符扫描热路径，`.pxd` 文件声明 C 结构和字段。没有编译加速时，同名 `.py` 实现提供相同的 Python 级算法和接口。

## 19. 示例 07：Unicode 和中文文本

示例文件为 `examples_local/ex07_unicode.py`。它检测仓库中的中文样本，读取最佳结果的编码、语言、coherence 和字母表，再用 `is_cjk` 与 `unicode_range` 检查首个汉字的 Unicode 属性。

在项目根目录运行：

```bash
python3 examples_local/ex07_unicode.py
```

实际输出：

```text
encoding=big5
language=Chinese
coherence=11.41%
alphabets=['Basic Latin', 'CJK Compatibility Forms', 'CJK Symbols and Punctuation', 'CJK Unified Ideographs', 'Control character', 'Halfwidth and Fullwidth Forms']
first_character='維'
first_character_is_cjk=True
first_character_range=CJK Unified Ideographs
```

## 20. 参数化多用例测试

在 `test_local.py` 中使用 `unittest.subTest` 增加两组多用例测试。第一组覆盖 ASCII、普通 UTF-8、UTF-8 BOM 和中文文本的编码、解码文本及 BOM 标志。第二组覆盖空输入、ASCII 文本、带 BOM 的文本和二进制字节的 `is_binary` 结果。

运行完整测试：

```bash
python3 test_local.py
```

实际结果为 **12 个测试全部通过**：

```text
test_composed_json_report (__main__.CharsetNormalizerLocalTests.test_composed_json_report) ... ok
test_detect_legacy_shape (__main__.CharsetNormalizerLocalTests.test_detect_legacy_shape) ... ok
test_empty_and_invalid_inputs (__main__.CharsetNormalizerLocalTests.test_empty_and_invalid_inputs) ... ok
test_error_paths (__main__.CharsetNormalizerLocalTests.test_error_paths) ... ok
test_extreme_parameters_and_empty_collection (__main__.CharsetNormalizerLocalTests.test_extreme_parameters_and_empty_collection) ... ok
test_from_bytes_basic (__main__.CharsetNormalizerLocalTests.test_from_bytes_basic) ... ok
test_from_path_and_from_fp (__main__.CharsetNormalizerLocalTests.test_from_path_and_from_fp) ... ok
test_is_binary (__main__.CharsetNormalizerLocalTests.test_is_binary) ... ok
test_multiple_binary_classification_cases (__main__.CharsetNormalizerLocalTests.test_multiple_binary_classification_cases) ... ok
test_multiple_encoding_cases (__main__.CharsetNormalizerLocalTests.test_multiple_encoding_cases) ... ok
test_result_collection_and_output (__main__.CharsetNormalizerLocalTests.test_result_collection_and_output) ... ok
test_uncommon_option_combinations (__main__.CharsetNormalizerLocalTests.test_uncommon_option_combinations) ... ok

----------------------------------------------------------------------
Ran 12 tests in 0.140s

OK
```

## 21. 常见坑

- 样本太短时，多个代码页可能都能解码，启发式排序会出现误判。应尽量提供更长的文本，并结合文件格式或协议元数据。前面的短中文 `detect` 测试曾得到 `johab`，短 CP1252 文本也曾被判为相近的 `cp1250`。
- 编码识别成功不代表语言一定能识别。UTF-8 本身没有固定的目标语言集合，中文 UTF-8 文本可能得到 `language="Unknown"`。此时可以结合 `alphabets`、`coherence` 和业务上下文判断。
- `language_threshold` 设得过高会让语言结果变成 `Unknown`，即使编码结果正确。示例 06 中 `1.0` 与 `0.01` 就产生了不同语言结果。
- `cp_isolation` 会缩小候选集合，`cp_exclusion` 会排除候选。两者同时排除唯一候选时，函数会返回空的 `CharsetMatches`，调用方应检查 `best()` 是否为 `None`。
- `is_binary` 默认关闭回退候选，结果为空时返回 `True`。短文本、特殊控制字节和自定义阈值都可能影响这个启发式判断，不能把它当作文件格式鉴定器。
- `from_bytes` 只接受 `bytes` 或 `bytearray`。`from_fp` 会读取当前文件指针位置的全部内容，但不会替调用方关闭文件。`from_path` 会自己以二进制模式打开和关闭文件。
- BOM 的检测状态保存在 `CharsetMatch.bom`。`str(match)` 通常会把签名字节产生的 BOM 字符剥离，因此 `bom=True` 和返回文本不含 `\ufeff` 可以同时成立。
- `CharsetMatch.output()` 会重新编码文本，目标编码无法表示的字符会按源码中的 `replace` 策略处理。错误的源编码判断可能在转换时留下已经无法恢复的字符。
- `detect` 是 Chardet 兼容接口，编码名称、未知语言和置信度字段遵循兼容映射。需要完整候选列表、BOM、字母表或混乱度信息时应使用 `from_bytes` 等现代接口。
- 本地示例和测试都显式把仓库的 `src` 目录放到导入路径首位。直接使用环境中已安装的同名包可能得到不同版本、不同候选顺序或不同输出。

## 22. 本地完整验证汇总

本步运行了本地测试和 `examples_local/` 下的全部示例。

```bash
python3 test_local.py
for file in $(find examples_local -maxdepth 1 -type f -name 'ex*.py' -print | sort); do
    python3 "$file"
done
```

验证结果如下。

- `test_local.py` 运行 **12 个测试，全部通过**，结果为 `OK`。
- `ex01_basic.py` 到 `ex07_unicode.py` 共 **7 个示例全部成功退出**。
- 示例结果与前文记录一致。编码结果包括 UTF-8、CP1252 和 Big5，参数示例也分别得到预期的语言阈值和空候选结果。
- 本次没有发现失败项，因此没有额外修正测试或示例文件。

## 23. 总结与适用场景

### 总结

`charset-normalizer` 从原始字节中筛选可行的 Python codec，使用完整载荷验证、混乱度启发式和语言一致性排序候选，再通过 `CharsetMatch` 提供解码文本、编码名、语言、BOM、字母表和重新编码能力。`CharsetMatches` 保留多个可能结果，调用方可以取 `best()`，也可以检查替代编码。

### 适用场景

- 读取上传文件、字幕、日志或数据交换文件时处理未知或历史编码。
- 批量扫描目录并生成编码报告，或将确认后的旧编码文件转换为 UTF-8。
- 在需要判断文本与二进制内容的入口使用 `is_binary` 做启发式预检。
- 在已有 Chardet 代码中先用 `detect` 进行兼容迁移，再逐步改用 `from_bytes`、`from_path` 和结果对象接口。
- 对中文、日文、韩文和多种 Latin 字符集混合的文本查看候选编码、Unicode 区段和语言提示。

### 使用边界

- 检测结果是启发式判断。样本越短，近似代码页产生歧义的概率越高，应优先结合文件格式、协议声明或业务元数据。
- 语言字段用于辅助排序和说明，文本包含多种语言或共享字母时需要谨慎解释。编码正确时语言仍可能为 `Unknown`。
- `CharsetMatch.output()` 适合已确认源编码的规范化流程。错误的源编码选择或目标编码不可表示的字符会影响输出内容。
- 对已经解码成 Unicode 的乱码字符串，应该使用面向 Unicode 修复的工具。这个库的输入重点是原始字节。

### 建议的调用流程

1. 尽可能从文件格式或协议取得候选编码范围。
2. 使用 `from_bytes`、`from_fp` 或 `from_path` 获取 `CharsetMatches`。
3. 检查 `best()` 是否为 `None`，再查看 `encoding`、`chaos`、`coherence`、`language` 和 `bom`。
4. 对需要保留选择的场景检查 `submatch`、`could_be_from_charset` 和其他候选。
5. 确认结果后调用 `str(match)` 读取文本，或调用 `output("utf_8")` 写出规范化字节。

本项目的本地示例和测试都从当前仓库的 `src` 目录导入，避免把环境中安装的其他版本当作验证对象。
