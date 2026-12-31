# wheel 0.48.0 学习笔记

## 解决什么问题

Wheel 是 PEP 427 定义的 Python 预构建分发格式。`.whl` 是一个 ZIP 归档，包含待安装的文件和 `.dist-info/` 元数据。安装工具可以直接使用构建产物，省去在目标机器上从源码构建的步骤。

本项目主要提供 `wheel` 命令，用于检查、解包、重新打包和转换分发包。修改归档时，需要让文件名、兼容性标签和文件清单保持一致。例如，修改包内文件后，`wheel pack` 会重新计算文件哈希并生成 `RECORD`。

## 命令行接口

`wheel` 和 `python -m wheel` 使用同一套命令。入口分别见 `pyproject.toml` 和 `src/wheel/__main__.py`，子命令在 `src/wheel/_commands/__init__.py` 注册。

| 命令 | 用途 |
| --- | --- |
| `wheel info <文件.whl>` | 查看名称、版本、兼容性标签、依赖和大小。加 `-v` 列出文件。 |
| `wheel unpack <文件.whl>` | 解包到目标目录下的 `名称-版本/`，读取文件时校验哈希。 |
| `wheel pack <已解包目录>` | 根据 `.dist-info/WHEEL` 中的标签重新打包。可用 `--build-number` 和 `--local-version` 调整构建号和本地版本。 |
| `wheel tags <文件.whl> …` | 增删或替换 Python、ABI、平台标签，也可修改构建号。生成新文件时默认保留原件。 |
| `wheel convert <路径> …` | 将 `.egg` 归档、`.egg` 目录或旧式 Windows 安装包（wininst）转成 `.whl`。 |
| `wheel version`、`wheel help` | 显示工具版本或命令帮助。 |

## Python API

`wheel.__version__` 给出工具版本。`wheel.wheelfile` 的 `__all__` 明确导出以下三个名称。

| 名称 | 用途 |
| --- | --- |
| `WheelFile(file, mode="r", compression=ZIP_DEFLATED)` | 继承 `zipfile.ZipFile`，支持 `with`，为 ZIP 读写增加 wheel 文件名解析和 `RECORD` 处理。 |
| `WheelError` | 文件名无效、缺少 `RECORD`、文件哈希缺失或不匹配等情况引发的异常。 |
| `WHEEL_INFO_RE` | 匹配 wheel 文件名，提取 `namever`、`name`、`ver`、可选的 `build` 以及 `pyver`、`abi`、`plat`。 |

### WheelFile 常用成员

- `parsed_filename` 保存文件名匹配结果。`dist_info_path` 和 `record_path` 分别指向归档内的元数据目录和文件清单。
- 读取时，构造函数先加载 `RECORD` 中的预期哈希。`open()` 或继承的 `read()` 读到文件末尾时才比对哈希。仅打开归档不会校验全部文件。
- `write()` 写入本地文件，`writestr()` 写入内存中的内容，`write_files(base_dir)` 递归写入目录并跳过旧的 `RECORD`。这些方法默认用 SHA-256 记录文件摘要。
- 在 `"w"` 模式下写入文件后，`close()` 将路径、哈希和字节数写入 `RECORD`。退出 `with` 块时会自动调用它。

## 构建命令与兼容接口

- `wheel.bdist_wheel.bdist_wheel` 是注册在 `distutils.commands` 下的构建命令类。它从项目构建 wheel，与接收已解包目录的 `wheel pack` 用途不同。自 setuptools 70.1 起，setuptools 已内置该命令，无需为此单独安装 wheel。
- 导入 `wheel.bdist_wheel` 会发出 `FutureWarning`。它优先使用 `setuptools.command.bdist_wheel.bdist_wheel`，导入失败时才使用本地 `wheel._bdist_wheel`。本地实现由 `run()` 组织构建，`get_tag()` 计算兼容性标签，`egg2dist()` 转换元数据，`write_wheelfile()` 写入 `WHEEL`。
- `wheel.metadata` 已转为私有接口，导入会发出 `DeprecationWarning`。为兼容旧代码仍转出 `safe_name`、`safe_extra`、`split_sections`、`requires_to_requires_dist`、`convert_requirements`、`generate_requirements` 和 `pkginfo_to_metadata`。
- `wheel.macosx_libfile` 仅为兼容 setuptools 保留，用于从动态库推算 macOS 平台标签。源码明确提示不要直接导入。`wheel._commands`、`wheel._bdist_wheel`、`wheel._metadata` 和 `wheel._setuptools_logging` 均为内部实现。

## 内部实现

### 从文件名定位元数据

[`WheelFile.__init__()`](src/wheel/wheelfile.py#L65) 先用 `WHEEL_INFO_RE` 匹配文件名，再交给 `zipfile.ZipFile` 打开归档。以 `demo-1.0-2a-py3-none-any.whl` 为例，`parsed_filename` 是正则匹配对象，其中 `namever` 为 `demo-1.0`，`build` 为 `2a`。构建号不参与元数据目录命名，因此清单路径是 `demo-1.0.dist-info/RECORD`。读模式下若精确查找失败，代码会忽略大小写扫描成员名，以兼容包名大小写不同的归档。

### 成员信息和清单索引

| 数据结构 | 存储内容 | 用途 |
| --- | --- | --- |
| `ZipFile.filelist` | 按归档顺序排列的 `ZipInfo` 对象 | 记录成员路径、压缩方式、时间戳和权限等属性。 |
| `_file_hashes` | 以归档内路径为键，值为算法名和摘要组成的二元组 | 写入时保存编码后的摘要字符串，读取时保存解码后的预期摘要字节，便于按路径查找。 |
| `_file_sizes` | 归档内路径到未压缩字节数的映射 | 写入时生成 `RECORD` 第三列。读取时解析这一列，但不使用它校验大小。 |

### 写入时怎样生成 RECORD

1. [`write_files()`](src/wheel/wheelfile.py#L168) 用 `os.walk()` 遍历目录，逐层排序目录名和文件名，将相对路径的分隔符统一为 `/`。它跳过旧清单，把直接位于 `.dist-info` 目录中的其他文件放入 `deferred` 列表，等普通文件写完后再排序写入。
2. [`write()`](src/wheel/wheelfile.py#L190) 一次读入一个完整文件，将文件类型和权限存入 `ZipInfo.external_attr` 的高 16 位，再调用 `writestr()`。生成时间戳时，`SOURCE_DATE_EPOCH` 优先于文件修改时间，日期下限为 ZIP 支持的 1980-01-01。
3. [`writestr()`](src/wheel/wheelfile.py#L207) 将字符串编码为 UTF-8，调用父类方法写入 ZIP。对清单自身以外的成员，它用未压缩的内容计算 SHA-256，把摘要转为去掉末尾填充符 `=` 的 URL 安全 Base64 字符串，并记下字节数。
4. [`close()`](src/wheel/wheelfile.py#L238) 仅在归档仍打开、模式为 `"w"` 且 `_file_hashes` 非空时生成清单。`csv.writer` 按字典插入顺序输出各行，最后追加清单自身的路径，并留空摘要和大小，避免自引用。

以示例 01 的 `demo.py` 为例，文件末尾的换行也计入 26 个字节。以下摘录了清单中的文件行和最后一行。

```csv
demo.py,sha256=42RWtGlGNdQQYfX1omlaTitkVEekUrKGCkoRM4uNEUw,26
demo-1.0.dist-info/RECORD,,
```

### 读取时何时校验

打开归档时，构造函数用 `csv.reader` 解析清单，跳过空摘要，拒绝不支持的算法以及 MD5、SHA-1，并将解码后的摘要放入 `_file_hashes`。`RECORD`、`RECORD.jws` 和 `RECORD.p7s` 预先登记为 `(None, None)`，允许它们没有摘要。

读取普通文件时，[`open()`](src/wheel/wheelfile.py#L134) 先按路径查找预期摘要。缺少记录会立即触发 `WheelError`。有摘要时，它包装 ZIP 成员流的 `_update_crc()`，每次保留原有的 CRC 检查，并用同一块解压数据更新哈希。底层流到达末尾时才比较摘要，若不匹配则抛出 `WheelError`。

这解释了示例 04 的两项检查。比较必需文件清单能发现打包时遗漏的模板，逐个读完成员才能核对已有文件的内容。只调用 `namelist()` 不会验证成员内容。分块读取可以限制单次读取的数据量，而 `write()` 仍需容纳整个源文件。

### 标签和元数据怎样进入归档

- [`pack.compute_tagline()`](src/wheel/_commands/pack.py#L127) 把每个 `Tag` 拆成 Python、ABI、平台三列，各列分别去重、排序并用点连接。例如 `py3-none-any` 和 `py2-none-any` 合并为文件名中的 `py2.py3-none-any`。
- [`tags()`](src/wheel/_commands/tags.py#L50) 先核对文件名与 `WHEEL` 中各列的标签集合和构建号，再用集合的并集、差集或替换处理用户参数。文件名变化时，它用 `itertools.product()` 展开三列的全部组合，逐条写回 `Tag`，复制其他文件并让新归档重新生成 `RECORD`。
- [`convert()`](src/wheel/_commands/convert.py#L304) 按输入选择 egg 文件、egg 目录或 wininst 对应的读取类。各类的 `generate_contents()` 逐个产出路径和文件内容，同时收集元数据。依赖由 [`generate_requirements()`](src/wheel/_metadata.py#L116) 转换为 `Requires-Dist` 和 `Provides-Extra` 字段，最后写入 `METADATA`。兼容旧版 setuptools 的 [`bdist_wheel.run()`](src/wheel/_bdist_wheel.py#L394) 则先准备构建目录、转换包信息并写入 `WHEEL`，再调用同一个 `WheelFile.write_files()` 打包。

## 示例 01 · 用 WheelFile 创建和读取 wheel

在仓库根目录运行 `python3 -I -B -S examples_local/ex01_basic.py`。脚本从本地 `src/wheel` 导入 `WheelFile`，在临时目录中创建归档，列出成员并读回 `demo.py`。运行结束后临时目录自动清理。

### 实际输出

```text
demo-1.0-py3-none-any.whl
  demo.py
  demo-1.0.dist-info/METADATA
  demo-1.0.dist-info/WHEEL
  demo-1.0.dist-info/RECORD
读回 demo.py 的内容
message = "Hello, wheel!"
```

脚本显式调用三次 `writestr()`，分别写入 `demo.py`、`METADATA` 和 `WHEEL`。退出写入用的 `with` 块时，`WheelFile.close()` 会再调用一次 `writestr()`，写入第四个文件 `RECORD`。

## 示例 02 · 用 write_files() 批量打包目录

在仓库根目录运行 `python3 -I -B -S examples_local/ex02_more.py`。脚本在临时目录中准备一个 Python 包、嵌套的数据文件和两份元数据，再用 `WheelFile(path, mode="w", compression=ZIP_STORED)` 创建归档。

`write_files(str(root))` 递归写入目录，保留相对于 `root` 的路径。`ZIP_STORED` 表示原样存储，不压缩。输出文件放在 `root` 外，避免打包时把归档本身也读进去。

### 实际输出

```text
demo-1.0-py3-none-any.whl
  demo/__init__.py  ZIP_STORED
  demo/data/greeting.txt  ZIP_STORED
  demo-1.0.dist-info/METADATA  ZIP_STORED
  demo-1.0.dist-info/WHEEL  ZIP_STORED
  demo-1.0.dist-info/RECORD  ZIP_STORED
已验证 4 个源文件的内容和 RECORD 哈希。
```

重新打开归档后，脚本检查成员清单和每个成员的 `compress_type`，包括自动生成的 `RECORD`。随后用 `read()` 完整读回四个源文件，触发哈希校验，并逐一与原文比较。

## 示例 03 · 空文件、特殊字符路径与异常输入

在仓库根目录运行 `python3 -I -B -S examples_local/ex03_edge.py`。脚本从本地 `src/wheel` 导入 `WheelFile` 和 `WheelError`，用临时目录验证四种边界情况。

### 实际输出

```text
demo/__init__.py 占 0 字节
demo/说明, 第 1 版.txt 的内容为 你好，wheel！
WheelError: Missing empty-1.0.dist-info/RECORD file
WheelError: Bad wheel filename 'demo.whl'
```

- **空文件**仍有一条 `RECORD` 记录，读回的内容是 `b""`。
- **特殊字符路径**包含中文、空格和英文逗号。`RECORD` 使用 CSV 格式，写入时会给含逗号的路径加引号，重新打开后仍可按原路径读取。
- **空归档**没有任何成员，当前版本关闭它时不会生成 `RECORD`。以读模式重新打开时会抛出 `WheelError`。
- **无效文件名** `demo.whl` 缺少版本和兼容性标签。`WheelFile` 在访问文件前就会检查名称并抛出 `WheelError`。

最后两行是脚本捕获并核对过的预期异常。

## 示例 04 · 发布前检查 wheel 是否漏带模板

报表工具 `reportkit` 生成摘要时需要 `reportkit/templates/summary.txt`。如果打包时遗漏模板，自动生成的 `RECORD` 也不会列出它，单靠哈希校验就发现不了遗漏。

在仓库根目录运行 `python3 -I -B -S examples_local/ex04_real.py`。不传参数时，脚本在临时目录中模拟两次打包。第一次缺少模板，脚本捕获预期的 `WheelError`，补齐模板后重新打包。两次结果均符合预期时，演示以退出码 `0` 结束。

### 实际输出

```text
首次打包未通过检查，缺少必需文件 reportkit/templates/summary.txt
补齐模板后，reportkit-1.0-py3-none-any.whl 通过检查。
```

`check_release()` 先将项目要求的路径以及 `METADATA`、`WHEEL` 与归档成员清单比对，再分块读完每个文件，让 `WheelFile` 按 `RECORD` 校验内容。整个过程无需安装或执行包内代码。

检查已有的本地构建产物时，在脚本名后传入 wheel 路径，再逐个列出必需的包内路径。以下命令假设 `dist/` 下已有该文件。检查通过时退出码为 `0`，缺少所列模板时会向标准错误输出原因并返回 `1`。如果只传 wheel 路径，脚本不会自动要求包含模板。

```bash
python3 -I -B -S examples_local/ex04_real.py dist/reportkit-1.0-py3-none-any.whl reportkit/__init__.py reportkit/templates/summary.txt
```

## 示例 05 · 用 email.parser 和 json 生成 wheel 摘要

在仓库根目录运行 `python3 -I -B -S examples_local/ex05_compose.py`。脚本在临时目录中创建示例包 `reportkit`，提取名称、版本、摘要、Python 版本要求、依赖和兼容性标签。两个依赖名来自示例元数据，无需安装。

`summarize(path)` 用 `WheelFile.read()` 读取 `.dist-info/METADATA` 和 `.dist-info/WHEEL`。这两个文件都使用类似邮件头的字段格式，可以直接交给标准库的 `email.parser.BytesParser` 解析。用 `get_all()` 可保留重复出现的 `Requires-Dist` 和 `Tag`，再用 `json.dumps(..., ensure_ascii=False, indent=2)` 输出带中文的 JSON。

### 实际输出

```json
{
  "name": "reportkit",
  "version": "1.0",
  "summary": "生成月度报表",
  "requires_python": ">=3.11",
  "dependencies": [
    "tablekit>=2.0",
    "chartkit>=1.1"
  ],
  "tags": [
    "py3-none-any"
  ]
}
```

## 示例 06 · 为单个文件设置压缩方式和 Unix 权限

在仓库根目录运行 `python3 -I -B -S examples_local/ex06_options.py`。脚本在临时目录中创建 wheel，重新打开后用 `getinfo()` 检查三个成员的压缩方式和脚本的权限，并读回脚本与数据文件核对内容。

- **普通模块**用字符串路径写入，沿用 `WheelFile(..., compression=ZIP_DEFLATED)` 的归档默认值。
- **已压缩的 CSV** 用 `writestr(..., compress_type=ZIP_STORED)` 单独关闭 ZIP 压缩，保留原有的 gzip 数据。
- **可执行脚本**用 `ZipInfo` 指定成员属性。`create_system = 3` 表示 Unix，`external_attr` 的高 16 位保存文件类型和权限。新建的 `ZipInfo` 默认使用 `ZIP_STORED`，因此写入脚本时显式指定 `compress_type=ZIP_DEFLATED`。

### 实际输出

```text
reportkit/__init__.py  ZIP_DEFLATED
reportkit/data/sample.csv.gz  ZIP_STORED
reportkit-1.0.data/scripts/reportkit  ZIP_DEFLATED
脚本权限为 0o755，脚本和 CSV 内容校验通过。
```

## 示例 07 · 中文路径与 Unicode 规范化

在仓库根目录运行 `python3 -I -B -S examples_local/ex07_unicode.py`。脚本用 `unicodedata.normalize()` 将同一句问候语分别转换为 NFC 和 NFD，写入 wheel 内两个中文路径。读回时，`WheelFile.read()` 校验各文件的摘要。脚本另用 `csv.reader` 解析 `RECORD`，核对每个文件的字节数，并确认两条记录的摘要不同。

### 实际输出

```text
greetings/文案/问候_NFC.txt  9 个码位  21 个 UTF-8 字节
greetings/文案/问候_NFD.txt  10 个码位  22 个 UTF-8 字节
两份文件的 RECORD 摘要不同，统一为 NFC 后均为「你好，café！🌍」。
```

两份文本中的 `é` 看起来一样。NFC 用一个码位 `U+00E9`，占 2 个 UTF-8 字节。NFD 用字母 `e`（`U+0065`）和组合重音符（`U+0301`），共占 3 个字节。这个差异解释了输出中多出的一个码位和一个字节。

`WheelFile.writestr()` 直接将字符串编码为 UTF-8，保留原有的规范化形式。`RECORD` 的大小和摘要都取决于写入的字节。比较文本是否等价时，可先把两份文本统一为 NFC。

## 常见坑

| 现象 | 原因与处理 |
| --- | --- |
| 运行后找不到示例生成的 `.whl` | 7 个示例无参数运行时都使用临时目录，结束后自动清理。[示例 04](examples_local/ex04_real.py) 的 `dist/` 命令用于检查已有归档。 |
| 文件以 `.whl` 结尾，仍报 `Bad wheel filename` | [示例 03](examples_local/ex03_edge.py) 中的 `demo.whl` 缺少版本和标签。可对照 `demo-1.0-py3-none-any.whl` 检查各段。 |
| 重新打开时提示缺少 `RECORD` | 当前版本只在 `"w"` 模式下关闭归档且有文件摘要时自动生成清单。按[示例 01](examples_local/ex01_basic.py) 先写入成员，退出写入块后再读。零字节文件也会产生摘要。 |
| 打包时把输出文件也收进归档 | `write_files()` 会遍历输入目录。像[示例 02](examples_local/ex02_more.py) 一样，把目标 `.whl` 放在输入目录之外。 |
| 只读到一条依赖或兼容性标签 | 字段可以重复出现。按[示例 05](examples_local/ex05_compose.py) 使用 `get_all("Requires-Dist", [])` 和 `get_all("Tag", [])` 取全。 |
| 指定了归档压缩方式，个别文件仍未压缩 | [示例 06](examples_local/ex06_options.py) 传入的 `ZipInfo` 自带压缩设置。可在 `writestr()` 显式传入 `compress_type`，再用 `getinfo()` 核对。 |
| 解析清单时路径被拆开，或中文文本长度与记录不符 | 按[示例 07](examples_local/ex07_unicode.py) 用 `csv.reader` 处理带逗号的路径，用 `len(data)` 统计读回的原始字节数。解码后的 `len(text)` 统计 Unicode 码位。 |

## 总结与适用场景

拿到一个 `.whl`，可以先看三份文件。`METADATA` 说明包名、版本和依赖，`WHEEL` 声明兼容性标签，`RECORD` 列出归档成员及其摘要和大小。日常检查可直接用 `wheel` 命令。需要批量提取字段或执行项目自己的检查规则时，可以用 `WheelFile` 读取这些文件。

| 任务 | 推荐做法 | 关键判断 |
| --- | --- | --- |
| 排查依赖或版本问题 | 用 `wheel info` 查看版本、标签和依赖。按[示例 05](examples_local/ex05_compose.py) 导出 JSON 还能看到 `Requires-Python`。 | 核对目标 Python 版本是否符合要求，并检查所有 `Requires-Dist` 条目。 |
| 发布前检查资源文件 | 按[示例 04](examples_local/ex04_real.py) 将必需路径与归档成员对照，再读完各成员。 | 打包时遗漏的模板也会从 `RECORD` 中缺席，因此需要独立的必需文件清单。 |
| 调整已有归档的内容 | 用 `wheel unpack` 解包，修改后用 `wheel pack` 重打包。需要逐个设置压缩方式或权限时参考[示例 06](examples_local/ex06_options.py)。 | 重新打开成品，核对内容、权限和新生成的 `RECORD`。 |
| 修正兼容性标签 | 确认目标解释器、ABI 和平台能运行包内代码后，再用 `wheel tags` 更新声明。 | 更改标签不会重新编译二进制扩展，也不会自动增加平台兼容性。 |

如果手头是项目源码，应使用项目配置的构建后端生成 wheel。`wheel pack` 接收的是已解包且带有 `.dist-info/WHEEL` 的目录。使用 setuptools 70.1 及以上版本时，构建命令 `bdist_wheel` 已由 setuptools 提供。

## 本地测试与示例运行汇总

使用 Python 3.12.3 离线运行，已确认测试和示例均从本仓库的 `src/wheel/` 导入 wheel 0.48.0。

| 检查范围 | 运行结果 |
| --- | --- |
| `test_local.py` | 31 个测试全部通过，0 失败、0 错误、0 跳过。其中 `TestWheelFile` 25 个，`TestEx05Compose` 和 `TestEx06Options` 各 3 个。 |
| `examples_local/` | 7 个示例均以退出码 `0` 结束，标准输出与各节记录逐行一致。 |

测试总数按 `unittest` 的测试方法统计，参数化子用例和 7 个示例不另计入。示例 03 捕获的异常和示例 04 首次打包时发现的模板缺失均符合预期。仓库原有的 `tests/` 套件因环境中未安装 `pytest` 未能运行，未计入上述结果。

在仓库根目录可用以下命令复跑本地测试和示例。

```bash
python3 -I -B -S test_local.py -v
for script in examples_local/ex*.py; do
    python3 -I -B -S "$script" || break
done
```
