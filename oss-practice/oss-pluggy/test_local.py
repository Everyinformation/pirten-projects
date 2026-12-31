"""本地 pluggy 核心 API 测试。运行 python3 -B -m unittest -v test_local。"""

from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
import sys
import unittest
from unittest.mock import patch


SRC = Path(__file__).resolve().parent / "src"
# 示例导入时也会修改 sys.path，加载后恢复原来的搜索路径。
with patch.object(sys, "path", [str(SRC), str(SRC.parent), *sys.path]):
    import pluggy
    from examples_local import ex05_compose
    from examples_local import ex06_options
    from examples_local import ex07_unicode


if Path(pluggy.__file__).resolve() != SRC / "pluggy" / "__init__.py":
    raise ImportError("测试需要使用当前仓库 src/pluggy 下的源码")

PROJECT = "local_demo"
hookspec = pluggy.HookspecMarker(PROJECT)
hookimpl = pluggy.HookimplMarker(PROJECT)


class Specs:
    @hookspec
    def greet(self, name):
        """返回问候语。"""

    @hookspec(firstresult=True)
    def lookup(self, key):
        """返回第一个找到的设置值。"""

    @hookspec(historic=True)
    def notify(self, message):
        """将通知也发给稍后注册的插件。"""


class Greeter:
    def __init__(self, prefix):
        self.prefix = prefix

    @hookimpl
    def greet(self, name):
        return f"{self.prefix} {name}"


class Echo:
    """记录收到的参数并原样返回，便于区分参数传递和结果过滤。"""

    def __init__(self):
        self.received = []

    @hookimpl
    def greet(self, name):
        self.received.append(name)
        return name


class TestPluginManager(unittest.TestCase):
    def setUp(self):
        self.pm = pluggy.PluginManager(PROJECT)
        self.pm.add_hookspecs(Specs)

    def test_register_and_find_plugin(self):
        plugin = Greeter("Hello")
        self.assertEqual(self.pm.register(plugin, name="hello"), "hello")
        self.assertTrue(self.pm.is_registered(plugin))
        self.assertIs(self.pm.get_plugin("hello"), plugin)
        self.assertEqual(self.pm.get_name(plugin), "hello")
        self.assertEqual(self.pm.get_plugins(), {plugin})

    def test_register_none_leaves_name_available(self):
        self.assertIsNone(self.pm.register(None, name="empty"))
        self.assertEqual(self.pm.list_name_plugin(), [])
        self.assertEqual(self.pm.register(Greeter("Hi"), name="empty"), "empty")

    def test_plugin_without_hooks_can_be_registered(self):
        plugin = object()
        self.pm.register(plugin)
        self.assertTrue(self.pm.is_registered(plugin))
        self.assertEqual(self.pm.get_hookcallers(plugin), [])
        self.assertEqual(self.pm.hook.greet(name="x"), [])

    def test_hook_implementation_belongs_to_plugin(self):
        plugin = Greeter("Hello")
        self.pm.register(plugin)
        self.assertEqual(self.pm.get_hookcallers(plugin), [self.pm.hook.greet])
        (impl,) = self.pm.hook.greet.get_hookimpls()
        self.assertIs(impl.plugin, plugin)
        self.assertEqual(impl.argnames, ("name",))

    def test_unregister_removes_only_that_plugin(self):
        self.pm.register(Greeter("Hello"))
        other = Greeter("Hi")
        self.pm.register(other, name="hi")
        self.assertIs(self.pm.unregister(name="hi"), other)
        self.assertFalse(self.pm.has_plugin("hi"))
        self.assertEqual(self.pm.hook.greet(name="pluggy"), ["Hello pluggy"])

    def test_block_and_unblock_name(self):
        plugin = Greeter("Hi")
        self.pm.set_blocked("hi")
        self.assertTrue(self.pm.is_blocked("hi"))
        self.assertIsNone(self.pm.register(plugin, name="hi"))
        self.assertEqual(self.pm.hook.greet(name="pluggy"), [])
        self.assertTrue(self.pm.unblock("hi"))
        self.assertEqual(self.pm.register(plugin, name="hi"), "hi")

    def test_unknown_hook_detected_by_check_pending(self):
        class Unknown:
            @hookimpl
            def unknown(self):
                pass

        plugin = Unknown()
        self.pm.register(plugin)
        with self.assertRaises(pluggy.PluginValidationError) as error:
            self.pm.check_pending()
        self.assertIs(error.exception.plugin, plugin)

    def test_incompatible_signature_rejected_at_registration(self):
        class Invalid:
            @hookimpl
            def greet(self, name, extra):
                pass

        with self.assertRaises(pluggy.PluginValidationError):
            self.pm.register(Invalid())
        self.assertEqual(self.pm.get_plugins(), set())

    def test_duplicate_name_does_not_replace_plugin(self):
        original = Greeter("Hi")
        self.pm.register(original, name="greeting")
        with self.assertRaises(ValueError):
            self.pm.register(Greeter("Hello"), name="greeting")
        self.assertIs(self.pm.get_plugin("greeting"), original)
        self.assertEqual(self.pm.hook.greet(name="x"), ["Hi x"])

    def test_same_plugin_cannot_register_under_another_name(self):
        plugin = Greeter("Hi")
        self.pm.register(plugin, name="first")
        with self.assertRaises(ValueError):
            self.pm.register(plugin, name="second")
        self.assertEqual(self.pm.get_name(plugin), "first")
        self.assertIsNone(self.pm.get_plugin("second"))

    def test_unregister_requires_plugin_or_name(self):
        with self.assertRaises(TypeError):
            self.pm.unregister()

    def test_unregister_unknown_name_returns_none_but_unknown_object_raises(self):
        self.assertIsNone(self.pm.unregister(name="missing"))
        with self.assertRaises(ValueError):
            self.pm.unregister(plugin=Greeter("Hi"))

    def test_unregister_mismatched_name_keeps_both_plugins(self):
        hello = Greeter("Hello")
        hi = Greeter("Hi")
        self.pm.register(hello, name="hello")
        self.pm.register(hi, name="hi")
        with self.assertRaises(ValueError):
            self.pm.unregister(plugin=hello, name="hi")
        self.assertIs(self.pm.get_plugin("hello"), hello)
        self.assertIs(self.pm.get_plugin("hi"), hi)
        self.assertEqual(self.pm.hook.greet(name="x"), ["Hi x", "Hello x"])

    def test_hookspecs_from_another_project_are_rejected(self):
        other_spec = pluggy.HookspecMarker("other_project")

        class OtherSpecs:
            @other_spec
            def other_hook(self):
                pass

        with self.assertRaises(ValueError):
            self.pm.add_hookspecs(OtherSpecs)
        self.assertFalse(hasattr(self.pm.hook, "other_hook"))

    def test_historic_and_firstresult_are_incompatible(self):
        def invalid_spec():
            pass

        with self.assertRaises(ValueError):
            hookspec(invalid_spec, historic=True, firstresult=True)

    def test_wrapper_must_be_a_generator(self):
        class InvalidWrapper:
            @hookimpl(wrapper=True)
            def greet(self, name):
                return name

        plugin = InvalidWrapper()
        with self.assertRaisesRegex(pluggy.PluginValidationError, "generator") as err:
            self.pm.register(plugin)
        self.assertIs(err.exception.plugin, plugin)
        self.assertFalse(self.pm.is_registered(plugin))

    def test_wrapper_modes_are_mutually_exclusive(self):
        class ConflictingWrapper:
            @hookimpl(wrapper=True, hookwrapper=True)
            def greet(self, name):
                yield

        with self.assertRaisesRegex(pluggy.PluginValidationError, "mutually exclusive"):
            self.pm.register(ConflictingWrapper())
        self.assertEqual(self.pm.hook.greet.get_hookimpls(), [])


class TestHookCalls(unittest.TestCase):
    def setUp(self):
        self.pm = pluggy.PluginManager(PROJECT)
        self.pm.add_hookspecs(Specs)

    def test_basic_call_before_and_after_registration(self):
        greet = self.pm.hook.greet
        self.assertEqual(greet(name="pluggy"), [])
        self.pm.register(Greeter("Hello"))
        self.assertEqual(greet(name="pluggy"), ["Hello pluggy"])

    def test_firstresult_without_implementations_returns_none(self):
        self.assertIsNone(self.pm.hook.lookup(key="missing"))

    def test_empty_and_false_results_are_collected(self):
        self.pm.register(Echo())
        for value in ("", [], {}, (), False, 0):
            with self.subTest(value=value):
                results = self.pm.hook.greet(name=value)
                self.assertEqual(results, [value])
                self.assertIs(type(results[0]), type(value))

    def test_explicit_none_reaches_plugin_but_is_not_collected(self):
        plugin = Echo()
        self.pm.register(plugin)
        self.assertEqual(self.pm.hook.greet(name=None), [])
        self.assertEqual(plugin.received, [None])

    def test_missing_required_argument_warns_and_prevents_call(self):
        plugin = Echo()
        self.pm.register(plugin)
        with self.assertWarnsRegex(UserWarning, "name"):
            with self.assertRaisesRegex(pluggy.HookCallError, "name"):
                self.pm.hook.greet()
        self.assertEqual(plugin.received, [])

    def test_positional_argument_rejected_before_calling_plugin(self):
        plugin = Echo()
        self.pm.register(plugin)
        with self.assertRaises(TypeError):
            self.pm.hook.greet("x")
        self.assertEqual(plugin.received, [])

    def test_plugin_exception_stops_current_call_only(self):
        class ValidateName:
            @hookimpl(tryfirst=True)
            def greet(self, name):
                if not name:
                    raise ValueError("name cannot be empty")

        plugin = Echo()
        self.pm.register(ValidateName())
        self.pm.register(plugin)
        with self.assertRaisesRegex(ValueError, "name cannot be empty"):
            self.pm.hook.greet(name="")
        self.assertEqual(plugin.received, [])
        self.assertEqual(self.pm.hook.greet(name="ok"), ["ok"])

    def test_extreme_values_pass_through_unchanged(self):
        self.pm.register(Echo())
        large = 1 << 4096
        for case, value in (
            ("large positive", large),
            ("large negative", -large),
            ("long Unicode text", "中文\n\0" * 16384),
        ):
            with self.subTest(case=case):
                self.assertEqual(self.pm.hook.greet(name=value), [value])

    def test_subset_excluding_every_plugin_is_empty(self):
        plugin = Greeter("Hi")
        self.pm.register(plugin)
        subset = self.pm.subset_hook_caller("greet", remove_plugins=[plugin])
        self.assertEqual(subset(name="x"), [])
        self.assertEqual(self.pm.hook.greet(name="x"), ["Hi x"])

    def test_reverse_registration_order_and_skip_none(self):
        class Observer:
            @hookimpl
            def greet(self, name):
                seen.append(name)

        seen = []
        self.pm.register(Greeter("Hello"))
        self.pm.register(Observer())
        self.pm.register(Greeter("Hi"))
        self.assertEqual(self.pm.hook.greet(name="x"), ["Hi x", "Hello x"])
        self.assertEqual(seen, ["x"])

    def test_firstresult_stops_at_zero_and_falls_back_on_none(self):
        class Overrides:
            @hookimpl(tryfirst=True)
            def lookup(self, key):
                return {"retries": 0}.get(key)

        class Defaults:
            @hookimpl
            def lookup(self, key):
                queries.append(key)
                return {"retries": 3, "timeout": 30}.get(key)

        queries = []
        self.pm.register(Overrides())
        self.pm.register(Defaults())
        self.assertEqual(self.pm.hook.lookup(key="retries"), 0)
        self.assertEqual(self.pm.hook.lookup(key="timeout"), 30)
        self.assertIsNone(self.pm.hook.lookup(key="unknown"))
        self.assertEqual(queries, ["timeout", "unknown"])

    def test_subset_does_not_change_original_hook(self):
        excluded = Greeter("Hi")
        self.pm.register(Greeter("Hello"))
        self.pm.register(excluded)
        subset = self.pm.subset_hook_caller("greet", remove_plugins=[excluded])
        self.assertEqual(subset(name="x"), ["Hello x"])
        self.assertEqual(self.pm.hook.greet(name="x"), ["Hi x", "Hello x"])

    def test_wrapper_transforms_results(self):
        class Uppercase:
            @hookimpl(wrapper=True)
            def greet(self):
                results = yield
                return [text.upper() for text in results]

        self.pm.register(Greeter("Hello"))
        self.pm.register(Uppercase())
        self.assertEqual(self.pm.hook.greet(name="pluggy"), ["HELLO PLUGGY"])

    def test_historic_call_replayed_for_late_plugin(self):
        class Listener:
            @hookimpl
            def notify(self, message):
                messages.append(message)

        messages = []
        notify = self.pm.hook.notify
        notify.call_historic(kwargs={"message": "before"})
        self.assertEqual(messages, [])
        self.pm.register(Listener())
        self.assertEqual(messages, ["before"])
        notify.call_historic(kwargs={"message": "after"})
        self.assertEqual(messages, ["before", "after"])


class TestEx05Compose(unittest.TestCase):
    def setUp(self):
        pm = pluggy.PluginManager(ex05_compose.PROJECT)
        pm.add_hookspecs(ex05_compose.InventorySpec)
        pm.register(ex05_compose.NegativeStock())
        pm.register(ex05_compose.LowStock())
        self.check_stock = pm.hook.check_stock

    def test_negative_quantity_takes_priority_over_restocking(self):
        self.assertEqual(self.check_stock(quantity=-1, minimum=5), "数量异常")

    def test_nonnegative_stock_below_minimum_needs_restocking(self):
        for quantity in (0, 4):
            with self.subTest(quantity=quantity):
                status = self.check_stock(quantity=quantity, minimum=5)
                self.assertEqual(status, "需要补货")

    def test_stock_at_or_above_minimum_has_no_issue(self):
        for quantity in (5, 6):
            with self.subTest(quantity=quantity):
                self.assertIsNone(self.check_stock(quantity=quantity, minimum=5))

    def test_csv_preserves_quoted_comma_and_counts_each_item_once(self):
        inventory = (
            "item,quantity,minimum\n"
            '"便签,蓝色",2,10\n'
            "铅笔,-1,5\n"
            "橡皮,0,1\n"
            "直尺,5,5\n"
        )
        with (
            patch.object(ex05_compose, "INVENTORY", inventory),
            redirect_stdout(StringIO()) as output,
        ):
            ex05_compose.main()
        self.assertEqual(
            output.getvalue().splitlines(),
            [
                "便签,蓝色 -> 需要补货",
                "铅笔 -> 数量异常",
                "橡皮 -> 需要补货",
                "直尺 -> 库存正常",
                "汇总 需要补货 2 项，数量异常 1 项，库存正常 1 项",
            ],
        )


class TestEx06Options(unittest.TestCase):
    def setUp(self):
        self.pm = pluggy.PluginManager(ex06_options.PROJECT)
        self.pm.add_hookspecs(ex06_options.BuildSpec)
        self.finished = self.pm.hook.stage_finished

    def test_specname_binds_format_entry_to_historic_hook(self):
        log = ex06_options.BuildLog()
        self.pm.register(log)
        self.pm.check_pending()
        self.assertTrue(self.finished.is_historic())
        (impl,) = self.finished.get_hookimpls()
        self.assertEqual(impl.function, log.format_entry)

    def test_late_registration_replays_stages_in_order(self):
        entries = []
        for stage in ("编译", "测试"):
            result = self.finished.call_historic(
                kwargs={"stage": stage}, result_callback=entries.append
            )
            self.assertIsNone(result)
        self.assertEqual(entries, [])
        self.pm.register(ex06_options.BuildLog())
        self.assertEqual(entries, ["编译完成", "测试完成"])

    def test_new_stage_uses_its_own_callback_without_replaying_history(self):
        previous = []
        current = []
        self.finished.call_historic(
            kwargs={"stage": "编译"}, result_callback=previous.append
        )
        self.pm.register(ex06_options.BuildLog())
        self.finished.call_historic(
            kwargs={"stage": "打包"}, result_callback=current.append
        )
        self.assertEqual(previous, ["编译完成"])
        self.assertEqual(current, ["打包完成"])

    def test_main_shows_log_before_and_after_registration_and_new_stage(self):
        with redirect_stdout(StringIO()) as output:
            ex06_options.main()
        self.assertEqual(
            output.getvalue().splitlines(),
            [
                "插件注册前 []",
                "插件注册后 ['编译完成', '测试完成']",
                "收到新通知后 ['编译完成', '测试完成', '打包完成']",
            ],
        )


class TestEx07Unicode(unittest.TestCase):
    def test_preview_preserves_original_and_returns_nfc(self):
        pm = pluggy.PluginManager(ex07_unicode.PROJECT)
        pm.add_hookspecs(ex07_unicode.TextSpec)
        pm.register(ex07_unicode.OriginalText())
        pm.register(ex07_unicode.NormalizedText())

        cases = (
            ("空字符串", "", ""),
            ("中文和生僻字", "你好，𠮷", "你好，𠮷"),
            ("已规范化", "Café", "Café"),
            ("组合重音", "Cafe\u0301", "Café"),
            ("拼音双重标记", "lu\u0308\u0300", "lǜ"),
            ("全角字符", "ＡＢＣ", "ＡＢＣ"),
            ("零宽连接符", "👩\u200d💻", "👩\u200d💻"),
            ("混合文本", "你好，𠮷🌏 Cafe\u0301", "你好，𠮷🌏 Café"),
        )
        for case, text, expected_nfc in cases:
            with self.subTest(case=case):
                self.assertEqual(
                    pm.hook.预览(文本=text), [("原文", text), ("NFC", expected_nfc)]
                )

    def test_preview_results_by_plugin_registration_order(self):
        original = ex07_unicode.OriginalText
        normalized = ex07_unicode.NormalizedText
        raw = ("原文", "e\u0301")
        nfc = ("NFC", "é")
        cases = (
            ((), []),
            ((original,), [raw]),
            ((normalized,), [nfc]),
            ((original, normalized), [raw, nfc]),
            ((normalized, original), [raw, nfc]),
        )
        for plugins, expected in cases:
            with self.subTest(plugins=plugins):
                pm = pluggy.PluginManager(ex07_unicode.PROJECT)
                pm.add_hookspecs(ex07_unicode.TextSpec)
                for plugin in plugins:
                    pm.register(plugin())
                self.assertEqual(pm.hook.预览(文本="e\u0301"), expected)


if __name__ == "__main__":
    unittest.main()
