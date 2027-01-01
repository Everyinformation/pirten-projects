# mdlinks

`mdlinks` 是一个只使用 Python 标准库的 Markdown 链接审计工具。它检查本地文件链接和标题锚点，识别常见外部协议，并输出结构化审计结果。

## 用法

需要 Python 3.11 或更高版本。在项目根目录运行模块入口

```bash
python3 -m mdlinks PATH [PATH ...]
```

也可以直接运行模块文件

```bash
python3 mdlinks.py PATH [PATH ...]
```

位置参数可以是一个或多个 Markdown 文件或目录。目录会递归扫描 `.md` 和 `.markdown` 文件。

## 参数

| 参数 | 作用 |
| --- | --- |
| `--json` | 输出 JSON。默认包含 `counts` 和 `results`。 |
| `--exclude GLOB` | 排除匹配路径。该参数可以重复使用。 |
| `--only-broken` | 只显示坏链结果。汇总和退出码仍按全部结果计算。 |
| `--quiet` | 只输出汇总。和 `--json` 一起使用时只输出 JSON 中的 `counts`。 |

示例

```bash
python3 -m mdlinks example
python3 -m mdlinks --quiet example
python3 -m mdlinks --only-broken --exclude 'draft/**' docs example.md
python3 -m mdlinks --json example
```

## 文本输出

默认模式每个链接输出一行，格式如下

```text
source:line [status] target (reason)
```

运行示例目录

```bash
python3 -m mdlinks example
```

输出如下。由于示例包含坏链，命令退出码为 `1`。

```text
example/index.md:3 [ok] guide.md
example/index.md:5 [ok] guide.md#installation
example/index.md:7 [broken] missing.md (target file does not exist)
example/index.md:9 [broken] guide.md#missing (anchor 'missing' not found)
example/index.md:11 [external] https://www.python.org/
```

`--quiet` 输出状态汇总

```text
ok=2 broken=2 external=1
```

## 退出码

| 退出码 | 含义 |
| --- | --- |
| `0` | 没有 broken 链接。 |
| `1` | 至少有一个 broken 链接。 |
| `2` | 路径不存在、参数错误或输入无法处理。 |

## 检查范围

- 支持行内链接、图片链接和引用式链接
- 支持引用定义的大小写不敏感匹配
- 支持 ATX 标题和 Setext 标题生成锚点
- 本地相对路径按链接所在 Markdown 文件的目录解析
- 支持 URL 编码路径、Unicode 文件名、目录、绝对路径和符号链接
- `http`、`https`、`mailto`、`tel`、`ftp` 链接标记为 `external`，不会发起网络请求
- 扫描目录时跳过隐藏目录、`node_modules` 和 `.git`

## 限制

- 这是轻量级 Markdown 解析器，不替代完整 CommonMark/GitHub Markdown 渲染器
- 锚点验证依据 Markdown 标题生成的 slug，不检查任意 HTML `id`
- 外部链接只按协议分类，不验证远端响应
- 不可读或非 UTF-8 的 Markdown 文件会跳过，作为锚点目标的不可读文档会标记为 broken
- 空目标 `[]()` 按当前文档链接处理

项目只依赖 Python 标准库，没有第三方运行时依赖。
