"""观察钩子没有实现、收到特殊值和缺少必填参数时的行为。"""

from pathlib import Path
import sys
import warnings

# 优先使用本仓库 src/ 下的 pluggy。
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import pluggy


PROJECT = "echo"
hookspec = pluggy.HookspecMarker(PROJECT)
hookimpl = pluggy.HookimplMarker(PROJECT)


class EchoSpec:
    @hookspec
    def echo(self, text):
        """原样返回传入的值。"""


class EchoPlugin:
    @hookimpl
    def echo(self, text):
        return text


def main():
    pm = pluggy.PluginManager(PROJECT)
    pm.add_hookspecs(EchoSpec)
    echo = pm.hook.echo
    print("未注册插件 ->", echo(text="pluggy"))

    pm.register(EchoPlugin())
    for text in ("", "你好，pluggy！\n第二行", None):
        print(f"text={text!r} -> {echo(text=text)}")

    # 省略 text 与显式传入 None 不同。记录警告，同时捕获调用异常。
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always", UserWarning)
        try:
            echo()
        except pluggy.HookCallError as exc:
            for warning in caught:
                print(f"{warning.category.__name__}: {warning.message}")
            print(f"HookCallError: {exc}")


if __name__ == "__main__":
    main()
