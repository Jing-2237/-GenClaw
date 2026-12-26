# ImgEdit 单轮编辑的抽样与评测

这套适配器用 [ImgEdit-Bench 官方 Basic 单轮题](https://github.com/PKU-YuanGroup/ImgEdit/tree/b79848168744c8db8389086d01fe3def1758aa45/Benchmark/Basic) 检查指令执行，用 [CoCoEdit 的公开掩码与评分脚本](https://huggingface.co/datasets/wyh6666/GEditBench_ImgEditBench_with_mask/tree/35434fda9af1db75f78901f7d2cbd028f7dad377/imgedit) 检查保留程度。两项要并排看。原样返回输入照片会得到极高的保留分，却没有执行编辑。

## 哪些数字可以比较

[GenClaw §4.2.4、表 3](https://arxiv.org/html/2605.30248#S4.SS2.SSS4) 报告 VLM 4.29、PSNR 27.87 dB、SSIM 0.718，并明确引用 CoCoEdit 的掩码。论文没有给出可逐项核对的测试 ID、裁判快照或完整评分代码。这里可以复现公开题目、ImgEdit 的分类评分模板和 CoCoEdit 脚本的计算。更换编辑后端、裁判或子集后，只在相同配置下比较两组。

| 口径 | 范围 | 报告方法 |
|---|---|---|
| ImgEdit Basic | 9 类，发布的清单共有 737 条 | 每个编辑结果打三个 1–5 分，再按类别汇总 |
| CoCoEdit 论文的 ImgEdit 表 | 列出 7 类，去掉 extract、style | 论文用 Qwen2.5-VL-72B 评估，勿与其他裁判的分数混报 |
| CoCoEdit 像素脚本 | 6 类，再去掉 add，完整清单适用 425 条 | 按可用样本分别平均 PSNR、SSIM，并报告实际分母 |

[ImgEdit 论文 Basic-Edit Suite](https://arxiv.org/html/2505.20275) 写了 734 例，固定版本的 [basic_edit.json](https://github.com/PKU-YuanGroup/ImgEdit/blob/b79848168744c8db8389086d01fe3def1758aa45/Benchmark/Basic/basic_edit.json) 与 [CoCoEdit 的对照表](https://huggingface.co/datasets/wyh6666/GEditBench_ImgEditBench_with_mask/blob/35434fda9af1db75f78901f7d2cbd028f7dad377/imgedit/metafile_imgeditbench.json) 实际都有 737 条，逐条核对过 ID、相对路径、原指令和编辑类型。七类和六类的区别见 [CoCoEdit 论文评测设置及附录表 5](https://arxiv.org/html/2602.14068v1) 与 [公开评分脚本](https://huggingface.co/datasets/wyh6666/GEditBench_ImgEditBench_with_mask/blob/35434fda9af1db75f78901f7d2cbd028f7dad377/imgedit/run_psnr_score.py)。GenClaw 没有逐条说明其采用的筛选，不能从对照数值相近推出使用了相同题集。

## 准备与抽样

在仓库根目录安装项目依赖后执行以下命令。准备数据和计算保留分都不需要模型密钥。

~~~bash
python -c "from pathlib import Path; from benches.imgedit import prepare; print([(x['id'], x['category']) for x in prepare(Path.cwd())])"
python -m unittest discover -s tests -p test_imgedit.py -v
~~~

`prepare(root, per_category=1)` 按原始 JSON 在每类中的出现顺序取前 k 个，再交替输出各类。默认返回下表 9 项。k 可取 1 到 23，受样本最少的 compose 类限制。传 0 选全量。首项抽样适合快速排查，发布顺序可能存在题材偏差。同一幅图对应多条指令，完整清单共有 171 个不同源文件。如需统计区间，建议按源图分组，配对比较相同题目与重复编号。

| 类别 | 发布条数 | 首题 | 可计算保留分 |
|---|---:|---|---|
| add 增加 | 95 | ie-97 | 跳过 |
| replace 替换 | 92 | ie-628 | 是 |
| remove 移除 | 86 | ie-510 | 是 |
| adjust 属性 | 94 | ie-1082 | 是 |
| background 背景 | 94 | ie-281 | 是 |
| action 动作 | 36 | ie-1009 | 是 |
| compose 多项操作 | 23 | ie-1149 | 是 |
| extract 提取 | 117 | ie-450 | 跳过 |
| style 风格 | 100 | ie-673 | 跳过 |

首次运行从官方仓库与 Hugging Face 下载两份 Basic JSON、掩码对照表和约 36.4 MB 的 [singleturn.zip](https://huggingface.co/datasets/wyh6666/GEditBench_ImgEditBench_with_mask/blob/35434fda9af1db75f78901f7d2cbd028f7dad377/imgedit/singleturn.zip)。压缩包本身含源图和掩码。已对照 [ImgEdit 官方 Benchmark.tar](https://huggingface.co/datasets/sysuyy/ImgEdit/blob/f8de753484a2b6bd37f135fd20d308b66b09a523/Benchmark.tar)，清单引用的所有源图逐字节相同，因此无须另下整包。仅解出所选图像和掩码。适配器校验每个下载文件的 SHA-256，缓存完整时可离线准备。

如网络受限，可将上面两份 CoCoEdit 数据文件和官方 [basic_edit.json](https://raw.githubusercontent.com/PKU-YuanGroup/ImgEdit/b79848168744c8db8389086d01fe3def1758aa45/Benchmark/Basic/basic_edit.json)、[prompts.json](https://raw.githubusercontent.com/PKU-YuanGroup/ImgEdit/b79848168744c8db8389086d01fe3def1758aa45/Benchmark/Basic/prompts.json) 按原文件名放入 `data/imgedit/`，再运行准备命令。缓存校验失败时恢复对应原始文件。数据目录已列入 git 忽略规则。

编辑后端只取原始指令和源图。**保留掩码、裁判提示和 CoCoEdit 注释只用于评测**，将它们传给任一生成组都会泄漏评测信息。若 B 组使用位置引导图，只能根据同一输入和指令产生。保存每组实际送入编辑模型的图像和文字，以便核查。

## 指令执行分

`score(root, case, output, judge)` 按 [basic_bench.py](https://github.com/PKU-YuanGroup/ImgEdit/blob/b79848168744c8db8389086d01fe3def1758aa45/Benchmark/Basic/basic_bench.py) 的顺序提交一条用户消息，先放 [按类别选择的官方评分要求](https://github.com/PKU-YuanGroup/ImgEdit/blob/b79848168744c8db8389086d01fe3def1758aa45/Benchmark/Basic/prompts.json)，将占位符替换成原始编辑指令，再依次给出原图、结果图。九类均用两张图，包括模板文字有特殊说法的 style 与 extract。上游脚本指定 GPT-4o。本项目由调用者配置裁判，记录实际模型，使用本地图片路径交给统一接口编码。评分调用可能计费。

三个维度随类别变化。替换类评估指令符合度、视觉自然度、物理与细节完整性。照 [Step 1](https://github.com/PKU-YuanGroup/ImgEdit/blob/b79848168744c8db8389086d01fe3def1758aa45/Benchmark/Basic/step1_get_avgscore.py)，三个整数取算术平均并用 Python 的 round 保留两位。返回 `score`、带原始字段名的 `ratings` 和原文 `raw`。上游解析器能对残缺行直接求均值，本适配器额外要求三项不重复且在 1–5 之间，否则抛错，避免缺项挤高均分。评分提示中有后两项不高于首项的约束，上游脚本没有事后截断，适配器同样保留原分。

照 [Step 2](https://github.com/PKU-YuanGroup/ImgEdit/blob/b79848168744c8db8389086d01fe3def1758aa45/Benchmark/Basic/step2_typescore.py) 分类别分别求均值并保留两位。若进一步汇总，应标明按题目还是按类别加权。不同类别题数不等，两种总体结果可能不同。

## 保留分与计算细节

下面的例子只做本地计算。将输出路径指向确实对应 ie-628 的编辑图片。若要自检，用 `root / case["source"]` 作为输出，两项 SSIM 应为 1，PSNR 按脚本约定为 100 dB。

~~~python
from pathlib import Path
from benches.imgedit import prepare, preservation

root = Path.cwd()
case = next(row for row in prepare(root) if row["id"] == "ie-628")
print(preservation(root, case, root / "runs" / "external" / "ie-628-direct.png"))
~~~

- `psnr` 按上游将原图和结果转 RGB，归一化至 0–1。结果尺寸不符时用 Pillow 双线性缩放到原图宽高，不做平移配准或裁剪。脚本先把原始 uint8 转 float32 除 255，再乘 255 转回 uint8 后缩放。本实现直接缩放 RGB 字节，两者在此等价。灰度掩码以严格大于 128 为真，必要时用最近邻缩放，background 类取反。按真值像素和 RGB 三通道求均方误差，再计算 10 log₁₀(1/MSE)。无有效像素记空值，零误差记 100。
- `ssim` 复现上游脚本**实际得到的全图值**。三通道分别计算，使用 11×11 高斯窗口、标准差 1.5、总体协方差、动态范围 1，再平均。CoCoEdit 代码传入了 mask 参数，但 [scikit-image 0.25.2 源码](https://github.com/scikit-image/scikit-image/blob/v0.25.2/skimage/metrics/_structural_similarity.py#L148-L254) 不读取该参数，只裁掉边缘 5 像素后对全图有效中心求平均。单元测试针对同图用两幅互补掩码核对这一行为。论文所述意图和脚本运行结果要分开理解。
- `ssim_masked` 是额外的局部诊断。只对 11×11 邻域全部落在保留区的中心平均 SSIM 图，避免跨界窗口泄入目标区。没有完整可用窗口时记空值。该分数与论文表格不可直接比较。
- `preserved_fraction` 是保留区像素占比，`valid_windows` 是严格局部 SSIM 使用的窗口数。非空掩码可能仍分错对象，尤其同一源图下的不同编辑指令共用掩码。评分前应查看具体目标是否与掩码对应。

测试代码不请求付费模型。可在本地将结果按原始数字 ID 命名，例如 `628.png`，再按 [CoCoEdit 上游说明](https://github.com/langmanbusi/CoCoEdit#guideline-of-gedit-bench-and-imgedit-bench-with-our-mask-annotation) 运行评分脚本交叉验证。默认抽样仅有 6 条能计算保留分，未适用项返回空值，不补零。
