# Flit 4.2.0 源码笔记

## 解决什么问题

Flit 把一个纯 Python 模块或包做成可安装、可发布的发行包。开发者在 `pyproject.toml` 中声明元数据和依赖，Flit 自动收集子包和包内数据，也能从源码提取版本与摘要，减少漏打文件和重复维护版本号的问题。它适合无需编译扩展或执行自定义构建步骤的项目。

- **`flit`** 面向开发者，提供初始化、构建、本地安装和发布命令。
- **`flit_core`** 面向 pip 等构建前端，负责读取配置、生成元数据、构建 wheel（`.whl`）和源码发行包 sdist（`.tar.gz`）。前端可以单独使用它。

## 公开 Python API

按 [flit_core 的 README](flit_core/README.rst)，公开接口限于 [`flit_core.buildapi`](flit_core/flit_core/buildapi.py) 的标准构建钩子。当前实现提供 PEP 517 构建钩子和 PEP 660 可编辑安装钩子。旧入口 `flit.buildapi` 仅作兼容转发，导入时会发出警告。

构建前端以项目根目录为工作目录，后端读取其中的 `pyproject.toml`。

| 钩子签名 | 作用与返回值 |
| --- | --- |
| `get_requires_for_build_wheel(config_settings=None)` | 返回构建 wheel 所需的额外依赖字符串列表。 |
| `get_requires_for_build_sdist(config_settings=None)` | 同上，供 sdist 构建使用。 |
| `get_requires_for_build_editable(config_settings=None)` | 同上，供可编辑构建使用。 |
| `prepare_metadata_for_build_wheel(metadata_directory, config_settings=None)` | 写入 `METADATA`、`WHEEL` 和可选的 `entry_points.txt`，返回 `.dist-info` 目录名。 |
| `prepare_metadata_for_build_editable(metadata_directory, config_settings=None)` | 与普通 wheel 共用元数据生成逻辑，返回 `.dist-info` 目录名。 |
| `build_wheel(wheel_directory, config_settings=None, metadata_directory=None)` | 将模块或包及元数据写入目标目录中的 wheel，返回文件名。 |
| `build_editable(wheel_directory, config_settings=None, metadata_directory=None)` | 构建用 `.pth` 指向源码目录的 wheel，返回文件名。 |
| `build_sdist(sdist_directory, config_settings=None)` | 归档源码、配置、引用文件和 `PKG-INFO`，返回 `.tar.gz` 文件名。 |

三个依赖查询钩子共用实现。若版本和摘要可从配置或源码的抽象语法树（AST）取得，返回 `[]`。若必须导入模块才能取得所需信息，则返回配置解析得到的 `requires_dist` 列表。三个 `build_*` 钩子返回文件名，两个 `prepare_metadata_for_build_*` 钩子返回目录名，均不含父路径。当前实现未使用 `config_settings`，构建两类 wheel 时也未使用传入的 `metadata_directory`。

## 配置接口 · pyproject.toml

下面是[示例 01](examples_local/ex01_basic.py) 为单文件模块 `demo_pkg.py` 写入的完整配置。构建依赖范围沿用[当前初始化模板](flit/init.py)。根 [README](README.rst) 示例中的 `>=3.2,<4` 对应旧版。

```toml
[build-system]
requires = ["flit_core >=3.11,<5"]
build-backend = "flit_core.buildapi"

[project]
name = "demo-pkg"
requires-python = ">=3.8"
dynamic = ["version", "description"]
```

`[build-system].requires` 声明构建环境所需的包，`[project].requires-python` 声明发行包支持的 Python 版本。示例 01 中的 `>=3.8` 使 wheel 使用 `py3` 标签。省略这一行时，本仓库的 Flit 4.2.0 会为该示例生成 `py2.py3` 标签。

`demo_pkg.py` 的 `__version__` 提供版本，模块文档字符串首行提供摘要。也可以直接填写 `version` 和 `description`，同时从 `dynamic` 移除相应字段。

### `[project]` 字段

| 字段 | 含义与约束 |
| --- | --- |
| `name` | 必填的发行名。默认导入名将连字符换成下划线，类型存根包保留 `-stubs` 后缀。 |
| `version`、`description` | 版本字符串按 PEP 440 规范化，摘要为单行文本。两项都必须直接给出或列入 `dynamic`。 |
| `dynamic` | 仅接受 `version`、`description`、`import-names`、`import-namespaces`。列出的字段不能再静态赋值。 |
| `import-names`、`import-namespaces` | 默认从模块名及其父命名空间推导，显式声明必须匹配。使用这两个字段需要 `flit_core >=4`。 |
| `readme` | 长描述。可用相对路径（`.md`、`.rst`、`.txt`），或用表指定 `content-type` 和 `file`、`text` 二者之一。 |
| `requires-python`、`dependencies`、`optional-dependencies` | 支持的 Python 版本范围、运行依赖列表、按 extra 分组的可选依赖表。 |
| `license`、`license-files` | SPDX 许可证表达式和许可证文件匹配模式列表。旧式 `license` 表可用 `file` 或 `text`，不能与 `license-files` 同用。 |
| `authors`、`maintainers`、`keywords`、`classifiers`、`urls` | 作者和维护者信息、关键词、Trove 分类及项目链接。 |
| `scripts`、`gui-scripts`、`entry-points` | 前两张表将命令名映射到 `模块:函数`。其他插件入口按组写在 `[project.entry-points.<组名>]`，保留组 `console_scripts` 和 `gui_scripts` 由前两张表定义。 |

### Flit 专用配置

- `[tool.flit.module]` 的 `name` 覆盖默认导入名，可用点分名称。Flit 在项目根目录和 `src/` 下查找对应的 `.py` 文件或包目录，必须唯一匹配。
- `[tool.flit.sdist]` 的 `include`、`exclude` 接受相对项目根目录的路径或 glob 列表。排除优先，排除构建必需文件会报错。规则直接作用于 sdist，也会影响从该 sdist 构建的 wheel。
- `[tool.flit.external-data]` 的 `directory` 指向项目内已有的子目录，用于随包安装手册页等包外数据。包内数据自动收集。

4.x 已移除 `[tool.flit.metadata]`、`[tool.flit.scripts]` 和 `[tool.flit.entrypoints]`，对应配置写入 `[project]` 及其子表。`python -m flit.tomlify` 可转换旧 `flit.ini`，但生成的仍是面向 `flit_core <4` 的旧式 TOML。

## 命令行接口

[`flit`](flit/__init__.py) 和 `python -m flit` 都调用 `flit.main(argv=None)`。全局选项有 `-h/--help`、`-V/--version`、`--debug` 和 `-f/--ini-file`（默认读取 `pyproject.toml`）。

| 子命令 | 行为与常用选项 |
| --- | --- |
| `flit init` | 交互生成当前目录的 `pyproject.toml`，可生成许可证文件。 |
| `flit build` | 默认先生成 sdist，再解包构建 wheel，两者写入 `dist/`。可用 `--format wheel` 或 `--format sdist` 选择格式。 |
| `flit install` | 默认调用 pip 安装。用 `--python`、`--user`、`--env` 选择环境，用 `-s/--symlink` 或 `--pth-file` 引用源码，用 `--deps`（默认 `all`，另有 `production`、`develop`、`none`）、`--extras`、`--only-deps` 控制依赖。 |
| `flit publish` | 构建并上传到 PyPI 或指定仓库。共享构建选项，另有 `--repository` 和 `--pypirc`。 |

4.x 的 `build` 与 `publish` 默认采用 `--no-use-vcs`。指定 `--use-vcs` 可从 Git 或 Mercurial 跟踪的文件开始筛选 sdist。`flit_core` 后端本身不查询版本库。

## 内部实现

从 [`buildapi.py`](flit_core/flit_core/buildapi.py) 看，普通 wheel、可编辑 wheel 和 sdist 都要先读配置、定位源码、生成发行元数据。三者共用这套处理逻辑，各自决定把哪些文件写到哪里。下面的类和辅助函数属于 4.2.0 的内部实现。

### 配置如何变成 `LoadedConfig`

[`config.py`](flit_core/flit_core/config.py) 的 `read_flit_config()` 将 UTF-8 TOML 解析为嵌套字典。`prep_toml_config()` 先调用 `read_pep621_metadata()` 处理 `[project]`，再应用 `[tool.flit]` 的设置。字段类型错误、静态字段与 `dynamic` 冲突等会触发 `ConfigError`。

| `LoadedConfig` 字段 | 保存的数据及用途 |
| --- | --- |
| `module`、`metadata` | 前者是定位源码用的导入名，后者是发行元数据字典。项目的 `description` 映射到 `summary`，README 正文映射到 `description`。 |
| `dynamic_metadata` | 若声明了 `dynamic`，将字段名转成集合，用集合求差找出不支持的字段，用交集找出重复赋值。 |
| `reqs_by_extra` | 将规范化后的可选依赖组名映射到依赖列表。普通依赖非空时，另存到内部键 `.none` 供安装器选择。 |
| `entrypoints` | 两层字典，外层按组、内层按入口名索引。示例 04 的命令对应 `entrypoints["console_scripts"]["todo-report"]`。写入 `entry_points.txt` 前两层都按键排序。 |
| `referenced_files`、`sdist_include_patterns`、`sdist_exclude_patterns`、`data_directory` | 分别记录引用的 README 和许可证文件、源码包的包含与排除规则，以及可选的包外数据目录。 |

依赖有两种表示。安装器按组读取 `reqs_by_extra`，发行元数据则需要扁平的 `requires_dist` 列表。例如，`Test_Tools = ["checker"]` 的组名会转成小写，连续的 `-`、`_`、`.` 会合并成一个 `-`。`_expand_requires_extra()` 将这条依赖写成 `checker ; extra == "test-tools"`。若原依赖已有环境条件，函数会给该条件加括号，再用 `and` 连接。组名规范化后发生重名会报错。

### 如何定位源码和提取版本

[`common.py`](flit_core/flit_core/common.py) 的 `Module` 把点分导入名转换成路径，在项目根目录和 `src/` 下分别检查包目录和 `.py` 文件。四个候选中必须恰好有一个存在，否则抛出 `ValueError`。以[示例 06](examples_local/ex06_options.py) 为例，发行名是 `monthly-reports`，导入名是 `demo_tools.reports`。`Module.path` 指向 `src/demo_tools/reports.py`，`source_dir` 指向 `src/`。两者取相对路径，得到 wheel 中的 `demo_tools/reports.py`。

需要动态版本或摘要时，`get_docstring_and_version_via_ast()` 解析源码的抽象语法树，读取模块文档字符串，并查找顶层赋给 `__version__` 的常量。对包而言，它按 `__version__.py`、`_version.py`、`version.py`、`__init__.py` 的顺序检查，前三个文件不存在就跳过。后面文件中找到的赋值优先，包摘要取自 `__init__.py`。

| 调用阶段 | 静态分析取得所需值 | 静态分析缺少所需值 |
| --- | --- | --- |
| 查询构建依赖 | 三个 `get_requires_for_build_*` 钩子均返回 `[]`。 | 返回配置中的 `requires_dist`，此时不会执行目标模块。 |
| 生成元数据 | `get_info_from_module()` 从文档字符串提取首行摘要，校验版本。 | 用 `importlib` 加载目标文件，执行模块代码后读取 `__doc__` 和 `__version__`。临时模块名在 `finally` 中从 `sys.modules` 移除。 |

例如，`__version__ = "1.2"` 可在语法树中直接读取，`__version__ = ".".join(["1", "2"])` 则要执行才能求值。若 `dynamic_metadata` 为空，`get_info_from_module()` 直接返回空字典。

[`normalise_version()`](flit_core/flit_core/versionno.py) 按 PEP 440 用正则表达式拆分版本，去掉数字段的前导零，统一预发布标记再拼接，例如 `v01.02RC1` 变成 `1.2rc1`。`make_metadata()` 依次合并模块默认值、动态结果和配置字典，构造 `Metadata`。同一套 `write_metadata_file()` 逻辑生成 wheel 的 `METADATA` 和 sdist 的 `PKG-INFO`。

### wheel 如何记录文件

1. [`make_wheel_in()`](flit_core/flit_core/wheel.py) 在目标目录建立临时文件。`WheelBuilder.from_ini_path()` 读取配置并准备模块和元数据，据此确定最终文件名。
2. 普通构建通过 `Module.iter_files()` 按稳定顺序遍历源码，跳过 `__pycache__` 和 `.pyc`。可编辑构建通过 `add_pth()` 将 `source_dir` 的绝对路径写入 `.pth` 文件。两种构建都会复制已配置的包外数据到 `.data/data/`，并写出 `.dist-info/`。
3. `_add_file()` 每次读取 8 KiB，写入 ZIP 的同时计算 SHA-256。`_write_to_zip()` 对生成的文本按 UTF-8 编码后计算摘要。两条路径都向 `records` 列表追加 `(归档路径, 摘要, 字节数)`。
4. `write_record()` 最后用 CSV 写出 `RECORD`。摘要用去掉末尾填充符的 URL 安全 Base64 编码，并加上 `sha256=` 前缀。`RECORD` 自身的摘要和大小留空。[示例 05](examples_local/ex05_compose.py) 反向核对了这些记录。
5. 构建成功后，`os.replace()` 将临时文件移到最终路径。构建抛出异常时，`make_wheel_in()` 删除临时文件并重新抛出异常。

### sdist 如何筛选文件

[`SdistBuilder`](flit_core/flit_core/sdist.py) 以项目目录为基准，保留源码的原始目录结构。它在写入压缩包前按以下顺序筛选文件。

1. 初始化时，`FilePatterns` 用递归 glob 展开规则，将文件和目录分别存入集合。匹配时用 Unicode NFC 规范化路径，打开文件时保留原始路径。
2. `select_files()` 收集模块或包、包外数据、配置文件和引用文件。`apply_includes_excludes()` 过滤掉排除项，把其余路径存入集合去重，再补入显式包含的文件和目录内容。补入时仍检查排除规则，遍历目录时跳过被排除的子目录。因此[示例 02](examples_local/ex02_more.py) 中的 `docs/draft.md` 没有进入归档。
3. 检查配置、引用文件和模块入口是否齐全。类型存根包免查模块入口。缺少必需文件就报错，否则按路径排序写入由 gzip 压缩的 tar 归档，最后追加 `PKG-INFO`。

为减少构建环境造成的差异，两类归档都会规范化文件权限，并支持用 `SOURCE_DATE_EPOCH` 控制时间戳。ZIP 可表示的最早时间是 1980 年 1 月 1 日，早于该日期的时间戳会调到这个下限。sdist 还会把源文件的用户和组 ID 置零，清空对应名称。

### 命令行如何复用构建逻辑

[`flit.main()`](flit/__init__.py) 解析子命令并分派任务。[`flit.config`](flit/config.py) 在核心配置解析后调用 [`validate_config()`](flit/validate.py)，额外校验依赖、入口、链接和 README 等内容。

[`flit.build.main()`](flit/build.py) 同时构建两种格式时，先生成 sdist，再解压到临时目录构建 wheel。只构建 wheel 时直接读取原项目目录中的文件。因此，sdist 排除规则可能间接改变前一种方式得到的 wheel。启用 `--use-vcs` 时，[`flit.sdist.SdistBuilder`](flit/sdist.py) 重写的 `select_files()` 可用版本库跟踪的文件作为候选，后续筛选仍复用核心逻辑。[`publish`](flit/upload.py) 复用构建结果，按所选格式上传。

本地安装时，[`Installer`](flit/install.py) 用集合合并 `--deps` 和 `--extras` 选中的依赖组。默认将项目目录交给 pip 安装。指定 `--symlink` 或 `--pth-file` 时，`install_directly()` 创建源码链接或路径文件，并写入命令脚本、包外数据和安装元数据。

## 示例 01 · 构建一个 wheel

[`ex01_basic.py`](examples_local/ex01_basic.py) 在临时目录中创建上文的 `demo_pkg.py` 和 `pyproject.toml`，调用本仓库的 `flit_core.buildapi.build_wheel("dist")`，再列出 wheel 内的文件。文件名中的 `0.1.0` 来自模块的 `__version__`。脚本退出时会清理临时项目和构建产物。

在仓库根目录运行，实际输出如下。

```console
$ python3 -I -B -S examples_local/ex01_basic.py
生成的 wheel: demo_pkg-0.1.0-py3-none-any.whl
  demo_pkg.py
  demo_pkg-0.1.0.dist-info/WHEEL
  demo_pkg-0.1.0.dist-info/METADATA
  demo_pkg-0.1.0.dist-info/RECORD
```

## 示例 02 · 筛选源码发行包中的文件

[`ex02_more.py`](examples_local/ex02_more.py) 在临时项目中调用本仓库的 `flit_core.buildapi.build_sdist(sdist_directory="dist")`。`sdist_directory` 指定输出目录，函数返回归档文件名。文件筛选规则写在 `pyproject.toml` 中。

```toml
[tool.flit.sdist]
include = ["docs/"]
exclude = ["docs/draft*.md"]
```

脚本创建了 `docs/guide.md` 和 `docs/draft.md`，再用 `tarfile` 检查归档清单。两份文档都匹配包含规则，但排除规则优先，所以这两份文档中只有 `guide.md` 进入源码包。

在仓库根目录运行，实际输出如下。

```console
$ python3 -I -B -S examples_local/ex02_more.py
生成的 sdist: demo_pkg-0.1.0.tar.gz
  demo_pkg-0.1.0/demo_pkg.py
  demo_pkg-0.1.0/docs/guide.md
  demo_pkg-0.1.0/pyproject.toml
  demo_pkg-0.1.0/PKG-INFO
验证通过，已收录 guide.md，已排除 draft.md。
```

## 示例 03 · 配置校验的边界情况

[`ex03_edge.py`](examples_local/ex03_edge.py) 在临时项目中反复改写 `pyproject.toml`，调用本仓库的 `flit_core.buildapi.get_requires_for_build_wheel()`。该钩子先校验配置，再判断构建 wheel 是否需要额外依赖。

空文件缺少 `[project]` 表，发行名 `demo@pkg` 含有不允许的 `@`，两者都触发 `ConfigError`。版本号 `latest` 不符合 PEP 440，触发 `InvalidVersion`。脚本核对了每次异常的类型和报错关键词。对照组使用合法发行名 `demo-pkg` 和中文摘要，版本与摘要都直接写在配置中，返回的空列表表示无需额外构建依赖。

在仓库根目录运行，实际输出如下。

```console
$ python3 -I -B -S examples_local/ex03_edge.py
空配置 → ConfigError: No [project] table found in pyproject.toml
项目名含 @ → ConfigError: name demo@pkg is not valid
无效版本号 → InvalidVersion: Version number 'latest' does not match PEP 440 rules
项目名含连字符，摘要含中文 → 额外构建依赖 []
```

## 示例 04 · 打包并试运行 Markdown 待办统计工具

[`ex04_real.py`](examples_local/ex04_real.py) 在临时目录中创建 `src/todo_report.py`，构建 wheel 后用两份示例清单检验统计结果。工具用正则表达式识别以 `-`、`*` 或 `+` 开头的任务行，允许行首缩进。列表标记与复选框之间、复选框之后都需要空格。`[x]` 和 `[X]` 计为完成，`[ ]` 计为待办。

在 `pyproject.toml` 中把命令名映射到模块的 `main` 函数。

```toml
[project.scripts]
todo-report = "todo_report:main"
```

脚本用本仓库的 `flit_core.buildapi.build_wheel("dist")` 构建 wheel，再用 `importlib.metadata` 从归档中读取 `console_scripts` 入口。它直接加载并调用该入口，核对模块来源、每份清单的进度和总数，全程无需安装。

在仓库根目录运行，实际输出如下。

```console
$ python3 -I -B -S examples_local/ex04_real.py
生成的 wheel: todo_report-0.1.0-py3-none-any.whl
命令入口 todo-report → todo_report:main
docs.md 已完成 1/2
release.md 已完成 2/3
合计已完成 3/5，待办 2 项
```

## 示例 05 · 用标准库核对 wheel 清单

[`ex05_compose.py`](examples_local/ex05_compose.py) 在临时目录中调用本仓库的 `flit_core.buildapi.build_wheel("dist")`，再用 `zipfile` 直接读取 wheel。脚本用 `csv.reader` 解析 `.dist-info/RECORD`，这样 `prices,2026.csv` 文件名中的逗号也能正确保留。

脚本先检查清单与归档路径是否一一对应、有无重复。`RECORD` 自身的摘要和大小两栏应为空。对其余 4 个文件，脚本用 `hashlib` 计算 SHA-256 摘要，用 `base64` 转成去掉末尾填充符的 URL 安全编码，逐项比对摘要和字节数。这个检查验证归档内部是否一致，无法证明发布者身份。

在仓库根目录运行，实际输出如下。

```console
$ python3 -I -B -S examples_local/ex05_compose.py
生成的 wheel: demo_pkg-0.1.0-py3-none-any.whl
通过  demo_pkg/__init__.py  20 字节
通过  demo_pkg/prices,2026.csv  17 字节
通过  demo_pkg-0.1.0.dist-info/WHEEL  81 字节
通过  demo_pkg-0.1.0.dist-info/METADATA  129 字节
清单共 5 项，已核对 4 个文件及 RECORD 自身的空字段。
```

## 示例 06 · 自定义导入名和包外数据目录

[`ex06_options.py`](examples_local/ex06_options.py) 用本地 `flit_core.buildapi.build_wheel("dist")` 构建月报工具 `monthly-reports`，在临时项目的 `pyproject.toml` 中设置两个选项。

```toml
[tool.flit.module]
name = "demo_tools.reports"

[tool.flit.external-data]
directory = "assets"
```

- `module.name` 将默认导入名 `monthly_reports` 改为 `demo_tools.reports`。Flit 按点分名称找到 `src/demo_tools/reports.py`，并在元数据中自动记录父命名空间 `demo_tools`。
- `external-data.directory` 将 `assets/` 作为包外数据的根目录。模板在 wheel 的 `.data/data/` 下保留从 `share/` 开始的相对路径。

脚本检查了 wheel 内的三个元数据字段，并逐字节比对了源码和模板。在仓库根目录运行，实际输出如下。

```console
$ python3 -I -B -S examples_local/ex06_options.py
生成的 wheel: monthly_reports-0.1.0-py3-none-any.whl
Name: monthly-reports
Import-Name: demo_tools.reports
Import-Namespace: demo_tools
src/demo_tools/reports.py → demo_tools/reports.py
assets/share/monthly-reports/template.csv → monthly_reports-0.1.0.data/data/share/monthly-reports/template.csv
```

## 示例 07 · 中文文件名与 UTF-8 元数据

[`ex07_unicode.py`](examples_local/ex07_unicode.py) 用本地 `flit_core` 在临时目录构建 `hello-zh`。配置中的 `dynamic = ["description"]` 让 Flit 从包的 `__init__.py` 文档字符串提取中文摘要，`readme = "说明.md"` 指定长描述。脚本按 UTF-8 解码 wheel 中的 `METADATA`，分别核对 `Summary` 字段和正文。

脚本还用中文路径 `hello_zh/资源/问候.txt` 读取包内文件，并核对 `RECORD` 中同一路径的大小。问候语有 7 个 Unicode 码点，其中 4 个汉字和 2 个全角标点各占 3 字节，地球表情占 4 字节，共 22 字节。

在仓库根目录运行，实际输出如下。

```console
$ python3 -I -B -S examples_local/ex07_unicode.py
生成的 wheel: hello_zh-0.1.0-py3-none-any.whl
摘要: 中文问候工具
README: 支持中文、带重音的 café 和表情符号。
hello_zh/资源/问候.txt → 你好，世界！🌏
7 个字符，UTF-8 编码后 22 字节，RECORD 记录 22 字节
```

## 常见坑

| 遇到的情况 | 原因与处理方法 |
| --- | --- |
| 导入不到 `flit_core.buildapi`，或加载了已安装的版本 | 仓库中包的实际路径是 `flit_core/flit_core/`。七个脚本都把外层 `flit_core/` 放到导入路径首位，并检查 `buildapi.__file__`。在仓库根目录按上面的命令运行即可。 |
| 找不到 `pyproject.toml` 或生成的 wheel | 后端从当前工作目录读取配置。直接调用 `build_wheel("dist")` 前要先创建 `dist/`，再把返回的文件名与输出目录拼接。`build_sdist()` 会自行创建输出目录。示例使用临时目录，退出后自动清理。 |
| 动态版本触发导入错误 | 示例 01 的字符串常量可直接解析。若版本由函数计算，生成元数据时可能执行模块顶层代码。可改用字符串常量，或在 `[project]` 写入版本并从 `dynamic` 移除 `version`。 |
| `get_requires_for_build_wheel()` 返回 `[]` | 示例 03 的空列表只表示无需额外构建依赖。检查运行依赖时应查看 `[project].dependencies` 或 `METADATA` 中的 `Requires-Dist`。 |
| 文件进了 sdist，却没进 wheel | 示例 02 的 `include` 只扩充源码包清单。运行时资源可放在包内，参见示例 07。需要安装到环境中 `share/` 等位置的文件，可像示例 06 那样配置已有的包外数据目录。 |
| `RECORD` 的列数或文件大小对不上 | 按示例 05 用 `csv.reader` 解析带逗号的路径。按示例 07 直接对 `wheel.read(path)` 返回的字节串取长度，避免把字符数当成字节数。 |
