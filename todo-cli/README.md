# todo.py

一个只使用 Python 标准库的命令行待办事项工具。任务保存在当前目录的 `todos.json`，也可以通过 `--file` 指定其他文件。

## 环境

- Python 3.8 或更高版本
- 不需要安装第三方依赖

## 快速开始

```bash
python3 todo.py add "提交周报" --priority high --due 2026-12-31
python3 todo.py add "买牛奶" --tag 生活
python3 todo.py list
python3 todo.py done 1
python3 todo.py stats
```

## 命令

### `add`

添加一个未完成任务。

```bash
python3 todo.py add TITLE [--priority high|medium|low] [--due YYYY-MM-DD] [--repeat daily|weekly] [--tag TAG]
```

优先级默认为 `medium`。标签参数可以重复指定。截止日期和重复周期都是可选的。

### `list`

列出任务，并按优先级和截止日期排序。优先级顺序是 `high`、`medium`、`low`，同一优先级按截止日期从早到晚排列，没有截止日期的任务排在最后。未完成且已经过截止日期的任务会使用 ANSI 红色显示。

```bash
python3 todo.py list
python3 todo.py list --tag 工作
python3 todo.py list --tag 工作 --tag 紧急
```

多个 `--tag` 条件取交集，标签使用完整名称匹配。

### `done`

将任务标记为已完成，并记录完成日期。

```bash
python3 todo.py done ID
```

带有 `--repeat daily` 或 `--repeat weekly` 的任务完成后，会自动追加一个相同内容的下一次任务。原任务保留为已完成状态。逾期重复任务的下一次日期从完成当天计算，没有截止日期的重复任务也从完成当天计算。

### `tag`

为已有任务添加或移除标签。

```bash
python3 todo.py tag ID 新标签
python3 todo.py tag ID 新标签1 新标签2 --remove 旧标签
```

### `stats`

显示全部任务的总数、已完成数、完成率、本周完成数和逾期数。

```bash
python3 todo.py stats
```

本周从星期一开始计算。逾期数只包含未完成且截止日期早于今天的任务。旧版数据中没有 `completed_at` 的已完成任务会计入完成率，但无法计入本周完成数。

## 数据格式

`todos.json` 是一个 JSON 数组，每个任务包含以下字段。

```json
{
  "id": 1,
  "title": "提交周报",
  "priority": "high",
  "due": "2026-12-31",
  "done": false,
  "tags": ["工作"],
  "repeat": null,
  "completed_at": null
}
```

`repeat` 可以是 `null`、`daily` 或 `weekly`。`due` 和 `completed_at` 使用 `YYYY-MM-DD` 格式。程序写入数据时使用临时文件替换原文件，降低写入中断造成文件损坏的风险。

## 测试

在项目目录运行：

```bash
python3 -B -m unittest -v
```

`test_todo.py` 使用临时目录隔离每个测试，覆盖以下核心行为。

- 添加、列出和完成任务
- JSON 读写、损坏数据保护和旧格式兼容
- 优先级及截止日期排序、逾期 ANSI 颜色
- 标签添加、移除和交集过滤
- 每天及每周重复任务的自动生成
- 完成率、本周完成数和逾期数统计
- 参数校验和核心辅助函数
