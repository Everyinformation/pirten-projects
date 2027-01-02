"""Small, dependency-free message catalog."""

MESSAGES = {
    "en": {
        "help": "Poll commands: create, vote, results, close, list, schedule, schedules, cancel-schedule, export, import.",
        "created": "Poll {id} created: {question}",
        "voted": "Your vote for poll {id} was recorded.",
        "closed": "Poll {id} is closed.",
        "not_found": "That poll or schedule was not found.",
        "denied": "You do not have permission to do that.",
        "error": "Command error: {message}",
        "results": "{question}\n{lines}",
        "listed": "{lines}",
        "scheduled": "Schedule {id} created for {time}.",
        "cancelled": "Schedule {id} cancelled.",
        "imported": "Imported {polls} polls and {schedules} schedules.",
        "exported": "Exported your poll data to {path}.",
    },
    "zh": {
        "help": "投票命令：create、vote、results、close、list、schedule、schedules、cancel-schedule、export、import。",
        "created": "投票 {id} 已创建：{question}",
        "voted": "已记录你对投票 {id} 的选择。",
        "closed": "投票 {id} 已关闭。",
        "not_found": "找不到该投票或计划。",
        "denied": "你没有执行此操作的权限。",
        "error": "命令错误：{message}",
        "results": "{question}\n{lines}",
        "listed": "{lines}",
        "scheduled": "计划 {id} 已创建，下次运行时间为 {time}。",
        "cancelled": "计划 {id} 已取消。",
        "imported": "已导入 {polls} 个投票和 {schedules} 个计划。",
        "exported": "已将你的投票数据导出到 {path}。",
    },
}


def message(key: str, language: str = "en", **values: object) -> str:
    catalog = MESSAGES.get(language, MESSAGES["en"])
    template = catalog.get(key, MESSAGES["en"].get(key, key))
    return template.format(**values)

