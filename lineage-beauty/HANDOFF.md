# Handoff

## 当前总目标与验收标准
完成一个纯 Python 标准库、离线可测的 LineageOS 美化资源生成器，能够从配置生成可审查的 overlay 文本和确定性 ZIP，并通过阶段测试与三轮审计。

## 已完成改动清单
- `DESIGN.md`：确定离线 overlay 主题包方向、架构、布局和验收标准。
- `lineage_beauty/model.py`：实现 `Color`、`ComponentConfig`、`ThemeConfig`、对比度计算和名称/包名校验，模型输入拷贝为稳定值。
- `lineage_beauty/palette.py`：实现明暗/自动模式色板、色相派生、WCAG 对比度修正。
- `lineage_beauty/resources.py`：生成 XML colors/styles/dimens、`module.prop` 和仅供审查的安装脚本模板，包含 XML 和单行字段校验。
- `lineage_beauty/mapping.py`：实现包名精确/通配规则、优先级、冲突检测和回退映射。
- `lineage_beauty/package.py`：实现固定时间戳、排序、固定压缩参数、SHA-256 manifest 和归档成员安全检查。
- `lineage_beauty/config.py`：实现 JSON/TOML 风格读写、v0 到 v1 迁移、严格类型校验和非标准 JSON 常量拒绝。
- `lineage_beauty/cli.py`、`lineage_beauty/__main__.py`：实现 `init/generate/pack/validate/preview` 和退出码 0/2。
- `lineage_beauty/report.py`：实现文本和 HTML 预览报告及 HTML 转义。
- `lineage_beauty/extensions.py`、`examples/example_plugin.py`：实现生成器注册点、输出冲突与路径校验和示例插件。
- `pyproject.toml`、`lineage_beauty/__init__.py`、`.gitignore`：声明 Python 3.11+ 项目、命令行入口和构建缓存忽略规则。
- `README.md`：记录安装、配置示例、生成物、扩展点和不刷机/不改系统分区安全边界。
- `tests/`：阶段测试、回归测试和 AUDIT 1/2 测试，共 34 项。

## 已运行验证与真实结果
- `python3 -m unittest discover -s tests -v`：34 项全部通过。
- `python3 -m compileall -q lineage_beauty tests`：通过。
- CLI 冒烟：`init`、`preview` 文本、`preview --html` 均通过。
- 确定性 ZIP 测试确认相同输入产生完全相同字节和固定时间戳。
- AUDIT 1 修复并验证了双分隔符路径、重复/目录/符号链接归档成员和扩展输出路径。
- AUDIT 2 修复并验证了配置布尔值强制类型、非标准 JSON 常量拒绝、模型输入拷贝。
- 依赖自查未发现第三方运行时依赖或外部源码。

## 未完成事项与下一步第一条指令
当前计划中的功能和审计均已完成，没有已知未完成事项。若要继续维护，第一条指令是：`python3 -m unittest discover -s tests -v`，然后再针对新增需求添加回归测试。

## 关键约束与已排雷结论
- 只使用 Python 标准库，构建过程离线运行。
- 工具只生成配置、资源文本和 ZIP，不刷机、不连接设备、不执行 ADB、不修改系统分区。
- ZIP 成员必须是安全的相对 POSIX 路径，manifest 由打包器自动生成，不能由输入覆盖。
- XML 内容经过转义，HTML 报告经过转义，模块字段拒绝换行。
- 已验证空配置数组、Unicode、极端颜色、路径穿越、通配映射冲突、未来配置版本和确定性构建。
- 首次测试环境没有 `python` 命令，项目验证统一使用 `python3`。
