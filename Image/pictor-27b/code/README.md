# Pictor-27B · 训练和评测代码

这次实验从 Qwen3.8-27B 训练 LoRA，并用同一推理协议比较基座、自训 SFT、官方 SFT 和官方 GRPO-IPR。GRPO 使用作者发布的权重。主评测在本地完成 GenEval2 和 DPG-Bench 评分，PRISM、WISE 的在线判断未完成。

## 先看哪些文件

| 文件 | 作用 |
| --- | --- |
| [snapshot/sft.env](snapshot/sft.env) | 正式训练保存的参数。学习率按 2,400 步衰减，第 2,200 步停止，训练长度上限为 8,192。 |
| [snapshot/protocol.json](snapshot/protocol.json) | 上游评测协议原件，包含系统提示、抽样、逐题种子规则和渲染设置。推理最多生成 12,000 个新 token。 |
| [snapshot/run.json](snapshot/run.json) | 从两组评测配置、检查点和合并回执等提取的参数及哈希，去除了机器路径。weights 下的 sha256sums 指权重校验清单本身的摘要。 |
| [run.sh](run.sh) 与 [helpers](helpers/) | 分步下载、训练、合并、推理、渲染、评分及导出。 |
| [snapshot/gallery-hashes.csv](snapshot/gallery-hashes.csv) 与 [export_programs.py](export_programs.py) | 图库 30 道题 × 四个模型的程序指纹、原图指纹和离线源码导出工具。 |

## 找到某张图的生成代码

交接轻量包只带抽样图、状态与程序哈希，没有模型输出的逐题 JavaScript。不能从图片还原当时的源码。拿到原版全量包后，在此目录执行以下命令。仅需 Python 3.8 以上版本，不联网，不加载模型，不执行 JavaScript。

```bash
python3 export_programs.py /path/to/Pictor-Full.zip --check
python3 export_programs.py /path/to/Pictor-Full.zip
```

也可以把 ZIP 路径替换为含有 `runs/eval/` 的解压根目录。工具会核对 [全部尝试记录](../data/attempts.csv) 和图库清单中的 `program_sha256`。只有 120 份文件都匹配，才会新建 `programs/` 并写入例如 `Base-geneval2-0000-00.js.txt` 这样的文本，包含 8 个渲染失败位置。它不会覆盖已有目录。公开前请人工审阅模型生成的文本。

新跑的程序保存到上游工作目录的 `runs/eval/<模型>/programs/<题号>.js`，原始回复位于同级 `raw/`，渲染图位于 `images/`。新跑结果可能与本次哈希不同，请单独建批次保存。

## 在新机器复跑

下列命令以本目录为起点，在独立的 Linux 工作目录运行。需要 Git、uv、Python 3.12、Node.js 22、npm、GCC 11 以上、Chrome 系统依赖及兼容 CUDA 13 的驱动。训练和推理默认使用 8 张 GPU。原批次评测的单卡监测峰值约为 87 GiB，在 80 GB 卡上应先跑小测。模型与中间文件会占用数百 GB 磁盘。模型生成的程序会在浏览器执行，建议使用隔离的非特权工作环境，不要暴露凭据和无关文件。

```bash
set -euo pipefail
export PICTOR_ROOT="$HOME/pictor-work"
git clone https://github.com/codeimagegen/codeimagegen.git "$PICTOR_ROOT"
git -C "$PICTOR_ROOT" switch --detach 1ce75edf1271b0e80204e1ad295eccc1ea209170
bash run.sh setup          # 上游环境和 CPU 测试
bash run.sh models         # 三个发布模型与 GenEval2 裁判，按 revision 下载并校验
bash run.sh data           # 官方 35k 数据、校验和、监督掩码与长度
bash run.sh train-smoke    # 独立目录从第 2 步恢复至第 5 步
bash run.sh train          # 正式训练，再次执行会从完整存档续训
bash run.sh merge          # FP16 合并，逐项检查 LoRA 和 MTP
for model in Base Reproduced-SFT Official-SFT Official-GRPO; do
  bash run.sh eval-smoke "$model"  # 每 100 题取一题，共 15 题
  bash run.sh eval "$model"        # 800 GenEval2 + 700 PRISM，评分仅限 GenEval2
done
bash run.sh summary
```

只评测三份发布权重时可跳过 data 至 merge，循环时删去 Reproduced-SFT。此时直接读取各模型 `runs/eval/<模型>/geneval/scores/`，四模型汇总命令需要等自训模型也完成后再用。

### 可选的 DPG-Bench 与 WISE 出图

```bash
bash run.sh extra-setup
# 若下载脚本打印的模型位置与默认目录不同，按其提示设置 DPG_MPLUG_DIR。
for model in Base Reproduced-SFT Official-SFT Official-GRPO; do
  bash run.sh extra "$model"
done
bash run.sh summary
bash run.sh index
```

- 上游 `runs/eval/summary/` 内的 `measured.csv`、`paired.csv` 对应 GenEval2，`extra.csv`、`extra-paired.csv` 对应 DPG。上游差值按 after 减 before 计算，第三组为官方 SFT 减自训 SFT。阅读本站表格时以其列名的方向为准。
- DPG 使用单图协议与旧版渲染器，实际输出尺寸会变化。保留 mPLUG 兼容补丁，ModelScope 的原下载脚本使用 master，无法保证未来下载的权重逐字节相同。WISE 仅生成图片。
- 完成四模型和四数据集后，index 会在 `runs/evidence/cases.csv` 写出逐题索引。脚本不会发起 PRISM 或 WISE 付费调用。缺失的在线分数保持空缺。

## 来源和边界

[上游固定版本](https://github.com/codeimagegen/codeimagegen/tree/1ce75edf1271b0e80204e1ad295eccc1ea209170) 的训练、推理、渲染和评分实现在独立工作目录使用，见[上游说明](https://github.com/codeimagegen/codeimagegen/blob/1ce75edf1271b0e80204e1ad295eccc1ea209170/docs/RUNNING.md)及 [Apache 2.0 许可](LICENSE.upstream)。训练数据来自 [CodeImageGen/Pictor-SFT-35k](https://huggingface.co/datasets/CodeImageGen/Pictor-SFT-35k)，模型与基准按各自许可获取。

helpers 保留本批交接包中用于核验和统计的 11 份辅助脚本。run.sh 是面向新工作目录整理的入口，省去原机器的任务调度、共享缓存、内存盘和在线评分，DPG 本地评分改为单卡顺序执行。该入口已检查语法与参数对应关系，尚未在新机器上重跑 GPU 流程。这里的公开结果来自原批次。
