# Lineage Beauty

## 方向
Lineage Beauty 是一个离线、纯 Python 标准库工具，用于从主题配置生成可安装的 Magisk 风格资源包。生成物只包含 RRO 风格 overlay XML、模块元数据、安装脚本模板、图标映射和报告文本，不包含系统镜像、二进制文件或 Android/LineageOS 源码。

## 目标用户
- 想在桌面环境预览并审查配色的 LineageOS 美化爱好者
- 需要可复现主题包的 ROM 维护者和自动化构建人员
- 不希望联网或执行设备操作的设计师

## 功能清单
1. 主题、配色和组件配置的数据模型与校验
2. 从种子色生成明暗色板并计算 WCAG 对比度
3. 生成 `res/values/*.xml` overlay 资源、`module.prop` 和安装脚本模板
4. 应用包名到图标/样式的映射、冲突检测和默认回退
5. 确定性 ZIP 打包、固定时间戳和 SHA-256 manifest
6. JSON 与受限 TOML 风格配置导入导出及版本迁移
7. `init/generate/pack/validate/preview` CLI
8. HTML/文本预览报告
9. 自定义生成器注册扩展点与示例插件
10. 全量单元测试、输入安全审计和可复现性审计

## 架构
- `lineage_beauty/model.py`：不可变领域模型、颜色和对比度校验
- `lineage_beauty/palette.py`：色板算法与无障碍修正
- `lineage_beauty/resources.py`：XML、模块元数据和脚本生成
- `lineage_beauty/mapping.py`：包名映射和冲突处理
- `lineage_beauty/package.py`：确定性打包与 manifest
- `lineage_beauty/config.py`：JSON/TOML 风格配置和迁移
- `lineage_beauty/report.py`：预览报告
- `lineage_beauty/extensions.py`：生成器注册点
- `lineage_beauty/cli.py`：命令行入口

## 文件布局
```
lineage-beauty/
  DESIGN.md
  README.md
  pyproject.toml
  lineage_beauty/
  tests/
  examples/
```

## 验收标准
- 仅依赖 Python 3.11+ 标准库，离线运行
- 所有公共输入在边界处校验，错误包含可操作信息
- 同一配置和相同源码生成的 ZIP 字节完全一致
- XML 属性和值经过转义，归档成员无法逃出目标目录
- CLI 子命令拥有稳定退出码，`validate` 能拒绝无效配置
- 阶段测试与最终全量测试全部通过
- README 明确说明工具不会刷机，也不会修改系统分区
