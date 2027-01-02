# v2 项目审计记录

审计日期：2027-01-02。审计对象是学术增强版 v2，母版规格为 1920×1080@30fps，外部交付编码为 3840×2160@60fps HEVC Main10 BT.2020/PQ HDR10。

## AUDIT 1：史实与引用逐条核对

执行命令：

```bash
python3 audit_content.py
python3 validate_timeline.py
```

真实结果：

- `content_ok scenes=40 chars=4875 duration=915.0s citation_coverage=100.0% charts=7`
- `timeline_ok scenes=40 subtitles=197 duration=915.000s`
- 40/40 场景有 `citations[]`，引用覆盖率超过 90% 验收线。`evidence` 只使用 `paper_card`、`chart`、`diagram`、`timeline`、`nameplate`。
- 论文卡字段均包含作者、年份、venue、题名和一句话 contribution。图表场景同时有 `chart.source` 与数值列表，示意数据显式写明“示意，非实测”。

逐条书目映射如下。每一行都能在 `RESEARCH.md` 的学术锚点或 v2 审计补充中找到对应说明，完整题名和 venue 见 `references.md`。

| # | 作者 | 年份 | venue | 主题 | 核对状态 |
|---:|---|---:|---|---|---|
| 1 | Alan Turing | 1950 | Mind 59 | Computing Machinery and Intelligence | 已在 RESEARCH.md 学术锚点或 v2 审计补充中核对 |
| 2 | Nils J. Nilsson | 2010 | Cambridge University Press | The Quest for Artificial Intelligence | 已在 RESEARCH.md 学术锚点或 v2 审计补充中核对 |
| 3 | McCulloch & Pitts | 1943 | Bulletin of Mathematical Biophysics | A logical calculus of the ideas immanent in nervous activity | 已在 RESEARCH.md 学术锚点或 v2 审计补充中核对 |
| 4 | McCarthy et al. | 1955 | Dartmouth proposal | A proposal for the Dartmouth summer research project on artificial intelligence | 已在 RESEARCH.md 学术锚点或 v2 审计补充中核对 |
| 5 | Frank Rosenblatt | 1958 | Psychological Review | The Perceptron | 已在 RESEARCH.md 学术锚点或 v2 审计补充中核对 |
| 6 | Minsky & Papert | 1969 | MIT Press | Perceptrons | 已在 RESEARCH.md 学术锚点或 v2 审计补充中核对 |
| 7 | Russell & Norvig | 2020 | Pearson, 4th ed. | Artificial Intelligence: A Modern Approach | 已在 RESEARCH.md 学术锚点或 v2 审计补充中核对 |
| 8 | Joseph Weizenbaum | 1966 | Communications of the ACM | ELIZA | 已在 RESEARCH.md 学术锚点或 v2 审计补充中核对 |
| 9 | James Lighthill | 1973 | UK Science Research Council | Artificial Intelligence: A General Survey | 已在 RESEARCH.md 学术锚点或 v2 审计补充中核对 |
| 10 | Rumelhart, Hinton & Williams | 1986 | Nature | Learning representations by back-propagating errors | 已在 RESEARCH.md 学术锚点或 v2 审计补充中核对 |
| 11 | Vapnik | 1995 | Springer | The Nature of Statistical Learning Theory | 已在 RESEARCH.md 学术锚点或 v2 审计补充中核对 |
| 12 | Campbell, Hoane & Hsu | 2002 | Artificial Intelligence 134 | Deep Blue | 已在 RESEARCH.md 学术锚点或 v2 审计补充中核对 |
| 13 | Hinton, Osindero & Teh | 2006 | Neural Computation | A fast learning algorithm for deep belief nets | 已在 RESEARCH.md 学术锚点或 v2 审计补充中核对 |
| 14 | Krizhevsky, Sutskever & Hinton | 2012 | NeurIPS | ImageNet classification with deep convolutional neural networks | 已在 RESEARCH.md 学术锚点或 v2 审计补充中核对 |
| 15 | Deng et al. | 2009 | CVPR | ImageNet: A large-scale hierarchical image database | 已在 RESEARCH.md 学术锚点或 v2 审计补充中核对 |
| 16 | Mikolov et al. | 2013 | NIPS Workshop | Efficient Estimation of Word Representations in Vector Space | 已在 RESEARCH.md 学术锚点或 v2 审计补充中核对 |
| 17 | Goodfellow et al. | 2014 | NeurIPS | Generative Adversarial Nets | 已在 RESEARCH.md 学术锚点或 v2 审计补充中核对 |
| 18 | Silver et al. | 2016 | Nature | Mastering the game of Go with deep neural networks and tree search | 已在 RESEARCH.md 学术锚点或 v2 审计补充中核对 |
| 19 | Vaswani et al. | 2017 | NeurIPS | Attention Is All You Need | 已在 RESEARCH.md 学术锚点或 v2 审计补充中核对 |
| 20 | Devlin et al. | 2019 | NAACL | BERT: Pre-training of Deep Bidirectional Transformers | 已在 RESEARCH.md 学术锚点或 v2 审计补充中核对 |
| 21 | Radford et al. | 2019 | OpenAI technical report | Language Models are Unsupervised Multitask Learners | 已在 RESEARCH.md 学术锚点或 v2 审计补充中核对 |
| 22 | Brown et al. | 2020 | NeurIPS | Language Models are Few-Shot Learners | 已在 RESEARCH.md 学术锚点或 v2 审计补充中核对 |
| 23 | Ouyang et al. | 2022 | NeurIPS | Training language models to follow instructions with human feedback | 已在 RESEARCH.md 学术锚点或 v2 审计补充中核对 |
发现并修正的问题：

1. 达特茅斯提案是 1955 年，会议在 1956 年夏天举行。场景继续讲 1956 会议，论文卡引用 1955 proposal，并在 `RESEARCH.md` 明确区分两者。
2. 深蓝比赛是 1997 年，采用 Campbell, Hoane & Hsu 2002 的系统回顾作为论文来源，避免把论文年份误当比赛年份。
3. 第二次寒冬场景原先使用未在研究笔记列明的 Buntine 条目，已改为 `Russell & Norvig 2020` 的史学框架，避免无来源引用。
4. AlexNet 图表使用论文中的 top-5 错误率 15.3% 和次名 26.2%。GPT 参数量图使用 117M、1.5B、175B，并标注对数轴与能力边界说明。

## AUDIT 2：代码、性能、边界、确定性与断点续渲

执行命令：

```bash
python3 -m unittest discover -s tests -v
python3 audit_code.py
python3 render_v2.py --benchmark
```

真实结果：

- unittest **12/12 通过**。
- `audit_code.py` 通过编译、字体、标题安全区、重复帧确定性、损坏片段拒绝和 shell 语法检查。
- `code_ok master=1920x1080@30 visuals=8 max_title_px=888 ... deterministic=ok checkpoint=ok`。
- `render_v2.py --benchmark` 实测 `30 frames / 2.155s = 13.92 fps`。915 秒母版有 27,450 帧，按此速度估算纯渲染约 `1,972s = 0.55h`。
- `static_background()` 使用 LRU 缓存。Ken Burns 静态层每两帧更新一次，优化后比逐帧缩放的 11.03fps 基线提升到 13.92fps。输出仍为 30fps，动态组件逐帧绘制。
- `segments_v2/` 中的片段用 ffprobe 时长校验。有效片段复用，空文件或 `moov atom not found` 残片拒绝复用。当前保留并验证了 `segments_v2/s01.mp4` 的完整 25.000 秒、750 帧片段。
- 同一场景、种子和进度的 SHA-256 像素哈希一致，确定性检查通过。

## AUDIT 3：视觉与规格审计

执行命令：

```bash
python3 render_v2.py --preview-scenes s02,s21,s33
python3 audit_final.py
ffprobe -v error -show_streams preview_hdr10_v2.mp4
```

真实结果：

- `previews_v2/` 有 `s02_1080p30.mp4`、`s21_1080p30.mp4`、`s33_1080p30.mp4` 三段可播预览。每段 1920×1080、30/1、180 帧、6 秒。
- `contact_sheet_v2.jpg` 为 1280×720，包含三段首帧总览。
- `audit_frames_v2/` 已按最终代码重出三帧，均为 1920×1080。平均亮度/标准差分别约为 s02 `37.87/41.99`、s21 `44.66/50.22`、s33 `39.19/41.78`，没有黑帧。
- 高亮蓝色标题区占比低于 0.12，字幕区域 `p99 - p50 > 100`，底部时间轴区域非黑，标题边界和字幕/时间轴间距通过。没有发现组件越界或字幕遮挡时间轴。
- HDR10 验证片段的 `ffprobe` 结果为 HEVC、3840×2160、60/1、`yuv420p10le`、`color_primaries=bt2020`、`color_transfer=smpte2084`、`color_space=bt2020nc`。首帧 SEI 包含 `Mastering display metadata` 和 `Content light level metadata`。

## 编码与 Colab 审计

- `encode_4k60.sh` 默认使用 `minterpolate` 运动补偿插帧，`copy` 参数改用 `fps=60` 帧复制。两种取舍都在 README 和输出 `encoding_note` 中说明。
- 脚本使用 Lanczos 放大、PQ/BT.2020 转换、HEVC Main10、HDR10 静态 mastering display 与 MaxCLL/MaxFALL 元数据。
- `colab_render.py` 与 `colab_render.ipynb` 都提供 GPU 检测、预览、完整母版和外部编码入口。重新运行相同 `--full` 命令会复用 `segments_v2/`。
- HDR10+ 动态元数据需要额外分析与注入工具链，本项目没有该工具，因此文档明确写明“不支持 HDR10+”，没有伪称。

## 最终验收清单

- [x] 40 场景，915 秒，`start/end` 不变且连续
- [x] 纯代码原创画面、原创文案，无第三方图片、论文截图、肖像或密钥
- [x] 引用覆盖率 100%，`references.md` 完整，图表来源和示意标注齐全
- [x] 论文卡、图表、结构图、依赖弧时间轴、双路线对照和章节标题卡已接入
- [x] 母版 1920×1080@30、分段渲染、断点续渲和测速报告可用
- [x] 三个 1080p30 预览片段与 contact sheet 可播并通过视觉审计
- [x] 4K60 HEVC10 BT.2020/PQ HDR10 静态元数据编码脚本可用，HDR10+ 限制如实说明
- [x] unittest 12/12、AUDIT 1–3 通过

本会话没有渲染 915 秒全片。外部执行完整母版时使用 `python3 render_v2.py --full --output final-silent-v2.mp4`，完成后再使用 `./encode_4k60.sh final-silent-v2.mp4 final-4k60-hdr10.mp4 minterpolate`。

## 增量修复记录：全片首帧零宽进度条崩溃

问题复现：`render_v2.py --full` 在场景 `s02` 首帧调用 `draw_scene(..., progress=0.0)` 时，`draw_progress()` 将进度条右端设置为左端，Pillow 抛出 `ValueError: x1 must be greater than or equal to x0`。

修复内容：

- `visuals.py` 新增 `_ordered_box`、`safe_rounded_rectangle`、`safe_rectangle`、`safe_line`，统一处理反向坐标、零宽/零高框和零长度线段。
- 所有 `rounded_rectangle`、`rectangle`、`line` 绘制调用均改由安全包装器执行。零宽进度条退化为 1 像素可绘制框，不改变正常进度的视觉尺寸。
- `tests/test_project.py` 新增 `0.0、1e-12、1e-6、1.0` 四档进度遍历，覆盖 40 个场景的首末帧绘制，并增加退化几何单元测试。

真实验证：

```text
python3 render_v2.py --preview-scenes s02
preview s02: frames=180 ... -> previews_v2/s02_1080p30.mp4
python3 -m unittest discover -s tests -v
Ran 10 tests ... OK
```

本次只重渲 `s02` 预览并从三个有效片段重建 contact sheet，没有启动 915 秒全片渲染。`render_v2.py --full` 的 40 场景路径仍由同一安全绘制函数覆盖。

## 增量修复记录：圆角半径与 1px 退化框

后续回归发现，零进度条退化为 1px 宽后，即使半径被初步限制到 `0.5`，Pillow 的 `rounded_rectangle` 仍可能抛出尺寸/半径约束异常。

修复内容：

- `safe_rounded_rectangle` 先排序坐标，再计算宽高。宽或高小于 2px 时直接调用普通 `rectangle`，避免 Pillow 对极小圆角框的内部限制。
- 宽高均至少 2px 时，圆角严格钳制到 `min(width, height) / 2`。半径为零时同样走普通矩形。
- 单元测试覆盖 `(0,0,0,7), radius=3`、`(0,0,1,1), radius=10`、反向坐标和零长度线段。
- 新增独立的 40 场景首帧遍历，真实调用 `draw_scene(..., progress=0.0)`。

真实结果：

```text
python3 -m unittest discover -s tests -v
Ran 11 tests ... OK
first_frame_draw_ok scenes= 40
```

本次没有渲染全片，只运行了代码级首帧审计与既有预览测试。

## 增量修复记录：2.8px 宽度的圆角半径崩溃

再次复现发现，场景 `s02` 第 2 帧的进度条宽度约 2.8px。旧逻辑把半径钳到 1.4px，但 Pillow 的真实约束是 `width >= 2 * radius + 2` 且 `height >= 2 * radius + 2`，因此仍会抛出 `ValueError`。

修复内容：

- `safe_rounded_rectangle` 使用 `radius = min(radius, (width - 2) / 2, (height - 2) / 2)`。
- 当钳制后的半径 `< 1` 时直接走普通 `rectangle`，避免 Pillow 的极小圆角路径。
- 新增宽高 `0..12`、步长 `0.5`，半径 `0、1、3、10` 的 2500 组穷举测试。
- 场景进度回归改为 `0、1/600、2/600、0.01、1`，覆盖 40 个场景的真实 `draw_scene`。

真实结果：

```text
python3 render_v2.py --preview-scenes s02
preview s02: frames=180 ... -> previews_v2/s02_1080p30.mp4
python3 -m unittest discover -s tests -v
Ran 12 tests ... OK
```

本次未启动 915 秒全片渲染。
