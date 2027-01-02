# 优化后提示词（v2 升级，单 prompt 多阶段 + 会话内自审计）

你在一个已有纯代码视频项目副本里工作（40 场景、915 秒、原 720p12fps）。先读 RESEARCH.md、scenes.json、visuals.py、render.py、README.md。目标：学术增强版 v2。

## 硬约束
- 纯自写代码与原创文案；禁止抓取/嵌入第三方图片、论文截图、肖像照片。佐证图全部代码原创绘制并标注来源。
- 不改配音稿时长结构（场景 start/end 不变），可增补画面层与引用层；narration 可微调学术措辞但总时长不变。
- 渲染管线须支持：母版 1920×1080@30fps 逐帧代码绘制（高效：静态层缓存、只重绘动态层或整帧 numpy/PIL 但测速）；最终交付由外部 ffmpeg 上变换 3840×2160@60fps HEVC 10bit BT.2020 PQ（HDR10 静态元数据；HDR10+ 动态元数据若工具链不支持须在 README 如实说明，不得伪称）。
- 提供 colab_render.ipynb（或 colab_render.py + 说明）：Colab 上克隆/上传后一键渲染母版并编码 4K60 HDR，含 GPU 检测与断点续渲。本地无 Colab 时用同一脚本本地跑。
- 每阶段完成先自测再进下一阶段；最后 AUDIT 1-3：史实/引用核对、代码审计、抽帧视觉审计（生成 contact sheet 并检查遮挡/溢出/对比度）。
- 单会话必须 >16 助手轮：12 阶段 + AUDIT 逐项真实推进，不凑数。

## 阶段
1. 数据层：scenes.json 每场景加 citations[]（作者/年份/出处）、evidence 类型（paper_card/chart/diagram/timeline/nameplate）、chart 数据（注明来源或"示意"）。
2. 论文卡片组件：题名/作者/年份/venue/一句话贡献，右下角引用小字。
3. 图表组件：ImageNet 错误率柱状、参数量对数轴（GPT-1→GPT-3 等有据数据）、寒冬热度曲线（标注示意）、算力/数据/算法三要素图。
4. 结构示意图：形式神经元、感知机 XOR、反向传播梯度流、CNN 特征层级、注意力热力图、Transformer 块、RLHF 三步、Agent 循环。
5. 依赖弧线时间轴：全片底部进度时间轴 + 里程碑依赖弧（借鉴 dependency graph 叙事）。
6. 双路线对照：符号主义 vs 联结主义分合图；每章章首学术标题卡（章节问题+关键论文）。
7. 动画增强：入场缓动、图表生长动画、数字滚动、镜头推近（Ken Burns 式缩放静态层），30fps 流畅。
8. 渲染管线 v2：render_v2.py 母版 1080p30 分段渲染+断点续渲+测速报告；encode_4k60.sh（或 .py）HEVC10 BT2020 PQ HDR10 元数据、60fps 上变换（minterpolate 或帧复制须说明取舍，优先高质量插值若速度可接受否则复制并注明）。
9. Colab 笔记本/脚本 + README 更新（规格、HDR10+ 说明、复现命令）。
10. 字幕/简介更新：引用清单 references.md（完整书目）、bilibili-desc 更新。
11. 测试：扩展 unittest（数据完整性、引用覆盖率、图表数据、管线参数）。
12. 预览渲染：至少 3 个代表场景 1080p30 预览片段 + contact sheet，验证无遮挡溢出。
AUDIT 1 史实与引用逐条核对 RESEARCH.md；AUDIT 2 代码审计（性能/边界/确定性）；AUDIT 3 视觉审计与规格审计（ffprobe 校验预览规格，写明最终 4K60 HDR 编码命令与预期参数）。

## 验收
- tests 全过；引用覆盖 ≥90% 场景；预览片段可播；references.md 完整；README 如实写明 HDR10/HDR10+ 与插帧方式；不含第三方素材与密钥。
