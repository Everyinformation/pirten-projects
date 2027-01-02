# AI 发展历程：从图灵测试到大模型时代 · 学术增强版 v2

这是一个纯代码生成的中文科普视频项目。画面、动画、图表、字幕和占位氛围音由 Python、numpy、Pillow 与 ffmpeg 生成。项目不抓取或嵌入第三方图片、论文截图、肖像照片、视频或密钥。所有佐证卡、图表和结构图都是原创绘制，并在画面与 `references.md` 标注来源。

## 规格与产物

- 40 个场景，唯一时间轴 `scenes.json`，总时长 915 秒，配音稿时长结构保持不变
- 母版 `final-silent-v2.mp4` 为 1920×1080、30 fps，逐帧代码绘制
- `final-4k60-hdr10.mp4` 为外部 ffmpeg 编码的 3840×2160、60 fps、HEVC Main10、BT.2020/PQ、HDR10 静态元数据
- `previews_v2/` 含 3 个代表场景预览，`contact_sheet_v2.jpg` 是抽帧总览
- `scenes.json` 每场景含 `citations[]`、`evidence`，图表场景含 `chart` 数据与来源说明
- `references.md` 是完整书目清单，`bilibili-desc.md` 是发布简介

HDR10+ 动态元数据需要额外的分析与注入工具链，本项目当前没有该工具，因此不会声称输出 HDR10+。编码脚本提供两种 60fps 方式。默认 `minterpolate` 使用运动补偿插帧，资源受限时传入 `copy` 使用帧复制，README 与输出元数据都会写明选择。

## 环境

Python 3.12+、`/usr/bin/ffmpeg`、`ffprobe`、numpy、Pillow。字体优先使用系统 Noto CJK 字体。CPU 可以运行全部脚本，GPU 只用于 Colab 检测提示，当前母版绘制与 libx265 编码仍以 CPU 兼容路径为准。

## 复现命令

```bash
python3 scenes.py
python3 generate_subtitles.py
python3 validate_timeline.py
python3 render_v2.py --benchmark
python3 render_v2.py --preview-scenes s02,s21,s33
python3 -m unittest discover -s tests -v
python3 audit_content.py
python3 audit_code.py
```

预览和母版均支持断点续渲。有效场景片段保存在 `segments_v2/`，再次运行会通过 `ffprobe` 校验时长后复用。完整母版命令如下，预计需要较长 CPU 时间：

```bash
python3 render_v2.py --full --output final-silent-v2.mp4
```

外部 4K60 HDR10 编码：

```bash
./encode_4k60.sh final-silent-v2.mp4 final-4k60-hdr10.mp4 minterpolate
# 低资源模式，帧复制而非运动补偿插帧
./encode_4k60.sh final-silent-v2.mp4 final-4k60-hdr10-copy.mp4 copy
ffprobe -v error -show_streams final-4k60-hdr10.mp4
```

`encode_4k60.sh` 使用 Lanczos 放大、60fps 插帧、BT.2020/PQ 转换与 HEVC 10bit，并写入 mastering display 与 MaxCLL/MaxFALL 静态元数据。音频轨道会按 `-c:a copy` 复制，母版无音轨时输出也保持无音轨。

## Colab / 本地一键入口

- `colab_render.ipynb` 提供两个最小单元格，先预览再完整渲染
- `colab_render.py` 在 Colab 或本地执行相同流程，启动时报告 GPU 是否可见
- 断点后重新运行相同的 `--full` 命令即可复用 `segments_v2/`

```bash
python3 colab_render.py --repo . --preview-scenes s02,s21,s33
python3 colab_render.py --repo . --full --encode-method minterpolate
```

## 音频与字幕

`narration.txt` 和 `subtitles.srt` 保持 915 秒时间结构。`synthesize_voice.py --check` 在缺少 edge-tts、piper 或 espeak 时明确失败，不会生成伪造旁白。`bgm.wav` 是 numpy 合成的可替换占位氛围音。发布前请替换为拥有授权的旁白和配乐，再用 ffmpeg 混音。

## 审计

- AUDIT 1：逐场景引用与 `RESEARCH.md` 的史实锚点核对
- AUDIT 2：编译、确定性、性能、边界与断点续渲代码审计
- AUDIT 3：contact sheet 抽帧、字幕与安全区视觉审计，以及 4K60 HDR10 `ffprobe` 规格审计

## 性能记录

本机 `python3 render_v2.py --benchmark` 实测 1920×1080@30 约 **13.92 帧/秒**。按 915 秒母版的 27,450 帧估算，纯渲染约 **0.55 小时**，实际时间会随 CPU、磁盘和 ffmpeg 编码器变化。静态背景由 `static_background()` 缓存，Ken Burns 层每两帧更新一次，动态组件逐帧绘制。完整渲染仍建议在 Colab 或本地后台运行，并依赖 `segments_v2/` 断点续渲。
