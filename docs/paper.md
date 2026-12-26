# GenClaw 评测考据与实现对照

**下列四表摘录自 [GenClaw v2 原文](https://arxiv.org/abs/2605.30248v2)，均为作者报告值。** 每表保留 GenClaw 的全部指标和若干可比基线。题量按公开数据核对，打分规则按基准作者的论文和脚本还原。GenClaw 未发布这四张表的逐题生成文件、工具调用记录及完整评测配置，无法从上游仓库独立重算论文分数。

## 论文系统和可运行实现

[论文 §3、§4.1](https://arxiv.org/html/2605.30248v2#S3) 将生成分为理解与检索、可执行画布、图像生成与检查三层。实验主代理为 **Claude-Opus-4.6**，默认图像模型为 **Gemini-3.1-Flash-Image**。[上游发布说明](https://github.com/yejy53/GenClaw/blob/beaf18ad6d9e01fbba91183bec2612e7da75e66f/README.md) 将可运行代码的范围列为复杂构图、文字渲染和世界知识生成。本次核对固定在提交 `beaf18ad6d9e01fbba91183bec2612e7da75e66f`。

| 环节 | 固定提交中能核实的行为 | 对复现的影响 |
|---|---|---|
| 模型 | [配置样例](https://github.com/yejy53/GenClaw/blob/beaf18ad6d9e01fbba91183bec2612e7da75e66f/config.example.yaml) 主代理及默认子模型用 `gpt-5.5`，可单配代码模型。图像模型为 `gemini-3.1-flash-image-preview`，[提供方配置](https://github.com/yejy53/GenClaw/blob/beaf18ad6d9e01fbba91183bec2612e7da75e66f/src/cc_genclaw/tools/_image_gen/providers.yaml) 走 OpenAI 兼容的聊天接口 | 按样例运行会更换论文主代理。论文没有指明图像接口的精确快照，须记录实际模型标识和服务日期 |
| 路由 | [运行入口](https://github.com/yejy53/GenClaw/blob/beaf18ad6d9e01fbba91183bec2612e7da75e66f/src/cc_genclaw/runtime/agent_runner.py) 初始化感知和工具。[系统提示](https://github.com/yejy53/GenClaw/blob/beaf18ad6d9e01fbba91183bec2612e7da75e66f/src/cc_genclaw/prompts/system.md) 允许简单任务直接 `t2i`，复杂任务按需调用推理、检索、画布和 `vlm_review` | 逐题保存 `trace.jsonl`，区分走过代码画布、直接出图和失败回退。内部复核与外部基准裁判分开 |
| 复杂场景 | [场景工具](https://github.com/yejy53/GenClaw/blob/beaf18ad6d9e01fbba91183bec2612e7da75e66f/src/cc_genclaw/tools/_code_scene_draft/core.py) 生成 SVG，经 [Playwright / Chromium](https://github.com/yejy53/GenClaw/blob/beaf18ad6d9e01fbba91183bec2612e7da75e66f/src/cc_genclaw/tools/_code_scene_draft/render.py) 渲染成 PNG，默认自审，判为 FAIL 时最多修改三轮。代理再把草图交给 `i2i` 写实化 | [完成检查](https://github.com/yejy53/GenClaw/blob/beaf18ad6d9e01fbba91183bec2612e7da75e66f/src/cc_genclaw/runtime/completion_guard.py) 将场景草图视为中间结果。对最终图评分，另存草图诊断物体在哪一步丢失 |
| 长文字 | [文字管线](https://github.com/yejy53/GenClaw/blob/beaf18ad6d9e01fbba91183bec2612e7da75e66f/src/cc_genclaw/tools/_code_text_draft/pipelines.py) 的 `pure_code` 可直接排版，`layered` 在生成背景上叠加 HTML 文字，`embedded_svg` 提供继续写实化的参考图 | 前两种可直接交付，第三种按[工具说明](https://github.com/yejy53/GenClaw/blob/beaf18ad6d9e01fbba91183bec2612e7da75e66f/src/cc_genclaw/prompts/tool_cards/code_text_draft.yaml) 再经 `format_prompt → i2i`。额外重绘会改变 OCR 结果 |
| 图片编辑 | [论文 §3.3](https://arxiv.org/html/2605.30248v2#S3.SS3) 描述 SAM 3 分割、遮挡补全和可编辑图层。[默认工具表](https://github.com/yejy53/GenClaw/blob/beaf18ad6d9e01fbba91183bec2612e7da75e66f/src/cc_genclaw/tools/__init__.py) 未注册这套分层操作，[i2i](https://github.com/yejy53/GenClaw/blob/beaf18ad6d9e01fbba91183bec2612e7da75e66f/src/cc_genclaw/tools/i2i.py) 接收主图、提示及可选参考图，没有单独的 mask 参数 | 普通 `i2i` 可测编辑基线。文字工具的 `layered` 仅合成背景和文字，无法据此认定复现了论文表 3 的分层保护 |
| 知识与推理 | [系统提示](https://github.com/yejy53/GenClaw/blob/beaf18ad6d9e01fbba91183bec2612e7da75e66f/src/cc_genclaw/prompts/system.md) 支持 `reason`、`search` 及多图参考，检索依赖 Tavily。搜不到图时可凭事实描述走 `t2i` | 记录查询、时间、命中网址、选图和回退。论文 §4.2.3 的 Python、Canvas、Three.js 物理示例属于定性展示，默认工具表也未单列物理模拟器 |

## 1. GenEval++ · 复杂构图

[GenClaw 表 1、§4.2.1](https://arxiv.org/html/2605.30248v2#S3.T1) 对应参考文献 [61] 的 [Echo-4o §4.1](https://arxiv.org/html/2508.09987v1#S4.SS1)。三套近名基准的分数不能横向替换。

| 基准 | 题量与判法 |
|---|---|
| [GenEval 原版](https://arxiv.org/html/2310.11513v1) | 553 题，6 类，原实验每题 4 图，[官方实现](https://github.com/djghosh13/geneval) 用目标检测等自动判别 |
| [GenEval++，本表所用](https://github.com/yejy53/Echo-4o/blob/28f36d76558e5f53b9deceda78bf025ef0d0ea24/Eval.md) | 280 题，7 类各 40。GPT-4.1 对每张图给 0 或 1 |
| [GenEval 2](https://github.com/facebookresearch/GenEval2) | 800 题，按原子视觉问题做 VQA，Soft-TIFA 报告算术或几何均值 |

| 模型 | 数量 | 颜色 | 颜色/数量 | 颜色/位置 | 位置/数量 | 位置/大小 | 多物计数 | 总分 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| GPT-Image-1.5 | 0.950 | 0.850 | 0.775 | 0.500 | 0.600 | 0.775 | 0.800 | 0.750 |
| Gemini-3.1 Flash-Image | 0.850 | 0.850 | 0.800 | 0.750 | 0.675 | 0.725 | 0.775 | 0.775 |
| Mind-Brush | 0.700 | 0.775 | 0.775 | 0.750 | 0.850 | 0.775 | 0.850 | 0.782 |
| **GenClaw** | **0.950** | **0.875** | **0.825** | **0.850** | **0.925** | **0.825** | **0.900** | **0.878** |

公开的 [TXT 提示](https://github.com/yejy53/Echo-4o/blob/28f36d76558e5f53b9deceda78bf025ef0d0ea24/test_scripts/Geneval%2B%2B.txt) 与 [JSONL 元数据](https://github.com/yejy53/Echo-4o/blob/28f36d76558e5f53b9deceda78bf025ef0d0ea24/test_scripts/Geneval%2B%2B.jsonl) 逐行一致。[评测脚本](https://github.com/yejy53/Echo-4o/blob/28f36d76558e5f53b9deceda78bf025ef0d0ea24/test_scripts/Eval-gpt-4.1-geneval%2B%2B.py) 按行读取 `1.jpg` 到 `280.jpg`，转 RGB 并重编码 JPEG，连同原提示和由 `include/exclude` 生成的检查清单发给 `gpt-4.1`，温度 0。所有条件都满足且画面为单幅、连贯的自然照片才得 1。风格化草图或拼贴即使计数正确也无法通过。缺图记 0，裁判三次尝试均失败记 −1，两者都进入分母且不算通过。

按类别核算时，脚本对七类准确率取宏平均。按表中七项重算，GenClaw 得到 6.150 ÷ 7 = 0.878571…，脚本四位输出应为 0.8786，常规三位四舍五入为 0.879。表格保留论文的 **0.878**。缺少逐题结果和原始汇总代码，无法判定差异原因。

## 2. LongText-Bench · 中英文排字

[GenClaw 表 2、§4.2.2](https://arxiv.org/html/2605.30248v2#S4.T2) 分语言报告官方文字指标。英文与 Seedream 4.5 同分，中文相差 0.001，论文未给重复试验的波动范围。

| 模型 | 英文 | 中文 |
|---|---:|---:|
| X-Omni | 0.900 | 0.814 |
| Qwen-Image | 0.943 | 0.946 |
| Gemini-3.0 Pro-Image | 0.981 | 0.949 |
| Seedream 4.5 | 0.989 | 0.987 |
| **GenClaw** | **0.989** | **0.988** |

[X-Omni 附录 A](https://arxiv.org/html/2507.22058v1#A1) 描述 8 类场景。[发布数据](https://huggingface.co/datasets/X-Omni/LongText-Bench/tree/429e30e9c1e0dea535038ae4238ea6ec42823098) 的英文、中文 JSONL **各 160 条**。[官方运行说明](https://github.com/X-Omni-Team/X-Omni/blob/2b8237bb3789638c290eeda3e83ed81bd3652c3b/README.md#L79-L100) 要求每题生成 4 张，按 `{prompt_id}_{repeat_id}.png` 保存。完整双语共 1,280 张，需按语种分开，单次抽样须另标。

[OCR 脚本](https://github.com/X-Omni-Team/X-Omni/blob/2b8237bb3789638c290eeda3e83ed81bd3652c3b/textbench/evaluate_text_reward.py) 使用 `Qwen/Qwen2.5-VL-7B-Instruct` 读图。[汇总脚本](https://github.com/X-Omni-Team/X-Omni/blob/2b8237bb3789638c290eeda3e83ed81bd3652c3b/textbench/summary_scores.py) 清理标点后，英文转小写、按词计数，中文按字符计数。每张图对目标和识别结果取带重复次数的交集，各图匹配数之和除以目标总数。长文本对总分影响更大。目标为“乾清门”而 OCR 为“门清乾外”时，仍可匹配 3/3。此分数无法单独保证顺序、无多字或版面质量。脚本按现有结果汇总，必须同时检查缺图数。

## 3. ImgEdit · 编辑完成度与保留程度

[GenClaw 表 3、§4.2.4](https://arxiv.org/html/2605.30248v2#S4.T3) 以 VLM-Score 衡量编辑效果，以 PSNR 和 SSIM 衡量保护程度。GenClaw 两项保留指标最高，但 VLM-Score 低于表中三种基线。复制原图可得到很高的保留分，仍可能完全没有执行指令。

| 模型 | VLM-Score | PSNR，dB | SSIM |
|---|---:|---:|---:|
| FLUX.1 Kontext | 3.43 | 19.59 | 0.592 |
| Qwen-Image-Edit | 3.70 | 17.64 | 0.526 |
| CoCoEdit | 3.79 | 19.13 | 0.555 |
| FLUX.2 Klein 9B | 4.33 | 22.50 | 0.695 |
| Gemini-3.1 Flash | 4.51 | 20.19 | 0.583 |
| GPT-Image-1.5 | 4.69 | 16.36 | 0.433 |
| **GenClaw** | **4.29** | **27.87** | **0.718** |

**三种分母必须分开。** [ImgEdit 原论文 v1 §4.1–4.2](https://arxiv.org/html/2505.20275v1#S4) 的 Basic-Edit 文字写 734 例。核对[官方 Basic 文件](https://github.com/PKU-YuanGroup/ImgEdit/tree/b79848168744c8db8389086d01fe3def1758aa45/Benchmark/Basic) 和 [CoCoEdit 发布数据](https://huggingface.co/datasets/wyh6666/GEditBench_ImgEditBench_with_mask/tree/35434fda9af1db75f78901f7d2cbd028f7dad377/imgedit) 后，两份元数据均为 **737** 条，按键匹配的指令、原图相对路径一致。图像来源为 [ImgEdit Benchmark.tar](https://huggingface.co/datasets/sysuyy/ImgEdit/blob/main/Benchmark.tar)。以下为按公开类别筛选的候选数，实际有效数还受图像和裁判返回影响。

| 用途 | 题量 | 判法 |
|---|---:|---|
| ImgEdit Basic 全集 | 737 | 9 类。官方 `basic_bench.py` 将原图、编辑图和分任务模板送给 GPT-4o，指令、编辑质量、细节各 1–5 分，后两项上限为指令分。后处理先平均每题可解析的整数，再按类平均，两步均保留两位，未统一规定最后如何合成单一总分 |
| [CoCoEdit 表 2、§4.1](https://arxiv.org/html/2602.14068v1#S3.T2) 的 VLM 类别 | 520 | 排除 style 100、extract 117，保留 add。原文裁判为 Qwen2.5-VL-72B |
| [CoCoEdit 像素脚本](https://huggingface.co/datasets/wyh6666/GEditBench_ImgEditBench_with_mask/blob/35434fda9af1db75f78901f7d2cbd028f7dad377/imgedit/run_psnr_score.py) | 425 | 再排除 add 95。剩 adjust、background、replace、remove、action、compose 共 6 类 |

GenClaw 明确说像素比较沿用 CoCoEdit 掩码。其表 3 的 FLUX.1 Kontext、Qwen-Image-Edit、CoCoEdit 三行与 CoCoEdit 表 2 相应数值在展示精度上相符。**GenClaw 没有写明自己的 VLM 型号、评测子集和类别权重。** 采用官方 GPT-4o 全集或采用 CoCoEdit 七类时，都应标注选择，保留逐类结果。

**SSIM 的代码差异。** 上述像素脚本按灰度值大于 128 二值化 mask，必要时最近邻缩放，background 类反转。编辑图以双线性插值对齐原图。PSNR 在选区计算归一化 RGB 的均方误差，每图折算为分贝后平均，零误差记 100，空选区忽略。SSIM 逐通道调用 `structural_similarity`，传入 `mask`，但 [scikit-image 0.25.2 源码](https://github.com/scikit-image/scikit-image/blob/v0.25.2/skimage/metrics/_structural_similarity.py#L149-L255) 未使用这个参数，实际对整图去掉窗口边界后求均值。因此应区分“公开脚本 SSIM”和另行实现的“掩码内 SSIM”。现有证据不足以判断论文的 0.718 来自哪种实现。

## 4. Mind-Bench · 检索与推理

[GenClaw 表 4、§4.2.5](https://arxiv.org/html/2605.30248v2#S4.T4) 的前五列为知识题，后五列为推理题。其十类均值为 0.568，按原文显示为 0.57。地图理解 GU 一项低于 Nano Banana Pro。

| 模型 | SE | 天气 | MC | IP | WK | SL | 诗词 | 生活 | GU | 数学 | 总分 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Nano Banana Pro | 0.52 | 0.24 | 0.20 | 0.04 | 0.52 | 0.60 | 0.72 | 0.28 | 0.44 | 0.28 | 0.38 |
| Mind-Brush | 0.54 | 0.16 | 0.62 | 0.18 | 0.40 | 0.26 | 0.54 | 0.10 | 0.16 | 0.14 | 0.31 |
| **GenClaw** | **0.64** | **0.44** | **0.66** | **0.32** | **0.64** | **0.78** | **0.90** | **0.38** | **0.32** | **0.60** | **0.57** |

[Mind-Brush §4、附录表 7](https://arxiv.org/html/2602.01756v1#S4) 与[数据文件](https://huggingface.co/datasets/PicoTrex/Mind-Brush/tree/233808bf7ee79cf9024c8448a5a34a5e68139608) 共 500 题，每类 50。SE 指特定事件，MC 指电影角色，IP 指相关产品或形象，WK 指世界知识，SL 指科学逻辑，GU 指地图到实景。按上表顺序映射到 `Type` 数字前缀 **1、2、3、4、5、9、10、6、7、8**。其中 6、7、8 是 150 道图生图，其他 350 道为文生图。各类的 ID 重复，必须用 `(Type, ID)` 定位。

生成阶段只输入 `Prompt` 和题目指定的 `Image_Name`。将 `Checklist` 与 `World_Knowledge` 留给独立评测，防止泄题。[原评测脚本](https://github.com/PicoTrex/Mind-Brush/blob/b62980b8b599a901824445c36e02e4e2e6f0d880/eval.py) 使用 `gemini-3-pro-preview`，温度 0，输入生成图、检查清单和可选参考图。严格准确率 CSA 要求清单非空且每项通过才记 1。气温允许 ±3°C，区间两端分别判断。脚本扫描已有文件，复现时应核对缺失题、无参考图及调用失败数。

## 如何判断与论文的距离

- **先核对输入与分母。** 保存数据版本、题号、每题计划生成量、完成量和有效裁判量。抽样或只生成一张的结果单独列出。
- **再核对生成过程。** 固定模型与预算，记录分辨率、采样设置、最大轮数、失败重试、选图规则、检索快照及最终交付图。GenClaw v2 未逐基准公开这些细节或统计不确定性。[论文 §5](https://arxiv.org/html/2605.30248v2#S5) 还指出写实化依赖强图像模型，多轮推理增加成本，代码本身也可能画错。
- **最后核对因果解释。** 表 1 中 GenClaw 与 Gemini-3.1 Flash-Image 的报告总分相差 0.103。要估计 SVG 的独立贡献，可用同一批题、同一生成器和相同候选预算，配对比较直接生成、仅改写提示、SVG 加图生图，并记录草图正确但终图失败的题数。原表没有提供这组受控消融。
