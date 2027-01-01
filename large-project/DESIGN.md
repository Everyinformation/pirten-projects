# TreeLedger · 离线目录快照与变更追踪

## 目标与使用场景

给经常整理资料、制作交付包或核对本地备份的人留下一份可重复比较的目录清单。今天记录源目录，明天再记录同一目录或它的副本，用两个快照编号回答哪些文件新增、丢失或改变了内容。比较时可以移走源目录。

项目使用 Python 3.11+ 标准库，首轮支持 Linux，直接在仓库根目录运行。无需联网、账号、密钥、安装脚本或外部服务。数据库包含绝对根路径、相对文件名、时间、大小和 SHA-256 摘要，请保存在受信任的本地位置。数据库不保存文件正文，无法用于恢复文件，也不提供防篡改证明。

## 第一轮范围

先交付一条可以跨进程复用的工作流。下例假设已有 `source` 与 `copy` 两个目录，数据库首次创建，位于两个目录之外。

```sh
python3 -m treeledger --db snapshots.sqlite3 capture source
python3 -m treeledger --db snapshots.sqlite3 capture copy
python3 -m treeledger --db snapshots.sqlite3 history
python3 -m treeledger --db snapshots.sqlite3 diff 1 2 --format json
```

| 命令 | 约定 |
| --- | --- |
| `capture ROOT` | 先完整扫描，再写入一份新快照。成功时标准输出只打印正整数编号。即使内容相同也保留每次采集。 |
| `history` | 按编号递增列出编号、UTC 时间、文件数、总字节数和根目录。 |
| `diff OLD NEW [--format text\|json]` | 从 OLD 到 NEW 按相对路径比较，允许跨根目录。默认输出文本，JSON 包含 `old`、`new`、`changes`，每项含 `kind` 和 `path`。 |

全局参数 `--db PATH` 必填。数据库所在目录应已存在。读取命令不会初始化缺失的数据库。成功返回 0，比较发现变化返回 1，参数、扫描、存储或报告错误返回 2 并写入标准错误。命令输出中的特殊文件名要可区分，不能让换行符伪造多条记录。

## 架构与模块

```text
python -m treeledger
        │
    __main__ → cli
                ├─ scanner ─── 文件系统
                ├─ storage ─── SQLite
                └─ diff ────── reports / 调用者提供的报告函数
        以上模块共用 models 和 errors
```

| 文件 | 责任与公开接口 |
| --- | --- |
| `treeledger/__init__.py`、`__main__.py` | 包信息与命令入口。导入包不访问文件或数据库。 |
| `treeledger/models.py` | 冻结数据类 `FileEntry(path, size, sha256)`、`Snapshot(root, captured_at, entries)`、`SnapshotInfo(id, root, captured_at, file_count, total_bytes)`。验证持久化边界上的数据。 |
| `treeledger/errors.py` | `LedgerError` 为应用异常基类，`ScanError`、`StorageError`、`ReportError` 区分失败环节。 |
| `treeledger/scanner.py` | `scan(root: Path) -> Snapshot`，遍历、分块读取、计算摘要，任何普通文件读取失败则放弃整次扫描。 |
| `treeledger/storage.py` | `save_snapshot(db: Path, snapshot: Snapshot) -> int`、`list_snapshots(db: Path) -> tuple[SnapshotInfo, ...]`、`load_snapshot(db: Path, snapshot_id: int) -> Snapshot`。管理连接、版本校验和事务。 |
| `treeledger/diff.py` | 纯函数 `compare(old, new)` 合并两个有序清单，生成按路径排列的变化。 |
| `treeledger/reports.py` | 将含编号和变化的只读 `DiffReport` 渲染为文本或 JSON。 |
| `treeledger/cli.py` | `main(argv=None, *, reporters=None) -> int`，组装命令、注入报告函数、处理可预期异常和退出码。 |

### 清单语义

- 根目录为规范化绝对路径字符串，采集时间为带 UTC 时区的 ISO 8601 字符串。清单为按 Python 字符串顺序排列的元组，路径唯一，使用相对 POSIX 路径，保留大小写及 Unicode 原貌。拒绝无法表示为 UTF-8 的文件名，以免错误合并记录。
- 收录普通文件，包含隐藏文件和空文件。每个硬链接路径各记一条。跳过子目录符号链接、文件符号链接、设备、套接字及 FIFO。拒绝将符号链接本身作为扫描根。空目录、权限和修改时间不进入清单。
- 文件大小按字节计。内容指纹使用标准库 SHA-256，保存 64 位小写十六进制。读取前后核对文件状态，已发现的并发变化需报错。目标为受信任、相对静止的本地目录，无法保证整个文件系统在同一时刻冻结。遍历中每层目录持有一个打开的文件描述符，树过深触及递归或描述符上限时，整次扫描失败。
- 仅 NEW 有该路径为 `added`，仅 OLD 有为 `removed`，同路径大小或摘要不同为 `modified`。重命名表现为删除和新增。比较无需读原文件。扫描时间与总字节数和文件排序成本有关，比较时间为 O(n + m)，本轮清单驻留内存。

### 持久化与失败边界

- SQLite 格式第 1 版，用应用标记和版本识别数据库。快照头记录编号、根目录和采集时间，文件表以快照编号和相对路径为联合主键，通过外键关联。历史统计由存储层查询产生。
- 扫描前调用 `validate_location(db, root)`，保存时复核。规范化后的数据库路径必须在扫描根目录外，避免数据库及日志影响结果。已有数据库须为普通文件，写入时拒绝有多个硬链接的数据库，避免别名混入清单或使用不同的日志路径。检查依赖本地可信路径，调用期间请勿切换挂载点或替换数据库文件。
- 只有写入命令可以创建库，拒绝接管有其他表的数据库或不支持的版本。采集本身不持有数据库锁，写入时通过 `BEGIN IMMEDIATE` 串行化建表和追加操作，失败回滚。读取连接使用 `mode=ro`，只看到完整快照。
- 扫描失败不能产生部分快照。存储层将 SQLite 故障、找不到编号或无效清单转为可读的应用异常。读取与写入都及时关闭连接。

### 扩展点

报告插件是 `Callable[[DiffReport], str]`。调用方通过 `main(..., reporters={"name": render})` 显式注册，随后通过 `diff --format name` 选择。内置名称保留。插件只接收不可变数据，不要求数据库连接。插件和宿主同权限，仅注册可信代码。首轮不从扫描目录自动发现或执行 Python 文件。

## 验收与验证

运行 `python3 -m unittest discover -v`。测试只使用合成数据和临时目录，标准库 `subprocess` 覆盖真实命令入口。

1. 扫描空目录、嵌套目录、二进制、隐藏文件和特殊文件名，校验摘要、排序、链接处理以及读取失败。
2. 独立连接保存并回读空清单和非空清单，验证编号、历史统计、事务回滚、缺失编号、错误数据库和版本拒绝。库位于扫描树内时拒绝写入。
3. 比较相同清单、跨目录副本、同大小改写、新增和删除。验证顺序、反向比较及空清单边界。
4. 跨进程采集两次、查看历史、移走原目录再比较。验证文本和 JSON、退出码 0/1/2、错误输出与报告扩展点。
5. 人工复核文件系统和数据库失败路径，记录本轮实际运行结果与剩余限制。

## 后续阶段

第二轮可引入可复用的排除规则及策略记录，避免把不同筛选条件造成的差异误判为内容变化。后续再按需要加入大目录流式处理、历史保留与迁移、可移植的清单导入导出、更多报告格式和跨平台适配。每项单独定义兼容性及故障测试。本轮不实现这些功能，也不删除、同步或改写被扫描的文件。
