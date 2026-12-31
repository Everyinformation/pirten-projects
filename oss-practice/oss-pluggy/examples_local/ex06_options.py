"""用历史钩子让晚注册的日志插件补收构建通知。"""

from pathlib import Path
import sys

# 优先使用本仓库 src/ 下的 pluggy。
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import pluggy


PROJECT = "build_events"
hookspec = pluggy.HookspecMarker(PROJECT)
hookimpl = pluggy.HookimplMarker(PROJECT)


class BuildSpec:
    @hookspec(historic=True)
    def stage_finished(self, stage):
        """记录构建阶段完成的通知，供后来注册的插件重放。"""


class BuildLog:
    # specname 让方法名与钩子名可以不同。
    @hookimpl(specname="stage_finished")
    def format_entry(self, stage):
        return f"{stage}完成"


def main():
    pm = pluggy.PluginManager(PROJECT)
    pm.add_hookspecs(BuildSpec)
    finished = pm.hook.stage_finished
    entries = []

    # 历史钩子通过回调逐条交付结果。
    for stage in ("编译", "测试"):
        finished.call_historic(kwargs={"stage": stage}, result_callback=entries.append)
    print("插件注册前", entries)

    pm.register(BuildLog())
    print("插件注册后", entries)

    finished.call_historic(kwargs={"stage": "打包"}, result_callback=entries.append)
    print("收到新通知后", entries)


if __name__ == "__main__":
    main()
