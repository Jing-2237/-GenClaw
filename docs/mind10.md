# 从地图到真实地点图像 · 10 题交接

**[打开地图到实景看板](https://jing-2237.github.io/-GenClaw/mindbench/)** · [主评 CSV](https://jing-2237.github.io/-GenClaw/mindbench/scores.csv) · [复评 CSV](https://jing-2237.github.io/-GenClaw/mindbench/repeat.csv)

这一轮研究地点识别、检索与视角还原。10 道题来自 [Mind-Brush 地图子集](https://huggingface.co/datasets/PicoTrex/Mind-Brush/tree/233808bf7ee79cf9024c8448a5a34a5e68139608/7_Map-to-View)。先读[方法与局限](../mind10/protocol.md)、[逐题结果](../mind10/analysis.md)、[主评](../mind10/scores.csv)、[复评](../mind10/repeat.csv)和[实景照片署名](../mind10/refs.json)。完整地图及原始成片在单独的 MindBench-10.zip，解压后从 index.html 进入。

**主评和独立复评都通过了 2/10 题，共满足 19/30 项。** 9 张图能认出目标地点。仅巨石阵和卢浮宫满足各自的三项要求。这个结果适用于这批抽样、检索和替代模型。没有测试纯文本对照或 SVG。地图带地名标签，不能把第一项理解成通用地理定位准确率。

## 复核步骤

与其余实验相同，仓库根目录位于工作区的 work/repro，完整数据解压到工作区的 outputs/MindBench-10。Python 3.12、Pillow、Playwright、Chromium、requests、beautifulsoup4。下面的命令从仓库根目录运行。

```shell
python -m pip install -r requirements.txt beautifulsoup4 requests
python -m playwright install chromium
python -m mind10.restore
python -m mind10.verify
```

restore 使用固定版 JSONL 重新抽样并恢复匿名地图，依据已选照片的来源链接校验 SHA-256。若图片在上游发生变化，使用交付压缩包内原件。verify 使用解压后的 10 份成片、主评分及复评分，验证哈希、检查项、图片加载、页面跳转和小屏幕适配，同时重建离线 ZIP。没有成片时仍可运行 python -m mind10.gallery 查看空缺状态。

## 从头测一遍

1. 在另一工作目录执行 python -m mind10.experiment maps。仅把 maps/ 交给独立定位会话，隔离带地名的文件路径、答案和本次预测。将地标、朝向、地图证据、拟检索词和场景描述保存成 location.json。此次冻结记录见[定位输出](../mind10/location.json)。
2. 实际检索程序为 mind10.references、mind10.gather、mind10.angles。先根据预测选择相应地标页面，再提取公开许可的 Commons 图片，筛选实景候选并目检机位。补充关键词与来源文件写在 angles.py 中。网页顺序会随时间改变，gather.py 里的索引仅代表本次候选位置。重放本次参考时用 restore，避免因网页更新选错图片。
3. mind10.choose 将冻结的图片和视线描述组织为最终输入。以 prompts.json 每一条完整文字和唯一同名 refs/*.jpg 各调一次内置图像工具，保存为 generated/题号.png。原始工具由会话提供，命令行不模拟生图。回执为 .png.json，含 id、arm、prompt、backend、reference、call_ms、source_id 和 completed。工具不提供固定快照或可复用随机种子。
4. 成片齐全后运行 python -m mind10.experiment judge。脚本只读取固定版作者评分器中的系统文本，不执行远程 Python。把 work/mind10rating 中的系统文本、各题检查项、生成图和可用的基准参考文件交给两个互不可见的评分会话，分别写 primary.json 和 second.json。键为 m05 等题号，值包含等长的 results 布尔数组和 reasons 说明数组。执行 python -m mind10.experiment collect 再运行 python -m mind10.gallery。评分器要求与本次替代模型的区别见实验协议。verify 的验收值针对已交付批次，若未来两轮评审产生分歧，需保留分歧而非改分。

本次评测没有将地图或检索照片推送到代码仓库。交付包中照片的署名、许可链接和来源全部保留。
