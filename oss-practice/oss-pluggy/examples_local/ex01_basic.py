"""用一个问候插件演示钩子的声明、实现、注册和调用。"""

from pathlib import Path
import sys

# 优先使用本仓库 src/ 下的 pluggy。
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import pluggy


PROJECT = "greeting"
hookspec = pluggy.HookspecMarker(PROJECT)
hookimpl = pluggy.HookimplMarker(PROJECT)


class GreetingSpec:
    @hookspec
    def greet(self, name):
        """返回给指定对象的问候语。"""


class GreetingPlugin:
    @hookimpl
    def greet(self, name):
        return f"你好，{name}！"


def main():
    pm = pluggy.PluginManager(PROJECT)
    pm.add_hookspecs(GreetingSpec)
    pm.register(GreetingPlugin())
    print(pm.hook.greet(name="pluggy"))


if __name__ == "__main__":
    main()
