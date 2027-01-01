# Lineage Beauty

Lineage Beauty 是一个离线的 LineageOS 美化资源生成器。它使用 Python 标准库从主题配置生成色板、RRO 风格 `res/values` XML、Magisk 风格模块元数据、安装脚本模板、映射清单和确定性 ZIP。项目只生成文本配置和归档结构，不携带 Android 或 LineageOS 源码。

## 要求与安装

需要 Python 3.11 或更高版本。项目没有第三方运行时依赖，可以直接从源码运行：

```bash
python3 -m lineage_beauty init theme.json
python3 -m lineage_beauty validate theme.json
python3 -m lineage_beauty preview theme.json
python3 -m lineage_beauty generate theme.json build/theme
python3 -m lineage_beauty pack theme.json build/theme.zip
```

也可以使用标准的本地打包流程安装命令行入口：

```bash
python3 -m pip install .
lineage-beauty preview theme.json
```

所有命令都离线运行。`init` 不会覆盖已有文件。

## 配置示例

```json
{
  "schema_version": 1,
  "name": "midnight",
  "seed": "#6750A4",
  "mode": "dark",
  "version": 1,
  "metadata": {"author": "local"},
  "components": [],
  "mappings": [
    {"pattern": "com.example.camera", "icon": "camera", "style": "photo", "priority": 10},
    {"pattern": "com.example.*", "icon": "brand", "style": "rounded"}
  ],
  "fallback": {"icon": "generic_app", "style": "default"}
}
```

`seed` 使用 `#RRGGBB` 或 `#RRGGBBAA`。`mode` 可以是 `dark`、`light` 或 `auto`。CLI 也能读取扩展名为 `.toml` 的受限 TOML 配置。旧版 v0 配置中的 `colour` 字段会迁移为 `seed`。

## 生成物

- `res/values/colors.xml`、`styles.xml` 和 `dimens.xml` 是经过 XML 转义的 overlay 资源文本
- `module.prop` 是模块元数据文本
- `customize.sh` 是仅供用户审查和后续集成的安装脚本模板
- `META-INF/manifest.sha256` 列出每个成员的 SHA-256
- ZIP 使用排序成员、固定时间戳和固定压缩参数，可复现构建

报告命令默认输出文本。`python3 -m lineage_beauty preview theme.json --html` 会输出独立 HTML 预览。

## 扩展生成器

`lineage_beauty.extensions.GeneratorRegistry` 接受一个 `(ThemeBundle, Palette) -> Mapping[str, bytes]` 函数。`examples/example_plugin.py` 展示了最小注册方式。扩展输出会检查类型并拒绝路径或成员冲突，随后可以与核心生成物一起交给打包器。

## 安全边界

本工具不刷机，不连接设备，不执行 ADB，不修改系统分区，也不自动安装生成的 ZIP。它只在用户指定的目录写入配置、文本资源和归档文件。使用前应自行审查生成内容，并由熟悉设备恢复流程的人员决定是否将资源用于测试设备。

## 测试

```bash
python3 -m unittest discover -s tests -v
```

测试覆盖模型、色板、XML 资源、映射、确定性打包、配置迁移、CLI、报告、扩展点和安全回归。
