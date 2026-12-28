# Pictor-27B · 自训 SFT 与四模型评测

[打开交互看板](https://jing-2237.github.io/-GenClaw/image/pictor-27b/) · [逐题分析](https://jing-2237.github.io/-GenClaw/image/pictor-27b/#cases) · [训练曲线](https://jing-2237.github.io/-GenClaw/image/pictor-27b/#training) · [复现入口](code/) · [数据字典](data/) · [返回论文目录](../)

[Code-based Image Generation: Benchmarking, Baselines, and Improved Rewards](https://arxiv.org/abs/2612.02434) · [上游固定版本 1ce75ed](https://github.com/codeimagegen/codeimagegen/tree/1ce75edf1271b0e80204e1ad295eccc1ea209170) · 2026-12-28 10:36（北京时间）实验快照。

模型根据文字生成 JavaScript，浏览器渲染图片，再由视觉裁判检查指令完成情况。本次从 Qwen3.8-27B 自训一次 SFT，另外评测同一基座、作者发布的 Pictor-27B-SFT 和 Pictor-27B（GRPO-IPR）。没有重新训练 GRPO。

## 主要结果

| 模型 | GenEval2 GM | AM | 有图 / 800 | 仅有图 GM | DPG |
| --- | ---: | ---: | ---: | ---: | ---: |
| Base | 30.91 | 60.31 | 715 | 34.59 | 46.72 |
| **自训 SFT** | **43.63** | **72.57** | **785** | **44.47** | **60.14** |
| 官方 SFT | 43.97 | 72.98 | 785 | 44.81 | 61.67 |
| 官方 GRPO | 49.72 | 77.26 | 786 | 50.61 | 62.81 |

[实测主表](results/metrics.csv) · [95% 配对区间](results/paired_ci.csv) · [出图与内容贡献](results/decomposition.csv) · [能力分组](results/skills.csv) · [数量分组](results/count_by_target.csv) · [生成统计](results/render.csv)

- 自训 SFT 比 Base 高 **12.72 GM**，95% 区间为 [9.64, 15.80]。共同出图题贡献 8.00 分，仅一方出图的题净贡献 4.72 分。代码错误由 85 次降至 15 次，数量分提高 12.81 分。
- 自训减官方 SFT 为 **−0.34 GM**，区间为 [−3.25, 2.57]。两者共同出图的 770 题中，180 题分差超过 50 分，自训领先 88 题，官方领先 92 题。均分接近尚不能证明等效。
- 官方 GRPO 比官方 SFT 高 **5.75 GM**，区间为 [2.85, 8.70]。共同出图题贡献 5.51 分，平均生成长度减少约 472 个 token。物体和数量分分别提高 6.93、4.27 分。动作只涉及 82 题，其增益区间跨零。
- DPG 对应差值为 **+1.14**，区间为 [−0.71, 3.02]。官方 SFT 和 GRPO 分别出现 7、20 次超时。旧版渲染器的实际输出尺寸不统一，详见 [14,260 条逐题记录](data/attempts.csv) 的 dpg_width 列。尚不能确认跨基准一致提升。

同题固定 seed，各生成一次，不择优。GenEval2 的 GM 和 AM 先对每张图的问答软分取几何、算术平均，再按题等权平均。缺图计零，低方差图片保留。DPG 为单图协议，主分剔除 1 道不可评分题后分母为 1,064。差值按未舍入值计算，按提示配对重采样 10,000 次。区间不含重新训练的波动，能力细分未做多重比较校正。

## 同题查看

[第 0350 题](https://jing-2237.github.io/-GenClaw/image/pictor-27b/#sample-geneval2-0350-00) 要求一只棕色火烈鸟、六头奶牛和七只企鹅。以下为单题 GM，不能用单个例子推断排名。

| Base · 0.11 | 自训 SFT · 97.76 | 官方 SFT · 35.57 | 官方 GRPO · 1.66 |
| --- | --- | --- | --- |
| ![Base](images/Base-geneval2-0350-00.png) | ![自训 SFT](images/Reproduced-SFT-geneval2-0350-00.png) | ![官方 SFT](images/Official-SFT-geneval2-0350-00.png) | ![官方 GRPO](images/Official-GRPO-geneval2-0350-00.png) |

[第 0050 题](https://jing-2237.github.io/-GenClaw/image/pictor-27b/#sample-geneval2-0050-00) 中官方 SFT 的数量与木质属性软分超过 97，但“图中有没有狗”只有 0.0123。[第 0450 题](https://jing-2237.github.io/-GenClaw/image/pictor-27b/#sample-geneval2-0450-00) 中自训 SFT 对狮子数量与互动关系失分明显。打开问答可检查单项近零如何拉低 GM。对应的 [800 题分差表](results/case_review.csv) 先列共同出图题，组内按两份 SFT 的 GM 绝对差降序排列。

## 训练与评测范围

[训练设置](code/snapshot/sft.env) · [评测协议](code/snapshot/protocol.json) · [模型、依赖和配置](data/config.json) · [训练 440 个记录点](data/training.csv)

训练采用 35,000 条公开样本、LoRA（64 / 32 / 0.05）、FSDP2、bf16、全局常规批量 32、长度匹配、seed 42。只监督助手程序和 EOS。按 2,400 步调度，在第 2,200 步停止，训练长度 8,192，推理输出上限 12,000。首末各 50 步平均训练损失由 0.4692 降至 0.3704。没有记录验证损失，不能确定最优停止点。

正式训练约 158.43 GPU 小时，全项目监测累计约 218.35 GPU 小时，含失败重试。训练使用单机 8 卡，部分评测在两台各 8 卡的机器上并行。使用约 96 GB 显存的 GPU，评测单卡峰值约 87 GiB，尚未验证 80 GB 的推理配置。

PRISM 出图 2,589 张，仅 96 张完成双项评分，均来自一个类别的 Base 和官方 SFT。WISE 出图 3,769 张，无有效评分。线上评测因账户额度中断，缺失判断不补零。两项都无法支持四模型质量比较。该上游版本未提供完整 GenOlympiad 流程。

## 离线复算与复跑

在本目录运行。基础校验使用 Python 标准库，完整区间复算需要 NumPy。两项均无须原压缩包或 GPU。

```bash
python analysis/verify_public.py
python analysis/verify_public.py --bootstrap
```

[analysis/audit.py](analysis/audit.py) 可从原交接包检查内部文件清单、训练和评分记录，导出 results 中的表格。[analysis/export_public.py](analysis/export_public.py) 导出公开数据，[analysis/gallery.py](analysis/gallery.py) 提取样图并核对哈希。[训练与评测脚本](code/) 使用固定上游版本。公开运行入口为新机器整理，未重新执行 GPU 训练。网站构建见 [Image 目录说明](../README.md)。

本快照仅含 30 个样题的 112 张原始图片及 8 个出图失败位置。未提供逐题模型生成的 JavaScript 正文、完整原图、权重或完整训练语料。程序哈希已保留，另有[原文核验导出工具](code/export_programs.py)。没有将重新编写的程序记作当时的模型输出。
