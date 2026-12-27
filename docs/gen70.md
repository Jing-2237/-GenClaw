# 70 题四组文生图实验交接

**[看 70 题四组对照](https://jing-2237.github.io/-GenClaw/geneval/)** · [只看 14 道日常题](https://jing-2237.github.io/-GenClaw/geneval/#daily) · [下载网页评分 CSV](https://jing-2237.github.io/-GenClaw/geneval/scores.csv)

这轮实验把“改写一次提示”和“先画布局”拆成两条路径，进一步观察对草图做几何检查有没有帮助。上一轮 GenEval++ 七题里，时钟中心在渲染后移到中线另一侧。因此检查以浏览器最终画布为准。上次的七道题未入样。

先读[实验协议](../gen70/protocol.md)，再看[全题单](../gen70/cases.json)、[四组实际请求文本](../gen70/prompts.json)与[生成程序](../gen70/drafts.py)。本次的题目抽样、原始元数据核验、草图渲染、自动检查、匿名化、统计和报告生成都可离线复核。完整实验包保留原始 PNG 与交互页面。网页上的 280 张成片使用原尺寸 WebP，网页 CSV 同时列出评分原图与展示文件的 SHA-256。

## 主要结果

**本轮逐题改写文字的 B 组通过率最高。** A 原始指令通过 55/70（78.6%），B 文字改写通过 69/70（98.6%）。B 对 A 有 15 胜、54 平、1 负，提升 20.0 个百分点，分层重抽的 95% 区间为 +10.0 至 +30.0 个百分点，六组比较经 Holm 校正后 p = 0.00208。C 初始草图、D 检查后草图均为 45/70（64.3%）。D 对 C 各有 3 胜、3 负，另有 64 平，差值区间为 −7.1 至 +7.1 个百分点。

| 原题 | A / B / C / D | 从主评记录能看到什么 |
|---|---|---|
| ge-042　上方两只棒球手套，下方三头牛 | 0 / 1 / 0 / 0 | B 把手套挂在牧场横梁上，牛在下方草地。A 的手套悬空，C、D 两部分视角或背景断开。 |
| ge-179　两张长椅、两本书、三匹斑马 | 1 / 1 / 0 / 0 | 四组数量都对。C、D 的斑马姿势和条纹近乎重复，主评判为拼贴。几何检查没有解决自然度问题。 |
| ge-238　上方大笔记本电脑，下方小飞机 | 1 / 0 / 0 / 1 | 这是 B 唯一未通过的题，窗框错位并出现两条天际线。D 保留了大小关系和清晰的飞机结构。 |
| ge-277　五只猫 | 1 / 1 / 0 / 1 | C、D 草图完全相同，成片和主评却有差别。第二次评审又判 C 通过，不能把此题的 D 胜归因于几何修正。 |

**解释边界。** 本地用内置图像工具和 Codex 匿名评审。B 逐题扩写场景，C、D 使用原文、统一说明和 576 × 432 的 SVG 渲染图，图像入口、画幅和措辞都可能影响结果。B 对 C 的差距无法单独归因于代码。D 在 64 题修改了几何布局，6 题沿用原稿，全部独立出图。D 只检查成图前的间距、边界和尺度，未运行完整的模型视觉审稿。每组每题仅有一张入选，重抽区间没有计入模型重采样与评审差异。额外随机复评 14 题，二元判定一致 51/56。图集的“日常题”是另一组按语义选的 14 题，全部从文字生成，没有实拍原图。

**中断与恢复。** 首次会话中断时，130 张成片有可核实的请求回执。另有 7 个同一时段的工具输出无法可靠匹配题号和组别，全部排除。按冻结清单补齐余下 150 项，最终 280 个单元各收录一张有回执的图。无法从 280 张推断实际请求总数、费用或跨会话模型快照的一致性。

解压 `GenClaw-70.zip`，打开 `GenClaw-70/index.html`。可搜索上述题号，在“日常题”筛选中浏览更常见的场景。点击草图打开 SVG 源码，展开题末的提示词与清单。仓库内的[配对报告](../gen70/analysis.md)、[完整精度统计](../gen70/pairs.json)、[逐图表格](../gen70/scores.csv)、[主评](../gen70/scores.json)、[复评](../gen70/repeat.json)、[哈希与盲评编号](../gen70/inventory.json)和[几何检查记录](../gen70/sketch/audit.json)可单独查看。表格中的图片与 SVG 路径以解压后的 `GenClaw-70/` 为根目录。

## 工作目录与依赖

以下命令以当前 Git 仓库根目录为工作目录。使用仓库 requirements.txt 和 Playwright Chromium。首次需要拉取锁定的 GenClaw 子模块、安装依赖及浏览器。复用已有环境时可以直接执行生成和复核命令。没有本地 GPU 要求。

```shell
git submodule update --init --recursive
python -m pip install -r requirements.txt
python -m playwright install chromium
python -m gen70.sample
python -m gen70.drafts --out runs/gen70-review/sketch
```

首次读取数据时 benches/genevalpp.py 下载固定 Git 提交的三个文件并检查哈希。工作区已有 data/genevalpp 缓存时直接使用。冻结抽样由 gen70.sample 生成，改动种子就不能继续沿用当前参数、提示与分数。

- gen70/plans.py、shapes.py 为逐题手写的布局与图元，按提示文字编制。drafts.py 调用固定版本的 GenClaw SVG 解析、HTML 模板与浏览器。默认输出目录为仓库上两级的 outputs/GenClaw-70，使用 --out 重新渲染到新目录可避免覆盖主结果。
- 默认文件布局为工作根下 work/repro/（仓库）和 outputs/GenClaw-70/（实验包内容）。gen70/prepare.py、gallery.py 和 drafts.py 的默认路径按这个布局定义。在独立机器上，可将仓库放在 work/repro，解压图集到同级结构。
- 内置生图由会话工具调度。工作站脚本无法在终端直接启动该工具。按 prompts.json 的每题每组逐张提交，不拼图。A、B 无参考图，C、D 分别附上 sketch/C 或 sketch/D 中的同名 PNG。请求时不传种子或引用历史图。每张输出存到 images/组名/题号.png。相邻 .png.json 是请求回执，包含题号、组别、请求文本、工具标记、参考图相对路径、耗时与源文件标识。原生 CLI 不具备重建模型随机样本的能力。
- 运行 python -m gen70.prepare --freeze 可重建 prompts.json 及匿名评审副本。仅对保留完整图片和回执的实验包执行。只重建匿名文件时可省略 --freeze。blind 函数使用逐题私有排列创建 runs/gen70blind/xNNk.jpg 及相应预览。仅将独立序号 k 对应的图片和题目交给一名评审，避免同时看到同题四组。输入没有分组字段。
- 四个主评文件按 runs/gen70blind/ratings1.json 到 ratings4.json 保存，键为匿名编号，值带 correct、reason、realism。重新收集时执行 python -m gen70.analysis。使用已交付的分数复算请执行下方命令，不需要重新判分或收费调用。

```shell
python -m gen70.analysis --replay
python -m gen70.gallery
python -m gen70.rescore
```

最后一条默认只盘点图片，检查清单以未经改写的题目为准。若有独立授权并配置 JUDGE_API_KEY 与 JUDGE_BASE_URL，加入 --execute --limit 1 才触发首次真实 GPT-4.1 请求。显式加 --execute 且不指定 limit 会依次处理全部待评图片，可能产生费用。可断点重跑，结果单列 official-rescore.json，保留本地原判分。不能仅靠换判官就声称复现论文完整模型。

## 复核建议

先按组核对 70 个 PNG、70 个哈希及 70 个判定。用交互页的分歧筛选核查典型失败。区分题目语义、草图对象造型、几何定位、最终渲染和判官边界。D 只在成图前检查几何条件，未检查写实材质、遮挡常识与物体类别。逐组通过率之外，应查看同题胜负与区间，且每类仅有 10 题。

## 完整性校验与复评

执行 `python -m gen70.check` 独立检查 280 个成片的哈希、提示、回执和评分，核对 140 份草图与 SVG，验证配对计数。在有完整原始工作目录时，`python -m gen70.replicate` 使用固定随机数抽取每类两题并打乱顺序，读取二评会话提供的 `runs/gen70repeat/review.json`。只拿到解压包时，`python -m gen70.analysis --replay` 读取随包提供的 `scores.json` 和 `repeat.json`，重算主评与复评之间的差异。复评不修改分数。
