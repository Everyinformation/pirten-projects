# envlens

用 `envlens.py` 检查单个 `.env` 文件，或比较两个文件中哪些键发生了变化。运行需要 Python 3.9 或更高版本，仅使用标准库。

## 检查配置

在项目根目录运行以下命令。[example.env](example.env) 全部使用假值，特意保留了四类问题，方便核对输出。

```bash
python3 envlens.py check example.env
```

```text
keys: 9
duplicates: 1 (LOG_LEVEL)
issues: 4
  duplicate LOG_LEVEL=d***g
  empty REGION=
  placeholder PROFILE=c***e
  invalid_key old-flag=***
```

`keys` 是不同键名的数量。`duplicates` 统计出现多次的键，每个键只计一次，最后一次赋值生效。`issues` 统计所有问题，包含重复键。同一个键可以有多项问题。

| 问题类型 | 触发条件 |
| --- | --- |
| `duplicate` | 同一键被多次赋值 |
| `empty` | 最终值为空或仅含空白 |
| `placeholder` | 去除两端空白后，整个值匹配 `changeme`、`example`、`xxx`、`todo` 等占位词，忽略大小写 |
| `invalid_key` | 键名不符合 `[A-Z_][A-Z0-9_]*`，例如含小写字母或连字符 |

### 遮罩规则

`check` 只在问题明细中显示遮罩后的最终值。文本和 JSON 使用相同规则。

| 值的长度 | 显示方式 | 示例 |
| --- | --- | --- |
| 0 | 保持为空 | `REGION=` |
| 1 至 4 个字符 | 全部替换为三个星号 | `on` → `***` |
| 5 个字符及以上 | 只保留首尾各一个字符 | `debug` → `d***g` |

如果长值的首尾任一字符为空白或不可打印字符，整个值显示为 `***`。报告会显示完整键名和其他长值的首尾字符，分享前请确认这些信息可以公开。

### 标准输入与 JSON

`check` 接受文件路径，也可以用 `-` 从标准输入读取。以下两条命令产生相同的 JSON 报告。

```bash
python3 envlens.py check example.env --json
python3 envlens.py check - --json < example.env
```

JSON 中的 `keys` 是数字，`duplicates` 是去重后的键名数组，`issues` 是问题数组。每个问题只包含 `key`、`type` 和 `masked_value`。

## 比较配置

`python3 envlens.py diff A B` 以文件 A 为基准，列出文件 B 新增的键（`added`）、移除的键（`removed`）和最终值有变化的键（`changed`）。各组按键名排序，只输出键名，省略未变化的键。

在 Bash 中可以直接用示例生成第二份配置，原文件保持不变。

```bash
python3 envlens.py diff example.env <(
  sed -e 's/^PORT=8080$/PORT=9090/' -e '/^old-flag=/d' example.env
  printf '%s\n' 'FEATURE_X=on'
)
```

```text
added: FEATURE_X
removed: old-flag
changed: BASE_URL PORT
```

示例中的 `BASE_URL` 引用了 `$PORT`，所以修改 `PORT` 也会改变 `BASE_URL` 的展开结果。加上 `--json` 后，同一组差异会输出为以下对象。

```json
{"added": ["FEATURE_X"], "removed": ["old-flag"], "changed": ["BASE_URL", "PORT"]}
```

## 解析与退出码

- 文件使用 UTF-8，支持文件开头的 BOM、CRLF、空行、注释和 `export` 前缀。每行一条赋值，按第一个 `=` 分隔键和值。
- 无引号值中的 `#` 前有空白时才开始行内注释。引号内的 `#` 属于值。
- 无引号和双引号值中的 `$VAR`、`${VAR}` 按行展开一次，只引用前面已定义的键。CLI 不读取系统环境变量，未定义的引用保留原样，单引号内不展开。
- 为防止重复引用导致值成倍增长，每次解析最多允许变量替换累计增加 16,777,216 个字符。只统计每次替换比原引用多出的字符，原始文本长度不计入。超限时报告行号并返回 `2`。
- 默认正常完成返回 `0`，即使发现审计问题或差异也是如此。
- CI 中可加 `--strict`。运行 `python3 envlens.py check FILE --strict` 时，有审计问题返回 `1`。运行 `python3 envlens.py diff A B --strict` 时，有新增、移除或变更的键返回 `1`。其余正常情况返回 `0`。该选项可与 `--json` 一起使用，报告内容保持不变。
- 两种模式下，参数、文件读取或解析出错都返回 `2`，错误写入 `stderr`，`stdout` 为空。语法错误包含行号。

## 运行测试

```bash
python3 -B -m unittest discover -v
```
