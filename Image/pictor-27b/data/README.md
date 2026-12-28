# Pictor-27B 公开数据字典

这份数据取自北京时间 2026 年 12 月 28 日 10 时 36 分的交接快照。以 `model` 和 `case` 联合定位一次生成。四个模型在每道题使用相同的提示和 seed，每个模型只生成一个程序。缺图与裁判未完成是两种不同状态。

## 离线复算

在本论文目录运行，默认只用 Python 标准库，不需要原始压缩包、模型、GPU 或网络。完整区间复核使用 NumPy，已在 Python 3.8.5 和 NumPy 1.24.4 下验证。

```sh
python analysis/verify_public.py
python analysis/verify_public.py --bootstrap
```

第一条命令检查题号、种子、训练调度、训练吞吐、逐项问答分数和两项主表。第二条在此基础上复核 [128 组配对差值和 95% 区间](../results/paired_ci.csv)，每组按提示重采样 10,000 次。多道问答保留在所属提示中，技能项以对应问答数为分母。区间反映提示之间的差异，不含训练种子间波动。

持有同一快照时，可在新目录重建数据，并与仓库中 [主表](../results/metrics.csv) 和区间表核对。脚本会先核对输入归档的 SHA-256，仅导出本快照已审核的字段。

```sh
python analysis/export_public.py /path/to/Pictor-Handoff.zip --out rebuilt
python analysis/verify_public.py --data rebuilt --bootstrap
```

## [attempts.csv](attempts.csv)

共 14,260 行。每组有 GenEval2 800 题、PRISM 700 题、DPG 1,065 题、WISE 1,000 题。所有分数均为百分制。将空值读作缺失，勿自动补零。

| 字段 | 含义 |
| --- | --- |
| model | Base、Reproduced-SFT、Official-SFT、Official-GRPO |
| benchmark、case、seed | 基准名、含 rollout 后缀的题号、生成种子。不同基准可以复用种子 |
| status | ok 正常出图，blank 低方差图，code_error 代码错误，timeout 最终超时 |
| finish、tokens | stop 正常结束或 length 截断，以及输出 token 数。截断可与代码错误重叠 |
| flagged | True 表示程序被扩展基准的资源使用检查标记。False 表示没有标记 |
| judged | scored 有评分，pending 未完整评分，no_image 未出图，official_unscorable 为 DPG 官方无法评分的题 |
| gm、am | 仅 GenEval2 有值。每题取各问答软分的几何、算术平均，缺图为 0，低方差图正常评分 |
| dpg、dpg_width | DPG 单图最终分与送评图像宽度（像素）。缺图和被标记的程序得 0。未评分时不推算图像尺寸 |
| program_sha256、image_sha256 | 索引中的程序与 PNG 文件内容哈希。无图时图片哈希为空。可用于原始文件到位后的版本核对 |

GenEval2 有效率包含 ok 与 blank，分母为 800。DPG 最终分在剔除 `dpg-0000-00`（partiprompts97）后取 1,064 题的平均值。DPG 有效率以 1,065 题为分母，只计 ok 且未被标记的结果。仅官方 SFT 和官方 GRPO 在剔除题上有图，故这两组的有图计分数分别比实际出图数少一张。

PRISM 与 WISE 仅公开生成和评测进度。PRISM 有 96 张图完成双项打分，全在 affection 类，其余未完整打分的有图题均标为 pending。WISE 尚无有效评分。两项均不发布部分评分的均值或在线裁判原始回复。

## [geneval2.json](geneval2.json)

800 个对象组成的数组。每条含 `case`、`seed`、`prompt`、`atom_count`、`skills`、`vqa_list` 和 `models`。其中 `atom_count` 指提示的组合复杂度，可能与问答数不同。

- `vqa_list[i]` 为第 i 个问答的英文问题和预期答案。对应的 `skills[i]` 取 count、object、attribute、position 或 verb。
- `models[模型名]` 含 status、tokens、gm、am、atoms。图片存在时，`atoms[i]` 保存该问题的百分制软分。少量值会因原裁判的浮点误差略高于 100，保留原始精度。缺图时 atoms 为 null，gm 与 am 为 0。
- 对应真实生成程序与全量图片的哈希见 attempts.csv。问答分数用于分析模型对提示的满足程度，不能直接当作审美评分。

## [training.csv](training.csv) 与 [config.json](config.json)

training.csv 每 5 步记录一行，共 440 行。step、epoch 为累计进度，loss 为该窗口训练损失，grad_norm 和 learning_rate 来自训练器日志。examples、tokens、supervised 分别表示本窗口样本使用次数、非填充 token 和监督 token 的数量。s_per_update 为平均每步秒数，seconds 为该窗口时长，tokens_per_s 和 samples_per_s 分别表示每秒处理的 token 和样本数。首 5 步缺分段计时，计算吞吐时剔除，统计训练总量时保留。没有验证损失记录。

config.json 记录上游提交、发布模型修订号、训练参数、长度分布、合并检查结果、采样设置和裁判版本。primary_rendering 适用于 GenEval2 与 PRISM。DPG 和 WISE 用另一版渲染器，DPG 实际送评图片尺寸不统一。合并与训练语料的哈希来自交接回执，公开数据不含权重或训练集原文。

## 来源与使用范围

- 逐题索引取自交接包 `runs/evidence/cases.csv`，GenEval2 软分取自各模型 `geneval/scores`，DPG 宽度取自 `dpg-mplug-large/answers-0of1.jsonl`。DPG 复核从归档逐题最终分开始。未重新运行图像裁判。
- GenEval2 题目与问答来自 [Pictor 固定提交的评测清单](https://github.com/codeimagegen/codeimagegen/blob/1ce75edf1271b0e80204e1ad295eccc1ea209170/data/eval/endpoint-cases.jsonl)，原始来源为 [facebookresearch/GenEval2](https://github.com/facebookresearch/GenEval2/tree/a6e82d2289e8d418f27f0adee77908b07060eea3)。保留原有题目文本与答案，按题合并四模型测量值。基准材料沿用各自的上游许可。
- 训练长度、吞吐与参数摘要来自 Pictor-SFT-35k 清单、训练日志及 checkpoint-2200 配方回执。参见 [Pictor-SFT-35k](https://huggingface.co/datasets/CodeImageGen/Pictor-SFT-35k) 与 [CodeImageGen](https://github.com/codeimagegen/codeimagegen)。


## [gallery.json](gallery.json) 与[样图](../images/)

沿用交接包的抽样规则，按 [endpoint-cases.jsonl](https://github.com/codeimagegen/codeimagegen/blob/1ce75edf1271b0e80204e1ad295eccc1ea209170/data/eval/endpoint-cases.jsonl) 每 50 题取一题，共 16 条 GenEval2 与 14 条 PRISM-Bench。提示来自对应上游基准，PRISM-Bench 的参考修订号为 e7f45f7c0e85d92952504f3ecd41e5ec67128418。四模型输出均来自这次复现实验。112 张 PNG 原样保留，8 个失败位置不补图。文件名为“模型名-完整题号.png”，通过图片与程序 SHA-256 和 attempts.csv 对应。
