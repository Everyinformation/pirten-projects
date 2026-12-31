# platformdirs 学习笔记 · 第 1/17 步

## 解决什么问题

同一个应用在不同系统上应该把数据、配置、缓存和日志放在哪里？`platformdirs` 根据操作系统、目录用途和用户设置返回合适的路径，应用无需自行判断平台或硬编码目录。

例如，使用默认设置时，`user_data_dir("MyApp", "MyCompany")` 在 Linux 上通常指向 `~/.local/share/MyApp`，在 macOS 上指向 `~/Library/Application Support/MyApp`，在 Windows 上指向 `%LOCALAPPDATA%\MyCompany\MyApp`。这里用 `~` 和环境变量简写路径。Unix 和 macOS 还支持用 XDG 环境变量覆盖相应的默认位置。

## 公开 API

只查一个目录时可以直接调用顶层函数。需要复用应用名、版本等设置时，可以创建一个 `PlatformDirs` 实例，读取同名属性。

下面的片段只展示 API 用法。在这份未构建的源码目录中，可按第 2 步的命令运行 [ex01_basic.py](examples_local/ex01_basic.py)。7 个示例脚本都会在直接运行时优先从本项目的 `src/` 导入库，并在缺少 `version.py` 时于内存中补齐版本信息。

```python
from platformdirs import PlatformDirs, user_data_dir

data = user_data_dir("MyApp", "MyCompany")  # str
dirs = PlatformDirs("MyApp", "MyCompany")
assert data == dirs.user_data_dir
config = dirs.user_config_path / "settings.toml"  # pathlib.Path
```

### 目录函数与同名属性

按 [顶层导出清单](src/platformdirs/__init__.py) 统计，共 27 对、54 个目录函数。`*_dir` 返回 `str`，`*_path` 返回 `pathlib.Path`。`user_*` 面向当前用户，`site_*` 面向系统共享位置。Android 和 iOS 的 `site_*` 与对应的 `user_*` 返回相同路径。

| 用途 | 用户目录 | 共享目录 |
| --- | --- | --- |
| 需长期保存的应用数据 | `user_data_dir`、`user_data_path` | `site_data_dir`、`site_data_path` |
| 配置文件 | `user_config_dir`、`user_config_path` | `site_config_dir`、`site_config_path` |
| 偏好设置，macOS 默认单独存放 | `user_preference_dir`、`user_preference_path` | — |
| 可重新生成的缓存 | `user_cache_dir`、`user_cache_path` | `site_cache_dir`、`site_cache_path` |
| 跨会话保留的状态，如窗口位置 | `user_state_dir`、`user_state_path` | `site_state_dir`、`site_state_path` |
| 日志 | `user_log_dir`、`user_log_path` | `site_log_dir`、`site_log_path` |
| 运行期间使用的套接字、PID 文件等 | `user_runtime_dir`、`user_runtime_path` | `site_runtime_dir`、`site_runtime_path` |
| 可执行文件 | `user_bin_dir`、`user_bin_path` | `site_bin_dir`、`site_bin_path` |
| 应用程序或启动入口 | `user_applications_dir`、`user_applications_path` | `site_applications_dir`、`site_applications_path` |

以下标准用户目录不追加应用名或版本号。

| 用途 | 字符串 | 路径对象 |
| --- | --- | --- |
| 文档 | `user_documents_dir` | `user_documents_path` |
| 下载 | `user_downloads_dir` | `user_downloads_path` |
| 图片 | `user_pictures_dir` | `user_pictures_path` |
| 视频 | `user_videos_dir` | `user_videos_path` |
| 音乐 | `user_music_dir` | `user_music_path` |
| 桌面 | `user_desktop_dir` | `user_desktop_path` |
| 项目 | `user_projects_dir` | `user_projects_path` |
| 公共共享文件夹 | `user_publicshare_dir` | `user_publicshare_path` |
| 模板 | `user_templates_dir` | `user_templates_path` |
| 用户字体 | `user_fonts_dir` | `user_fonts_path` |

### 其余 6 个顶层导出

- `PlatformDirs` 自动选择平台实现。`AppDirs` 是它的兼容别名。`PlatformDirsABC` 是定义统一接口的抽象基类。
- `RuntimeDirWarning` 是 Unix 或 macOS 无法使用 `XDG_RUNTIME_DIR` 而回退到其他目录时可能发出的警告。
- `__version__` 和 `__version_info__` 分别提供库版本字符串和版本元组。

### PlatformDirs 的参数与方法

[基类](src/platformdirs/api.py) 定义了以下构造参数。各顶层函数只接受其中适用的参数。

- `appname` 和 `version` 用于按应用和版本区分目录。Windows 上的 `appauthor` 默认取应用名，传入 `False` 可省略作者这一层。启用 `roaming` 可为支持的目录选择漫游位置。
- `opinion=True` 默认按平台惯例添加某些子目录，例如 Unix 用户日志目录中的 `log`。
- `ensure_exists=False` 默认只查询路径。设为 `True` 后，读取支持创建的目录时会补建缺失的目录及其父目录。
- `multipath=True` 让支持多个位置的共享目录以 `os.pathsep` 连接各路径。对应的 `*_path` 仍只返回第一项。
- `use_site_for_root=True` 让 Unix 上以 root 身份运行的程序对适用的用户目录改用共享位置。

以下是实例方法。将 `<类别>` 替换为 `data`、`config`、`cache`、`state`、`log` 或 `runtime`，每类都有这 5 个方法。

| 方法 | 行为 |
| --- | --- |
| `iter_<类别>_dirs()` | 按搜索顺序逐个返回去重后的目录字符串，通常先用户、后共享 |
| `iter_<类别>_paths()` | 按相同顺序逐个返回 `Path` |
| `find_<类别>_file(name)` | 按相对文件名查找首个匹配的 `Path`，未找到返回 `None` |
| `find_<类别>_files(name)` | 返回全部匹配的 `Path` 列表，未找到返回空列表 |
| `place_<类别>_file(name)` | 返回目标文件的 `Path`，按需创建父目录，文件由调用方写入 |

例如，`dirs.find_config_file("settings.toml")` 只查找已有文件，`dirs.place_config_file("settings.toml")` 会为写入准备目录，即使 `ensure_exists=False` 也会创建缺失的父目录。

### 子模块入口

- 平台实现类有 `platformdirs.unix.Unix`、`platformdirs.windows.Windows`、`platformdirs.macos.MacOS`、`platformdirs.android.Android` 和 `platformdirs.ios.IOS`。
- 测试时可用 `platformdirs.testing.isolated_dirs(root)` 将目录临时重定向到指定位置。`platformdirs.pytest_plugin` 提供使用 `tmp_path` 的 pytest 夹具 `platformdirs_isolated`。

# 第 2/17 步 · 基本用法

[ex01_basic.py](examples_local/ex01_basic.py) 先用 `user_data_dir()` 查询数据目录，再用同一个 `PlatformDirs` 实例查询配置、缓存、状态和日志目录。最后用 `dirs.user_config_path / "settings.toml"` 拼出配置文件路径。整个示例只计算路径，不创建这些目录或文件。

## 运行方式

在项目根目录运行以下命令。为避免使用个人目录，运行时清空继承的环境变量，并将 `HOME` 设为虚构路径。

```bash
env -i HOME=/tmp/platformdirs-demo python3 -I -B -S examples_local/ex01_basic.py
```

## 实际输出（Linux）

```text
user_data_dir = /tmp/platformdirs-demo/.local/share/MyApp
user_config_dir = /tmp/platformdirs-demo/.config/MyApp
user_cache_dir = /tmp/platformdirs-demo/.cache/MyApp
user_state_dir = /tmp/platformdirs-demo/.local/state/MyApp
user_log_dir = /tmp/platformdirs-demo/.local/state/MyApp/log
config_file = /tmp/platformdirs-demo/.config/MyApp/settings.toml
```

# 第 3/17 步 · 按版本查找多个数据目录

[ex02_more.py](examples_local/ex02_more.py) 用 `version="2.0"` 查询以 `MyApp/2.0` 结尾的数据目录。示例先调用 `site_data_dir()` 获取第一个共享目录，再用 `PlatformDirs(..., multipath=True)` 查看多个共享位置，最后用 `dirs.iter_data_paths()` 遍历用户和共享目录。

## 运行方式

在项目根目录运行，沿用上一步的本地源码和虚构的主目录。示例只查询路径，不创建目录。

```bash
env -i HOME=/tmp/platformdirs-demo python3 -I -B -S examples_local/ex02_more.py
```

## 实际输出（Linux）

```text
site_data_dir (multipath=False) = /usr/local/share/MyApp/2.0
site_data_dir (multipath=True)  = /usr/local/share/MyApp/2.0:/usr/share/MyApp/2.0
site_data_path = /usr/local/share/MyApp/2.0
iter_data_paths [1] = /tmp/platformdirs-demo/.local/share/MyApp/2.0
iter_data_paths [2] = /usr/local/share/MyApp/2.0
iter_data_paths [3] = /usr/share/MyApp/2.0
```

这次运行中，`multipath=True` 让 `dirs.site_data_dir` 用 Linux 的路径列表分隔符 `:` 连接两个共享目录。脚本将默认返回的字符串 `first` 转成 `Path`，再断言 `dirs.site_data_path == Path(first)`。`dirs.iter_data_paths()` 在两种模式下都会遍历完整的搜索顺序。

# 第 4/17 步 · 应用名的边界情况

[ex03_edge.py](examples_local/ex03_edge.py) 用 `user_data_path()` 验证了 6 种应用名输入。示例只计算路径，不创建目录。

## 运行方式

在项目根目录运行，沿用前两步的本地源码和虚构的主目录。

```bash
env -i HOME=/tmp/platformdirs-demo python3 -I -B -S examples_local/ex03_edge.py
```

## 实际输出（Linux）

```text
appname=None -> /tmp/platformdirs-demo/.local/share
appname='' -> /tmp/platformdirs-demo/.local/share
appname='示例 应用 #1' -> /tmp/platformdirs-demo/.local/share/示例 应用 #1/2.0
appname='../MyApp' -> ValueError: appname must stay inside the base directory, got '../MyApp'
appname='/MyApp' -> ValueError: appname must stay inside the base directory, got '/MyApp'
appname='My\x00App' -> ValueError: appname must not contain a null byte, got 'My\x00App'
```

- 传入 `None` 或空字符串时，结果与直接调用 `user_data_path()` 相同。即使指定了 `version="2.0"`，路径也不含版本号。
- 应用名中的中文、空格和 `#` 都原样保留，版本号作为下一层目录。这个用例还传入了 `appauthor=False`，让 Windows 也省略作者目录。
- 名称含独立的 `..` 路径段、以 `/` 开头或包含空字节时，库会抛出 `ValueError`。示例逐项捕获并打印异常，输出中的 `\x00` 表示一个空字节。

# 第 5/17 步 · 记住设置和进度的单词卡片

[ex04_real.py](examples_local/ex04_real.py) 在一次脚本运行中调用两次 `review()`，模拟应用的两次启动。第一次调用 `review(batch_size=2)`，保存每次复习 2 张的设置。第二次调用 `review()` 时，程序从磁盘读回设置和进度，继续显示第 3、4 张卡片。只有未传入数量且找不到配置文件时，才会使用默认值 3。

| 文件 | 用途 | 使用的 API |
| --- | --- | --- |
| `settings.json` | 保存用户选择的每次复习数量 | `place_config_file()` 准备写入路径，`find_config_file()` 查找已有配置 |
| `next.txt` | 保存下一张卡片的下标，从 0 开始 | `place_state_file()` 准备状态文件路径 |

`place_*` 负责创建缺失的父目录并返回路径。应用用 `Path.write_text()` 写入文件，用 `Path.read_text()` 读回内容。

## 运行方式

在项目根目录运行。脚本使用 `isolated_dirs()` 将目录重定向到同一个 `TemporaryDirectory`，输出中的文件路径相对于该临时目录。脚本退出时自动清理文件，再次运行会从头演示。

```bash
env -i HOME=/tmp/platformdirs-demo python3 -I -B -S examples_local/ex04_real.py
```

## 实际输出（Linux）

```text
第一次启动，设置每次复习 2 张
1. sun 太阳
2. moon 月亮
第二次启动，沿用设置并继续复习
3. star 星星
4. cloud 云
临时目录中保存的文件
user_config/WordCards/settings.json = {"batch_size": 2}
user_state/WordCards/next.txt = 4
```

两次复习的卡片顺序和数量均通过断言验证。`next.txt` 中的 `4` 表示如果在同一临时目录清理前再调用一次 `review()`，就会从第 5 张卡片开始。

# 第 9/17 步 · 合并配置并写入日志

[ex05_compose.py](examples_local/ex05_compose.py) 独立演示单词卡片应用如何合并配置并记录日志。脚本在新的临时目录中创建两份 `settings.ini`。共享配置把每次复习的数量设为 `2`，日志级别设为 `WARNING`。用户配置只把日志级别改为 `INFO`。

1. 创建 `dirs = PlatformDirs("WordCards")` 后，调用 `files = dirs.find_config_files("settings.ini")`。返回的列表中，用户配置排在共享配置之前。
2. `config = ConfigParser()` 创建解析器。调用 `config.read(reversed(files), encoding="utf-8")` 时先加载共享配置，再加载用户配置。后读入的同名设置覆盖先前的值，最终保留共享的复习数量和用户的日志级别。
3. `dirs.place_log_file("review.log")` 准备日志路径和父目录，`logging.FileHandler` 写入日志。脚本读回文件并断言只有一条 `INFO` 记录，确认 `DEBUG` 消息已被过滤。

## 运行方式

在项目根目录运行。示例用 `isolated_dirs()` 和 `TemporaryDirectory` 隔离共享目录及用户目录。下方显示的路径均相对于临时目录，退出后自动清理。

```bash
env -i HOME=/tmp/platformdirs-demo python3 -I -B -S examples_local/ex05_compose.py
```

## 实际输出（Linux）

```text
加载配置 site_config/WordCards/settings.ini
加载配置 user_config/WordCards/settings.ini
batch_size = 2
log_level = INFO
日志文件 user_log/WordCards/review.log
INFO 本次复习 2 张卡片
```

# 第 10/17 步 · Unix 上的三个可选参数

[ex06_options.py](examples_local/ex06_options.py) 使用本地库的 `Unix` 类，分别对比日志目录的结构、目录创建时机和 root 进程的配置目录。

| 参数 | 默认行为 | 改变参数后的结果 |
| --- | --- | --- |
| `opinion` | `True`，用户日志放在状态目录的 `log` 子目录中 | `False`，日志目录与状态目录相同 |
| `ensure_exists` | `False`，查询日志路径时不创建目录 | `True`，构造实例后目录仍不存在，读取 `user_log_path` 时才补建目录 |
| `use_site_for_root` | `False`，即使以 root 运行，`user_config_path` 也使用用户配置目录 | `True`，有效用户 ID 为 0 时，`user_config_path` 改用共享配置目录 |

## 运行方式

在项目根目录运行。脚本将 `XDG_STATE_HOME`、`XDG_CONFIG_HOME` 和 `XDG_CONFIG_DIRS` 分别设为临时目录下的 `state`、`user-config` 和 `site-config`，输出相对路径。只有日志目录及其父目录会被创建。最后两行通过 `unittest.mock.patch` 模拟库查询到的有效用户 ID 为 0，进程权限保持不变。

```bash
env -i HOME=/tmp/platformdirs-demo python3 -I -B -S examples_local/ex06_options.py
```

## 实际输出（Linux）

```text
opinion=True  日志目录 = state/WordCards/log
opinion=False 日志目录 = state/WordCards
读取属性前，日志目录存在 = False
读取属性后，日志目录存在 = True
模拟 root，use_site_for_root=False = user-config/WordCards
模拟 root，use_site_for_root=True  = site-config/WordCards
```

# 第 12/17 步 · 内部实现

## 一次目录查询如何执行

以 Linux 上的 `user_config_path("WordCards", version="2.0")` 为例。假设 `XDG_CONFIG_HOME=/demo/user`，结果是 `Path("/demo/user/WordCards/2.0")`。

1. **导入时选择平台类。** [包入口](src/platformdirs/__init__.py#L32) 先识别 Android 应用环境，再根据 `sys.platform` 选择 Windows、macOS 或 iOS 实现，其余情况使用 `Unix`。`PlatformDirs` 直接指向选中的类，`AppDirs` 是它的兼容别名。
2. **调用时保存参数。** [顶层函数](src/platformdirs/__init__.py#L629) 创建一个 `PlatformDirs` 实例并读取同名属性。[PlatformDirsABC](src/platformdirs/api.py#L25) 保存应用名、版本和各项开关，定义抽象目录属性，并提供路径转换、迭代和文件查找方法。复用实例可以省去重复传参。
3. **读取属性时选择基础目录。** [Unix](src/platformdirs/unix.py#L350) 继承 `XDGMixin` 和 `_UnixDefaults`。若启用 `use_site_for_root` 且有效用户 ID 为 0，配置查询转向共享目录。否则 [XDGMixin](src/platformdirs/_xdg.py#L47) 优先采用绝对路径形式的 `XDG_CONFIG_HOME`，缺失或无效时由 `super()` 继续调用 [Unix 默认实现](src/platformdirs/unix.py#L179)，展开 `~/.config`。
4. **拼接路径并按需创建。** [`_join_app_name_and_version()`](src/platformdirs/api.py#L465) 用列表收集路径段，再交给 `os.path.join()`。应用名非空时才追加应用名和可选版本。[创建逻辑](src/platformdirs/api.py#L168) 检查 `ensure_exists`，最后由 [`user_config_path`](src/platformdirs/api.py#L199) 把目录字符串转换为 `Path`。这解释了 ex06 中为什么构造实例后目录仍未出现。

## 多个共享目录如何筛选、去重和返回

沿用上例，再设 `XDG_CONFIG_DIRS=/demo/a:relative:/demo/b:/demo/a`。[环境变量解析函数](src/platformdirs/_xdg.py#L202) 按 `os.pathsep` 拆分，丢弃空项和相对路径。每个有效目录都追加应用名和版本，形成有序的 `list[str]`。若没有有效项，Unix 使用默认共享配置目录 `/etc/xdg`。

[`_unique()`](src/platformdirs/api.py#L494) 用 `set[Path]` 记录见过的路径，生成器按输入顺序产出第一次出现的原始字符串。这里按 `Path` 的相等规则比较，不解析符号链接。假设路径长度有界，处理 n 个候选项平均耗时 O(n)，集合占用的空间与不同路径的数量成正比。

| 查询方式 | 上例的结果 |
| --- | --- |
| `site_config_dir`，默认参数 | `/demo/a/WordCards/2.0` |
| `site_config_dir`，`multipath=True` | `/demo/a/WordCards/2.0:/demo/b/WordCards/2.0` |
| `site_config_path`，任一模式 | 单个 `Path("/demo/a/WordCards/2.0")` |
| `iter_config_paths()`，任一模式 | 依次返回 `/demo/user/WordCards/2.0`、`/demo/a/WordCards/2.0`、`/demo/b/WordCards/2.0` 三个 `Path` |

[`_select_site_dirs()`](src/platformdirs/api.py#L482) 在多路径模式下先去重，再用分隔符连接各项。如果某个组成路径本身含有分隔符，就抛出 `ValueError`，避免调用方拆分时产生歧义。[`_iter_config_dirs()`](src/platformdirs/api.py#L511) 直接遍历候选目录，通常先用户、后共享。启用 root 重定向时跳过用户项。

## 文件查找和写入准备

[`_ensure_inside_base()`](src/platformdirs/api.py#L832) 对应用名、作者、版本和相对文件名做字符串检查，拒绝空字节、绝对路径、当前平台识别的驱动器前缀和独立的 `..` 路径段。文件接口先用 `os.fspath()` 接受字符串或路径对象。空文件名、末尾分隔符和末尾的 `.` 在查找时无匹配，在准备写入时会触发 `ValueError`。

| 操作 | 内部算法 | 对文件系统的影响 |
| --- | --- | --- |
| [`find_config_file(name)`](src/platformdirs/api.py#L691) | `_find_files()` 在实例的浅拷贝上关闭 `ensure_exists`，按顺序拼接文件名，用 `os.path.isfile()` 筛选。外层用 `next(..., None)` 取首个匹配 | 找到即停止，不创建目录 |
| [`find_config_files(name)`](src/platformdirs/api.py#L711) | 用 `list()` 收集同一生成器的所有结果 | 无匹配时返回空列表，不创建目录 |
| [`place_config_file(name)`](src/platformdirs/api.py#L598) | `_place_file()` 用浅拷贝取得单个目标目录，拼接相对文件名，再对 `path.parent` 调用目录创建方法 | 补建缺失的父目录，文件内容由调用方写入 |

这也解释了 [ex05](examples_local/ex05_compose.py) 里的 `reversed(files)`。库让用户配置排在共享配置之前，而 `ConfigParser` 对同名设置采用后读入的值。倒序加载才能保留用户的优先级。

## 目录创建和运行时回退

- [`create_checked_directories()`](src/platformdirs/_paths.py#L22) 在 POSIX 上处理需要检查的目录。它向上寻找最近的已有目录，检查通过后向下逐层创建，并用 `os.lstat()` 检查所有者、类型和权限。新建私有目录时请求的权限为 `0o700`。
- [`_verify_path()`](src/platformdirs/_paths.py#L60) 用双端队列 `deque` 保存待检查的路径段。每次从左端取一段，遇到符号链接时把目标路径段插回队首，先检查目标再继续原路径。绝对链接目标会让检查从根目录重新开始，解析超过 40 个链接时抛出 `PermissionError`。
- [Unix 用户运行时目录](src/platformdirs/unix.py#L392) 优先检查 `XDG_RUNTIME_DIR`。对于已存在的目录，会检查它是否为真实目录、是否属于当前用户、权限是否为 `0o700`，以及父目录是否符合要求。变量未设置或检查失败时，Linux 先尝试 `/run/user/<uid>`，再尝试临时目录下的 `runtime-<uid>`。[`warn_once()`](src/platformdirs/_runtime.py#L73) 用 `set[str]` 保存已经发出的警告文本，避免重复提示。

## 其他平台与测试隔离

| 源码 | 关键实现 |
| --- | --- |
| [macOS](src/platformdirs/macos.py#L250) | 复用 `XDGMixin`，缺少有效覆盖值时使用 `_MacOSDefaults`。检测到 Homebrew 管理的 Python 时，把其前缀下的共享数据目录排在系统默认目录之前。 |
| [Windows](src/platformdirs/windows.py#L441) | 按模块可用性选择通过 `ctypes` 调用系统接口、查注册表或读环境变量。查询时优先检查有效的 `WIN_PD_OVERRIDE_*`，再由 `_append_parts()` 按选项拼接作者、应用名等路径段。 |
| [Android](src/platformdirs/_android.py#L18) 和 [iOS](src/platformdirs/ios.py#L11) | Android 优先通过应用上下文获取目录，失败时用正则匹配 `sys.path`，并以 `lru_cache(maxsize=1)` 缓存结果。iOS 把应用沙盒作为主目录。两个平台都让共享目录属性复用对应的用户目录。 |
| [测试隔离](src/platformdirs/testing.py#L86) | `isolated_dirs()` 临时替换当前平台类的目录属性。`_ACTIVE` 字典以类为键，用栈记录嵌套的隔离上下文。`RLock` 保护属性的替换和恢复，修改对进程内各线程可见。ex05 用它隔离文件读写。ex06 要验证 Unix 自身的目录规则，所以只临时设置 XDG 变量并模拟有效用户 ID。 |

# 第 13/17 步 · 中文路径与 Unicode 文件名

[ex07_unicode.py](examples_local/ex07_unicode.py) 用中文应用名 `单词卡片 📚` 和版本号 `β1` 保存主题配置。示例用 `place_config_file()` 准备路径，再用 `find_config_file()` 查找同一文件。

看起来相同的 `é` 可以由单个码点 `U+00E9` 表示，也可以由字母 `e` 和组合重音符 `U+0301` 表示。示例在写入前用 `unicodedata.normalize("NFC", label)` 将后一种写法合成前一种。这样，查找时直接输入 `Café` 就能匹配保存的文件名。这个规范化步骤由示例代码完成。

路径和文件内容分开处理。`json.dumps(..., ensure_ascii=False)` 让中文和符号在 JSON 中保持可读，`write_text()` 和 `read_text()` 均显式使用 UTF-8。断言验证了找到的路径和读回的配置与写入时一致。

## 运行方式

在项目根目录运行。示例用 `isolated_dirs()` 将读写限制在临时目录中，输出相对路径，退出后自动清理。

```bash
env -i HOME=/tmp/platformdirs-demo python3 -I -B -S -X utf8 examples_local/ex07_unicode.py
```

## 实际输出（Linux）

```text
NFC 规范化后，Café 的码点数从 5 变为 4
写入文件 user_config/单词卡片 📚/β1/主题/Café 配色.json
找到文件 user_config/单词卡片 📚/β1/主题/Café 配色.json
读回配置 {"主题": "咖啡馆 ☕", "语言": "简体中文"}
```

# 第 15/17 步 · 示例核对

在 Linux 上按笔记中的命令逐个复跑了 ex01 至 ex07。7 个示例的 43 行标准输出均与上方记录一致。

## 常见坑

| 遇到的情况 | 原因与处理 |
| --- | --- |
| 用 `/` 拼接文件名时出现 `TypeError`（ex01） | `dirs.user_config_dir` 返回字符串。用 `dirs.user_config_path / "settings.toml"` 拼接路径。 |
| 开启 `multipath` 后仍只得到一个 `Path`（ex02） | `site_data_path` 始终取第一项。只需要共享目录时，可对 `dirs.site_data_dir` 调用 `.split(os.pathsep)`。需要同时搜索用户目录时，用 `dirs.iter_data_paths()`。 |
| 传了版本号，路径里却没有版本（ex03） | `appname=None` 或 `appname=""` 时会省略应用名和版本。需要版本子目录时同时传入非空应用名。 |
| 调用 `place_config_file()` 后仍找不到文件（ex04） | 它只准备父目录和目标路径。先用返回的 `Path` 写入内容，再查找。若 `find_config_file()` 返回 `None`，先处理缺失情况再读取。 |
| 共享设置覆盖了用户设置（ex05） | `find_config_files()` 把用户文件排在前面，`ConfigParser` 对同名选项采用后读入的值。用 `reversed(files)` 调整加载顺序。 |
| 设置了 `ensure_exists=True`，目录仍未出现（ex06） | 构造实例只保存选项。读取 `dirs.user_log_path` 才会触发日志目录创建。 |
| 文件名看起来一样，查找却失败（ex07） | 某些文件系统区分组合形式不同的 Unicode 字符。对写入和查找时的名称使用一致的 NFC 规范化规则。文件内容的 UTF-8 编码需单独指定。 |

ex04、ex05 和 ex07 输出的 `user_config/` 等路径来自 `isolated_dirs()`。它们相对于各自的临时目录，脚本退出后会被清理。要查看 Linux 默认路径，可参考 ex01 的输出。

# 第 16/17 步 · 本地测试与示例运行汇总

在 Linux、Python 3.12.3 下离线运行。已确认测试与示例均从当前项目的 `src/platformdirs/` 导入库。缺少的构建版本信息由脚本在内存中补齐。

| 检查范围 | 运行结果 |
| --- | --- |
| [test_local.py](test_local.py) 的全部单元测试 | 36 项全部通过，0 失败、0 错误、0 跳过。包括 23 项通用 API 测试、2 项配置与日志测试、11 项 Unix 目录测试 |
| [examples_local](examples_local/) 下的 ex01 至 ex07 | 7 个脚本均以退出码 0 结束，43 行标准输出与各节记录逐字一致，标准错误输出为空 |

测试命令为 `env -i HOME=/tmp/platformdirs-demo python3 -I -B -S -m unittest discover -v`。示例按各节的运行命令逐个执行。ex03 打印的 3 条 `ValueError` 是脚本主动捕获的预期结果。示例创建的临时目录均已清理，本次无需修复。
