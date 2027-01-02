# AI 发展历程：从图灵测试到大模型时代

这是一个完全由代码生成的中文科普视频项目。画面、动画、图表、字幕和背景氛围音由 Python、numpy、Pillow 与 ffmpeg 生成。项目不依赖外部图片、视频、音乐、扩散模型或复制的第三方文本。

## 产出概览

- `final.mp4` 约 15 分 15 秒，1280×720，12 fps，带代码生成的低音量 `bgm.wav`
- `final-silent.mp4` 同规格无旁白视频，字幕已烧录到画面
- `preview.mp4` 前 30 秒预览
- `cover.png` 1280×720 代码封面
- `scenes.json` 40 个场景的唯一时间轴数据源
- `narration.txt` 4875 字原创配音稿
- `subtitles.srt` 与 `subtitle_index.json`，共 197 条字幕
- `bilibili-desc.md` 标题、简介、标签和章节时间戳

## 环境

- Python 3.12+
- `/usr/bin/ffmpeg` 与 `ffprobe`
- numpy、Pillow
- 中文字体 `/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc` 与 `NotoSerifCJK-Bold.ttc`

安装 Python 依赖后可以直接运行：

```bash
python3 scenes.py
python3 generate_subtitles.py
python3 validate_timeline.py
python3 render.py --preview 30
python3 check_preview.py
python3 resume_render.py
python3 make_bgm.py --duration 915
/usr/bin/ffmpeg -i final-silent.mp4 -i bgm.wav \
  -filter_complex "[1:a]volume=0.18[a]" -map 0:v:0 -map "[a]" \
  -c:v copy -c:a aac -b:a 128k -shortest final.mp4
python3 make_cover.py
python3 -m unittest discover -s tests -v
```

`resume_render.py` 会复用 `ai_history_segments_*` 中通过时长校验的片段，只补齐缺失或损坏片段，然后使用 ffmpeg concat 拼接全片。

## 替换真实配音

本机没有可用 TTS 引擎时，`synthesize_voice.py --check` 会明确报告缺失，不会伪造音频。安装并配置 edge-tts、piper 或 espeak 后可以尝试：

```bash
python3 synthesize_voice.py --check
python3 synthesize_voice.py --engine edge-tts --text narration.txt --output voice.wav
```

真实旁白生成后，将旁白与背景音混合，再替换视频音轨：

```bash
/usr/bin/ffmpeg -i final-silent.mp4 -i voice.wav -i bgm.wav \
  -filter_complex "[1:a]volume=1.0[voice];[2:a]volume=0.12[bg];[voice][bg]amix=inputs=2:duration=longest[a]" \
  -map 0:v:0 -map "[a]" -c:v copy -c:a aac -b:a 192k -shortest final.mp4
```

发布前请确认旁白、音乐与任何新增素材拥有相应授权。当前 `bgm.wav` 只是 numpy 合成的可替换占位氛围音。

## 投稿 Bilibili

1. 打开 `bilibili-desc.md`，复制标题、简介、标签和章节时间戳。
2. 使用 `cover.png` 作为封面，检查标题与安全区在移动端缩略图中仍清晰。
3. 播放 `final.mp4`，抽查开场、章节切换、字幕边界和结尾互动提问。
4. 上传前用 `ffprobe` 复核视频为 1280×720、12 fps、约 915 秒，并确认音轨已经替换为最终授权版本。

## 审计文件

- `AUDIT.md` 汇总内容史实与字数审计、代码审计和成片审计。
- `validate_timeline.py` 可单独检查场景连续性和字幕边界。
- `tests/test_project.py` 使用 Python 标准库 `unittest`，无需 pytest。
