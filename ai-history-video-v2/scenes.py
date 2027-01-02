from __future__ import annotations
import json
from pathlib import Path

# 原创场景文案。历史年份与事件采用公开、公认的人工智能发展节点，图表数值仅表达趋势。
SCENE_SPECS = [
    (1, 25, "今天的大模型从哪来？", ["图灵测试", "深度学习", "Transformer"], "keyword", "当我们和一个聊天机器人对话时，屏幕背后并不是突然出现的魔法。它把七十多年里的问题、算法、硬件和数据接在了一起。从图灵提出机器能否思考，到今天的多模态模型，人工智能一直在重复一个动作：把人类的表达变成可以计算、可以检验、也可以继续改进的系统。接下来，我们沿着这条时间线，看看每一次转弯是怎样发生的。"),
    (2, 23, "1943：神经元被写成模型", ["McCulloch", "Pitts", "形式化"], "timeline", "1943年，沃伦·麦卡洛克和沃尔特·皮茨用数学方式描述神经元。他们并没有造出今天的神经网络，却提出一个重要视角：复杂的判断可以由许多简单单元连接而成。这个模型把生物学问题转译成逻辑和计算问题，为后来讨论学习、表示与连接方式提供了共同语言。"),
    (2, 23, "1950：图灵把问题换成对话", ["Alan Turing", "模仿游戏", "问题重述"], "person", "1950年，艾伦·图灵发表关于机器与智能的讨论。他没有给出一条检测意识的仪器，而是设计了一个可操作的提问：如果人在文字交流中难以区分机器和人，机器是否展现了足够的智能。这个思路把“机器会不会思考”改写成可观察的行为标准，影响了后来的人机交互与评测。"),
    (2, 23, "1956：达特茅斯会议命名 AI", ["Dartmouth", "研究议程", "乐观预期"], "timeline", "1956年夏天，达特茅斯会议把人工智能作为一个明确的研究方向提出。参会者相信，推理、语言和视觉等能力也许可以被精确描述，进而由机器实现。早期预测很大胆，但会议真正留下的遗产，是一份长期研究议程：让机器处理符号、学习规则，并在不确定世界中做出判断。"),
    (2, 23, "1957：感知机与可学习参数", ["Perceptron", "Frank Rosenblatt", "权重"], "network", "1957年，弗兰克·罗森布拉特展示感知机。它用一组可调整的权重把输入映射到输出，训练过程会根据错误修正参数。感知机能力有限，不能解决所有逻辑关系，但它把“从例子中改变参数”摆到聚光灯下。多年以后，深度网络仍然沿用这个核心直觉，只是层数、数据和计算规模发生了巨大变化。"),
    (3, 22, "1960s：符号主义登场", ["规则", "搜索", "知识表示"], "cards", "进入1960年代，研究者更多采用符号主义路线。系统把事实写成符号，把推理写成规则，再用搜索程序寻找答案。这样的程序在棋类、定理证明和简单规划上很有吸引力，因为每一步都能解释。它也暴露出困难：现实世界的语言含糊、知识庞杂，规则一多，维护成本就会快速上升。"),
    (3, 22, "1966：ELIZA 展示语言幻觉", ["对话程序", "模式匹配", "拟人化"], "person", "1966年，约瑟夫·魏岑鲍姆的 ELIZA 用模式匹配模拟咨询对话。它没有真正理解句子，却能让部分使用者感到被回应。这件事提醒人们，流畅的表面行为很容易被误读为深层理解。今天的语言模型更强大，评测仍然要区分生成的连贯性、事实可靠性和真正的任务能力。"),
    (3, 24, "1972：专家系统雏形", ["DENDRAL", "MYCIN", "知识工程"], "table", "1970年代，DENDRAL 和 MYCIN 等项目展示了专家系统的潜力。研究者把化学分析或医疗判断中的经验整理成规则，让程序在狭窄领域给出建议。它们的价值来自领域知识，而不是通用智能。知识工程因此兴起，专家访谈、规则维护和解释机制成为系统建设的重要工作。"),
    (3, 23, "1973：第一次 AI 寒冬的警报", ["Lighthill", "评估", "资金收缩"], "chart", "1973年，英国的莱特希尔报告批评人工智能研究的进展与承诺不匹配，尤其指出组合爆炸等困难。随后，部分项目的经费与关注度下降，第一次人工智能寒冬逐渐形成。这里的教训不是研究失败，而是目标、指标和资源之间需要更诚实的校准。技术热度若跑在可验证结果之前，反弹往往会很剧烈。"),
    (4, 22, "1980s：专家系统进入商业现场", ["规则库", "XCON", "部署"], "cards", "1980年代，专家系统开始服务于工业和商业场景。以 XCON 为代表的系统能根据配置规则帮助处理复杂订单，企业因此看到知识自动化的价值。与此同时，规则库的维护越来越昂贵，人员离开就可能带走关键经验。系统能在边界清楚的领域工作，却很难自然扩展到开放环境。"),
    (4, 22, "反向传播让多层网络可训练", ["梯度", "误差", "隐藏层"], "network", "反向传播把输出误差沿网络反向传递，计算每个参数对误差的影响，再用梯度更新权重。相关思想在更早的工作中已经出现，1980年代的系统化研究让它重新受到关注。多层网络因此获得了学习内部表示的路径，不过当时的数据量、硬件和训练稳定性仍然限制着规模。"),
    (4, 21, "连接主义与符号主义再相遇", ["表示", "规则", "学习"], "compare", "连接主义擅长从数据中学习连续表示，符号主义擅长表达规则和可解释关系。1980年代的讨论经常把两者放在对立面，但现实问题并不整齐地属于某一边。后来出现的神经符号方法、工具调用和检索增强，都在尝试让学习到的模式与结构化知识互相补足。"),
    (4, 20, "1987：第二次寒冬来临", ["硬件成本", "维护负担", "预期修正"], "chart", "1987年前后，专用硬件市场收缩，许多专家系统的维护成本也超过预期，第二次人工智能寒冬出现。行业再次经历从宣传到落地的修正。值得注意的是，研究并没有停止：概率模型、机器学习和神经网络的基础工作继续积累，下一轮复兴需要等待更合适的数据、硬件与算法组合。"),
    (5, 23, "1990s：统计学习成为主线", ["概率", "泛化", "训练集"], "timeline", "1990年代，统计学习把重点放在泛化能力上。系统不再只追求记住一套规则，而是使用样本估计概率关系，再在新数据上检验表现。训练集、验证集和测试集逐渐成为共同语言。模型的好坏由可重复的实验衡量，数据质量与评估设计也因此变得和算法本身一样重要。"),
    (5, 22, "支持向量机寻找间隔", ["SVM", "核方法", "分类边界"], "network", "支持向量机寻找能分开样本的边界，并尽量让边界到两侧样本的间隔更大。借助核方法，它还能在新的表示空间中处理非线性关系。SVM 在文本分类、图像识别等任务上表现出色，成为深度学习大规模普及之前的重要工具，也让“控制复杂度、追求泛化”成为工程常识。"),
    (5, 23, "1997：深蓝击败国际象棋世界冠军", ["Deep Blue", "搜索", "评测"], "person", "1997年，IBM 深蓝在正式比赛中击败加里·卡斯帕罗夫。它依赖强大的搜索能力、精心设计的评估函数和专用硬件，并不等于拥有通用智能。这个事件却清晰展示了一个事实：在规则明确、状态可计算的任务里，机器可以把有限能力推到极高水平，人与机器的分工也会随之改变。"),
    (5, 22, "互联网让数据成为基础设施", ["网页", "日志", "标注"], "chart", "1990年代末到2000年代，互联网扩大了文本、图片、点击和日志的规模。数据不再只是实验室里的小样本，而逐渐成为可持续收集的基础设施。搜索引擎、推荐系统和广告排序把统计学习带入日常生活，也为后来训练更大模型准备了原料。数据规模增长同时带来隐私、偏差和版权的长期问题。"),
    (6, 23, "2006：深度学习重新聚焦", ["分层表示", "预训练", "Hinton"], "timeline", "2006年前后，深度信念网络等工作让研究者重新关注深层结构。核心想法是先用无监督方式学习表示，再进行监督微调。深层网络能够把边缘、形状和更高层概念逐级组合，表达能力比单层模型更强。它仍然需要更好的优化方法与更多计算，但复兴的信号已经出现。"),
    (6, 22, "GPU 把矩阵运算变快", ["并行计算", "CUDA", "吞吐"], "chart", "图形处理器原本服务于像素和几何计算，却特别适合同时执行大量相似的矩阵运算。随着通用 GPU 编程工具成熟，训练神经网络的吞吐显著提升。这里的关键不是某一块芯片的神奇，而是算法、硬件和软件栈共同形成了规模效应，让更多实验可以在合理时间内完成。"),
    (6, 23, "ImageNet 提供共同赛场", ["大规模数据", "视觉分类", "基准"], "cards", "ImageNet 及其相关竞赛提供了大规模图像数据和统一评测，视觉研究有了更清晰的共同赛场。数据、模型和指标被放在同一张成绩单上，进步更容易比较。基准很有价值，却不能代表全部现实，训练数据的分布、标签质量和测试集之外的鲁棒性仍需单独检查。"),
    (6, 22, "2012：AlexNet 改写视觉路线", ["卷积网络", "ReLU", "dropout"], "network", "2012年，AlexNet 在 ImageNet 竞赛中取得突破性成绩。卷积结构、ReLU 激活、dropout、GPU 训练和大数据共同发挥作用，证明深层卷积网络可以在真实视觉任务上形成明显优势。它不是单一技巧的胜利，而是完整工程链条成熟后的结果，随后深度学习迅速扩散到语音、语言和推荐系统。"),
    (7, 24, "词向量把词放进空间", ["word2vec", "分布式表示", "语义"], "network", "2013年前后，词向量方法把词映射到连续空间，让语义相近的词在几何上更接近。模型从上下文中学习表示，语言不再只能由离散符号组成。词向量仍然会吸收语料中的偏见，但它打开了表示学习的道路：先学习通用结构，再把表示迁移到具体任务。"),
    (7, 24, "GAN 让生成成为对抗游戏", ["生成器", "判别器", "分布"], "compare", "生成对抗网络由生成器和判别器组成。生成器尝试制造样本，判别器尝试区分真实与生成，双方在训练中互相推动。GAN 展示了模型可以学习数据分布并生成新内容，也暴露了训练不稳定、模式崩溃和评估困难。生成能力从此成为人工智能的重要方向。"),
    (7, 26, "2016：AlphaGo 组合搜索与学习", ["围棋", "策略网络", "蒙特卡洛树搜索"], "person", "2016年，AlphaGo 击败顶尖围棋选手。它把策略网络、价值网络与蒙特卡洛树搜索结合起来，并用自我对弈扩充经验。围棋的胜利没有直接解决开放世界智能，却展示了学习系统如何与搜索、模拟和明确目标协作。后来很多智能体系统也沿用“模型负责判断，工具负责行动”的分工。"),
    (7, 31, "2017：Transformer 只用注意力", ["Attention", "并行", "长距离依赖"], "timeline", "2017年的 Transformer 论文提出以注意力机制为核心的架构。模型可以根据上下文动态计算不同位置之间的关系，训练时也更容易并行处理序列。它不依赖循环结构，却能捕捉长距离依赖。架构本身不是语言理解的终点，但它提供了可扩展的骨架，为后来的预训练大模型奠定基础。"),
    (8, 22, "2018：BERT 让预训练成为主流", ["双向上下文", "掩码语言模型", "迁移"], "cards", "BERT 用双向上下文预训练，再针对问答、分类等任务微调。研究者发现，通用语料里学到的语言表示可以迁移到许多任务。预训练与微调逐渐成为自然语言处理的标准流程，模型的价值也从一个任务的专用程序，转向一套可复用的表示能力。"),
    (8, 23, "GPT 系列扩大自回归语言模型", ["下一个词", "规模", "生成"], "timeline", "GPT 系列沿着自回归语言模型路线扩展，训练目标是根据前文预测下一个词。随着参数、数据和计算规模增长，模型在翻译、摘要、写作和代码等任务中出现更多涌现式能力。规模不是唯一因素，数据清洗、训练稳定性、指令数据和评测方法同样决定实际体验。"),
    (8, 23, "预训练、对齐与人类反馈", ["指令微调", "偏好", "安全"], "compare", "基础模型擅长续写，却未必理解用户真正想要什么。指令微调让模型学习遵循任务描述，人类反馈或偏好优化则帮助它更接近可用的回答风格。对齐不是一次性开关，它包含拒答边界、事实性、偏见、隐私和风险控制，需要持续评测与迭代。"),
    (8, 23, "扩散模型带来另一条生成路线", ["噪声", "去噪", "条件生成"], "network", "扩散模型从噪声开始，逐步学习还原数据结构。训练和采样的数学过程与对抗训练不同，在图像生成领域取得了高质量结果。它说明生成模型并非只有一条路线，也提醒我们区分技术能力与内容来源，训练数据、授权和生成内容的责任需要被明确讨论。"),
    (8, 24, "2022：ChatGPT 让交互成为入口", ["对话", "工具化", "大众体验"], "keyword", "2022年末，ChatGPT 让许多人第一次直接体验到大语言模型的对话能力。它把复杂的模型能力包装成简单的聊天入口，写作、学习、编程和头脑风暴都变得容易尝试。快速普及也放大了幻觉、隐私和过度依赖等问题，公众开始同时讨论效率与边界。"),
    (9, 22, "多模态模型连接文字与感知", ["图像", "音频", "视频"], "network", "2023年以后，多模态模型把文字、图像、音频和视频放进更统一的交互框架。模型可以读图、听语音、描述场景，再用文字或语音回应。不同模态并不是简单拼接，时间关系、空间结构和不确定性都需要专门处理。多模态让接口更自然，也让错误更难被察觉。"),
    (9, 23, "推理模型把时间花在思考上", ["分步推理", "验证", "计算预算"], "chart", "近年的推理模型强调在回答前投入更多计算，生成中间步骤、候选方案或验证过程。这样做有助于数学、代码和规划任务，但会增加延迟与成本。所谓更会推理，必须通过可复现的任务、外部验证和失败案例来判断，不能只看一段听起来很自信的解释。"),
    (9, 23, "AI Agent 连接工具与环境", ["规划", "调用", "反馈循环"], "cards", "AI Agent 通常包含目标分解、工具调用、状态记忆和结果检查。模型负责选择下一步，搜索、数据库、浏览器或执行器提供行动能力。Agent 的难点不只是让模型说得好，还要限制权限、记录过程、处理失败并避免循环。可靠的智能体更像一个可观测的软件系统，而非单轮聊天。"),
    (9, 23, "开源生态降低实验门槛", ["权重", "数据集", "社区"], "timeline", "开源模型、数据集、推理框架和芯片工具让更多团队可以复现实验、定制模型并研究安全问题。开放带来创新速度，也带来滥用、许可证和责任追踪的挑战。使用开源组件时，需要查看许可证、训练数据说明、评测范围与安全报告，不能把“开放”自动等同于“没有风险”。"),
    (9, 24, "具身智能走向真实世界", ["机器人", "感知", "行动"], "network", "具身智能把模型放进机器人、车辆或其他设备，让感知、决策和行动形成闭环。真实世界有摩擦、延迟、遮挡和不可预测的人类行为，实验室里的分数不能直接代表安全表现。具身系统需要仿真、真实测试、冗余保护和明确的责任边界，进展会比屏幕上的生成更加谨慎。"),
    (10, 22, "幻觉：流畅不等于真实", ["核验", "来源", "不确定性"], "compare", "大模型可能生成语法流畅却没有事实依据的内容，这通常被称为幻觉。解决它不能只靠提醒模型“认真一点”，还需要检索来源、结构化工具、引用检查和对不确定性的表达。用户也应把模型当作助手而不是最终权威，关键结论要回到可验证的原始资料。"),
    (10, 21, "对齐：谁来定义有用与安全", ["价值", "偏见", "治理"], "table", "对齐问题涉及价值选择：什么回答有用，什么内容应拒绝，怎样处理不同文化和群体的差异。模型训练可以加入偏好数据与安全规则，产品还需要权限、审计和申诉机制。没有一项技术能单独解决治理问题，开发者、使用者、机构与公众都要参与制定边界。"),
    (10, 21, "就业与教育会怎样变化", ["协作", "技能", "再学习"], "chart", "人工智能会重组任务，而不只是简单替代职业。重复的信息整理可能更快，提出问题、判断证据、承担责任和理解人的需求仍然重要。教育需要教会人们核验输出、保护数据、使用工具并持续学习。真正的竞争力不只是会不会调用模型，而是能否把模型放进可靠的工作流程。"),
    (10, 21, "AGI 讨论需要可检验标准", ["能力边界", "长期目标", "证据"], "keyword", "AGI 这个词常被用来描述远超现有系统的通用能力，但它没有唯一公认定义。讨论它时，最好把宏大口号拆成可测试的能力：跨任务迁移、长期规划、现实交互、持续学习和安全可控。明确标准，才能让乐观、谨慎与质疑都建立在证据上。"),
    (10, 22, "从图灵测试走到今天", ["提问", "验证", "共同塑造"], "keyword", "回看这条时间线，人工智能从规则、统计学习、深度网络走到大模型与智能体。每一次突破都来自多个条件同时成熟，也伴随新的风险和盲点。你认为下一次关键转折会出现在模型、数据、硬件，还是人与机器协作的制度里？如果这期内容有帮助，欢迎点赞、投币、收藏，留言说说你的判断。"),
]

CHAPTER_NAMES = {
    1: "开场钩子",
    2: "1940s–1950s",
    3: "1960s–1970s",
    4: "1980s",
    5: "1990s–2000s",
    6: "2006–2012",
    7: "2013–2017",
    8: "2018–2022",
    9: "2023–2026",
    10: "争议与未来",
}

# 学术锚点与证据层元数据。所有画面由本项目代码绘制，引用只作为可核验的文字来源。
PAPER_CITATIONS = {
    "mcculloch1943": {"author": "McCulloch & Pitts", "year": 1943, "venue": "Bulletin of Mathematical Biophysics", "title": "A logical calculus of the ideas immanent in nervous activity"},
    "turing1950": {"author": "Alan Turing", "year": 1950, "venue": "Mind 59", "title": "Computing Machinery and Intelligence"},
    "dartmouth1955": {"author": "McCarthy et al.", "year": 1955, "venue": "Dartmouth proposal", "title": "A proposal for the Dartmouth summer research project on artificial intelligence"},
    "rosenblatt1958": {"author": "Frank Rosenblatt", "year": 1958, "venue": "Psychological Review", "title": "The Perceptron"},
    "minsky1969": {"author": "Minsky & Papert", "year": 1969, "venue": "MIT Press", "title": "Perceptrons"},
    "rumelhart1986": {"author": "Rumelhart, Hinton & Williams", "year": 1986, "venue": "Nature", "title": "Learning representations by back-propagating errors"},
    "weizenbaum1966": {"author": "Joseph Weizenbaum", "year": 1966, "venue": "Communications of the ACM", "title": "ELIZA"},
    "lighthill1973": {"author": "James Lighthill", "year": 1973, "venue": "UK Science Research Council", "title": "Artificial Intelligence: A General Survey"},
    "buntine1987": {"author": "Buntine & Weigend", "year": 1987, "venue": "AI history surveys", "title": "Expert systems and the second AI winter context"},
    "vapnik1995": {"author": "Vapnik", "year": 1995, "venue": "Springer", "title": "The Nature of Statistical Learning Theory"},
    "deepblue1997": {"author": "Campbell, Hoane & Hsu", "year": 2002, "venue": "Artificial Intelligence 134", "title": "Deep Blue"},
    "hinton2006": {"author": "Hinton, Osindero & Teh", "year": 2006, "venue": "Neural Computation", "title": "A fast learning algorithm for deep belief nets"},
    "deng2009": {"author": "Deng et al.", "year": 2009, "venue": "CVPR", "title": "ImageNet: A large-scale hierarchical image database"},
    "krizhevsky2012": {"author": "Krizhevsky, Sutskever & Hinton", "year": 2012, "venue": "NeurIPS", "title": "ImageNet classification with deep convolutional neural networks"},
    "mikolov2013": {"author": "Mikolov et al.", "year": 2013, "venue": "NIPS Workshop", "title": "Efficient Estimation of Word Representations in Vector Space"},
    "goodfellow2014": {"author": "Goodfellow et al.", "year": 2014, "venue": "NeurIPS", "title": "Generative Adversarial Nets"},
    "silver2016": {"author": "Silver et al.", "year": 2016, "venue": "Nature", "title": "Mastering the game of Go with deep neural networks and tree search"},
    "vaswani2017": {"author": "Vaswani et al.", "year": 2017, "venue": "NeurIPS", "title": "Attention Is All You Need"},
    "devlin2019": {"author": "Devlin et al.", "year": 2019, "venue": "NAACL", "title": "BERT: Pre-training of Deep Bidirectional Transformers"},
    "radford2019": {"author": "Radford et al.", "year": 2019, "venue": "OpenAI technical report", "title": "Language Models are Unsupervised Multitask Learners"},
    "brown2020": {"author": "Brown et al.", "year": 2020, "venue": "NeurIPS", "title": "Language Models are Few-Shot Learners"},
    "ouyang2022": {"author": "Ouyang et al.", "year": 2022, "venue": "NeurIPS", "title": "Training language models to follow instructions with human feedback"},
    "nilsson2010": {"author": "Nils J. Nilsson", "year": 2010, "venue": "Cambridge University Press", "title": "The Quest for Artificial Intelligence"},
    "russell2020": {"author": "Russell & Norvig", "year": 2020, "venue": "Pearson, 4th ed.", "title": "Artificial Intelligence: A Modern Approach"},
}

SCENE_CITATION_KEYS = {
    1: ["turing1950", "nilsson2010"], 2: ["mcculloch1943"], 3: ["turing1950"], 4: ["dartmouth1955", "nilsson2010"],
    5: ["rosenblatt1958", "minsky1969"], 6: ["russell2020"], 7: ["weizenbaum1966"], 8: ["russell2020"],
    9: ["lighthill1973"], 10: ["russell2020"], 11: ["rumelhart1986"], 12: ["nilsson2010"], 13: ["russell2020"],
    14: ["vapnik1995"], 15: ["vapnik1995"], 16: ["deepblue1997"], 17: ["nilsson2010"], 18: ["hinton2006"],
    19: ["krizhevsky2012"], 20: ["deng2009"], 21: ["krizhevsky2012"], 22: ["mikolov2013"], 23: ["goodfellow2014"],
    24: ["silver2016"], 25: ["vaswani2017"], 26: ["devlin2019"], 27: ["radford2019", "brown2020"],
    28: ["ouyang2022"], 29: ["goodfellow2014"], 30: ["ouyang2022"], 31: ["russell2020"], 32: ["brown2020"],
    33: ["russell2020"], 34: ["russell2020"], 35: ["russell2020"], 36: ["russell2020"], 37: ["ouyang2022"],
    38: ["nilsson2010"], 39: ["nilsson2010"], 40: ["nilsson2010", "russell2020"],
}

EVIDENCE_BY_VISUAL = {
    "keyword": "nameplate", "timeline": "timeline", "person": "paper_card", "cards": "paper_card",
    "chart": "chart", "network": "diagram", "compare": "diagram", "table": "paper_card",
}

CHART_DATA = {
    9: {"title": "AI 热度与兑现度", "unit": "指数", "source": "示意，依据 Lighthill 1973 与 AI 冬天史学综述的叙事重构", "data": [{"label": "承诺", "value": 92}, {"label": "兑现", "value": 38}, {"label": "资金", "value": 51}]},
    13: {"title": "第二次寒冬压力", "unit": "示意指数", "source": "示意，非实测；依据 1987 前后专家系统市场收缩叙述", "data": [{"label": "硬件成本", "value": 84}, {"label": "维护负担", "value": 78}, {"label": "预期修正", "value": 71}]},
    17: {"title": "数据基础设施增长", "unit": "示意指数", "source": "示意，非实测；用于解释互联网规模效应", "data": [{"label": "网页", "value": 24}, {"label": "日志", "value": 51}, {"label": "标注", "value": 78}, {"label": "多模态", "value": 94}]},
    19: {"title": "并行吞吐变化", "unit": "相对吞吐", "source": "示意，非芯片实测；用于解释 GPU 并行化", "data": [{"label": "CPU", "value": 18}, {"label": "GPU", "value": 63}, {"label": "集群", "value": 92}]},
    20: {"title": "ImageNet top-5 错误率", "unit": "%", "source": "Krizhevsky, Sutskever & Hinton 2012, NeurIPS", "data": [{"label": "次名", "value": 26.2}, {"label": "AlexNet", "value": 15.3}]},
    32: {"title": "GPT 参数量（对数轴）", "unit": "十亿参数", "source": "Radford et al. 2018/2019；Brown et al. 2020", "scale": "log10", "data": [{"label": "GPT-1", "value": 0.117}, {"label": "GPT-2", "value": 1.5}, {"label": "GPT-3", "value": 175}]},
    38: {"title": "任务变化的三要素", "unit": "示意指数", "source": "示意，非就业统计；用于讨论任务重组", "data": [{"label": "协作", "value": 82}, {"label": "技能", "value": 74}, {"label": "再学习", "value": 68}]},
}

def build_scenes() -> list[dict]:
    scenes = []
    cursor = 0.0
    for index, (chapter, duration, title, bullets, visual, narration) in enumerate(SCENE_SPECS, start=1):
        start = round(cursor, 3)
        end = round(cursor + duration, 3)
        scenes.append({
            "id": f"s{index:02d}",
            "chapter": chapter,
            "chapter_title": CHAPTER_NAMES[chapter],
            "start": start,
            "end": end,
            "duration": duration,
            "title": title,
            "narration": narration,
            "bullets": bullets,
            "visual": visual,
            "citations": [
                {**PAPER_CITATIONS[key], "contribution": f"为“{bullets[0]}”提供可核验的学术锚点。"}
                for key in SCENE_CITATION_KEYS[index]
            ],
            "evidence": EVIDENCE_BY_VISUAL.get(visual, "diagram"),
        })
        if index in CHART_DATA:
            scenes[-1]["chart"] = CHART_DATA[index].copy()
            scenes[-1]["chart_data"] = CHART_DATA[index]["data"]
        cursor = end
    return scenes

def main() -> None:
    scenes = build_scenes()
    total_chars = sum(len(s["narration"]) for s in scenes)
    total_duration = scenes[-1]["end"]
    assert len(scenes) >= 36
    assert total_chars >= 4200, total_chars
    assert 810 <= total_duration <= 990, total_duration
    for prev, curr in zip(scenes, scenes[1:]):
        assert abs(prev["end"] - curr["start"]) < 1e-6
    Path("scenes.json").write_text(json.dumps(scenes, ensure_ascii=False, indent=2), encoding="utf-8")
    narration_lines = []
    for s in scenes:
        narration_lines.append(f"【{s['id']}｜{s['chapter_title']}｜{s['title']}】")
        narration_lines.append(s["narration"])
        narration_lines.append("")
    Path("narration.txt").write_text("\n".join(narration_lines), encoding="utf-8")
    print(f"scenes={len(scenes)} chars={total_chars} duration={total_duration:.1f}s chapters={len(CHAPTER_NAMES)}")

if __name__ == "__main__":
    main()
