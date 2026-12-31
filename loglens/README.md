# loglens

`loglens` 是一个只使用 Python 标准库的日志分析 CLI 工具。它可以解析常见的时间、级别、消息格式，对无法解析的行保留 `raw` 内容，并输出级别统计和消息排行。

## 安装和运行

项目不依赖第三方包。需要 Python 3.10 或更高版本。直接在项目目录运行即可。

```bash
python3 -m unittest -v
python3 loglens.py stats LOG_FILE
```

把路径写成 `-` 或省略路径时，工具从标准输入读取日志。

```bash
cat application.log | python3 loglens.py stats -
python3 loglens.py stats < application.log
```

## 示例

示例日志文件 `example.log` 的内容如下。

```text
2026-12-31 22:00:01 INFO service started
2026-12-31 22:00:02 WARNING disk space low
2026-12-31T22:00:03 ERROR user 123 failed
2026-12-31T22:00:04 ERROR user 456 failed
2026-12-31 22:00:05 INFO request completed
not a structured log
```

基础统计：

```bash
python3 loglens.py stats example.log
```

```text
Total: 6
INFO: 2
WARNING: 1
ERROR: 2
```

只统计 `WARNING` 及以上级别：

```bash
python3 loglens.py stats example.log --level WARNING
```

```text
Total: 3
WARNING: 1
ERROR: 2
```

只保留消息中匹配正则的记录：

```bash
python3 loglens.py stats example.log --grep 'failed'
```

```text
Total: 2
ERROR: 2
```

输出 JSON 统计：

```bash
python3 loglens.py stats example.log --json
```

```json
{"total": 6, "levels": {"INFO": 2, "WARNING": 1, "ERROR": 2}}
```

`--exclude PATTERN` 可以排除匹配消息。`--grep` 和 `--exclude` 可以组合使用。`--top N` 输出归一化后的前 N 条消息，消息中的数字会替换为 `#`。CLI 中的 `N` 必须是正整数。

## 功能列表

- 解析 `YYYY-MM-DD HH:MM:SS LEVEL message` 和 `YYYY-MM-DDTHH:MM:SS LEVEL message`
- 解析失败的行保留为 `raw`
- 按级别统计，级别比较不区分大小写
- 按最小级别过滤
- 按包含或排除正则过滤消息
- 支持包含边界的时间范围过滤，边界可以是 `datetime` 或 ISO 字符串
- 统计最常见消息并把数字归一化为 `#`
- CLI 支持文件、stdin、JSON 和消息排行
- CLI 文件输入逐行处理，错误参数返回非零退出码并给出清晰提示

## Python API

基础解析和分析函数位于 `loglens.py`。

```python
from loglens import count_by_level, parse_lines, top_messages

records = parse_lines([
    "2026-12-31 22:00:01 INFO started",
    "2026-12-31T22:00:02 ERROR user 123 failed",
])

count_by_level(records)
top_messages(records, n=5)
```
