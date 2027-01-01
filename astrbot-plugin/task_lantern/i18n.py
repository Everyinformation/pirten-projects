"""Small bilingual message catalog and output formatters."""

from __future__ import annotations

from typing import Any, Iterable

from .models import Task
from .scheduling import format_user_datetime


MESSAGES: dict[str, dict[str, str]] = {
    "en": {
        "help": "Use /task add, list, show, done, reopen, delete, stats, export, import, settings, or help.",
        "empty": "No matching tasks.",
        "task_not_found": "Task not found.",
        "created": "Created #{id}: {title}",
        "completed": "Completed #{id}: {title}",
        "reopened": "Reopened #{id}: {title}",
        "deleted": "Task deleted.",
        "settings": "Settings updated: {locale}, {timezone}",
        "stats": "Total {total} | Open {open} | Done {done}",
        "exported": "Exported {name}.",
        "imported": "Imported {count} task(s).",
        "error": "Error: {message}",
        "due_none": "none",
        "status_open": "open",
        "status_done": "done",
        "status_due": "due",
        "status_overdue": "overdue",
        "detail_status": "Status",
        "detail_due": "Due",
    },
    "zh": {
        "help": "可用命令：/task add、list、show、done、reopen、delete、stats、export、import、settings、help。",
        "empty": "没有符合条件的任务。",
        "task_not_found": "找不到任务。",
        "created": "已创建 #{id}：{title}",
        "completed": "已完成 #{id}：{title}",
        "reopened": "已重新打开 #{id}：{title}",
        "deleted": "任务已删除。",
        "settings": "设置已更新：{locale}，{timezone}",
        "stats": "全部 {total}｜未完成 {open}｜已完成 {done}",
        "exported": "已导出 {name}。",
        "imported": "已导入 {count} 个任务。",
        "error": "错误：{message}",
        "due_none": "无",
        "status_open": "未完成",
        "status_done": "已完成",
        "status_due": "到期",
        "status_overdue": "逾期",
        "detail_status": "状态",
        "detail_due": "截止",
    },
}


class Translator:
    def __init__(self, locale: str = "en"):
        self.locale = locale if locale in MESSAGES else "en"

    def text(self, key: str, **values: Any) -> str:
        template = MESSAGES[self.locale].get(key, MESSAGES["en"].get(key, key))
        try:
            return template.format(**values)
        except (KeyError, IndexError, ValueError):
            return template


def format_task(task: Task, translator: Translator, timezone_name: str = "UTC") -> str:
    status_key = "status_done" if task.is_done else "status_open"
    due = format_user_datetime(task.due_at, timezone_name) if task.due_at else translator.text("due_none")
    return (
        f"#{task.id} [{translator.text(status_key)}] {task.title}\n"
        f"{translator.text('detail_due')}: {due}"
    )


def format_task_list(tasks: Iterable[Task], translator: Translator, timezone_name: str = "UTC") -> str:
    rendered = [format_task(task, translator, timezone_name) for task in tasks]
    return "\n".join(rendered) if rendered else translator.text("empty")


def format_stats(stats: dict[str, int], translator: Translator) -> str:
    return translator.text("stats", total=stats.get("total", 0), open=stats.get("open", 0), done=stats.get("done", 0))


def format_error(error: Exception, translator: Translator) -> str:
    return translator.text("error", message=str(error))
