# GenClaw · 图像生成与真实照片编辑的小规模复现

这个仓库用于回答一个具体问题。给同一个生图后端增加 GenClaw 的规划和执行工具后，**组合约束能否更准确地落在图上，照片编辑能否兼顾指令完成与无关区域保留？** 我们把 [GenClaw v2](https://arxiv.org/html/2605.30248v2) 表 1 的 GenEval++ 和表 3 的 ImgEdit 接到[作者发布的代码](https://github.com/yejy53/GenClaw/tree/beaf18ad6d9e01fbba91183bec2612e7da75e66f)，用小样本先定位失败环节。

**当前状态**　已核对官方题库、实际渲染草图、用两道真题生成 4 张补充样例、复算编辑保留指标并验证推理调用链。样例使用 Codex 内置图像工具和预先写好的 SVG。缺少原配置的模型网关与裁判凭据，尚未获得完整 GenClaw Agent 或论文指定后端的在线分数。默认 32 个成图任务是待执行计划。两道样例的[输入记录](examples/pilot.json)和[实测说明](docs/pilot.md)与正式跑分分开存放。

## 为什么先测这两项

我们想研究从真实照片恢复可编辑代码、修改后再写实化的流程。直接在乾清门上做实验，题目和评分都由研究者自己定义，很难判断结果能否与已有工作比较。因此第一步固定公开输入和验收条件。GenEval++ 让对象数量、颜色及相对位置有明确的对错。ImgEdit 让两个系统拿到同一张照片，能同时观察是否改对和是否破坏背景。

| 路径 | 模型得到什么 | 能回答的问题 |
|---|---|---|
| direct | 原始文字，编辑时另附真实原图 | 共享图像后端本身能做到什么 |
| agent | 相同原始任务，交由固定提交的上游 Agent 选择工具 | 开启规划、草图、审查等工具后，端到端结果如何 |
| draft | 仅生成题。自动写 SVG，渲染后与相同原文一同交给图像后端 | 仅增加自动草图条件后有什么变化 |

agent 可能直接调用 i2i。报告检查真实输入路径，不能仅凭组名认定它使用了代码。公开的草图工具只接收文字，编辑不强制走 draft。论文中描述的 SAM 3 分层、补洞与图层重排没有在此假定为已复现。

## 建议阅读顺序

1. [交接手册](docs/handoff.md) 写明研究目的、环境、网关协议、预算、逐步操作、结果判读及故障恢复。
2. [论文与源码核对](docs/paper.md) 给出四张原表的来源、模型、分母和已知差异。LongText-Bench 和 Mind-Bench 本轮只调研评测协议。
3. [GenEval++ 适配](docs/genevalpp.md) 和 [ImgEdit 适配](docs/imgedit.md) 说明抽样、裁判输入、打分及掩码处理。
4. [两题四图实测记录](docs/pilot.md) 列出这次真正得到的数值、限制和复核方法。

## 第一次运行

推荐 Python 3.12。CPU 即可运行数据、浏览器与打分代码。GitHub 的 Download ZIP 默认没有子模块源码，请递归克隆。

~~~bash
git clone --recurse-submodules https://github.com/Jing-2237/-GenClaw.git genclaw-repro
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

## 代码索引

| 文件 | 责任 |
|---|---|
| [bench.py](bench.py) | 抽题、冻结实验清单、运行、断点恢复、汇总 |
| [backend.py](backend.py) | 上游推理、图片输入审计、预算和裁判网关 |
| [benches/genevalpp.py](benches/genevalpp.py) | 读取 Echo-4o 官方题目和判分提示，输出二元分 |
| [benches/imgedit.py](benches/imgedit.py) | 编辑指令、输入图、类别评分、CoCoEdit 保留指标 |
| [replay.py](replay.py) | 核验 4 张已交接样例，重算像素分或接入在线判官 |
| [tests](tests) | 数据、上游调用链、评分、配对和异常路径 |

上游 GenClaw 以 Git 子模块固定，沿用其 [MIT 许可](https://github.com/yejy53/GenClaw/blob/beaf18ad6d9e01fbba91183bec2612e7da75e66f/LICENSE)。各数据集和模型遵循各自许可，数据在本地按需下载。
