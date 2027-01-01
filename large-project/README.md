# TreeLedger

用本地 SQLite 保存目录清单，随时比较两次采集的文件内容。适合核对备份副本、复查交付包或追踪资料目录的变化。只依赖 Python 3.11+ 标准库，首轮面向 Linux。

## 试跑

从项目根目录执行。示例只写入一个新建的临时目录，数据库与被扫描的目录平级。

```sh
demo=$(mktemp -d)
mkdir "$demo/data"
printf 'one' > "$demo/data/note.txt"
python3 -m treeledger --db "$demo/log.sqlite3" capture "$demo/data"

printf 'two' > "$demo/data/note.txt"
touch "$demo/data/extra.txt"
python3 -m treeledger --db "$demo/log.sqlite3" capture "$demo/data"
python3 -m treeledger --db "$demo/log.sqlite3" history
python3 -m treeledger --db "$demo/log.sqlite3" diff 1 2
```

两次采集分别输出 `1` 和 `2`。最后一个命令会返回退出码 **1** 并输出两行。

```text
added	"extra.txt"
modified	"note.txt"
```

脚本可用 `diff 1 2 --format json` 读取结构化结果。退出码 **0** 表示成功且比较时无变化，**1** 表示发现变化，**2** 表示参数或执行错误。使用 `set -e` 时请在条件判断中运行比较命令。

## 使用边界

- `capture` 每次都会读取树中的所有普通文件，包括隐藏文件。只扫描有权读取的本地目录。请将数据库放在扫描范围以外的私有目录中。数据库有多个硬链接时只能读取。
- 只保存路径、大小、摘要和采集信息。数据库可以暴露目录结构，不能用于还原文件。比较不依赖原目录仍然存在。
- 不跟随符号链接，不记录空目录、权限和时间戳差异。修改文件名会产生一条删除和一条新增。请尽量在源目录静止时采集。

## 自定义报告

在自己的 Python 程序里调用 `main`，传入可信的报告函数。名称须匹配 `[a-z][a-z0-9_-]*`，`text` 和 `json` 已保留。函数返回一个字符串，CLI 负责输出。

```python
from treeledger.cli import main
from treeledger.diff import DiffReport


def summary(report: DiffReport) -> str:
    return f"{report.old} → {report.new} 共 {len(report.changes)} 处变化"


raise SystemExit(main(reporters={"summary": summary}))
```

将示例保存到仓库根目录的 `my_report.py`，即可用 `python3 my_report.py --db "$demo/log.sqlite3" diff 1 2 --format summary`。插件只在这个程序中注册。

## 开发与验证

```sh
python3 -m treeledger --help
python3 -m unittest discover -v
```

详见 [设计文档](DESIGN.md) 中的接口契约、验收条件和后续范围。
