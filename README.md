# Image · 图像生成与编辑论文复现

**[在线浏览所有实验](https://jing-2237.github.io/-GenClaw/image/)** · [论文目录与新增方法](Image/README.md) · [复现模板](Image/template/README.md)

| 论文 | 复现范围 | 数据与代码 | 在线查看 |
| --- | --- | --- | --- |
| [Pictor-27B](https://arxiv.org/abs/2612.02434) | 自训 SFT，对照基座、官方 SFT 与官方 GRPO。已完成 GenEval2 和 DPG 单图评测 | [实验记录](Image/pictor-27b/) · [分析数据](Image/pictor-27b/data/) · [结果表](Image/pictor-27b/results/) · [代码](Image/pictor-27b/code/) | [四模型同题对照](https://jing-2237.github.io/-GenClaw/image/pictor-27b/) |
| [GenClaw v2](https://arxiv.org/abs/2605.30248v2) | 替代模型小样本实验，覆盖构图、照片编辑与地图生图 | [实验说明](docs/handoff.md) · [论文对照](docs/paper.md) | [ImgEdit](https://jing-2237.github.io/-GenClaw/) · [GenEval++](https://jing-2237.github.io/-GenClaw/geneval/) · [Mind-Bench](https://jing-2237.github.io/-GenClaw/mindbench/) |

新论文按项目保存在 [Image/](Image/)。为保持原有命令和分享链接可用，GenClaw 仍使用仓库根目录，以下说明均属于该项目。不同实验采用的生成后端、题目与评分协议各异，分数不可直接混排。

## GenClaw · 图像生成与真实照片编辑

### 在线看板

| 实验 | 逐题查看 | 数据 |
| --- | --- | --- |
| [Mind-Bench 地图生图 · 10 题](https://jing-2237.github.io/-GenClaw/mindbench/) | 地图红箭头、实景参考与来源、生成图、视角判断和三项评分 | [主评](https://jing-2237.github.io/-GenClaw/mindbench/scores.csv) · [复评](https://jing-2237.github.io/-GenClaw/mindbench/repeat.csv) |
| [GenEval++ 四组文生图 · 70 题](https://jing-2237.github.io/-GenClaw/geneval/) | 原始与实际提示词、SVG 草图、四组成片和逐图理由，可单看[日常题](https://jing-2237.github.io/-GenClaw/geneval/#daily) | [280 张评分](https://jing-2237.github.io/-GenClaw/geneval/scores.csv) |
| [ImgEdit 照片编辑 · 60 对](https://jing-2237.github.io/-GenClaw/) | 原图、直接编辑、代码分层编辑、局部素材、掩码和两轮评分 | [配对评分](https://jing-2237.github.io/-GenClaw/scores.csv) |

三项均为替代模型实验，评分规则各异。文生图网页大图为同分辨率 WebP，评分沿用原始 PNG 的记录。[看板发布与离线查看](webdash/README.md)

### 结果与复现

**[Mind-Bench 地图到实景 · 10 题](docs/mind10.md)**　按地图红箭头定位，检索真实照片后生成。9 张图可辨认目标地点，2 张满足完整清单，30 条检查项通过 19 条。采用内置图像工具和两轮 Codex 评审。见[逐题分析](mind10/analysis.md)与[实景参考来源](mind10/refs.json)。

**[GenEval++ 文生图 · 70 题、四组、280 张成片](docs/gen70.md)**　同题比较，原始指令通过 55/70，改写文字通过 69/70，初始草图和几何检查后草图均通过 45/70。使用替代图像后端和 Codex 匿名评审。详见[配对结果](gen70/analysis.md)、[逐图分数和理由](gen70/scores.csv)、[实验协议](gen70/protocol.md)。

**[扩样验证 · 42 张新图，合计 60 对](docs/extend.md)**　新增三类各 14 对。代码组主评 3.69，直接组 3.43，差值 95% 区间 [−0.04, +0.55]，尚不能确认整体编辑优势。保留区 PSNR 在 41/42 对提高，中位数 +6.23 dB。另做 42 对固定素材的掩码控制。见[事先固定的方案](extend/protocol.md)、[分层程序](extend/edits.jsonl)、[逐项评分](extend/results.json)和[配对统计](extend/stats.json)。

**[18 张摄影风格图的配对编辑对照](docs/photos.md)**　沿用上次展示的原图，重新生成 18 张直接编辑和 18 份局部素材，逐题执行代码合成。主评 3.32 → 3.67，代码组 10 胜、3 平、5 负，保留区 PSNR 20.49 → 30.59 dB。改色收益较明显，移除任务双方各胜 4 题。这是使用替代模型的独立实验。可查看[图层代码与提示](photos/edits.jsonl)、[两轮评语与指标](photos/results.json)、[对照页生成器](photos/gallery.py)。

**新实验 · [直接编辑 vs 代码分层编辑](docs/layers.md)**　另选 12 张不同原图，实际执行对象分割、局部补绘、JSONL 图层和程序改色。两轮编辑评分均偏向直接组，主评 3.47 → 3.17。代码组的保留区 PSNR 在 12 对上均提高，平均 17.92 → 26.51 dB。固定同一张补绘素材的 6 题控制实验中，单独启用对象掩码带来 +4.09 dB。另有 3 个风格迁移示例。这是独立实现，使用 SlimSAM 和替代后端。见[图层程序](layers/plans.jsonl)、[合成器](layers/compose.js)、[逐图得分](layers/results.json)。

GenClaw 实验聚焦一个具体问题。给同一个生图后端增加 GenClaw 的规划和执行工具后，**组合约束能否更准确地落在图上，照片编辑能否兼顾指令完成与无关区域保留？** 我们把 [GenClaw v2](https://arxiv.org/html/2605.30248v2) 表 1 的 GenEval++ 和表 3 的 ImgEdit 接到[作者发布的代码](https://github.com/yejy53/GenClaw/tree/beaf18ad6d9e01fbba91183bec2612e7da75e66f)，用小样本先定位失败环节。

**已完成 [16 题、32 张成片的配对小测](docs/mini32.md)。** 引导组在 6 道可计算保留度的编辑题上均提高了 PSNR 和 SSIM。编辑主评分持平，构图少通过一道。时钟题定位到了 SVG 解析后坐标越过中线的问题。另做一次修正草图的诊断，独立于主分。

| 本次实测 | 原始指令 | 引导组 |
|---|---:|---:|
| GenEval++ 通过数 | 5/7 | 4/7 |
| ImgEdit 九类主评 | 4.22 | 4.22 |
| 保留区 PSNR，6 对 | 20.28 dB | 22.06 dB |
| CoCoEdit 脚本 SSIM，6 对 | 0.62395 | 0.65648 |

每个类别只有一道题。因缺少原配置模型网关和裁判凭据，本轮使用 Codex 内置图像工具及两轮匿名 AI 评审。生成引导组使用固定 SVG、上游解析渲染和布局说明，编辑引导组使用看图后补充的编辑与保护指令。没有运行论文的分层编辑系统。下文的 direct/agent 在线计划与本次 direct/guided 实测分开保存。详见[逐图分数及评语](study/results.json)和[额外诊断](study/diagnosis.json)。

### 为什么先测这两项

我们想研究从真实照片恢复可编辑代码、修改后再写实化的流程。直接在乾清门上做实验，题目和评分都由研究者自己定义，很难判断结果能否与已有工作比较。因此第一步固定公开输入和验收条件。GenEval++ 让对象数量、颜色及相对位置有明确的对错。ImgEdit 让两个系统拿到同一张照片，能同时观察是否改对和是否破坏背景。

| 路径 | 模型得到什么 | 能回答的问题 |
|---|---|---|
| direct | 原始文字，编辑时另附真实原图 | 共享图像后端本身能做到什么 |
| agent | 相同原始任务，交由固定提交的上游 Agent 选择工具 | 开启规划、草图、审查等工具后，端到端结果如何 |
| draft | 仅生成题。自动写 SVG，渲染后与相同原文一同交给图像后端 | 仅增加自动草图条件后有什么变化 |

agent 可能直接调用 i2i。报告检查真实输入路径，不能仅凭组名认定它使用了代码。公开的草图工具只接收文字，编辑不强制走 draft。论文中描述的 SAM 3 分层、补洞与图层重排没有在此假定为已复现。

### 建议阅读顺序

1. [交接手册](docs/handoff.md) 写明研究目的、环境、网关协议、预算、逐步操作、结果判读及故障恢复。
2. [论文与源码核对](docs/paper.md) 给出四张原表的来源、模型、分母和已知差异。LongText-Bench 和 Mind-Bench 本轮只调研评测协议。
3. [GenEval++ 适配](docs/genevalpp.md) 和 [ImgEdit 适配](docs/imgedit.md) 说明抽样、裁判输入、打分及掩码处理。
4. [16 题生成与编辑](docs/mini32.md) 中的编辑引导只用了文字。[新一轮分层编辑](docs/layers.md) 单独测量代码执行效果。[早期两题四图](docs/pilot.md) 用于前期验证。

### 第一次运行

推荐 Python 3.12。CPU 即可运行数据、浏览器与打分代码。以下命令会递归克隆主分支及上游子模块，跳过 `gh-pages` 分支的看板图片。

~~~bash
git clone --single-branch --recurse-submodules https://github.com/Jing-2237/-GenClaw.git genclaw-repro
cd genclaw-repro
python -m venv .venv
~~~

激活环境，Windows PowerShell 用 `.\.venv\Scripts\Activate.ps1`，Linux / macOS 用 `source .venv/bin/activate`。下面几步会下载依赖和公开数据，不调用计费模型。

~~~bash
python -m pip install -r requirements.txt
python -m playwright install chromium --only-shell
python bench.py prepare --name pair --ids ge-161,ie-628
python bench.py prepare --name mini
python -m unittest discover -s tests -v
~~~

| 计划 | 题数 | 输出位 | 用途 |
|---|---:|---:|---|
| pair | 1 条生成、1 条编辑 | 4 | 先验证真实网关能出图、传图、审图 |
| mini | 7 条生成、9 条编辑 | 32 | 每个公开类别第一条，direct 与 agent 配对 |

按[配置说明](docs/handoff.md#配置)在根目录创建本地 config.yaml。以下命令中的 `--live` 会访问所配模型，可能计费。先跑 pair，检查结果后再把 pair 改成 mini。不要把密钥、真实数据与运行日志提交到 Git。

~~~bash
python bench.py run --name pair --live
python bench.py score --name pair
python bench.py score --name pair --vlm --live
python bench.py report --name pair
~~~

每次运行查看 `runs/pair/report.md`，逐题结果在 `results.json`。生成与编辑的分数尺度不同，只做同题、同重复序号的配对比较。空白项表示未评或不适用。不要用仅两道题的差值推断总体排名。

### 代码索引

| 文件 | 责任 |
|---|---|
| [bench.py](bench.py) | 抽题、冻结实验清单、运行、断点恢复、汇总 |
| [backend.py](backend.py) | 上游推理、图片输入审计、预算和裁判网关 |
| [benches/genevalpp.py](benches/genevalpp.py) | 读取 Echo-4o 官方题目和判分提示，输出二元分 |
| [benches/imgedit.py](benches/imgedit.py) | 编辑指令、输入图、类别评分、CoCoEdit 保留指标 |
| [replay.py](replay.py) | 核验 4 张已交接样例，重算像素分或接入在线判官 |
| [study/](study) | 32 图重算、API 复评、盲评制包、上游交叉检查、SVG 诊断和离线看图页 |
| [tests](tests) | 数据、上游调用链、评分、配对和异常路径 |

上游 GenClaw 以 Git 子模块固定，沿用其 [MIT 许可](https://github.com/yejy53/GenClaw/blob/beaf18ad6d9e01fbba91183bec2612e7da75e66f/LICENSE)。各数据集和模型遵循各自许可，数据在本地按需下载。
