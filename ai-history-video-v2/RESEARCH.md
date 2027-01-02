# 联网研究要点（2027-01-03，Muse 检索后整理，均为自写转述）

## 相似视频/文章的叙事借鉴（只借结构，不复制文案/画面）
- B站《一口气看完AI发展史｜时间开始加速了》：1943→ChatGPT 一条时间线、两次寒冬、ChatGPT 后"时间加速"——借鉴：全片贯穿时间轴进度条、时代加速的节奏设计、结尾回望。
  https://www.bilibili.com/video/BV1dgnG62E33/
- B站达特茅斯会议科普：1955 提案命名 vs 1956 会议集结的区分、符号主义/联结主义双路线图——借鉴：史实精确化、双路线对照图。
  https://www.bilibili.com/opus/1277188403323994150
- AI Atlas dependency graph：每个里程碑问"什么使它成为可能、它使什么成为可能"——借鉴：依赖弧线图、因果链而非流水账。
  https://ai-atlas-platform.vercel.app/learn/introduction/history-of-ai
- Availit 75 years in 15 minutes：15 分钟体量、关键数字锚点（AlexNet 15.3% vs 26.2%）——借鉴：数字佐证卡。
  https://availitworld.org/en/lessons/history/

## 学术锚点（论文卡片须含作者/年份/出处，画面右下角小字引用）
- McCulloch & Pitts 1943, Bull. Math. Biophysics：形式神经元
- Turing 1950, Mind 59：Computing Machinery and Intelligence / 模仿游戏
- Rosenblatt 1958, Psychological Review：Perceptron；Minsky & Papert 1969《Perceptrons》XOR 局限
- Linnainmaa 1970 / Werbos 1974：反向传播前史；Rumelhart, Hinton & Williams 1986, Nature：反向传播推广
- Hochreiter & Schmidhuber 1997, Neural Computation：LSTM
- LeCun et al. 1998, Proc. IEEE：LeNet / 文档识别
- Hinton, Osindero & Teh 2006, Neural Computation：深度信念网络
- Deng et al. 2009, CVPR：ImageNet
- Krizhevsky, Sutskever & Hinton 2012, NeurIPS：AlexNet，top-5 错误率 15.3%（次名 26.2%），2×GTX 580
- Mikolov et al. 2013：Word2Vec；Goodfellow et al. 2014, NeurIPS：GAN
- Bahdanau et al. 2015, ICLR：注意力机制
- He et al. 2016, CVPR：ResNet 残差连接
- Silver et al. 2016, Nature：AlphaGo 4:1 李世石；2017 Nature：AlphaGo Zero
- Vaswani et al. 2017, NeurIPS：Attention Is All You Need / Transformer
- Devlin et al. 2019, NAACL：BERT；Radford et al. 2018/2019：GPT/GPT-2
- Kaplan et al. 2020：Scaling Laws；Brown et al. 2020, NeurIPS：GPT-3 175B 上下文学习
- Ouyang et al. 2022, NeurIPS：InstructGPT / RLHF；ChatGPT 2022-11-30 发布
- 2024 Nobel 物理学奖 Hopfield & Hinton；化学奖 Baker / Hassabis / Jumper（AlphaFold）
- 史学框架：Nilsson《The Quest for Artificial Intelligence》2010；Russell & Norvig AIMA 4th ed. §1.3

## 佐证图片策略（版权安全）
- 不抓取/不嵌入第三方照片与论文截图。全部"佐证图"由代码原创绘制：论文卡片（题名/作者/年份/出处/一句话贡献）、数据图表（ImageNet 错误率、参数量对数轴、算力曲线示意并标注"示意"）、结构示意图（感知机、CNN、注意力热力图、Transformer 块、RLHF 流程）、人物以姓名牌+年份呈现（不画肖像冒充照片）。
- 每张图表标注数据来源论文；示意数据明确标"示意，非实测"。

## v2 审计补充与数值核对

- 达特茅斯需要区分 1955 年提案与 1956 年夏季会议。场景标题讲 1956 会议，引用卡使用 McCarthy 等人的 1955 proposal 作为可核验的前置文献。
- 深蓝事件发生在 1997 年，引用卡采用 Campbell, Hoane & Hsu, 2002, *Artificial Intelligence* 对系统与比赛结果的回顾，不把论文年份误写成比赛年份。
- Vapnik, 1995, *The Nature of Statistical Learning Theory* 用于统计学习与支持向量机的理论背景。Nilsson, 2010 与 Russell & Norvig, 2020 用于史学框架和符号主义、Agent、治理等跨章节背景。
- AlexNet 图表使用 Krizhevsky, Sutskever & Hinton, 2012 的 ImageNet top-5 错误率 15.3%，并以同一论文报道的次名 26.2%作对照。
- GPT 参数量图使用公开论文与技术报告中的 117M（GPT-1）、1.5B（GPT-2）与 175B（GPT-3）。图表轴为 `log10`，不把参数量当作能力的充分条件。
- AI 寒冬热度、互联网数据增长、GPU 吞吐和就业任务变化图均明确标注“示意，非实测”，只表达叙事趋势。
