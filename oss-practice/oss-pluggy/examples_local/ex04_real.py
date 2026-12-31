"""用 pluggy 为 Markdown 文档添加发布前检查。"""

from pathlib import Path
import sys

# 优先使用本仓库 src/ 下的 pluggy。
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import pluggy


PROJECT = "doc_check"
hookspec = pluggy.HookspecMarker(PROJECT)
hookimpl = pluggy.HookimplMarker(PROJECT)


class DocumentSpec:
    @hookspec
    def check_document(self, text):
        """检查一篇文档。有问题时返回提示字符串，通过时返回 None。"""


class TitleCheck:
    @hookimpl
    def check_document(self, text):
        first_line = text.partition("\n")[0]
        if not first_line.startswith("# ") or not first_line[2:].strip():
            return "首行缺少一级标题"
        return None


class TodoCheck:
    @hookimpl
    def check_document(self, text):
        lines = [
            str(number)
            for number, line in enumerate(text.splitlines(), start=1)
            if "TODO" in line
        ]
        if lines:
            return f"第 {'、'.join(lines)} 行仍有 TODO"
        return None


def main():
    pm = pluggy.PluginManager(PROJECT)
    pm.add_hookspecs(DocumentSpec)
    pm.register(TodoCheck())
    pm.register(TitleCheck())

    documents = {
        "guide.md": "# 快速入门\n\n点击新建按钮创建项目。",
        "install.md": "# 安装指南\n\nTODO 补充安装步骤。",
        "faq.md": "常见问题\nTODO 补充示例。\n\nTODO 添加故障排查步骤。",
    }
    blocked = 0
    for filename, text in documents.items():
        # 一次调用收集所有插件的提示。全部通过时列表为空。
        issues = pm.hook.check_document(text=text)
        if issues:
            blocked += 1
            print(f"[需修改] {filename}")
            for issue in issues:
                print(f"  - {issue}")
        else:
            print(f"[通过] {filename}")

    print(f"共检查 {len(documents)} 篇，{blocked} 篇需修改。")


if __name__ == "__main__":
    main()
