# appdirs 1.4.4 阅读笔记

## 解决什么问题

同一个应用在不同操作系统上存放数据、配置和缓存的位置各不相同。`appdirs` 让调用者按用途选择函数，由库根据平台约定返回目录路径字符串。目录的创建和文件读写由应用负责。

## 主要函数

`user_*` 用于当前用户，`site_*` 用于同一台机器上的多个用户。下表以应用名 `MyApp` 为例，展示 Linux 在未设置 XDG 环境变量时的默认路径。用 `~` 表示用户主目录。

| 函数 | 用途 | Linux 默认路径 |
| --- | --- | --- |
| `user_data_dir` | 用户的应用数据 | `~/.local/share/MyApp` |
| `user_config_dir` | 用户偏好和配置 | `~/.config/MyApp` |
| `user_cache_dir` | 可重新生成的缓存 | `~/.cache/MyApp` |
| `user_state_dir` | 重启应用后仍需保留的状态，如上次打开的位置 | `~/.local/state/MyApp` |
| `user_log_dir` | 运行日志 | `~/.cache/MyApp/log` |
| `site_data_dir` | 多用户共享的应用数据 | `/usr/local/share/MyApp` |
| `site_config_dir` | 多用户共享的配置 | `/etc/xdg/MyApp` |

需要查询多个目录时，可以用 `dirs = AppDirs("MyApp")` 保存公共参数，再通过 `dirs.user_config_dir` 等同名属性取路径。指定应用名后，还可以用 `version` 为不同版本划分子目录。

## 跨平台思路

模块根据 `sys.platform` 判断平台，在 Jython 下通过 `platform.java_ver()` 识别宿主系统。各函数先选择基础目录，再用 `os.path.join` 等方法拼接应用名和版本号。

- **Windows** 通过系统接口查找应用数据目录，必要时回退到注册表。用户数据、配置和状态默认使用本地目录，调用相应函数时可用 `roaming=True` 切换到漫游目录。共享数据和配置使用公共应用数据目录。`appauthor` 默认取应用名，设为 `False` 可省略作者这一层。
- **macOS** 用户数据、配置和状态放在 `~/Library/Application Support` 下，共享数据和配置放在 `/Library/Application Support` 下。缓存和日志分别使用 `~/Library/Caches` 和 `~/Library/Logs`。
- **Linux 等 Unix 系统** 优先读取 `XDG_DATA_HOME`、`XDG_CONFIG_HOME`、`XDG_CACHE_HOME` 和 `XDG_STATE_HOME`。两个共享目录函数分别读取 `XDG_DATA_DIRS` 和 `XDG_CONFIG_DIRS`，默认只返回首个候选路径。设置 `multipath=True` 可返回用路径分隔符连接的全部候选路径，例如 `/usr/local/share/MyApp:/usr/share/MyApp`。

默认情况下，Windows 的缓存和日志路径分别追加 `Cache` 和 `Logs`，Linux 的日志路径在缓存目录下追加 `log`。调用对应函数时，设置 `opinion=False` 可省略这些子目录。

## 示例 01 · 查询当前平台的用户目录

在当前 Linux 平台上，脚本向四个函数传入 `appname="MyApp"`。为避免使用个人数据，本次运行将 `HOME` 指向示例路径，未设置 XDG 环境变量。

```sh
env -i PATH=/usr/bin:/bin HOME=/tmp/appdirs-demo-home python3 -B -S examples_local/ex01_basic.py
```

实际输出（退出码为 0）

```text
user_data_dir: /tmp/appdirs-demo-home/.local/share/MyApp
user_config_dir: /tmp/appdirs-demo-home/.config/MyApp
user_cache_dir: /tmp/appdirs-demo-home/.cache/MyApp
user_log_dir: /tmp/appdirs-demo-home/.cache/MyApp/log
```

## 示例 02 · 作者和版本如何影响用户数据目录

在 Linux 上沿用示例主目录，固定 `appname="MyApp"`，分别改变 `appauthor` 和 `version`。

```sh
env -i PATH=/usr/bin:/bin HOME=/tmp/appdirs-demo-home python3 -B -S examples_local/ex02_appauthor.py
```

实际输出（退出码为 0）

```text
user_data_dir(appname='MyApp')
appauthor=None, version=None -> /tmp/appdirs-demo-home/.local/share/MyApp
appauthor=False, version=None -> /tmp/appdirs-demo-home/.local/share/MyApp
appauthor='MyCompany', version=None -> /tmp/appdirs-demo-home/.local/share/MyApp
appauthor='MyCompany', version='1.0' -> /tmp/appdirs-demo-home/.local/share/MyApp/1.0
appauthor='MyCompany', version='2.0' -> /tmp/appdirs-demo-home/.local/share/MyApp/2.0
```

在本次 Linux 运行中，三种 `appauthor` 取值产生相同路径。指定 `version` 后，`user_data_dir` 在应用名下追加版本子目录，便于各版本分开存放数据。

根据源码，只有 Windows 会使用 `appauthor`。上面三种作者设置在 Windows 下对应的相对路径依次为 `MyApp\MyApp`、`MyApp` 和 `MyCompany\MyApp`。本次未在 Windows 上运行。

## 示例 03 · 共享目录与 `multipath`

在 Linux 上用 `appname="MyApp"` 运行 `examples_local/ex03_site.py`。两次运行的退出码均为 0。

先使用 XDG 默认值。共享数据有两个候选目录，共享配置只有 `/etc/xdg`，所以两次查询配置目录得到相同结果。

```console
$ env -i PATH=/usr/bin:/bin HOME=/tmp/appdirs-demo-home python3 -B -S examples_local/ex03_site.py
site_data_dir(multipath=False) -> /usr/local/share/MyApp
site_data_dir(multipath=True) -> /usr/local/share/MyApp:/usr/share/MyApp
site_config_dir(multipath=False) -> /etc/xdg/MyApp
site_config_dir(multipath=True) -> /etc/xdg/MyApp
```

再为共享数据和配置各指定两个候选目录。

```console
$ env -i PATH=/usr/bin:/bin HOME=/tmp/appdirs-demo-home XDG_DATA_DIRS=/opt/demo/share:/usr/share XDG_CONFIG_DIRS=/opt/demo/xdg:/etc/xdg python3 -B -S examples_local/ex03_site.py
site_data_dir(multipath=False) -> /opt/demo/share/MyApp
site_data_dir(multipath=True) -> /opt/demo/share/MyApp:/usr/share/MyApp
site_config_dir(multipath=False) -> /opt/demo/xdg/MyApp
site_config_dir(multipath=True) -> /opt/demo/xdg/MyApp:/etc/xdg/MyApp
```

`multipath=False`（默认）只返回首个路径。`multipath=True` 按原顺序给每个候选目录追加应用名，再用 `os.pathsep`（Linux 上为 `:`）连接成一个字符串。需要逐个处理路径时，可用 `path.split(os.pathsep)` 拆分。

## 示例 04 · 用 AppDirs 集中查询目录

创建一个 `AppDirs` 实例时统一设置应用名、作者、版本和共享目录选项。之后直接读取 `dirs.user_data_dir` 等属性，无需加括号或重复传参。

```python
import appdirs

dirs = appdirs.AppDirs(
    appname="MyApp", appauthor="MyCompany", version="1.0", multipath=True
)
print("user_data_dir:", dirs.user_data_dir)
```

在 Linux 上沿用示例主目录，完整脚本输出了 5 个用户目录属性和 2 个共享目录属性（退出码为 0）。

```console
$ env -i PATH=/usr/bin:/bin HOME=/tmp/appdirs-demo-home python3 -B -S examples_local/ex04_class.py
user_data_dir: /tmp/appdirs-demo-home/.local/share/MyApp/1.0
user_config_dir: /tmp/appdirs-demo-home/.config/MyApp/1.0
user_cache_dir: /tmp/appdirs-demo-home/.cache/MyApp/1.0
user_state_dir: /tmp/appdirs-demo-home/.local/state/MyApp/1.0
user_log_dir: /tmp/appdirs-demo-home/.cache/MyApp/1.0/log
site_data_dir: /usr/local/share/MyApp/1.0:/usr/share/MyApp/1.0
site_config_dir: /etc/xdg/MyApp/1.0
```

七个属性返回的路径都包含版本号 `1.0`。由于设置了 `multipath=True`，`dirs.site_data_dir` 一次返回两个共享数据路径。

## 示例 05 · 用 XDG 环境变量调整目录

在 Linux 上，脚本先读取默认路径，再临时设置 6 个 XDG 环境变量，重新读取同一个 `AppDirs("MyApp", multipath=True)` 实例的属性。退出 `patch.dict` 作用域后，环境变量恢复原值。

实际输出（退出码为 0）

```console
$ env -i PATH=/usr/bin:/bin HOME=/tmp/appdirs-demo-home python3 -B -S examples_local/ex05_xdg.py
设置前（XDG 默认值）
user_data_dir: /tmp/appdirs-demo-home/.local/share/MyApp
user_config_dir: /tmp/appdirs-demo-home/.config/MyApp
user_cache_dir: /tmp/appdirs-demo-home/.cache/MyApp
user_state_dir: /tmp/appdirs-demo-home/.local/state/MyApp
user_log_dir: /tmp/appdirs-demo-home/.cache/MyApp/log
site_data_dir: /usr/local/share/MyApp:/usr/share/MyApp
site_config_dir: /etc/xdg/MyApp

设置以下环境变量
XDG_DATA_HOME=/tmp/xdg/data
XDG_CONFIG_HOME=/tmp/xdg/config
XDG_CACHE_HOME=/tmp/xdg/cache
XDG_STATE_HOME=/tmp/xdg/state
XDG_DATA_DIRS=/opt/demo/share:/srv/share
XDG_CONFIG_DIRS=/opt/demo/xdg:/srv/xdg

设置后（同一个 AppDirs 实例）
user_data_dir: /tmp/xdg/data/MyApp
user_config_dir: /tmp/xdg/config/MyApp
user_cache_dir: /tmp/xdg/cache/MyApp
user_state_dir: /tmp/xdg/state/MyApp
user_log_dir: /tmp/xdg/cache/MyApp/log
site_data_dir: /opt/demo/share/MyApp:/srv/share/MyApp
site_config_dir: /opt/demo/xdg/MyApp:/srv/xdg/MyApp
```

7 个目录属性的值都发生了变化。修改 `XDG_CACHE_HOME` 会同时改变缓存和日志的位置，因为本版本将 Linux 日志放在应用缓存目录的 `log` 子目录中。两个共享目录属性都保留了环境变量中指定的路径顺序。

## 示例 06 · 创建应用目录、写入文件并清理

脚本用 `TemporaryDirectory` 创建临时目录，将 `XDG_DATA_HOME` 临时指向其中的 `data` 子目录。取得 `user_data_dir("MyApp")` 的路径后，先用 `resolve()` 和 `relative_to(root)` 确认路径位于临时目录内，再连续调用两次 `os.makedirs(data_dir, exist_ok=True)`，验证目录已存在时也能成功。

脚本用 `"x"` 模式新建 `hello.txt`，避免覆盖已有文件。写入 `Hello, MyApp!` 后读回并核对内容。退出 `with` 时，Python 自动清理临时目录及其内容，脚本随后检查临时目录已不存在。

Linux 实际输出（路径相对于临时目录，退出码为 0）

```console
$ env -i PATH=/usr/bin:/bin HOME=/tmp/appdirs-demo-home TMPDIR=/tmp python3 -B -S examples_local/ex06_ensure.py
目录 data/MyApp 创建成功，重复调用也成功
文件 data/MyApp/hello.txt 写入成功，读回内容一致
临时目录及其中的文件已清理
```

## 内部实现

### 平台判定与调用时机

导入 `appdirs.py` 时，第 28–41 行确定模块变量 `system`。通常直接取 `sys.platform`。若平台名以 `java` 开头，则读取 `platform.java_ver()[3][0]`，将以 `Windows`、`Mac` 开头的系统名分别映射为 `win32`、`darwin`，其余映射为 `linux2`。

目录函数只对 `win32` 和 `darwin` 做专门判断。Linux（`linux` 或 `linux2`）和其他平台都进入剩余的 XDG 分支。`AppDirs` 只保存参数，每次读取属性都会重新调用对应函数（第 407–450 行）。因此示例 05 中，即使沿用同一个实例，修改环境变量后也能读到新路径。

### Windows（`win32`）

导入时按 pywin32、`ctypes.windll`、JNA 的顺序尝试导入可用接口，遇到 `ImportError` 才尝试下一种，最后回退到注册表（第 558–571 行）。选中的函数绑定为 `_get_win_folder`。查询目录时先用系统标识取得基础路径，再用 `os.path.normpath` 规范化。

| 系统标识 | 用途 |
| --- | --- |
| `CSIDL_LOCAL_APPDATA` | 默认用户数据、配置和状态，以及本地缓存和日志 |
| `CSIDL_APPDATA` | 直接调用用户数据、配置或状态函数并传入 `roaming=True` 时使用 |
| `CSIDL_COMMON_APPDATA` | 共享数据和共享配置 |

有应用名时，通常按 `基础目录\作者\应用名` 拼接。`appauthor=None` 时用应用名作为作者，因此可能出现 `MyApp\MyApp`。`appauthor=False` 会省略作者层。此版本的 `AppDirs.user_state_dir` 属性没有转发 `self.roaming`，直接调用 `user_state_dir` 则会转发它收到的 `roaming` 参数（第 345–346、442–445 行）。

### macOS（`darwin`）

`user_data_dir` 用 `os.path.expanduser` 展开 `~/Library/Application Support/`，再拼接应用名。`site_data_dir` 从系统级的 `/Library/Application Support` 开始。缓存和日志各有独立的基础目录，分别为 `~/Library/Caches` 和 `~/Library/Logs`。

在 macOS 和 Windows 上，`user_config_dir` 与 `user_state_dir` 先调用 `user_data_dir`，`site_config_dir` 则调用 `site_data_dir`。这些调用先省去版本号，由外层函数追加一次（第 195–203、236–239、345–353 行）。

### Linux 与其他 XDG 平台

用户目录通过 `os.getenv` 读取下表中的变量。变量未设置时，使用 `os.path.expanduser` 展开默认路径中的 `~`，然后按顺序拼接非空的应用名和版本号。没有应用名时忽略版本号。

| 函数 | 环境变量 | 默认基础目录 |
| --- | --- | --- |
| `user_data_dir` | `XDG_DATA_HOME` | `~/.local/share` |
| `user_config_dir` | `XDG_CONFIG_HOME` | `~/.config` |
| `user_cache_dir` | `XDG_CACHE_HOME` | `~/.cache` |
| `user_state_dir` | `XDG_STATE_HOME` | `~/.local/state` |

`site_data_dir` 读取 `XDG_DATA_DIRS`，默认值为 `/usr/local/share:/usr/share`。`site_config_dir` 读取 `XDG_CONFIG_DIRS`，默认值为 `/etc/xdg`。两个函数都按 `os.pathsep`（Linux 上为 `:`）拆分路径，逐项去掉末尾的目录分隔符并展开 `~`，再把应用名和可选版本号拼到每一项后面。默认返回首项，`multipath=True` 时按原顺序连接成一个字符串（第 145–159、241–254 行）。

### 缓存与日志的拼接顺序

以下路径按源码推导，使用 `appname="MyApp"`、`appauthor="MyCompany"`、`version="1.0"` 和默认的 `opinion=True`。Windows 一行以本地应用数据目录为起点，Linux 一行使用 XDG 默认值。

| 平台 | `user_cache_dir` | `user_log_dir` |
| --- | --- | --- |
| Windows | `MyCompany\MyApp\Cache\1.0` | `MyCompany\MyApp\1.0\Logs` |
| macOS | `~/Library/Caches/MyApp/1.0` | `~/Library/Logs/MyApp/1.0` |
| Linux | `~/.cache/MyApp/1.0` | `~/.cache/MyApp/1.0/log` |

Windows 的缓存函数先追加 `Cache`，再追加版本号。日志函数在 Windows 上先取得带版本号的用户数据路径，在 Linux 上先取得带版本号的缓存路径，然后将局部变量 `version` 设为 `False`，防止末尾重复拼接版本号。`opinion=False` 可省去对应的 `Cache`、`Logs` 或 `log` 层。macOS 直接把应用名拼到日志基础目录后，再追加版本号，因此该分支传入 `appname=None` 时会在 `os.path.join` 处触发 `TypeError`（第 290–311、388–404 行）。

## 示例 07 · 对比 appdirs 与 pathlib 手工拼接

完整脚本循环比较数据、配置、缓存和状态目录。下面单独展开 Linux 用户数据目录的三种写法，统一用 `Path` 对象比较结果。

```python
import os
from pathlib import Path

import appdirs

appname = "MyApp"
library = Path(appdirs.user_data_dir(appname))
fixed = Path.home() / ".local" / "share" / appname
base = os.environ.get("XDG_DATA_HOME", Path.home() / ".local" / "share")
manual = Path(base) / appname
```

`appdirs` 根据平台和目录用途选择基础路径，返回字符串。`Path(...)` 让调用者可以继续用 `/` 拼接文件名。直接用 `pathlib` 时，调用者需要为每种目录选择对应的 XDG 变量和默认值。只用 `Path.home()` 拼接固定目录会忽略 XDG 设置。

在 Linux 隔离环境中运行以下命令，退出码为 0。

```sh
env -i PATH=/usr/bin:/bin HOME=/tmp/appdirs-demo-home python3 -B -S examples_local/ex07_compare.py
```

| 查询函数 | 未设置 XDG 时三种写法的结果 | 自定义 XDG 后 appdirs 和手工读取的结果 |
| --- | --- | --- |
| `user_data_dir` | `/tmp/appdirs-demo-home/.local/share/MyApp` | `/tmp/xdg/data/MyApp` |
| `user_config_dir` | `/tmp/appdirs-demo-home/.config/MyApp` | `/tmp/xdg/config/MyApp` |
| `user_cache_dir` | `/tmp/appdirs-demo-home/.cache/MyApp` | `/tmp/xdg/cache/MyApp` |
| `user_state_dir` | `/tmp/appdirs-demo-home/.local/state/MyApp` | `/tmp/xdg/state/MyApp` |

两组配置下，`appdirs` 和手工读取 XDG 的 8 次比较全部一致。自定义 XDG 后，固定拼接的 4 个路径仍为表中第二列的默认值。

## 与 platformdirs 的关系/迁移

`platformdirs` 从 `appdirs` 分支发展而来，保留了许多同名目录函数，并扩展了目录类型和 `pathlib.Path` 接口。本项目的示例 01–07 都从仓库根目录导入 `appdirs.py`（1.4.4）。以下是通用迁移说明，本次未安装或运行 `platformdirs`。

| 现有用法 | 迁移到 platformdirs 后的常见写法 | 返回值或用途 |
| --- | --- | --- |
| `appdirs.user_data_dir("MyApp")` | `platformdirs.user_data_dir("MyApp")` | 路径字符串 |
| `appdirs.AppDirs("MyApp")` | `platformdirs.PlatformDirs("MyApp")` | 集中保存参数，按属性查询目录 |
| `Path(appdirs.user_config_dir("MyApp"))` | `platformdirs.user_config_path("MyApp")` | 可直接用 `/` 拼接文件名的 `Path` 对象 |

例如，示例 04 的属性访问方式可以保留。需要拼接文件名时，可以直接读取 `user_config_path`。

```python
from platformdirs import PlatformDirs

dirs = PlatformDirs(appname="MyApp", appauthor="MyCompany", version="1.0", multipath=True)
print("user_data_dir:", dirs.user_data_dir)
config_file = dirs.user_config_path / "settings.json"
```

本地 `appdirs` 1.4.4 缺少 `user_documents_dir` 和 `user_downloads_dir`，因此对应测试会跳过。较新的 `platformdirs` 提供这两个函数。迁移时应按选定版本核对接口，并确认测试实际导入了目标库。示例命令中的 `-S` 会跳过 Python 的 `site` 初始化，可能导致安装在 `site-packages` 中的依赖无法导入。

迁移前，沿用示例 02、03、05 的参数和隔离环境，对照新旧库返回的数据、配置、日志和共享目录。特别留意 Linux 日志路径，本地版本使用缓存目录下的 `log`，较新的 `platformdirs` 通常使用状态目录下的 `log`。更换依赖不会搬移已有文件。若数据或配置路径变化，可先保留旧目录作为读取后备，确认新位置能正确读写后再决定是否迁移旧文件。

## 本地测试与示例运行汇总（第 16 步）

本次在 Linux、Python 3.12.3 下使用仓库中的 `appdirs` 1.4.4。所有命令均在隔离环境中运行，使用示例主目录。

| 检查项 | 运行结果 |
| --- | --- |
| `test_local.py` 全部单元测试 | 共 36 项，34 项通过，2 项跳过，0 项失败，0 项错误，耗时 0.007 秒 |
| `examples_local/` 下的示例 01–07 | 7 个脚本共运行 8 次，退出码均为 0，输出与各节记录一致 |
| `appdirs.py` 内置自检 | 4 组参数均输出了 7 个目录，退出码为 0 |

本地版本未提供 `user_documents_dir` 和 `user_downloads_dir`，对应的两项测试按条件跳过。示例 03 分别使用默认和自定义 XDG 共享目录运行了一次。示例 06 确认读回内容一致，临时目录已清理。本次未发现需要修复的失败。

单元测试和内置自检可在项目根目录运行。各示例的命令见对应小节。

```sh
env -i PATH=/usr/bin:/bin HOME=/tmp/appdirs-demo-home TMPDIR=/tmp python3 -B -S -m unittest discover -v
env -i PATH=/usr/bin:/bin HOME=/tmp/appdirs-demo-home python3 -B -S appdirs.py
```

## 学习总结（第 17 步）

`appdirs` 把平台差异封装在目录查询函数里。应用先根据文件用途和使用范围选择目录，再决定如何创建目录、读写文件和保留旧数据。

- **选目录。** 用户偏好放在 `user_config_dir`，需要长期保留的数据放在 `user_data_dir`，上次打开的位置等运行状态放在 `user_state_dir`，可重新生成的内容放在 `user_cache_dir`。查找多用户共享的数据或配置时使用 `site_*`。
- **复用参数。** 查询多个目录时，用 `AppDirs` 集中设置应用名、作者和版本。将版本号加入路径会让不同版本使用不同的目录。需要跨版本沿用配置时，可以单独调用不带版本号的 `user_config_dir`。
- **尊重环境设置。** 示例 05 和 07 表明，Linux 上固定拼接主目录会忽略自定义 XDG 路径。使用 `appdirs` 选定目录后，可以用 `Path` 拼接文件名。若共享目录启用了 `multipath=True`，先按 `os.pathsep` 拆分返回值，再逐个处理。
- **验证文件操作。** 查询成功只说明得到了路径。示例 06 在临时目录中验证了重复创建目录、写入、读回和清理。测试同时检查了已有文件保护和越界路径处理。

本项目在 Linux 上实测。Windows 和 macOS 的路径规则来自本地源码阅读，迁移到 `platformdirs` 的说明未做运行验证。

**最终复测**共发现 36 项单元测试，34 项通过，2 项跳过，0 项失败，0 项错误，耗时 0.006 秒。跳过的两项对应本版本未提供的 `user_documents_dir` 和 `user_downloads_dir`。`appdirs.py` 内置自检也正常结束，退出码为 0。
