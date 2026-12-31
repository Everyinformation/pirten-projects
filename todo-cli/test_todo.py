import contextlib
import io
import json
import subprocess
import sys
import unittest
from datetime import date, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory

import todo


SCRIPT = Path(__file__).resolve().with_name("todo.py")


class TodoTests(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.store = self.root / "todos.json"

    def cli(self, *args, status=0):
        result = subprocess.run(
            [sys.executable, str(SCRIPT), *args],
            cwd=self.root, capture_output=True, encoding="utf-8",
        )
        self.assertEqual(result.returncode, status, result.stderr)
        self.assertNotIn("Traceback", result.stderr)
        return result.stderr if status else result.stdout

    def test_core_validation_helpers(self):
        self.assertTrue(todo.valid_date("2028-02-29"))
        self.assertFalse(todo.valid_date("2027-02-29"))
        self.assertEqual(todo.clean_tags([" 工作 ", "工作", "紧急"]), ["工作", "紧急"])
        with self.assertRaises(ValueError):
            todo.clean_tags(["  "])

        task = {
            "id": 1, "title": "任务", "priority": "high", "due": "2028-02-29",
            "done": False, "tags": ["工作"], "repeat": "daily",
            "completed_at": None,
        }
        self.assertTrue(todo.valid_task(task))
        self.assertFalse(todo.valid_task({**task, "repeat": "monthly"}))
        self.assertFalse(todo.valid_task({**task, "completed_at": "昨天"}))

    def test_stats_function_output(self):
        tasks = [{
            "id": 1, "title": "已完成", "priority": "medium", "due": None,
            "done": True, "tags": [], "completed_at": date.today().isoformat(),
        }]
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            todo.show_stats(tasks)
        self.assertIn("完成率：100.0%", output.getvalue())
        self.assertIn("本周完成数：1", output.getvalue())

    def test_empty_list(self):
        self.assertIn("暂无待办事项", self.cli("list"))
        self.assertFalse(self.store.exists())

    def test_add_list_done(self):
        self.assertIn("#1", self.cli("add", "买牛奶"))
        added = self.cli("add", "写周报", "--priority", "high", "--due", "2028-02-29")
        self.assertIn("#2", added)
        tasks = json.loads(self.store.read_text(encoding="utf-8"))
        self.assertEqual(tasks[0]["priority"], "medium")
        self.assertIsNone(tasks[0]["due"])
        self.assertFalse(tasks[0]["done"])
        self.assertIsNone(tasks[0]["completed_at"])
        self.assertEqual(tasks[1]["priority"], "high")
        self.assertEqual(tasks[1]["due"], "2028-02-29")
        self.assertIn("[ ] #2 写周报", self.cli("list"))

        self.cli("done", "2")
        self.cli("done", "2")
        listing = self.cli("list")
        self.assertIn("[ ] #1 买牛奶", listing)
        self.assertIn("[x] #2 写周报", listing)
        self.assertIn("high", listing)
        self.assertIn("2028-02-29", listing)

    def test_daily_completion_generates_next_task(self):
        due = date.today() + timedelta(days=1)
        self.cli(
            "add", "浇花", "--priority", "high", "--due", due.isoformat(),
            "--repeat", "daily", "--tag", "家务",
        )
        output = self.cli("done", "1")
        self.assertIn("已生成下一次 #2 浇花", output)
        tasks = json.loads(self.store.read_text(encoding="utf-8"))
        self.assertEqual(len(tasks), 2)
        self.assertTrue(tasks[0]["done"])
        self.assertEqual(tasks[0]["completed_at"], date.today().isoformat())
        self.assertEqual(tasks[0]["repeat"], "daily")
        self.assertEqual(tasks[1]["due"], (due + timedelta(days=1)).isoformat())
        self.assertFalse(tasks[1]["done"])
        self.assertIsNone(tasks[1]["completed_at"])
        self.assertEqual(tasks[1]["tags"], ["家务"])
        self.assertIn("重复：每天", self.cli("list"))

        # 同一个已完成任务再次执行，不会重复生成下一次。
        self.cli("done", "1")
        self.assertEqual(len(json.loads(self.store.read_text(encoding="utf-8"))), 2)

    def test_weekly_without_due_uses_completion_date(self):
        self.cli("add", "整理账单", "--repeat", "weekly")
        self.cli("done", "1")
        tasks = json.loads(self.store.read_text(encoding="utf-8"))
        self.assertEqual(tasks[1]["due"], (date.today() + timedelta(days=7)).isoformat())
        self.assertEqual(tasks[1]["repeat"], "weekly")
        self.assertIn("重复：每周", self.cli("list"))

    def test_overdue_recurrence_starts_after_completion(self):
        self.cli("add", "备份", "--due", "2000-01-01", "--repeat", "daily")
        self.cli("done", "1")
        tasks = json.loads(self.store.read_text(encoding="utf-8"))
        self.assertEqual(tasks[1]["due"], (date.today() + timedelta(days=1)).isoformat())

    def test_stats(self):
        today = date.today()
        week_start = today - timedelta(days=today.weekday())
        tasks = [
            {
                "id": 1, "title": "今天完成", "priority": "high", "due": None,
                "done": True, "tags": [], "repeat": None,
                "completed_at": today.isoformat(),
            },
            {
                "id": 2, "title": "上周完成", "priority": "medium", "due": None,
                "done": True, "tags": [], "repeat": None,
                "completed_at": (week_start - timedelta(days=1)).isoformat(),
            },
            {
                "id": 3, "title": "逾期未完成", "priority": "low",
                "due": (today - timedelta(days=1)).isoformat(), "done": False,
                "tags": [], "repeat": None, "completed_at": None,
            },
            {
                "id": 4, "title": "未逾期", "priority": "low",
                "due": today.isoformat(), "done": False,
                "tags": [], "repeat": None, "completed_at": None,
            },
        ]
        self.store.write_text(json.dumps(tasks), encoding="utf-8")
        output = self.cli("stats")
        self.assertIn("总任务：4", output)
        self.assertIn("已完成：2", output)
        self.assertIn("完成率：50.0%", output)
        self.assertIn("本周完成数：1", output)
        self.assertIn("逾期数：1", output)

    def test_empty_stats(self):
        output = self.cli("stats")
        self.assertEqual(output.splitlines(), [
            "总任务：0", "已完成：0", "完成率：0.0%", "本周完成数：0", "逾期数：0",
        ])

    def test_invalid_repeat_does_not_write(self):
        self.cli("add", "任务", "--repeat", "monthly", status=2)
        self.assertFalse(self.store.exists())
        self.store.write_text(json.dumps([{
            "id": 1, "title": "坏任务", "priority": "medium",
            "due": None, "done": False, "tags": [], "repeat": "monthly",
        }]), encoding="utf-8")
        before = self.store.read_bytes()
        self.cli("done", "1", status=1)
        self.assertEqual(self.store.read_bytes(), before)

    def test_list_sorts_by_priority_then_due_date(self):
        self.cli("add", "低优先级", "-p", "low", "-d", "2030-01-01")
        self.cli("add", "没有截止日期", "-p", "high")
        self.cli("add", "较晚", "-p", "high", "-d", "2031-01-01")
        self.cli("add", "普通任务", "-d", "2030-02-01")
        self.cli("add", "较早", "-p", "high", "-d", "2030-12-31")
        self.cli("add", "同日", "-p", "high", "-d", "2030-12-31")
        before = self.store.read_bytes()

        lines = self.cli("list").splitlines()
        self.assertEqual(len(lines), 6)
        for line, task_id in zip(lines, [5, 6, 3, 2, 4, 1]):
            self.assertIn(f"#{task_id} ", line)
        self.assertEqual(self.store.read_bytes(), before)

    def test_list_colors_only_unfinished_overdue_tasks(self):
        today = date.today()
        yesterday = (today - timedelta(days=1)).isoformat()
        tomorrow = (today + timedelta(days=1)).isoformat()
        self.cli("add", "已逾期", "-d", yesterday)
        self.cli("add", "已处理", "-d", yesterday)
        self.cli("done", "2")
        self.cli("add", "今天到期", "-d", today.isoformat())
        self.cli("add", "明天到期", "-d", tomorrow)
        self.cli("add", "没有截止日期")

        lines = self.cli("list").splitlines()
        self.assertEqual(len(lines), 5)
        self.assertTrue(lines[0].startswith("\x1b[31m[ ] #1 已逾期"))
        self.assertTrue(lines[0].endswith("\x1b[0m"))
        for line in lines[1:]:
            self.assertNotIn("\x1b", line)

    def test_add_tags_and_filter(self):
        self.cli("add", "写周报", "--tag", " 工作 ", "-t", "紧急", "-t", "工作")
        self.cli("add", "开会", "-t", "工作")
        self.cli("add", "订票", "-t", "紧急")
        self.cli("add", "买灯", "-t", "工作室")
        self.cli("add", "买菜")
        self.cli("done", "1")
        tasks = json.loads(self.store.read_text(encoding="utf-8"))
        self.assertEqual(tasks[0]["tags"], ["工作", "紧急"])
        self.assertEqual(tasks[4]["tags"], [])

        lines = self.cli("list", "--tag", "工作").splitlines()
        self.assertEqual(len(lines), 2)
        self.assertIn("[x] #1 写周报", lines[0])
        self.assertIn("标签：工作、紧急", lines[0])
        self.assertIn("#2 开会", lines[1])
        both = self.cli("list", "-t", "紧急", "-t", "工作")
        self.assertEqual(both.splitlines(), [lines[0]])
        self.assertIn("没有匹配", self.cli("list", "-t", "旅行"))

    def test_tag_existing_task_and_remove(self):
        self.cli("add", "写周报", "-t", "工作")
        self.cli("tag", "1", "工作", "紧急", "文档")
        self.assertIn("标签：工作、紧急、文档", self.cli("list"))
        self.cli("tag", "1", "--remove", "工作", "文档")
        self.assertIn("没有匹配", self.cli("list", "-t", "工作"))
        self.assertIn("写周报", self.cli("list", "-t", "紧急"))
        self.cli("tag", "1", "--remove", "紧急")
        self.assertNotIn("标签：", self.cli("list"))

    def test_tag_legacy_task(self):
        legacy = {"id": 7, "title": "旧任务", "priority": "medium", "due": None, "done": False}
        self.store.write_text(json.dumps([legacy]), encoding="utf-8")
        before = self.store.read_bytes()
        self.assertIn("#7 旧任务", self.cli("list"))
        self.assertNotIn("旧任务", self.cli("list", "-t", "工作"))
        self.assertEqual(self.store.read_bytes(), before)
        self.cli("tag", "7", "工作")
        self.assertIn("#7 旧任务", self.cli("list", "-t", "工作"))

    def test_filtered_list_preserves_sort_and_color(self):
        self.cli("add", "稍后", "-p", "low", "-t", "工作")
        self.cli("add", "忽略", "-p", "high", "-t", "生活")
        self.cli("add", "已逾期", "-p", "high", "-d", "2000-01-01", "-t", "工作")
        lines = self.cli("list", "-t", "工作").splitlines()
        self.assertEqual(len(lines), 2)
        self.assertTrue(lines[0].startswith("\x1b[31m[ ] #3 已逾期"))
        self.assertTrue(lines[0].endswith("标签：工作\x1b[0m"))
        self.assertIn("#1 稍后", lines[1])

    def test_invalid_tags_do_not_write(self):
        self.cli("add", "保留")
        before = self.store.read_bytes()
        self.cli("add", "任务", "-t", "  ", status=2)
        self.cli("list", "--tag", "", status=2)
        self.cli("tag", "1", "工作", "  ", status=2)
        self.cli("tag", "99", "工作", status=1)
        self.assertEqual(self.store.read_bytes(), before)
        tasks = json.loads(before)
        for invalid in ("工作", [None], ["   "]):
            with self.subTest(tags=invalid):
                tasks[0]["tags"] = invalid
                data = json.dumps(tasks)
                self.store.write_text(data, encoding="utf-8")
                self.cli("done", "1", status=1)
                self.assertEqual(self.store.read_text(encoding="utf-8"), data)

    def test_invalid_add(self):
        for args in [
            ("  ",),
            ("任务", "-p", "urgent"),
            ("任务", "-d", "2027-02-29"),
            ("任务", "-d", "20280229"),
        ]:
            with self.subTest(args=args):
                self.cli("add", *args, status=2)
                self.assertFalse(self.store.exists())

    def test_unknown_id(self):
        self.cli("add", "保留")
        before = self.store.read_bytes()
        self.assertIn("#99", self.cli("done", "99", status=1))
        self.assertEqual(self.store.read_bytes(), before)

    def test_invalid_storage_is_preserved(self):
        for data in ("[", "{}", "[1]", '[{"id": 1}]'):
            with self.subTest(data=data):
                self.store.write_text(data, encoding="utf-8")
                self.cli("add", "新任务", status=1)
                self.assertEqual(self.store.read_text(encoding="utf-8"), data)
        invalid_completed_at = [{
            "id": 1, "title": "任务", "priority": "medium", "due": None,
            "done": True, "tags": [], "completed_at": "yesterday",
        }]
        data = json.dumps(invalid_completed_at)
        self.store.write_text(data, encoding="utf-8")
        self.cli("stats", status=1)
        self.assertEqual(self.store.read_text(encoding="utf-8"), data)

    def test_custom_file(self):
        self.cli("--file", "work.json", "add", "整理材料", "-p", "low")
        self.assertIn("low", self.cli("--file", "work.json", "list"))
        self.assertFalse(self.store.exists())


if __name__ == "__main__":
    unittest.main()
