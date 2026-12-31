"""读取 TOML 构建配置，预览串行任务清单并检查预计耗时。"""

import sys
from pathlib import Path

# 直接运行脚本时，优先导入项目根目录下的 toml 包。
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import toml


CONFIG = """
[build]
project = "demo-cli"
budget_minutes = 10

[[task]]
name = "代码检查"
minutes = 1

[[task]]
name = "单元测试"
minutes = 5

[[task]]
name = "生成文档"
minutes = 4
enabled = false

[[task]]
name = "打包"
minutes = 2
"""


def preview_build(config):
    build = config["build"]
    budget = build["budget_minutes"]
    tasks = [task for task in config["task"] if task.get("enabled", True)]

    print(f'{build["project"]} 构建计划（串行）')
    for index, task in enumerate(tasks, start=1):
        print(f'{index}. {task["name"]}（{task["minutes"]} 分钟）')

    total = sum(task["minutes"] for task in tasks)
    print(f"预计耗时 {total} 分钟，预算 {budget} 分钟")
    if total > budget:
        print(f"超出预算 {total - budget} 分钟")
    else:
        print(f"剩余预算 {budget - total} 分钟")


if __name__ == "__main__":
    preview_build(toml.loads(CONFIG))
