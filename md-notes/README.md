# Markdown 笔记工具

用 [notes.py](notes.py) 在本地创建、查找和整理 Markdown 笔记，也可以将多篇笔记导出为一个带目录的 HTML 文件。只用 Python 3 标准库，无需安装依赖。已在 Python 3.12.3 上验证。

## 快速开始

在 `notes.py` 所在目录运行以下命令。示例从空目录开始，第一篇笔记保存到 `./notes/1.md`。如果已有笔记，请在 `show` 和 `stats` 中使用 `new` 返回的编号。

```bash
python3 notes.py new "Python 入门" -b "今天学Python3" --tags "Python,编程" --category 学习
python3 notes.py list
python3 notes.py show 1
python3 notes.py search "Python"
python3 notes.py stats 1
python3 notes.py export
```

用浏览器打开当前目录的 `notes.html` 即可离线阅读。用文本编辑器直接修改对应的 `.md` 文件，保存后运行 `python3 notes.py recent` 查看最近编辑的笔记。

省略 `-b` 会创建空正文。多行正文可以通过 `-b -` 从标准输入读取。

```bash
printf '%s\n' '## 本周目标' '- 学习列表' '- 练习字典' | python3 notes.py new "学习计划" -b - -c 学习
```

## 命令速查

以下命令都接在 `python3 notes.py` 后面。用 `--help` 查看全部命令，用 `search --help` 等查看单个命令的选项。

| 命令示例 | 用途 |
| --- | --- |
| `new "标题" --body "正文"` | 创建笔记，输出编号和文件路径。同名笔记各自保存 |
| `list --tag Python` | 按编号从大到小列出匹配的笔记 |
| `show 1` | 输出完整的 Markdown 文件，包括开头的元数据 |
| `search "学习" --color never` | 搜索标题和正文，显示匹配行及其在文件中的行号 |
| `tags` | 按使用该标签的笔记篇数降序统计，每篇只计一次 |
| `tags --category 学习` | 只统计“学习”分类下的标签 |
| `tags --categories` | 统计各分类的笔记篇数，跳过没有分类的笔记 |
| `stats` 或 `stats 1` | 查看各篇正文字数和合计，或只统计指定编号 |
| `recent -n 5` | 按文件修改时间从新到旧列出 5 篇，默认 10 篇，时间相同时编号大的在前 |
| `export -o 学习.html -c 学习` | 将所选笔记合并导出，也可直接写 `export 学习.html -c 学习` |

### 筛选和搜索

每篇笔记可有多个标签和一个可选分类。`list`、`search`、`stats`、`recent` 和 `export` 共用筛选选项。标签和分类均忽略大小写，多个条件必须**同时满足**。

```bash
python3 notes.py list --tag Python --tag 编程
python3 notes.py search "入门" --tags "Python,编程" -c 学习
python3 notes.py recent --limit 5 --category 学习
```

- `-t`、`--tag`、`--tags` 等效，可重复使用或用中英文逗号分隔。`-c` 是 `--category` 的简写。
- 搜索按字面匹配，忽略大小写。含空格的短语用引号包住。关键词以连字符开头时，在前面加 `--`。例如，运行 `python3 notes.py search -- ---` 可以查找正文中的 `---`。
- `--color auto` 默认仅在终端高亮，设置非空的 `NO_COLOR` 环境变量可关闭自动高亮。用 `always` 强制高亮，用 `never` 输出纯文本。

### 字数和导出

`stats` 对汉字逐字计数，连续字母和数字按一个词计。例如，`今天学Python3` 计 4 字。统计包含正文中的标题、代码内容和链接文字，忽略文件头元数据、列表编号、代码围栏和链接地址。

`export` 支持一至六级井号标题、段落、单层有序和无序列表、围栏代码块及行内链接。原始 HTML 按普通文本显示。目录和样式都嵌在输出文件里。**重复导出会替换同名的 `.html` 或 `.htm` 文件**，即使没有匹配的笔记也会生成空页面。

## 文件存储

默认笔记目录是运行命令时的当前目录下的 `notes/`。要换目录，把全局选项 `--dir` 放在子命令之前，例如 `python3 notes.py --dir ./work-notes list`。后续命令也要指定同一目录。

工具只扫描该目录下以正整数命名的 `.md` 文件，例如 `1.md`、`2.md`。新笔记使用现有最大编号加一。文件编码为 UTF-8，开头的 frontmatter 保存元数据。

```markdown
---
title: "Python 入门"
created: "2026-12-27T10:30:00+08:00"
tags: ["Python", "编程"]
category: "学习"
---

今天学Python3
```

手动编辑时保留两行 `---`、`title` 和 `created`。每个字段占一行，`tags` 使用 JSON 字符串数组。`tags` 和 `category` 均可省略。批量读取时，工具会跳过无法解析的笔记，并在标准错误中提示文件路径和原因。

## 运行测试

[test_notes.py](test_notes.py) 使用标准库 `unittest`。函数级测试覆盖元数据、标签、文件编号、Markdown 解析和字数统计。命令行测试在临时目录运行，覆盖全部 8 个命令，不会改动日常笔记。

```bash
python3 -m unittest -v test_notes
```

只运行函数级测试可用 `python3 -m unittest -v test_notes.NotesUnitTests`。全部通过时，输出末尾会显示 `OK`。
