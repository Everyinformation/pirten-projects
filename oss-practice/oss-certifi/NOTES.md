# certifi 阅读笔记

## 解决什么问题

不同系统信任的根证书可能不同。certifi 将 Mozilla 维护的受信任根 CA 证书集合打包为 `certifi/cacert.pem`，让 Python 应用在不同环境中可以使用同一套信任根。TLS 客户端用这些根证书验证服务器的证书链，并负责核对主机名。

根据 `README.rst`，certifi 不支持增删或修改随包提供的根证书。需要自定义信任根时，应在使用它的客户端中配置。

## 公开 API

`certifi/__init__.py` 的 `__all__` 只列出两个函数，均在 `certifi/core.py` 中实现。

| Python 调用 | 返回值 | 对应命令行用法 |
| --- | --- | --- |
| `certifi.where() -> str` | `cacert.pem` 的文件路径，适用于接收 CA 文件路径的接口。 | `python3 -B -E -S -m certifi` |
| `certifi.contents() -> str` | 按 ASCII 读取的完整 PEM 文本，适用于直接接收证书内容的接口。 | `python3 -B -E -S -m certifi -c` 或 `python3 -B -E -S -m certifi --contents` |

`where()` 在首次调用时获取并缓存路径。从压缩包加载时，路径可能指向临时文件，解释器正常退出时会清理该文件。

`certifi.__version__` 是包版本字符串，未列入 `__all__`。命令行入口位于 `certifi/__main__.py`，会打印对应函数的返回值。

本文的命令均从项目根目录运行。示例脚本会把项目根目录放在 `sys.path` 首位，以便导入本地 `certifi`。示例 05 的版本号取自 `certifi.__version__`，文件大小取自本地 `cacert.pem`。更新库或证书包后，输出中的数值可能变化。

## 示例 01 基本用法

[ex01_basic.py](examples_local/ex01_basic.py) 用 `where()` 获取证书包路径，按项目根目录显示相对路径，再统计 `contents()` 返回的 PEM 文本中证书起始标记的数量。

```console
$ python3 -B -I -S examples_local/ex01_basic.py
证书包相对路径 certifi/cacert.pem
证书数量 113
```

## 示例 02 用 PEM 文本加载 CA 证书

[ex02_more.py](examples_local/ex02_more.py) 用 `certifi.contents()` 读取 PEM 文本，核对它与 `certifi.where()` 指向的文件按 ASCII 读取后的内容是否一致。

随后用 `context.load_verify_locations(cadata=pem)` 将文本直接加载到客户端 TLS 上下文中，通过 `context.cert_store_stats()["x509_ca"]` 查看已加载的 CA 证书数量。整个过程无需建立网络连接。

```console
$ python3 -B -I -S examples_local/ex02_more.py
证书包文本一致
已加载的 CA 证书数量 113
```

## 示例 03 空字符串与无参数调用

[ex03_edge.py](examples_local/ex03_edge.py) 分别给 `where()` 和 `contents()` 传入空字符串。空字符串也算一个位置参数，而这两个函数都不接受参数，因此 Python 抛出 `TypeError`。捕获异常后，示例再省略参数调用两个函数，检查证书文本非空且与文件内容一致。

```console
$ python3 -B -I -S examples_local/ex03_edge.py
where("") 抛出 TypeError
contents("") 抛出 TypeError
无参数调用成功，证书包非空且内容一致
```

## 示例 04 HTTPS 客户端启动自检

[ex04_real.py](examples_local/ex04_real.py) 的 `build_tls_context()` 用 `ssl.PROTOCOL_TLS_CLIENT` 创建 TLS 上下文，再通过 `cafile=certifi.where()` 加载本地 CA 证书包。这个上下文默认启用服务器证书验证和主机名检查。脚本确认至少加载了一张 CA 证书，并检查 `verify_mode == ssl.CERT_REQUIRED` 和 `check_hostname` 为真。加载或检查失败时，脚本报告原因并以非零状态退出。

自检只检查本地 TLS 配置，不发起网络请求，也无法判断某个网站的证书是否有效。

```console
$ python3 -B -I -S examples_local/ex04_real.py
已加载的 CA 证书数量 113
服务器证书验证和主机名检查均已启用
HTTPS 客户端启动自检通过
```

## 示例 05 在内存中打包 CA 证书和 JSON 清单

[ex05_compose.py](examples_local/ex05_compose.py) 用 `pathlib` 获取 `certifi.where()` 指向的文件名和字节数，用 `ssl` 离线加载该文件，再用 `json.dumps()` 生成清单。

`pem_blocks` 统计 `certifi.contents()` 中的证书起始标记，`loaded_ca` 统计 TLS 上下文实际加载的 CA 证书。本次两项计数相同。

脚本用 `zipfile.ZipFile` 将 `cacert.pem` 和 `manifest.json` 写入 `io.BytesIO`，无需在磁盘上创建 ZIP 文件。读回后，脚本用 `json.loads()` 把清单解析为字典，与原始摘要比较，并逐字节核对证书包。两项检查都通过后才打印清单。

```console
$ python3 -B -I -S examples_local/ex05_compose.py
{
  "certifi_version": "2026.11.20",
  "bundle": "cacert.pem",
  "size_bytes": 223646,
  "pem_blocks": 113,
  "loaded_ca": 113
}
```

## 示例 06 命令行选项 `-c` 和 `--contents`

[ex06_options.py](examples_local/ex06_options.py) 用 `sys.executable` 启动当前 Python 解释器，在项目根目录执行以下四种调用。下文用 `python3` 表示该解释器。

- `python3 -B -E -S -m certifi` 默认打印 `where()` 返回的证书包路径。
- `python3 -B -E -S -m certifi -c` 打印完整的 PEM 文本。
- `python3 -B -E -S -m certifi --contents` 是上一条命令的长选项写法，输出完全相同。
- `python3 -B -E -S -m certifi -c --contents` 同时传入两种写法。它们通过 `argparse` 的 `store_true` 设置同一个布尔开关，因此证书包只打印一次。

脚本捕获完整输出，与 `contents()` 返回的文本核对时计入 `print()` 追加的换行符。运行示例时只显示摘要。

```console
$ python3 -B -I -S examples_local/ex06_options.py
默认输出路径（相对项目根目录） certifi/cacert.pem
-c 与 --contents 输出相同，均与 contents() 加换行符一致
同时传入 -c 和 --contents 只输出一次证书包
证书数量 113
```

## 示例 07 从中文路径加载证书包

[ex07_unicode.py](examples_local/ex07_unicode.py) 将 `certifi.where()` 指向的文件复制到临时目录，给子目录和文件取中文名。脚本用 `os.fsencode()` 按系统的文件系统编码将路径转成字节，再用 `os.fsdecode()` 还原为字符串，检查中文路径是否保持不变。

文件名含中文，PEM 内容仍按 ASCII 读取。脚本通过还原后的路径读取副本，与 `certifi.contents()` 核对，再将该路径传给 `SSLContext.load_verify_locations(cafile=...)` 离线加载证书。退出 `TemporaryDirectory` 时会自动清理副本。

```console
$ python3 -B -I -S examples_local/ex07_unicode.py
临时目录内的路径 证书目录/受信任的根证书.pem
中文路径编解码前后一致
副本与 certifi.contents() 的文本一致
从中文路径加载的 CA 证书数量 113
```

## 内部实现

[certifi/__init__.py](certifi/__init__.py) 从 [core.py](certifi/core.py) 导出 `where()` 和 `contents()`。两者访问同一份包资源 `cacert.pem`，其中多个 PEM 证书块依次排列。导入包时不会读取证书内容或解压文件。

### 资源定位

`core.py` 在导入时根据 `sys.version_info` 选择一组 `importlib.resources` 接口。两种实现都按包名和资源名定位文件，因此不依赖调用者的工作目录。

| Python 版本 | `where()` 获取路径上下文 | `contents()` 读取文本 |
| --- | --- | --- |
| 3.11 及以上 | 用 `files("certifi").joinpath("cacert.pem")` 定位资源，再传给 `as_file()` | 对该资源调用 `read_text(encoding="ascii")` |
| 3.11 之前 | 用 `get_path("certifi", "cacert.pem")`，其中 `get_path` 是 `path` 的别名 | 调用 `read_text("certifi", "cacert.pem", encoding="ascii")` |

### `where()` 如何缓存路径并管理临时文件

模块用两个初始值为 `None` 的全局变量保存状态。`_CACERT_PATH` 缓存路径字符串，`_CACERT_CTX` 保存管理该路径的上下文管理器。

1. 若 `_CACERT_PATH` 已有值，直接返回缓存的字符串，耗时为 O(1)。
2. 首次调用时，将上下文管理器存入 `_CACERT_CTX`，调用其 `__enter__()`，把得到的路径转为字符串并存入 `_CACERT_PATH`。普通安装通常直接使用原文件。从 ZIP 包导入时，标准库可能需要先将资源提取到临时文件。
3. 通过 `atexit.register(exit_cacert_ctx)` 注册清理函数。解释器正常退出时，该函数调用 `_CACERT_CTX.__exit__(None, None, None)`，由标准库清理可能产生的临时文件。

保留上下文管理器可以让临时文件在 `where()` 返回后继续可用。如果在函数内用普通的 `with` 包住返回语句，离开代码块时临时文件就可能被删除。

下面按顺序跟踪同一个进程中的调用，假设每次调用都成功。

| 操作 | `_CACERT_CTX` | `_CACERT_PATH` | 本次执行的工作 |
| --- | --- | --- | --- |
| `import certifi` | `None` | `None` | 选择当前 Python 版本对应的实现 |
| `contents()` | `None` | `None` | 读取并解码资源 |
| 首次 `where()` | 已进入的上下文管理器 | 路径字符串 | 获取路径，注册退出清理函数 |
| 再次 `where()` | 保持不变 | 保持不变 | 直接返回缓存，不检查文件是否仍然存在 |
| 再次 `contents()` | 保持不变 | 保持不变 | 重新从包资源读取文本 |

判断缓存是否可用时，`where()` 只检查 `_CACERT_PATH`。如果首次调用时 `__enter__()` 抛出异常，`_CACERT_CTX` 已指向该管理器，但路径仍为 `None`，清理函数也尚未注册。异常会传给调用者，下次调用会重新获取路径。

### `contents()` 如何读取证书文本

每次调用都直接读取整个资源并按 ASCII 解码，不调用 `where()`，也不缓存文本。若文件大小为 n 字节，读取时间和返回字符串占用的空间均为 O(n)。

本地文件缺失时，`contents()` 会传出 `FileNotFoundError`，遇到非 ASCII 字节时会传出 `UnicodeDecodeError`。空文件会得到空字符串，缺少 PEM 结束标记的 ASCII 文本也能读出。证书格式解析和证书链验证由 TLS 库负责。

## 常见坑

- **导入了其他版本。** 示例脚本自己设置了导入路径，可以使用 `-I`。直接运行 `-m certifi` 时，`-I` 会排除当前目录。按示例 06 的方式在项目根目录使用 `python3 -B -E -S -m certifi`，可忽略 `PYTHONPATH` 和常规的第三方包目录。
- **混用路径与文本。** `where()` 和 `contents()` 都返回字符串，也都不接受参数。给 `SSLContext.load_verify_locations()` 传路径用 `cafile=certifi.where()`，传 PEM 文本用 `cadata=certifi.contents()`。示例 07 的中文路径传给 `cafile`，文件内容仍按 ASCII 解码。
- **把显示用的路径存进配置。** 示例 01 和 06 为便于阅读显示相对路径，换工作目录后它可能失效。从 ZIP 导入时临时文件还可能随进程退出而被清理。应用应在每次启动时调用 `where()` 获取可用路径。
- **把证书块数当成验证结果。** 示例 05 的 `pem_blocks` 只统计起始标记，格式残缺的块也可能被计入。`loaded_ca` 反映 TLS 上下文加载的 CA 数量。即使两项相等，也无法据此判断某个网站的证书是否有效。
- **用文本比较判断文件是否逐字节相同。** 示例 02、03 和 07 用文本模式读取文件，`\r\n` 和 `\n` 都会读成 `\n`。要检查归档是否保留了原始换行符，可像示例 05 那样直接比较 `archive.read(...)` 与 `Path(certifi.where()).read_bytes()`。
- **直接比较命令行输出与 API 返回值。** 示例 06 以文本模式捕获输出，`print()` 会在原文后再加一个换行符。要精确比较，请用 `certifi.contents() + "\n"` 作为预期值。

## 总结与适用场景

certifi 适合需要在开发机、容器和服务器上使用同一套公共根证书的 Python 应用。各环境部署同一版本的 certifi，并在创建 TLS 上下文时显式加载随包提供的 Mozilla 根证书集合。仅导入 `certifi` 不会改变系统或客户端的信任设置。

### 如何选用 API

如果客户端同时接受路径和文本，通常优先用 `where()`。它会缓存路径，应用无需在 Python 中反复读取整份 PEM 文本。需要直接处理证书文本时用 `contents()`，每次调用都会重新读取资源。

| 需求 | 做法 | 参考示例 |
| --- | --- | --- |
| HTTPS 客户端接受 CA 文件路径 | 用 `cafile=certifi.where()` 加载证书包，保留证书验证和主机名检查 | [启动自检](examples_local/ex04_real.py) |
| 接口直接接收 PEM 文本 | 用 `cadata=certifi.contents()` 传入完整文本，无需另存文件 | [从文本加载](examples_local/ex02_more.py) |
| 在命令行查看本地 certifi 的证书包 | 在项目根目录执行 `python3 -B -E -S -m certifi` 查看路径，加 `-c` 输出 PEM 文本 | [命令行选项](examples_local/ex06_options.py) |
| 离线核对部署包 | 记录版本、文件大小和加载的 CA 数量，归档后逐字节核对证书包 | [归档与清单](examples_local/ex05_compose.py) |

### 部署注意事项

- 遵循系统信任策略时，使用客户端支持的系统信任源。需要额外信任企业内部 CA 时，在客户端单独加载组织提供的 CA 文件，避免直接改动 `certifi/cacert.pem`。
- 升级 certifi 后，已经加载旧证书包的 `SSLContext` 不会自动刷新。为后续连接创建新的上下文并加载新版证书包。
- 离线自检可以确认本地证书包能加载、验证选项已启用。具体服务器的证书链和主机名仍需由 TLS 客户端在连接时验证。

## 本地测试与示例运行汇总

2026-12-30 在项目根目录用 Python 3.12.3 离线复跑，已确认导入本地 `certifi/__init__.py`（版本 `2026.11.20`），证书包为 `certifi/cacert.pem`。

- **测试全部通过。** 共 27 项，其中 `test_local.py` 24 项，`certifi/tests/` 3 项。失败、错误和跳过均为 0。
- **示例全部通过。** `examples_local/` 下的 7 个脚本（ex01 至 ex07）退出码均为 0，标准输出与本笔记中各示例的记录逐一一致。

示例 03 捕获了预期的两次 `TypeError`，随后无参数调用成功。示例 05 从 ZIP 中读回的 `cacert.pem` 与原文件逐字节一致，共 223646 字节。示例 02、04、05 和 07 均加载了 113 张 CA 证书。

本次没有发现需要修复的失败。可在项目根目录用以下命令复跑。

```sh
python3 -B -E -S -m unittest discover -s . -v
for script in examples_local/*.py; do
    python3 -B -I -S "$script" || exit 1
done
```
