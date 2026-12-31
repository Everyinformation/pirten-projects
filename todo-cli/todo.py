#!/usr/bin/env python3
"""用 JSON 保存待办事项的命令行工具。"""

import argparse
import json
from datetime import date, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory


PRIORITIES = ("high", "medium", "low")
REPEATS = ("daily", "weekly")
REPEAT_LABELS = {"daily": "每天", "weekly": "每周"}
RED = "\x1b[31m"
RESET = "\x1b[0m"


def valid_date(value):
    try:
        return date.fromisoformat(value).isoformat() == value
    except (TypeError, ValueError):
        return False


def valid_task(task):
    tags = task.get("tags", []) if isinstance(task, dict) else None
    repeat = task.get("repeat") if isinstance(task, dict) else None
    completed_at = task.get("completed_at") if isinstance(task, dict) else None
    return (
        isinstance(task, dict)
        and type(task.get("id")) is int
        and task["id"] > 0
        and isinstance(task.get("title"), str)
        and bool(task["title"].strip())
        and task.get("priority") in PRIORITIES
        and "due" in task
        and (task["due"] is None or valid_date(task["due"]))
        and isinstance(task.get("done"), bool)
        and repeat in (None, *REPEATS)
        and (completed_at is None or valid_date(completed_at))
        and isinstance(tags, list)
        and all(isinstance(tag, str) and bool(tag.strip()) for tag in tags)
        and len(tags) == len(set(tags))
    )


def load_tasks(path):
    try:
        tasks = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return []
    except (json.JSONDecodeError, UnicodeDecodeError) as exc:
        raise ValueError(f"{path} 不是有效的 UTF-8 JSON 文件") from exc

    if not isinstance(tasks, list) or not all(map(valid_task, tasks)):
        raise ValueError(f"{path} 中的任务格式错误")
    if len({task["id"] for task in tasks}) != len(tasks):
        raise ValueError(f"{path} 中有重复的任务编号")
    return tasks


def save_tasks(path, tasks):
    # 在同一文件系统上写完再替换，避免写入中断损坏原文件。
    with TemporaryDirectory(dir=path.parent) as directory:
        temporary = Path(directory) / "todos.json"
        temporary.write_text(
            json.dumps(tasks, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
        temporary.replace(path)


def task_sort_key(task):
    # 已校验的 YYYY-MM-DD 字符串可直接按时间顺序比较。
    due = task["due"]
    return PRIORITIES.index(task["priority"]), due is None, due, task["id"]


def clean_tags(tags):
    cleaned = []
    for tag in tags:
        tag = tag.strip()
        if not tag:
            raise ValueError("标签不能为空或只包含空格")
        if tag not in cleaned:
            cleaned.append(tag)
    return cleaned


def list_tasks(tasks, selected_tags=()):
    selected_tags = set(selected_tags)
    if selected_tags:
        tasks = [
            task for task in tasks
            if selected_tags.issubset(set(task.get("tags", [])))
        ]
    if not tasks:
        print("没有匹配的待办事项" if selected_tags else "暂无待办事项")
        return

    today = date.today().isoformat()
    for task in sorted(tasks, key=task_sort_key):
        mark = "x" if task["done"] else " "
        due = task["due"]
        line = (
            f"[{mark}] #{task['id']} {task['title']}  "
            f"优先级：{task['priority']}  截止：{due or '无'}"
        )
        if task.get("tags"):
            line += f"  标签：{'、'.join(task['tags'])}"
        if task.get("repeat"):
            line += f"  重复：{REPEAT_LABELS[task['repeat']]}"
        if not task["done"] and due is not None and due < today:
            line = f"{RED}{line}{RESET}"
        print(line)


def show_stats(tasks):
    today = date.today()
    completed = sum(task["done"] for task in tasks)
    total = len(tasks)
    completion_rate = completed / total * 100 if total else 0
    week_start = today - timedelta(days=today.weekday())
    completed_this_week = 0
    for task in tasks:
        completed_at = task.get("completed_at")
        if task["done"] and completed_at is not None:
            completed_date = date.fromisoformat(completed_at)
            if week_start <= completed_date <= today:
                completed_this_week += 1
    overdue = sum(
        not task["done"] and task["due"] is not None and task["due"] < today.isoformat()
        for task in tasks
    )
    print(f"总任务：{total}")
    print(f"已完成：{completed}")
    print(f"完成率：{completion_rate:.1f}%")
    print(f"本周完成数：{completed_this_week}")
    print(f"逾期数：{overdue}")


def run(args):
    tasks = load_tasks(args.file)
    if args.command == "list":
        list_tasks(tasks, args.tags)
    elif args.command == "stats":
        show_stats(tasks)
    elif args.command == "add":
        task_id = max((task["id"] for task in tasks), default=0) + 1
        task = {
            "id": task_id,
            "title": args.title,
            "priority": args.priority,
            "due": args.due,
            "done": False,
            "tags": args.tags,
            "repeat": args.repeat,
            "completed_at": None,
        }
        tasks.append(task)
        save_tasks(args.file, tasks)
        print(f"已添加 #{task_id} {args.title}")
    elif args.command == "done":
        task = next((task for task in tasks if task["id"] == args.id), None)
        if task is None:
            raise ValueError(f"找不到任务 #{args.id}")
        next_task = None
        if not task["done"]:
            completed_on = date.today()
            task["done"] = True
            task["completed_at"] = completed_on.isoformat()
            if task.get("repeat"):
                if task["due"] is None:
                    base_date = completed_on
                else:
                    base_date = date.fromisoformat(task["due"])
                    if base_date < completed_on:
                        base_date = completed_on
                interval = timedelta(days=1 if task["repeat"] == "daily" else 7)
                next_task = {
                    "id": max((item["id"] for item in tasks), default=0) + 1,
                    "title": task["title"],
                    "priority": task["priority"],
                    "due": (base_date + interval).isoformat(),
                    "done": False,
                    "tags": list(task.get("tags", [])),
                    "repeat": task["repeat"],
                    "completed_at": None,
                }
                tasks.append(next_task)
            save_tasks(args.file, tasks)
        print(f"已完成 #{args.id} {task['title']}")
        if next_task is not None:
            print(f"已生成下一次 #{next_task['id']} {next_task['title']}")
    elif args.command == "tag":
        task = next((task for task in tasks if task["id"] == args.id), None)
        if task is None:
            raise ValueError(f"找不到任务 #{args.id}")
        current = list(task.get("tags", []))
        if args.remove_tags:
            remove = set(args.remove_tags)
            current = [tag for tag in current if tag not in remove]
        current = clean_tags(current + args.tags)
        task["tags"] = current
        save_tasks(args.file, tasks)
        print(f"已更新 #{args.id} 的标签")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--file", type=Path, default=Path("todos.json"),
        help="数据文件（默认：当前目录的 todos.json）",
    )
    commands = parser.add_subparsers(dest="command", required=True)
    add = commands.add_parser("add", help="添加任务")
    add.add_argument("title", type=str.strip, help="任务标题")
    add.add_argument(
        "-p", "--priority", choices=PRIORITIES, default="medium",
        help="优先级（默认：medium）",
    )
    add.add_argument("-d", "--due", metavar="YYYY-MM-DD", help="截止日期")
    add.add_argument(
        "--repeat", choices=REPEATS, help="重复周期，可选 daily（每天）或 weekly（每周）",
    )
    add.add_argument(
        "-t", "--tag", dest="tags", action="append", default=[], metavar="TAG",
        help="标签，可重复指定",
    )
    commands.add_parser(
        "list", help="按优先级和截止日期列出全部任务",
        description="优先级从高到低，同级按截止日期从早到晚，无截止日期排最后。红色表示逾期未完成。",
    ).add_argument(
        "-t", "--tag", dest="tags", action="append", default=[], metavar="TAG",
        help="只显示包含此标签的任务，可重复指定（多个标签取交集）",
    )
    commands.add_parser(
        "stats", help="显示完成率、本周完成数和逾期数",
        description="统计全部任务的完成率、本周完成数和未完成逾期数。",
    )
    done = commands.add_parser("done", help="将任务标为已完成")
    done.add_argument("id", type=int, help="任务编号")
    tag = commands.add_parser("tag", help="添加或移除已有任务的标签")
    tag.add_argument("id", type=int, help="任务编号")
    tag.add_argument("tags", nargs="*", metavar="TAG", help="要添加的标签")
    tag.add_argument(
        "--remove", dest="remove_tags", nargs="+", default=[], metavar="TAG",
        help="要移除的标签",
    )

    args = parser.parse_args()
    if args.command == "add":
        if not args.title:
            add.error("任务标题不能为空")
        if args.due is not None and not valid_date(args.due):
            add.error("截止日期必须是有效的 YYYY-MM-DD 日期")
        try:
            args.tags = clean_tags(args.tags)
        except ValueError as exc:
            add.error(str(exc))
    elif args.command == "list":
        try:
            args.tags = clean_tags(args.tags)
        except ValueError as exc:
            parser.error(str(exc))
    elif args.command == "tag":
        if not args.tags and not args.remove_tags:
            tag.error("至少指定一个要添加或移除的标签")
        try:
            args.tags = clean_tags(args.tags)
            args.remove_tags = clean_tags(args.remove_tags)
        except ValueError as exc:
            tag.error(str(exc))
    try:
        run(args)
    except (OSError, ValueError) as exc:
        parser.exit(1, f"错误：{exc}\n")


if __name__ == "__main__":
    main()
