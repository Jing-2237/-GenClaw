# 交接手册 · 如何完成一次可核对的 GenClaw 实验

若要复查真实的代码编辑，请先读[分层编辑实验和离线复算](layers.md)。它有独立的输入程序、模型素材、分割掩码和报告。下文的在线 direct/agent 流程用于上游公开 Agent，和这次另写的图层合成管线分开运行。

## 背景和目的

团队长期目标是从单张真实照片恢复可执行场景，改写对象和关系，再生成与真实照片一致的结果。现在先做前置验证。如果给定正确的结构提示，图像模型仍会改错数量、遮挡或背景，单纯提高照片反演精度无法解决这些错误。反过来，若结构条件有效，下一步就值得研究如何自动获得这种表示。

本轮把问题拆开。GenEval++ 测试从文字开始构造图像时能否同时满足多条约束。ImgEdit 测试从真实照片做修改时能否兼顾目标和原有内容。两项分别对照相同图像后端。对比对象是每道题的两条生成路径，不跨题库比较绝对值。

研究顺序如下。

1. **先核对论文的测量对象。** [GenClaw §4](https://arxiv.org/html/2605.30248v2#S4) 把复杂构图、文字、图片编辑和世界知识分开报告。本文实现其中与当前研究最直接的两项。其余两项见[评测考据](paper.md)。
2. **验证生成与编辑的工具链。** 同一批公开题目，固定图像后端、输入语义与最终图请求上限，比较直接调用与 Agent。确认 Agent 是否实际使用草图，是否真的读取了指定原图。
3. **隔离草图的作用。** 单独跑生成题的 direct 与 draft，保持最终文字相同。这个差值反映增加自动布局条件的影响，仍包含从纯文本生成切换到参考图生成的影响。若要继续做因果对照，增加同规划器纯文本改写、空白图或错配草图对照。
4. **回到真实照片。** 后续再独立测试由照片反演的程序、人工优质布局和直接编辑。两组编辑必须来自同一张原照，未来编辑动作要在原始程序冻结后抽取。当前方案没有训练 Real2Code 模型，也没有直接测程序可编辑性。

## 接手时先确认的事实

| 资产 | 状态 | 交付位置 |
|---|---|---|
| GenClaw 源码 | 固定 beaf18ad6d9e01fbba91183bec2612e7da75e66f | Git 子模块 upstream/GenClaw |
| 基准题目和编辑图 | 运行时下载并校验，抽样可重建 | data/，不入库 |
| 外部两题四图 | 已生成，含非官方匿名评审和真实像素指标 | [实测记录](pilot.md)，四张 PNG 另行交付 |
| 16 题配对小测 | 32 张首轮有效成片、64 份匿名 AI 评审、上游像素交叉验证及单独的时钟修正实验 | [完整结果与复算命令](mini32.md)，[逐题记录](../study/results.json)，图片另随 GenClaw-mini32.zip 交付 |
| 正式输出与 API 裁判 | 需要接手环境配置后执行 | runs/，不入库 |
| 自动化测试 | 数据、消息、Agent 工具链、重试与汇总 | tests/，对远程调用使用模拟响应 |

这里的 Agent 是作者公开代码在本项目的受控配置。论文中的 VLM 评分与像素指标没有足够信息支持逐位复原。对外请写清题号、每类样本数、模型版本、是否使用公开版路径、裁判名称和分母，避免声称复现整张论文表格。

## 环境

建议使用 Python 3.12、Git、可运行 Playwright Chromium 的隔离机器。依赖下载及推理调用需要网络。浏览器和像素评分可以在 CPU 上运行，使用远端模型时无需本地 GPU。Windows 验证版本在 [windows-tested.txt](windows-tested.txt)，它是已测环境快照，跨平台请优先用 requirements.txt。

~~~bash
git clone --recurse-submodules https://github.com/Jing-2237/-GenClaw.git genclaw-repro
cd genclaw-repro
git submodule update --init --recursive
git -C upstream/GenClaw rev-parse HEAD
python -m venv .venv
~~~

Windows PowerShell 可直接使用虚拟环境解释器，避免激活策略影响。

~~~powershell
$py = ".\.venv\Scripts\python.exe"
& $py -m pip install -r requirements.txt
& $py -m playwright install chromium --only-shell
& $py bench.py prepare --name pair --ids ge-161,ie-628
$env:GC_TEST_BROWSER = "1"
& $py -m unittest discover -s tests -v
~~~

Linux 或 macOS 使用下面的写法。Linux 缺少浏览器系统库时，可在允许安装依赖的容器中改用 playwright install --with-deps chromium。

~~~bash
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m playwright install chromium --only-shell
python bench.py prepare --name pair --ids ge-161,ie-628
GC_TEST_BROWSER=1 python -m unittest discover -s tests -v
~~~

下文用 python 代表虚拟环境解释器。Windows 未激活时把 python 换成 `& $py`。若无法下载 Chromium 而已安装 Edge，可在当前 PowerShell 设置 `$env:GC_CHANNEL="msedge"`。若缺少 .git 目录或源码，请从 Git 递归克隆。下载仓库压缩包通常拿不到子模块。测试中的缓存题库检查会在数据未就绪时跳过，先运行 prepare 再看测试报告。

## 配置

从 [config.example.yaml](../config.example.yaml) 复制为根目录 config.yaml。仅首次执行，避免覆盖已有配置。

~~~powershell
if (-not (Test-Path config.yaml)) { Copy-Item -LiteralPath config.example.yaml -Destination config.yaml }
~~~

Linux 或 macOS 可运行 `cp -n config.example.yaml config.yaml`。密钥只在本机或密钥管理器设置。现有环境变量优先。不要把它们填进示例配置、issue、截图、实验报告或已跟踪文件。

| 配置项 | 需要的能力 |
|---|---|
| OPENAI_BASE_URL / OPENAI_API_KEY | 兼容 OpenAI Chat Completions 的 HTTPS 网关。填写含 /v1 的服务根地址，不再追加 /chat/completions |
| OPENAI_MODEL_NAME | 支持图像理解、工具调用和代码生成的规划模型。论文使用 Claude Opus 4.6，公开配置示例使用另一模型。实际部署名由网关决定 |
| GEMINI_BASE_URL / GEMINI_API_KEY | 可选图像专用地址和令牌。留空时复用上面的网关及令牌 |
| GEMINI_I2I_MODEL_NAME | 同一图像服务需支持零图文生图与单图或多图编辑。论文采用 Gemini 3.1 Flash Image，模板中的 preview 名称只是一个别名示例 |
| JUDGE_BASE_URL / JUDGE_API_KEY | 可选独立判官网关。留空时复用主网关。需要图片输入和文本输出 |
| GENEVALPP_JUDGE / IMGEDIT_JUDGE | 按各基准公开脚本默认设为 gpt-4.1 与 gpt-4o。这些是本仓库所用公开协议，不代表已确定 GenClaw 的每一项内部配置 |

**先确认返回格式。** [上游图片处理器](https://github.com/yejy53/GenClaw/blob/beaf18ad6d9e01fbba91183bec2612e7da75e66f/src/cc_genclaw/tools/_image_gen/core.py#L167-L212) 读取 choices[0].message.content 中形如 `data:image/png;base64,...` 的字符串。只返回下载链接、独立 images 数组或使用其他原生协议的端点不能直接套用。不要仅凭模型名称判断兼容。裁判使用标准 Chat Completions，正常返回文本即可。

## 最小正式实验

### 第一步　生成清单，不调用模型

~~~bash
python bench.py prepare --name pair --ids ge-161,ie-628
python bench.py report --name pair
~~~

核对 runs/pair/manifest.json。必须有 ge-161 与 ie-628，各有 direct、agent 两条记录。每个生成题的 source 为空，编辑题用同一原照。meta 含检查清单、掩码和数据版本，只在评分时读取。模型不会拿到这些评分信息。提前锁定题目可以避免看到结果再挑样本。

### 第二步　调用生成模型

~~~bash
python bench.py run --name pair --live --turns 20 --image-budget 1
~~~

先检验四张图能否生成。此命令会向配置的网关发出请求，包含 benchmark 题面、必要的原照和生成中间产物。每个成图任务最多请求一次图像后端，默认最多 20 轮 Agent 调度。这个限制不等于整个任务只发一次 API 请求，规划、感知、生成 SVG、审查和 SDK 传输层重试都可能产生额外费用。若供应商有预算限额，建议先在服务侧设置。记录账单、时间和所有失败，不挑最好一张。

| 路径 | 实现与预期 |
|---|---|
| direct | 原题直接传入 [generate_image](https://github.com/yejy53/GenClaw/blob/beaf18ad6d9e01fbba91183bec2612e7da75e66f/src/cc_genclaw/tools/_image_gen/core.py#L328-L390)。生成传空列表，编辑传原照绝对路径 |
| agent | [prepare_agent_run → initialize_perception → run_prompt](https://github.com/yejy53/GenClaw/blob/beaf18ad6d9e01fbba91183bec2612e7da75e66f/src/cc_genclaw/runtime/agent_runner.py)。原题不改写后送入入口，内部可改写、推理和审查。按 completion_guard 选择最后一次成功交付的图 |
| draft | [draft_scene](https://github.com/yejy53/GenClaw/blob/beaf18ad6d9e01fbba91183bec2612e7da75e66f/src/cc_genclaw/tools/_code_scene_draft/core.py) 关闭自审，原题写 SVG，草图渲染后以唯一参考图和原题生成。只开放给生成题 |

本仓库将工具名单收窄到任务规划、工具发现、reason、format_prompt、code_scene_draft、t2i、i2i、vlm_review。禁用搜索和长文排版，减少额外信息来源。公开版写入 SVG 后由 Playwright 执行截图，本项目保留画布解析与包装，运行时替换为无脚本、离线、拦截资源请求的静态 SVG 截图。代码生成尝试次数为 1，图片处理器异常重试为 0。Agent 内部仍可能按工具卡进行自审和修订。真实代码依赖运行环境，建议使用隔离目录、最小权限与串行执行。

### 第三步　先算保留指标，再调用裁判

~~~bash
python bench.py score --name pair
python bench.py score --name pair --vlm --live
python bench.py report --name pair
~~~

第一条只计算 ImgEdit 适用题的像素指标，不调用模型。第二条逐张送裁判，预计每个完成项一次。GenEval++ 按题目中的对象、数量、属性、位置和真实感等判 0 或 1。ImgEdit 根据 edit_type 对应三项 1–5 分取平均。第三条随时可从磁盘重新汇总。没有裁判时，报告中宏均显示空缺，不能称为零分。

检查三件事。生成 Agent 是否有实际草图输入。编辑 Agent 是否把题目原图交给图像后端。裁判确认的编辑是否也通过背景检查。若模型只返回原图，PSNR 可达到 100，仍然可能完全没完成编辑。

## 扩展到完整的小样本

~~~bash
python bench.py prepare --name mini
python bench.py run --name mini --live
python bench.py score --name mini
python bench.py score --name mini --vlm --live
~~~

mini 固定两个题库各类别的第一题。GenEval++ 7 题，ImgEdit 9 题，两组共 32 个成图任务。都成功时最多有 32 个结果送裁判，像素指标覆盖 6 类编辑题 × 2 组。pair 与 mini 有题目重叠，换目录会重新生成和付费，不能把这两批直接合并成 36 个独立样本。

下列两个扩展可以单独运行。第一个只改自动草图条件，第二个在编辑题上排除 extract 和 style，方便对照使用七类的 CoCoEdit 报告。后者仍使用指定的 ImgEdit 判官，不能自动与 CoCoEdit 的 Qwen 分数等同。

~~~bash
python bench.py prepare --name svg --bench genevalpp --arms direct,draft
python bench.py prepare --name edit7 --bench imgedit --ids ie-97,ie-628,ie-510,ie-1082,ie-281,ie-1009,ie-1149
~~~

针对新计划，把 run、score、report 的 --name 换成相应名称。--per-category 2 表示每类前两条，--repeats 2 表示同题重复两次，二者意义不同。--per-category 0 选全部公开数据，生成加编辑共 1,017 条，两组一轮就是 2,034 个成图任务，不属于本轮小测。只需某个指定编号时，先确保它包含在 --per-category 范围内。不同重复是独立调用序号，底层没有设置统一 seed 或固定分辨率的参数。

## 验收与故障排查

| 文件 | 如何使用 |
|---|---|
| manifest.json | 固定题号、原始文字、数据路径与摘要、任务顺序，重跑不覆盖不同计划 |
| generator.json / judge.json | 实际配置模型名和清单摘要。供应商实际快照、费用和机器情况请另填实验记录 |
| 每题 generation.json | 检查耗时、最终尺寸、状态、工具顺序、实际图片后端输入及摘要 |
| attempt-*/record.json | 保存每次尝试，避免重试冲掉失败证据。Agent 子目录有 trace.jsonl 和工具产物，直接调用没有完整 Agent trace |
| final.png / judgment.json / preservation.json | 对照最终图、评分和像素指标。原始模型输出仍留在 attempt-* 目录 |
| results.json / report.md | 前者有逐项、分类和配对差值，后者给出分组摘要 |

**汇总原则**　GenEval++ 类内正确率保留四位再取平均。ImgEdit 类内均分保留两位，本项目再以类别等权求宏均，并给出逐样本均值。仅在所有计划题都判分成功后展示该组宏均，避免无效返回被静默排除。按原始题号和重复序号配对，每项指标只保留两边均有效的配对，差值为新路径减 direct。新增区域 SSIM 与公开脚本 SSIM 分开。未标注、未运行或失败都不能编造分数。

- **任务失败。** 程序停止并保存已完成任务。检查具体失败的 attempt 和网关账单。设置不变时可加 --retry-incomplete 重试失败或中断项，成功项按摘要校验后跳过。换模型、改预算、改题库时必须用新目录。重试可能重复计费。报告实际费用时要把历史 attempt 算上。
- **找不到参考图。** 先执行 prepare 补齐缓存，检查源图及掩码摘要。不要把参考图换成先前生成的成图。网络失败可按数据适配文档的固定来源重试，保留文件原始字节。
- **空图、没有 choices 或判官格式错误。** 先核对图像网关能否返回内嵌 data URI，裁判是否支持视觉输入。GenEval++ 判官需要二元 JSON，ImgEdit 需要三行整数分。不要把解析失败手改成通过。
- **有 Agent 结果却没有 SVG。** 先查图片后端的 refs 和 tools。编辑时直接 i2i 是正常路由。分析草图效果应改做生成题的 direct/draft 对照。对照组不得删除自发跳过草图的 agent 样本。
- **背景指标与视觉结论相反。** 检查尺寸、机位和掩码。新物体超出旧物体范围会影响 PSNR。先报告两种 SSIM 和指令分，再检查是否存在整体位移，不得对某一组单独做配准或裁剪。

## 交接记录模板

每批填写一份，保存在对应 runs 目录内。发布前剔除密钥、私有路径、原始请求日志和无再分发许可的图片。

~~~text
日期、执行人、机器及软件环境
项目提交、上游提交、题库版本、计划名称与命令
规划模型、图像模型、判官的实际部署名和供应商快照
每组计划数 / 成图数 / 有效判决数 / 失败及重试数
真实调用次数、账单与时间，草图真正进入后端的题数
GenEval++ 各类准确率和子集宏均，配对胜 / 平 / 负
ImgEdit 分类别得分、像素题数、PSNR、公开与严格区域 SSIM
例题编号、草图是否正确、成图误差、原因假设、需要补做的对照
~~~
