import json
import os
import subprocess
import sys
import tempfile
import unittest
from datetime import datetime
from io import StringIO
from pathlib import Path
from unittest.mock import patch

import notes


SCRIPT = Path(__file__).resolve().with_name("notes.py")


class NotesUnitTests(unittest.TestCase):
    def test_note_ids_only_include_numbered_files_in_current_directory(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            for name in ("1.md", "23.md", "0.md", "02.md", "-3.md", "notes.md", "4.txt"):
                (root / name).touch()
            (root / "5.md").mkdir()
            (root / "5.md" / "6.md").touch()
            self.assertEqual(sorted(notes.note_ids(root)), [1, 23])

    def test_create_note_retries_if_another_writer_claimed_the_id(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            existing = root / "1.md"
            existing.write_text("原始内容", encoding="utf-8")
            # 模拟扫描目录后、打开文件前，编号 1 被另一进程占用。
            with patch.object(notes, "note_ids", return_value=iter(())):
                created = notes.create_note(root, "新笔记", "正文")
            self.assertEqual(created, root / "2.md")
            self.assertEqual(existing.read_text(encoding="utf-8"), "原始内容")
            self.assertTrue(created.read_text(encoding="utf-8").endswith("\n\n正文\n"))

    def test_metadata_preserves_body_and_defaults_for_legacy_notes(self):
        body = "\n第一段\n---\ntitle: 正文中的文字\n"
        stream = StringIO('---\ntitle: 计划: 下周\ncreated: "2026-01-02"\nextra: 123\n---\n' + body)
        fields, end = notes.read_metadata(stream)
        self.assertEqual(fields, {
            "title": "计划: 下周", "created": "2026-01-02", "tags": [], "category": "",
        })
        self.assertEqual(end, 5)
        self.assertEqual(stream.read(), body)

    def test_metadata_rejects_missing_required_fields_and_broken_quotes(self):
        for header in ("title: 甲", "created: 2026-01-02", 'title: "未闭合\ncreated: 2026-01-02'):
            with self.subTest(header=header), self.assertRaises(ValueError):
                notes.read_metadata(StringIO(f"---\n{header}\n---\n正文\n"))

    def test_tags_preserve_first_spelling_after_unicode_case_folding(self):
        names = [" Straße ", "读书", "STRASSE", "读书 ", "Python", "python"]
        self.assertEqual(notes.unique_tags(names), ["Straße", "读书", "Python"])

    def test_filtered_notes_skip_unrelated_bodies(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            notes.create_note(root, "甲", "读这一篇", tags=["A", "B"], category="Work")
            notes.create_note(root, "乙", "缺少标签", tags=["A"], category="Work")
            notes.create_note(root, "丙", "其他分类", tags=["A", "B"], category="Home")
            visited = []

            def read_body(file, header_end):
                visited.append((Path(file.name).name, header_end))
                return file.read().strip()

            rows = notes.iter_notes(root, tags=["a", "b"], category="work", read_body=read_body)
            self.assertEqual([body for _, _, body in rows], ["读这一篇"])
            self.assertEqual(visited, [("1.md", 6)])

    def test_markdown_fence_requires_same_marker_and_minimum_length(self):
        text = "~~~~text\n~~~\n```\n# 原文\n~~~~~\n## 标题 ##\n"
        self.assertEqual(list(notes.markdown_parts(text)), [
            ("pre", "~~~\n```\n# 原文\n"), ("h2", "标题"),
        ])

    def test_inline_links_escape_text_and_attributes_once(self):
        self.assertEqual(
            notes.inline_html('示例 < [A & B](https://example.org/?q="X"&v=1)'),
            '示例 &lt; <a href="https://example.org/?q=&quot;X&quot;&amp;v=1">A &amp; B</a>',
        )
        self.assertEqual(notes.inline_html("[无效](https://[)"), "[无效](https://[)")

    def test_markdown_closes_lists_at_blank_lines_and_end_of_input(self):
        text = "- 甲\n- 乙\n\n- 丙\n1. 丁"
        expected = "<ul><li>甲</li>\n<li>乙</li></ul>\n<ul><li>丙</li></ul>\n<ol><li>丁</li></ol>"
        self.assertEqual(notes.markdown_to_html(text), expected)
        self.assertEqual(notes.markdown_to_html(StringIO(text)), expected)

    def test_word_counts_for_strings_and_streams(self):
        for text, expected in [
            ("", 0), ("… ⚡！", 0), ("A中B𠮷", 4), ("今天学Python3", 4),
            ("don't isn’t", 2), ("1. [文档](https://example.org/v1)", 2),
            ("~~~python\nprint(42)\n~~~", 2),
        ]:
            with self.subTest(text=text):
                self.assertEqual(notes.count_words(text), expected)
                self.assertEqual(notes.count_words(StringIO(text)), expected)


class NotesCLITests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.notes = self.root / "notes"

    def cli(self, *args, stdin="", status=0):
        result = subprocess.run(
            [sys.executable, str(SCRIPT), *args],
            cwd=self.root, input=stdin, capture_output=True, encoding="utf-8",
        )
        self.assertEqual(result.returncode, status, result.stderr)
        self.assertNotIn("Traceback", result.stderr)
        return result

    def test_empty_list(self):
        self.assertIn("暂无笔记", self.cli("list").stdout)
        self.assertFalse(self.notes.exists())

    def test_create_list_show(self):
        title = r'计划: "发布" #1 \ 示例'
        body = "## 目标\n\n- 写测试\n---\n**完成**"
        result = self.cli("new", title, "--body", body)
        self.assertIn("1.md", result.stdout)
        raw = (self.notes / "1.md").read_text(encoding="utf-8")
        start, title_line, date_line, end, blank, content = raw.split("\n", 5)
        self.assertEqual((start, end, blank), ("---", "---", ""))
        self.assertEqual(title_line, "title: " + json.dumps(title, ensure_ascii=False))
        self.assertTrue(date_line.startswith("created: "))
        date = json.loads(date_line.split(": ", 1)[1])
        self.assertIsNotNone(datetime.fromisoformat(date).tzinfo)
        self.assertEqual(content, body + "\n")
        self.assertIn(f"1\t{date}\t{title}\n", self.cli("list").stdout)
        self.assertEqual(self.cli("show", "1").stdout, raw)

    def test_duplicate_titles_and_number_order(self):
        self.cli("new", "周报", "-b", "第一周")
        first = self.cli("show", "1").stdout
        self.cli("new", "周报")
        self.assertEqual(self.cli("show", "1").stdout, first)
        self.assertTrue(self.cli("show", "2").stdout.endswith("---\n\n"))
        (self.notes / "2.md").rename(self.notes / "10.md")
        self.cli("new", "第三篇")
        rows = self.cli("list").stdout.splitlines()[1:]
        self.assertEqual([row.split("\t")[0] for row in rows], ["11", "10", "1"])

    def test_custom_directory_and_stdin(self):
        directory = ("--dir", "work/daily")
        body = "第一行\n\n第二行\n"
        self.cli(*directory, "new", "工作", "-b", "-", stdin=body)
        self.assertIn("工作", self.cli(*directory, "list").stdout)
        self.assertTrue(self.cli(*directory, "show", "1").stdout.endswith("\n\n" + body))
        self.assertFalse(self.notes.exists())

    def test_missing_and_invalid_id(self):
        self.assertIn("找不到笔记", self.cli("show", "1", status=1).stderr)
        for value in ("0", "-1", "../1"):
            with self.subTest(value=value):
                self.cli("show", value, status=2)

    def test_invalid_title(self):
        for title in ("   ", "两\n行", "有\t制表符"):
            with self.subTest(title=title):
                self.cli("new", title, status=2)
        self.assertFalse(self.notes.exists())

    def test_bad_metadata_does_not_hide_other_notes(self):
        self.cli("new", "正常")
        (self.notes / "2.md").write_text("---\ntitle: 缺少结尾\n", encoding="utf-8")
        (self.notes / "other.md").write_text("不相关", encoding="utf-8")
        for args in [("list",), ("search", "正常")]:
            with self.subTest(args=args):
                result = self.cli(*args)
                self.assertIn("正常", result.stdout)
                self.assertIn("2.md", result.stderr)
                self.assertNotIn("other.md", result.stderr)

    def test_search_groups_matching_lines_and_titles(self):
        self.cli("new", "读书笔记", "-b", "学习计划\n无关内容\n---\n继续学习")
        self.cli("new", "学习心得", "-b", "只匹配标题")
        self.cli("new", "其他")
        result = self.cli("search", "学习")
        self.assertEqual(result.stdout.splitlines(), [
            "[2] 学习心得",
            "[1] 读书笔记",
            "  6: 学习计划",
            "  9: 继续学习",
        ])

    def test_search_highlights_all_occurrences_preserving_case(self):
        self.cli("new", "Python 入门", "-b", "python 和 PYTHON")
        before = (self.notes / "1.md").read_bytes()
        result = self.cli("search", "pYtHon", "--color", "always")
        self.assertEqual(result.stdout, (
            "[1] \033[1;33mPython\033[0m 入门\n"
            "  6: \033[1;33mpython\033[0m 和 \033[1;33mPYTHON\033[0m\n"
        ))
        self.assertEqual((self.notes / "1.md").read_bytes(), before)

    def test_search_literal_phrase_in_custom_directory(self):
        directory = ("--dir", "work")
        self.cli("new", "C++ [基础]")
        self.cli(*directory, "new", "课程", "-b", "C++ [基础]\nC++ 进阶")
        result = self.cli(*directory, "search", "c++ [基础]", "--color", "never")
        self.assertEqual(result.stdout, "[1] 课程\n  6: C++ [基础]\n")

    def test_search_empty_directory_and_no_matches(self):
        self.assertIn("未找到匹配", self.cli("search", "不存在").stdout)
        self.assertFalse(self.notes.exists())
        self.cli("new", "日记", "-b", "今天晴")
        for keyword in ("created", "title", "---", "不存在"):
            with self.subTest(keyword=keyword):
                self.assertIn("未找到匹配", self.cli("search", "--", keyword).stdout)

    def test_search_rejects_blank_or_multiline_keyword(self):
        for keyword in ("", "  ", "两\n行"):
            with self.subTest(keyword=keyword):
                self.cli("search", keyword, status=2)

    def test_labels_round_trip_and_legacy_notes(self):
        self.cli("new", "旧笔记")
        original = (self.notes / "1.md").read_bytes()
        category = '读书: "技术"'
        self.cli("new", "新笔记", "-b", "内容", "--category", f" {category} ",
                 "--tags", " Python, 读书，python ", "--tag", "C#", "-t", "读书")
        raw = self.cli("show", "2").stdout
        self.assertIn('tags: ["Python", "读书", "C#"]\n', raw)
        self.assertIn("category: " + json.dumps(category, ensure_ascii=False) + "\n", raw)
        self.assertTrue(raw.endswith("---\n\n内容\n"))
        rows = self.cli("list").stdout.splitlines()
        self.assertEqual(rows[0].split("\t")[2:], ["标题", "分类", "标签"])
        self.assertEqual(rows[1].split("\t")[2:], ["新笔记", category, "Python, 读书, C#"])
        self.assertEqual(rows[2].split("\t")[2:], ["旧笔记", "", ""])
        self.assertEqual((self.notes / "1.md").read_bytes(), original)

    def test_tag_stats_count_notes_and_sort_ties_by_name(self):
        self.cli("new", "甲", "-t", "b,a,python", "-c", "Work")
        self.cli("new", "乙", "-t", "Python,Python", "-c", "work")
        self.cli("new", "丙", "-t", "b,Python", "-c", "个人")
        self.cli("new", "丁", "-t", "a")
        self.assertEqual(self.cli("tags").stdout.splitlines(), [
            "标签\t笔记数", "Python\t3", "a\t2", "b\t2",
        ])
        self.assertEqual(self.cli("tags", "--category", "WORK").stdout.splitlines(), [
            "标签\t笔记数", "Python\t2", "a\t1", "b\t1",
        ])

    def test_category_stats_include_notes_without_tags(self):
        self.cli("new", "甲", "--category", "生活")
        self.cli("new", "乙", "-c", "工作", "-t", "周报,开发")
        self.cli("new", "丙", "-c", "工作")
        self.cli("new", "丁")
        self.assertEqual(self.cli("tags", "--categories").stdout.splitlines(), [
            "分类\t笔记数", "工作\t2", "生活\t1",
        ])
        self.assertIn("暂无标签", self.cli("tags", "-c", "生活").stdout)

    def test_list_and_search_filter_by_all_tags_and_category(self):
        self.cli("new", "甲", "-b", "正文", "-t", "Python,开发", "-c", "Work")
        self.cli("new", "乙", "-b", "正文", "-t", "Python", "-c", "Work")
        self.cli("new", "丙", "-b", "正文", "-t", "Python,开发", "-c", "个人")
        self.cli("new", "丁", "-b", "正文", "-t", "Python3,开发", "-c", "Work")
        filters = ("--tag", "python", "--tag", "开发", "--category", "work")
        rows = self.cli("list", *filters).stdout.splitlines()
        self.assertEqual([row.split("\t")[0] for row in rows[1:]], ["1"])
        self.assertEqual(self.cli("search", "正文", *filters).stdout, "[1] 甲\n  8: 正文\n")
        self.assertIn("未找到匹配", self.cli("search", "开发").stdout)
        self.assertIn("暂无笔记", self.cli("list", "--tag", "不存在").stdout)

    def test_empty_stats_and_custom_directory(self):
        self.assertIn("暂无标签", self.cli("tags").stdout)
        self.assertIn("暂无分类", self.cli("tags", "--categories").stdout)
        self.assertFalse(self.notes.exists())
        self.cli("--dir", "work", "new", "计划", "-t", "待办")
        self.assertIn("待办\t1", self.cli("--dir", "work", "tags").stdout)
        self.assertIn("暂无标签", self.cli("tags").stdout)

    def test_invalid_labels_do_not_create_files(self):
        for option, value in [("-t", "a, ,b"), ("-t", "a\nb"), ("-c", " "), ("-c", "a\tb")]:
            with self.subTest(option=option, value=value):
                self.cli("new", "错误", option, value, status=2)
        self.assertFalse(self.notes.exists())

    def test_tag_stats_defend_against_bad_or_duplicate_metadata(self):
        self.notes.mkdir()
        template = '---\ntitle: 笔记\ncreated: "2026-01-01"\ntags: {}\n---\n'
        for number, tags in enumerate(['["A", "a"]', '"a"', '[1]', '['], start=1):
            (self.notes / f"{number}.md").write_text(template.format(tags), encoding="utf-8")
        result = self.cli("tags")
        self.assertEqual(result.stdout, "标签\t笔记数\nA\t1\n")
        for number in (2, 3, 4):
            self.assertIn(f"{number}.md", result.stderr)

    def test_export_all_notes_with_navigation_and_metadata(self):
        self.cli("new", "旧笔记", "-b", "第一篇正文")
        self.cli("new", "读书 & 思考", "-t", "C++,笔记", "-c", "学习", "-b", "第二篇正文")
        result = self.cli("export")
        self.assertIn("2 篇", result.stdout)
        self.assertEqual({p.name for p in self.root.iterdir()}, {"notes", "notes.html"})
        page = (self.root / "notes.html").read_text(encoding="utf-8")
        self.assertTrue(page.startswith("<!DOCTYPE html>"))
        self.assertIn('<meta charset="utf-8">', page)
        self.assertIn("<style>", page)
        self.assertEqual(page.count("<article "), 2)
        self.assertLess(page.index("第二篇正文"), page.index("第一篇正文"))
        for number in (1, 2):
            self.assertIn(f'href="#note-{number}"', page)
            self.assertIn(f'<article id="note-{number}">', page)
        self.assertIn("读书 &amp; 思考", page)
        self.assertIn("#C++", page)
        self.assertIn("学习", page)
        self.assertNotIn("created:", page)
        self.assertNotIn("---", page)
        self.assertTrue(page.rstrip().endswith("</html>"))

    def test_export_headings_lists_and_links(self):
        body = (
            "# 第一级\n一段文字\n另起一行\n"
            "## [文档](https://example.org/guide)\n"
            "- 甲\n+ 乙\n* [丙](./local.html)\n"
            "1. 准备\n2. 完成\n###### 小结\n\n"
            "[查找 A & B](https://example.org/a_(b)?a=1&b=2) 和 [邮件](mailto:a@example.org)"
        )
        self.cli("new", "语法", "-b", body)
        self.cli("export", "输出/合集.html")
        page = (self.root / "输出/合集.html").read_text(encoding="utf-8")
        self.assertIn("<h1>第一级</h1>", page)
        self.assertIn("<p>一段文字\n另起一行</p>", page)
        self.assertIn('<h2><a href="https://example.org/guide">文档</a></h2>', page)
        self.assertIn('<ul><li>甲</li>\n<li>乙</li>\n<li><a href="./local.html">丙</a></li></ul>', page)
        self.assertIn("<ol><li>准备</li>\n<li>完成</li></ol>", page)
        self.assertIn("<h6>小结</h6>", page)
        self.assertIn('<a href="https://example.org/a_(b)?a=1&amp;b=2">查找 A &amp; B</a>', page)
        self.assertIn('<a href="mailto:a@example.org">邮件</a>', page)

    def test_export_code_is_literal_and_fences_do_not_cross_notes(self):
        self.cli("new", "另一篇", "-b", "# 下一篇")
        body = (
            "前言\n```python\n  a < b && c > d\n\n# 标题\n- [链接](https://example.org)\n"
            "```\n## 后记\n~~~\n未闭合\n"
        )
        self.cli("new", "代码", "-b", body)
        self.cli("export")
        page = (self.root / "notes.html").read_text(encoding="utf-8")
        self.assertIn("<pre><code>  a &lt; b &amp;&amp; c &gt; d\n\n# 标题\n"
                      "- [链接](https://example.org)\n</code></pre>", page)
        self.assertIn("<h2>后记</h2>", page)
        self.assertIn("<pre><code>未闭合\n</code></pre>", page)
        self.assertIn("<h1>下一篇</h1>", page)

    def test_export_escapes_raw_html_and_limits_link_schemes(self):
        self.cli("new", "<b>标题</b>", "-c", "甲 & 乙", "-t", "<测试>",
                 "-b", '<em>正文</em> [不支持](javascript:void(0)) [文本](data:text/plain,hi)')
        self.cli("export")
        page = (self.root / "notes.html").read_text(encoding="utf-8")
        self.assertIn("&lt;b&gt;标题&lt;/b&gt;", page)
        self.assertIn("甲 &amp; 乙", page)
        self.assertIn("#&lt;测试&gt;", page)
        self.assertIn("&lt;em&gt;正文&lt;/em&gt;", page)
        self.assertIn("不支持", page)
        self.assertNotIn('href="javascript:', page)
        self.assertNotIn('href="data:', page)

    def test_export_filters_and_skips_malformed_notes(self):
        directory = ("--dir", "work")
        self.cli(*directory, "new", "选中", "-t", "Python,开发", "-c", "工作")
        self.cli(*directory, "new", "分类不符", "-t", "Python,开发", "-c", "个人")
        self.cli(*directory, "new", "缺少标签", "-t", "Python", "-c", "工作")
        (self.root / "work/4.md").write_text("缺少元数据", encoding="utf-8")
        result = self.cli(*directory, "export", "--output", "work.html",
                          "--tags", "python,开发", "--category", "工作")
        self.assertIn("4.md", result.stderr)
        page = (self.root / "work.html").read_text(encoding="utf-8")
        self.assertIn("选中", page)
        self.assertNotIn("分类不符", page)
        self.assertNotIn("缺少标签", page)
        self.assertNotIn("缺少元数据", page)

    def test_export_empty_then_replace_without_changing_source(self):
        self.cli("export", "-o", "book.html")
        output = self.root / "book.html"
        self.assertIn("暂无笔记", output.read_text(encoding="utf-8"))
        self.assertFalse(self.notes.exists())
        self.cli("new", "新增笔记")
        source = self.notes / "1.md"
        original = source.read_bytes()
        self.cli("export", "book.html")
        page = output.read_text(encoding="utf-8")
        self.assertIn("新增笔记", page)
        self.assertNotIn("暂无笔记", page)
        self.cli("export", str(source), status=2)
        self.assertEqual(source.read_bytes(), original)

    def test_export_to_unwritable_path_leaves_existing_files_intact(self):
        folder = self.root / "book.html"
        folder.mkdir()
        existing = folder / "keep.txt"
        existing.write_text("保留", encoding="utf-8")
        result = self.cli("export", "book.html", status=1)
        self.assertIn("无法读写", result.stderr)
        self.assertEqual(existing.read_text(encoding="utf-8"), "保留")
        self.assertEqual(list(self.root.iterdir()), [folder])

    def test_stats_mixed_languages_and_empty_body(self):
        self.cli("new", "标题不计入", "-t", "读书,Python", "-c", "工作",
                 "-b", "你好，世界！Python3入门 2026\nDon't stop. 🚀")
        self.cli("new", "空白")
        self.cli("new", "英文", "-b", "Hello, world!")
        self.assertEqual(self.cli("stats").stdout.splitlines(), [
            "ID\t字数\t标题", "3\t2\t英文", "2\t0\t空白", "1\t10\t标题不计入",
            "共 3 篇笔记，总字数 12",
        ])

    def test_single_note_stats_skip_markdown_syntax_and_count_code(self):
        body = (
            "# 标题\n1. [查阅指南](https://example.org/guide?x=1)\n"
            "- **read** now\n~~~python\nprint(123)\n~~~"
        )
        self.cli("new", "示例", "-b", body)
        self.cli("new", "其他", "-b", "另一篇")
        result = self.cli("stats", "1")
        self.assertEqual(result.stdout.splitlines(), [
            "ID\t字数\t标题", "1\t10\t示例", "共 1 篇笔记，总字数 10",
        ])
        self.assertIn("找不到", self.cli("stats", "3", status=1).stderr)
        self.cli("stats", "0", status=2)

    def test_external_edits_update_counts_and_recent_order(self):
        self.cli("new", "先创建", "-b", "初稿")
        self.cli("new", "后创建")
        first = self.notes / "1.md"
        second = self.notes / "2.md"
        os.utime(first, (1700000000, 1700000000))
        os.utime(second, (1700000100, 1700000100))
        self.assertIn("1\t2\t先创建", self.cli("stats").stdout)
        self.assertIn("后创建", self.cli("recent", "-n", "1").stdout)

        with first.open("a", encoding="utf-8") as file:
            file.write("第二版\n")
        edited = 1700000200
        os.utime(first, (edited, edited))
        timestamp = datetime.fromtimestamp(edited).astimezone().isoformat(timespec="seconds")
        self.assertEqual(self.cli("recent", "--limit", "1").stdout.splitlines(), [
            "ID\t最近编辑时间\t标题", f"1\t{timestamp}\t先创建",
        ])
        self.assertIn("1\t5\t先创建", self.cli("stats").stdout)
        self.assertIn("后创建", self.cli("list").stdout.splitlines()[1])
        self.assertEqual(first.stat().st_mtime, edited)

    def test_recent_default_limit_and_equal_timestamps(self):
        self.notes.mkdir()
        for number in range(1, 13):
            path = self.notes / f"{number}.md"
            path.write_text(f"---\ntitle: 第{number}篇\ncreated: 2025-01-01\n---\n", encoding="utf-8")
            os.utime(path, (1700000000, 1700000000))
        rows = self.cli("recent").stdout.splitlines()[1:]
        self.assertEqual([int(row.split("\t")[0]) for row in rows], list(range(12, 2, -1)))
        for limit in ("0", "-1", "abc"):
            with self.subTest(limit=limit):
                self.cli("recent", "--limit", limit, status=2)

    def test_stats_and_recent_apply_filters_before_totals_and_limit(self):
        directory = ("--dir", "drafts")
        self.cli(*directory, "new", "匹配", "-b", "笔记", "-t", "Python,开发", "-c", "Work")
        self.cli(*directory, "new", "缺少标签", "-b", "正文", "-t", "Python", "-c", "Work")
        self.cli(*directory, "new", "其他分类", "-b", "正文", "-t", "Python,开发", "-c", "个人")
        os.utime(self.root / "drafts/1.md", (1700000000, 1700000000))
        filters = ("--tags", "python,开发", "--category", "work")
        result = self.cli(*directory, "stats", *filters)
        self.assertEqual(result.stdout.splitlines()[1:], ["1\t2\t匹配", "共 1 篇笔记，总字数 2"])
        rows = self.cli(*directory, "recent", "-n", "1", *filters).stdout.splitlines()
        self.assertEqual(rows[1].split("\t")[2:], ["匹配", "Work", "Python, 开发"])

    def test_stats_and_recent_empty_and_malformed_notes(self):
        self.assertIn("共 0 篇笔记，总字数 0", self.cli("stats").stdout)
        self.assertIn("暂无笔记", self.cli("recent").stdout)
        self.assertFalse(self.notes.exists())
        self.cli("new", "正常", "-b", "文字")
        (self.notes / "2.md").write_text("缺少元数据", encoding="utf-8")
        for command in ("stats", "recent"):
            with self.subTest(command=command):
                result = self.cli(command)
                self.assertIn("2.md", result.stderr)
                self.assertIn("正常", result.stdout)


if __name__ == "__main__":
    unittest.main()
