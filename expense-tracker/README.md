# Expense Tracker

一个只依赖 Python 标准库和 SQLite 的个人记账工具。

## 快速开始

```bash
python3 expense.py add 12.50 food "午餐"
python3 expense.py list
python3 expense.py stats
python3 expense.py report
```

默认数据库文件是脚本目录下的 `expenses.db`。所有命令都支持 `--db PATH` 指定其他 SQLite 文件，也可以通过 `EXPENSE_DB` 设置默认路径。

## 命令

| 命令 | 用途 |
| --- | --- |
| `add AMOUNT CATEGORY [NOTE]` | 记录一笔支出。日期默认今天，可用 `--date YYYY-MM-DD` 指定 |
| `list` | 列出最近 10 笔记录，可用 `--limit N` 调整数量 |
| `stats` | 显示总支出、按月汇总、分类金额和分类占比 |
| `stats --month YYYY-MM` | 查看指定月份的统计和预算状态 |
| `budget YYYY-MM AMOUNT` | 设置或覆盖月预算 |
| `export FILE.csv` | 将消费记录导出为 CSV |
| `import FILE.csv` | 从 CSV 导入消费记录 |
| `search` | 按 `--keyword`、`--category`、`--from` 和 `--to` 搜索 |
| `delete ID --yes` | 删除指定记录。`--confirm` 和 `-y` 也可以确认 |
| `report` | 生成按分类汇总的文本柱状图 |

## 示例

添加记录并查看单月报告

```bash
python3 expense.py add 35.80 food "晚餐" --date 2026-12-20
python3 expense.py budget 2026-12 500
python3 expense.py report --month 2026-12 --width 30
```

报告按金额最大的分类绘制满宽柱，其他分类按比例缩放。空数据库会显示 `No expenses recorded.`。

搜索和删除

```bash
python3 expense.py search --keyword coffee
python3 expense.py search --category food --from 2026-12-01 --to 2026-12-31
python3 expense.py delete 3 --yes
```

## CSV 格式

导出的 CSV 使用 UTF-8 编码和以下字段

```text
amount,category,note,date
```

导入会先校验全部数据，再写入数据库。金额、分类和日期沿用 `add` 命令的校验规则。CSV 不包含数据库内部自增 ID，导入后会生成目标数据库中的新 ID。

## 测试

```bash
python3 -m unittest discover -v
```

测试覆盖新增、列表、搜索、删除确认、月度统计、预算、CSV 往返和分类报告。
