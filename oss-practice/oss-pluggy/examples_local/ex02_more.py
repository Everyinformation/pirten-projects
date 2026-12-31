"""组合 tryfirst 和 firstresult，优先读取自定义设置。"""

from pathlib import Path
import sys

# 优先使用本仓库 src/ 下的 pluggy。
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import pluggy


PROJECT = "settings"
hookspec = pluggy.HookspecMarker(PROJECT)
hookimpl = pluggy.HookimplMarker(PROJECT)


class SettingsSpec:
    @hookspec(firstresult=True)
    def get_setting(self, key):
        """返回设置值，找不到时返回 None，让下一个插件继续查找。"""


class Overrides:
    @hookimpl(tryfirst=True)
    def get_setting(self, key):
        print(f"查询自定义设置 {key}")
        return {"retries": 0}.get(key)


class Defaults:
    @hookimpl
    def get_setting(self, key):
        print(f"查询默认设置 {key}")
        return {"retries": 3, "timeout": 30}.get(key)


def main():
    pm = pluggy.PluginManager(PROJECT)
    pm.add_hookspecs(SettingsSpec)
    # 故意先注册 Overrides，观察 tryfirst 如何改变默认的逆序调用。
    pm.register(Overrides())
    pm.register(Defaults())

    for key in ("retries", "timeout", "color"):
        value = pm.hook.get_setting(key=key)
        print(f"{key} = {value}")


if __name__ == "__main__":
    main()
