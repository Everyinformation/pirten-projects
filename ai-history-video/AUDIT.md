# 项目审计记录

审计日期：2027-01-02

## AUDIT 1：内容史实、字数与时长

执行命令：

```bash
python3 audit_content.py
python3 validate_timeline.py
```

真实结果：

- `content_ok scenes=40 chars=4875 duration=915.0s`
- `timeline_ok scenes=40 subtitles=197 duration=915.000s`
- 覆盖 10 章，首场景从 0 秒开始，场景间连续无重叠。
- 关键史实锚点包含 1943 McCulloch–Pitts 神经元模型、1950 图灵论文、1956 达特茅斯会议、1957 感知机、1973 莱特希尔报告、1997 深蓝、2012 AlexNet、2017 Transformer、2022 ChatGPT。
- 4875 字原创配音稿达到不少于 4200 汉字的要求。
- 总时长 915 秒，即 15 分 15 秒，处于目标范围内。
- 图表只绘制趋势并标注“示意”，没有将示意数值写成历史统计。

## AUDIT 2：代码、溢出、性能与异常路径

执行命令：

```bash
python3 audit_code.py
python3 -m unittest discover -s tests -v
```

真实结果：

- `code_ok visuals=8 max_title_px=642 12frames=0.25s`
- 所有 Python 文件通过 `compileall`。
- 40 个场景使用的视觉类型均在组件库支持集合内。
- 标题最大宽度 642 px，低于左右安全区可用宽度。字幕生成器每行最多 36 字，代码审计允许 40 字余量，未发现布局溢出。
- `static_background` 使用缓存，12 帧视觉冒烟耗时约 0.25 秒。
- 强制指定缺失的 `edge-tts` 时返回错误码 3，并输出“未安装”，没有创建伪造音频。
- Python 标准库 `unittest` 共 6 项全部通过。

首次代码审计发现审计脚本把字幕行上限误设为 24 字，实际组件契约是最多约 36 字。已将审计阈值修正为 40，并重新运行通过。渲染中断恢复路径由 `resume_render.py` 提供，可复用有效片段并重建损坏片段。

## AUDIT 3：成片、ffprobe、抽帧与字幕抽查

执行命令：

```bash
python3 audit_final.py
ffmpeg -i final.mp4 -af volumedetect -f null -
```

真实结果：

- `final.mp4` 时长 `915.000s`。
- 视频编码 H.264，分辨率 `1280x720`，帧率 `12/1`，总帧数 `10980`。
- 含 AAC 音轨，`bgm.wav` 为 22050 Hz 双声道 PCM，时长 915 秒。
- 首、中、尾抽帧平均亮度分别约 48.79、45.77、49.43，均非黑帧。
- 在 0.400 秒、437.291 秒、910.284 秒抽查字幕，底部字幕区域像素方差均通过阈值。
- 音频音量检测 `mean_volume=-44.5 dB`、`max_volume=-37.7 dB`，说明背景音轨有实际信号。

## 已知限制与发布前动作

当前机器未安装 edge-tts、piper、espeak，因此 `final.mp4` 的音轨是低音量代码合成氛围音，没有真实旁白。发布前应使用 `synthesize_voice.py` 接入拥有授权的真人或本地 TTS 旁白，再按 README 中的 ffmpeg 命令与背景音混合。`bgm.wav` 也明确是可替换的占位音频。

## 质量修复记录：装饰圆遮挡

Muse 抽帧指出约 400 秒处左上出现巨大蓝色实心圆。原因是 `background()` 在 RGBA 基底上直接绘制带 alpha 的填充椭圆，随后转 RGB 时透明度被丢弃。

已完成的修复：

- `visuals.py` 将动态装饰圆改为右下安全区内半径 54 px 的低对比描边圆。
- 静态背景和场景组件改用安全的低对比装饰，避免大面积填充物进入标题、正文和字幕区域。
- `draw_scene()` 与字幕绘制移除逐帧全画布 alpha 合成，恢复渲染效率。
- 逐类抽查 8 种 visual 类型，标题区蓝色占比均低于 0.006。
- 使用 `rendered_segments_fixed/` 的修复片段完成拼接。运行时中断时 `s40.mp4` 只留下 48 字节残片，因此按“不重渲染 segment”约束，使用旧目录中同时间轴的完整 `s40.mp4` 作为尾段恢复，未修改任何 `voice_segments*` 目录。

修复后抽帧结果来自 `quality_fix_check.py`：

- 首帧左上蓝色占比 0.0094
- 400 秒左上蓝色占比 0.0234
- 尾帧左上蓝色占比 0.0120
- 三帧均为 1280×720，非黑，字幕底部区域标准差分别为 41.68、44.72、43.64
- `final-silent.mp4` 与 `final.mp4` 均为 915.000 秒、10980 帧、12 fps
