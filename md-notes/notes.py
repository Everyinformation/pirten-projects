"""用本地 Markdown 文件管理笔记。"""

import argparse
import json
import os
import re
import sys
from collections import Counter
from datetime import datetime
from heapq import nlargest
from html import escape
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.parse import urlsplit


def note_ids(directory):
    if not directory.exists():
        return
    for path in directory.iterdir():
        if re.fullmatch(r"[1-9][0-9]*\.md", path.name) and path.is_file():
            yield int(path.stem)


def clean_label(value):
    if (
        not isinstance(value, str)
        or not value.strip()
        or re.search(r"[\x00-\x1f\x7f-\x9f\u2028\u2029]", value)
    ):
        raise ValueError("标签和分类必须是非空的单行文本")
    return value.strip()


def unique_tags(values):
    """忽略大小写去重，保留首次输入的拼写和顺序。"""
    tags = {}
    for value in values:
        name = clean_label(value)
        tags.setdefault(name.casefold(), name)
    return list(tags.values())


def create_note(directory, title, body, *, tags=(), category=None):
    directory.mkdir(parents=True, exist_ok=True)
    fields = {
        "title": title,
        "created": datetime.now().astimezone().isoformat(timespec="seconds"),
    }
    if tags:
        fields["tags"] = tags
    if category:
        fields["category"] = category
    # 用兼容 YAML 的 JSON 字符串和数组写入单行字段。
    header = "---\n" + "".join(
        f"{key}: {json.dumps(value, ensure_ascii=False)}\n"
        for key, value in fields.items()
    )
    header += "---\n\n"
    if body and not body.endswith("\n"):
        body += "\n"

    note_id = max(note_ids(directory), default=0) + 1
    while True:
        path = directory / f"{note_id}.md"
        try:
            with path.open("x", encoding="utf-8") as file:
                file.write(header + body)
            return path
        except FileExistsError:
            # 另一个进程可能已经创建了同一编号的笔记。
            note_id += 1


def read_metadata(file):
    """读取 frontmatter，返回字段和结束行号，文件停在正文开头。"""
    fields = {"tags": [], "category": ""}
    if file.readline().strip() != "---":
        raise ValueError("缺少 frontmatter")
    for number, line in enumerate(file, start=2):
        if line.strip() == "---":
            break
        key, _, value = line.partition(":")
        value = value.strip()
        if key in ("title", "created", "category"):
            value = json.loads(value) if value.startswith('"') else value
            fields[key] = clean_label(value) if key == "category" else value
        elif key == "tags":
            tags = json.loads(value)
            if not isinstance(tags, list):
                raise ValueError("tags 必须是字符串数组")
            fields["tags"] = unique_tags(tags)
    else:
        raise ValueError("frontmatter 缺少结束标记")
    if not fields.get("title") or not fields.get("created"):
        raise ValueError("缺少标题或创建时间")
    return fields, number


def iter_notes(directory, *, tags=(), category=None, read_body=None, only_id=None):
    """按编号倒序筛选。需要正文时，将文件和 frontmatter 结束行号交给 read_body。"""
    required = {tag.casefold() for tag in tags}
    if category:
        category = category.casefold()
    ids = (only_id,) if only_id is not None else sorted(note_ids(directory), reverse=True)
    for note_id in ids:
        path = directory / f"{note_id}.md"
        if only_id is not None and not path.is_file():
            return
        try:
            with path.open(encoding="utf-8") as file:
                fields, header_end = read_metadata(file)
                if category and fields["category"].casefold() != category:
                    continue
                if required and not required.issubset(tag.casefold() for tag in fields["tags"]):
                    continue
                body = read_body(file, header_end) if read_body else None
        except (ValueError, OSError) as error:
            print(f"跳过 {path}（{error}）", file=sys.stderr)
            continue
        yield note_id, fields, body


def list_notes(directory, *, tags=(), category=None, recent_limit=None):
    def modified_ns(file, _):
        return os.fstat(file.fileno()).st_mtime_ns

    recent = recent_limit is not None
    rows = iter_notes(directory, tags=tags, category=category,
                      read_body=modified_ns if recent else None)
    if recent:
        # 先筛选，再按修改时间取前几篇。时间相同时编号大的排在前面。
        notes = nlargest(recent_limit, rows, key=lambda row: (row[2], row[0]))
    else:
        notes = list(rows)
    if not notes:
        print("暂无笔记")
        return
    show_labels = any(fields["tags"] or fields["category"] for _, fields, _ in notes)
    time_label = "最近编辑时间" if recent else "创建时间"
    print(f"ID\t{time_label}\t标题" + ("\t分类\t标签" if show_labels else ""))
    for note_id, fields, modified in notes:
        timestamp = fields["created"]
        if recent:
            local = datetime.fromtimestamp(modified // 1_000_000_000).astimezone()
            timestamp = local.isoformat(timespec="seconds")
        row = [str(note_id), timestamp, fields["title"]]
        if show_labels:
            row.extend([fields["category"], ", ".join(fields["tags"])])
        print("\t".join(row))


def label_stats(directory, *, category=None, by_category=False):
    counts = Counter()
    names = {}
    for _, fields, _ in iter_notes(directory, category=category):
        labels = [fields["category"]] if by_category else fields["tags"]
        for name in labels:
            if name:
                key = name.casefold()
                names.setdefault(key, name)
                counts[key] += 1

    heading = "分类" if by_category else "标签"
    if not counts:
        print(f"暂无{heading}")
        return
    print(f"{heading}\t笔记数")
    for key in sorted(counts, key=lambda k: (-counts[k], k)):
        print(f"{names[key]}\t{counts[key]}")


def search_notes(directory, keyword, color, *, tags=(), category=None):
    pattern = re.compile(re.escape(keyword), re.IGNORECASE)

    def matching_lines(file, header_end):
        return [
            (number, line.rstrip("\n"))
            for number, line in enumerate(file, start=header_end + 1)
            if pattern.search(line)
        ]

    def highlight(text):
        if not color:
            return text
        return pattern.sub(lambda match: f"\033[1;33m{match.group()}\033[0m", text)

    found = False
    notes = iter_notes(directory, tags=tags, category=category, read_body=matching_lines)
    for note_id, fields, matches in notes:
        if not matches and not pattern.search(fields["title"]):
            continue
        found = True
        print(f"[{note_id}] {highlight(fields['title'])}")
        for number, line in matches:
            print(f"  {number}: {highlight(line)}")
    if not found:
        print("未找到匹配的笔记")


LINK = re.compile(r"\[([^\[\]]+)\]\(((?:[^\s()]|\([^\s()]*\))+)\)")
HEADING = re.compile(r" {0,3}(#{1,6})[ \t]+(.+)")
LIST_ITEM = re.compile(r" {0,3}([-+*]|\d{1,9}[.)])[ \t]+(.*)")
FENCE = re.compile(r" {0,3}(`{3,}|~{3,})")


def inline_html(text):
    def link(match):
        label, url = match.groups()
        try:
            scheme = urlsplit(url).scheme
        except ValueError:
            return match.group(0)
        if scheme not in ("", "http", "https", "mailto"):
            return label
        return f'<a href="{url}">{label}</a>'

    # 先转义原文，只有转换器生成的标签会被浏览器解析。
    return LINK.sub(link, escape(text))


def markdown_parts(lines):
    """逐行解析 Markdown 字符串或文件，围栏内的代码整体保留。"""
    if isinstance(lines, str):
        lines = lines.splitlines(keepends=True)
    lines = iter(lines)
    for raw in lines:
        line = raw.rstrip("\r\n")
        fence = FENCE.match(line)
        heading = HEADING.fullmatch(line)
        item = LIST_ITEM.fullmatch(line)
        if fence:
            marker = fence[1]
            code = []
            for source in lines:
                closing = FENCE.fullmatch(source.rstrip())
                if closing and closing[1].startswith(marker):
                    break
                code.append(source)
            yield "pre", "".join(code)
        elif heading:
            title = re.sub(r"[ \t]+#+$", "", heading[2].rstrip())
            yield f"h{len(heading[1])}", title
        elif item:
            yield ("ol" if item[1][0].isdigit() else "ul"), item[2]
        elif line.strip():
            yield "p", line
        else:
            yield None, ""


# 将汉字单独计数并替换为空格，避免中英文相连时合并成一个词。
HAN = re.compile(r"[\u3007\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff"
                 r"\U00020000-\U0002fa1f\U00030000-\U000323af]")
WORD = re.compile(r"[^\W_]+(?:['’][^\W_]+)*")


def count_words(lines):
    """统计 Markdown 正文，保留代码和链接文字。"""
    count = 0
    for kind, text in markdown_parts(lines):
        if kind != "pre":
            text = LINK.sub(r"\1", text)
        text, han_count = HAN.subn(" ", text)
        count += han_count + len(WORD.findall(text))
    return count


def word_stats(directory, note_id=None, *, tags=(), category=None):
    notes = iter_notes(directory, only_id=note_id, tags=tags, category=category,
                       read_body=lambda file, _: count_words(file))
    count = total = 0
    for number, fields, words in notes:
        if not count:
            print("ID\t字数\t标题")
        print(f"{number}\t{words}\t{fields['title']}")
        count += 1
        total += words
    if not count and note_id is not None:
        print(f"找不到符合条件的笔记 {note_id}", file=sys.stderr)
        return 1
    print(f"共 {count} 篇笔记，总字数 {total}")
    return 0


def markdown_to_html(text):
    """转换常用的 Markdown 块，代码围栏内的内容只做 HTML 转义。"""
    blocks = []
    pending = []
    block = None

    def flush():
        if pending:
            content = "\n".join(pending)
            blocks.append(f"<{block}>{content}</{block}>")
            pending.clear()

    for kind, content in markdown_parts(text):
        if kind != block:
            flush()
            block = kind
        if kind == "pre":
            blocks.append(f"<pre><code>{escape(content)}</code></pre>")
        elif kind in ("ol", "ul"):
            pending.append(f"<li>{inline_html(content)}</li>")
        elif kind == "p":
            pending.append(inline_html(content))
        elif kind:
            blocks.append(f"<{kind}>{inline_html(content)}</{kind}>")
    flush()
    return "\n".join(blocks)


HTML_HEAD = """<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>我的笔记</title>
<style>
* { box-sizing: border-box; }
body { margin: auto; padding: 2rem; max-width: 72rem; color: #233139; background: #fbfaf7;
       font: 1rem/1.8 system-ui, sans-serif; overflow-wrap: anywhere;
       display: grid; grid-template-columns: 15rem minmax(0, 1fr); gap: 4rem; }
a { color: #08675e; text-underline-offset: .2em; }
nav { align-self: start; position: sticky; top: 2rem; max-height: 90vh; overflow: auto; }
nav h1, header h2 { margin: 0; font-size: 1.6rem; }
nav ul { padding: 0; list-style: none; }
nav li { border-top: 1px solid #dedfd8; padding: .45rem 0; }
article { padding-bottom: 2rem; scroll-margin-top: 2rem; }
article + article { border-top: 2px solid #b7c9c3; padding-top: 2rem; }
header { border-left: .25rem solid #167668; padding-left: 1rem; margin-bottom: 1.5rem; }
header p, nav p { color: #50645f; font-size: .9rem; margin: .3rem 0; }
header p { display: flex; flex-wrap: wrap; gap: .2rem 1rem; }
pre { background: #203138; color: #f3f5f3; padding: 1rem; overflow: auto;
      border-radius: .45rem; line-height: 1.5; tab-size: 4; }
@media (max-width: 48rem), print {
  body { display: block; padding: 1rem; }
  nav { position: static; max-height: none; margin-bottom: 2rem; }
}
</style>
</head>
<body>"""


def export_notes(directory, output, *, tags=(), category=None):
    def render_body(file, _):
        return markdown_to_html(file)

    contents = []
    articles = []
    notes = iter_notes(directory, tags=tags, category=category, read_body=render_body)
    for note_id, fields, body in notes:
        title = escape(fields["title"])
        created = escape(fields["created"])
        meta = [f'<time datetime="{created}">{created.replace("T", " ", 1)}</time>']
        if fields["category"]:
            meta.append(f'<span>{escape(fields["category"])}</span>')
        meta.extend(f"<span>#{escape(tag)}</span>" for tag in fields["tags"])
        contents.append(f'<li><a href="#note-{note_id}">{title}</a></li>')
        articles.append(
            f'<article id="note-{note_id}">\n'
            f'<header><h2>{title}</h2><p>{" ".join(meta)}</p></header>\n'
            f'{body}\n<a href="#contents">返回目录</a>\n</article>'
        )

    count = len(articles)
    page = "\n".join([
        HTML_HEAD,
        f'<nav id="contents" aria-label="笔记目录"><h1>我的笔记</h1><p>共 {count} 篇</p>',
        "<ul>", *contents, "</ul></nav>",
        "<main>", *(articles or ["<p>暂无笔记</p>"]), "</main>",
        "</body></html>\n",
    ])
    # 在同一文件系统写完再替换，写入失败时保留上一次的导出。
    output.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=output.parent) as temp:
        draft = Path(temp) / "notes.html"
        draft.write_text(page, encoding="utf-8")
        draft.replace(output)
    print(f"已导出 {count} 篇笔记到 {output}")


def parse_args():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.set_defaults(tags=None, category=None)
    parser.add_argument("--dir", type=Path, default=Path("notes"),
                        help="笔记目录（默认 ./notes）")
    commands = parser.add_subparsers(dest="command", required=True)
    new = commands.add_parser("new", help="新建笔记")
    new.add_argument("title", help="笔记标题")
    new.add_argument("-b", "--body", default="", help="Markdown 正文，传入 - 从标准输入读取")
    listing = commands.add_parser("list", help="按编号从大到小列出笔记")
    recent = commands.add_parser(
        "recent", help="列出最近编辑的笔记",
        description="按文件修改时间从新到旧列出笔记，时间相同则编号大的在前。",
    )
    recent.add_argument("-n", "--limit", type=int, default=10, help="最多显示的篇数（默认 10）")
    stats = commands.add_parser(
        "stats", help="统计每篇笔记的正文字数和总字数",
        description="正文中每个汉字计一字，连续字母和数字计一词。计入代码内容和链接文字，"
                    "忽略 frontmatter、列表编号、代码围栏和链接目标。",
    )
    stats.add_argument("id", nargs="?", type=int, help="只统计此编号的笔记")
    show = commands.add_parser("show", help="输出完整 Markdown，包括 frontmatter")
    show.add_argument("id", type=int, help="笔记编号")
    search = commands.add_parser(
        "search", help="搜索标题和正文，显示匹配行及文件行号",
        epilog="关键词以 - 开头时，在前面加 --，例如 notes.py search -- ---",
    )
    search.add_argument("keyword", help="关键词或短语（按字面匹配，忽略大小写）")
    search.add_argument(
        "--color", choices=("auto", "always", "never"), default="auto",
        help="高亮关键词（默认 auto 仅在终端高亮，always 始终高亮，never 关闭）",
    )
    export = commands.add_parser(
        "export", help="合并导出为单个 HTML 文件",
        description="将笔记合并为带目录的 HTML，支持标题、列表、围栏代码块和链接。",
        epilog="重复导出会替换同名的 .html 或 .htm 文件。",
    )
    destination = export.add_mutually_exclusive_group()
    destination.add_argument("path", type=Path, nargs="?", help="输出文件（默认 ./notes.html）")
    destination.add_argument("-o", "--output", type=Path, help="指定输出文件")
    for command in (new, listing, recent, stats, search, export):
        action = "设置标签" if command is new else "筛选同时包含这些标签的笔记"
        command.add_argument(
            "-t", "--tag", "--tags", dest="tags", action="append", metavar="TAG",
            help=f"{action}，支持逗号分隔或重复指定，忽略大小写",
        )
        command.add_argument(
            "-c", "--category",
            help="设置分类" if command is new else "按分类筛选，忽略大小写",
        )
    tags = commands.add_parser("tags", help="按笔记数从多到少统计标签或分类")
    group = tags.add_mutually_exclusive_group()
    group.add_argument("-c", "--category", help="只统计此分类中的标签")
    group.add_argument("--categories", action="store_true", help="统计各分类的笔记数")
    args = parser.parse_args()

    try:
        args.tags = unique_tags(tag for raw in (args.tags or []) for tag in re.split("[,，]", raw))
        if args.category is not None:
            args.category = clean_label(args.category)
    except ValueError as error:
        parser.error(str(error))

    if args.command == "new":
        args.title = args.title.strip()
        if not args.title or len(args.title.splitlines()) != 1 or "\t" in args.title:
            parser.error("标题不能为空或包含换行符、制表符")
    elif args.command == "search":
        if not args.keyword.strip() or "\n" in args.keyword or "\r" in args.keyword:
            parser.error("搜索关键词不能为空或包含换行符")
    elif args.command in ("show", "stats") and args.id is not None and args.id < 1:
        parser.error("笔记编号必须是正整数")
    elif args.command == "recent" and args.limit < 1:
        parser.error("显示篇数必须是正整数")
    elif args.command == "export":
        args.output = args.output or args.path or Path("notes.html")
        if args.output.exists() and args.output.suffix.lower() not in (".html", ".htm"):
            parser.error("只能覆盖 .html 或 .htm 文件")
    return args


def main():
    try:
        args = parse_args()
        if args.command == "new":
            body = sys.stdin.read() if args.body == "-" else args.body
            path = create_note(args.dir, args.title, body, tags=args.tags, category=args.category)
            print(f"已创建笔记 {path.stem}（{path}）")
        elif args.command == "list":
            list_notes(args.dir, tags=args.tags, category=args.category)
        elif args.command == "recent":
            list_notes(args.dir, tags=args.tags, category=args.category, recent_limit=args.limit)
        elif args.command == "stats":
            return word_stats(args.dir, args.id, tags=args.tags, category=args.category)
        elif args.command == "tags":
            label_stats(args.dir, category=args.category, by_category=args.categories)
        elif args.command == "export":
            export_notes(args.dir, args.output, tags=args.tags, category=args.category)
        elif args.command == "search":
            color = args.color == "always" or (
                args.color == "auto" and sys.stdout.isatty() and not os.getenv("NO_COLOR")
            )
            search_notes(args.dir, args.keyword, color, tags=args.tags, category=args.category)
        elif args.command == "show":
            path = args.dir / f"{args.id}.md"
            if not path.is_file():
                print(f"找不到笔记 {args.id}", file=sys.stderr)
                return 1
            sys.stdout.write(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError) as error:
        print(f"无法读写笔记（{error}）", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
