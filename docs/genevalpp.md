# GenEval++ 复现说明

[GenClaw v2 §4.1、表 1](https://arxiv.org/html/2605.30248v2#S4.SS1) 引用的文献 [61] 是 Echo-4o。[Echo-4o §4.1 和图 4](https://arxiv.org/html/2508.09987v1#S4.SS1) 将 GenEval++ 定义为 7 类、每类 40 条、共 280 条指令，使用 GPT-4.1 判断多个条件是否同时满足。作者同时发布了普通 GenEval 的检测器评测，两套题目和评分器相互独立。[作者评测指南](https://github.com/yejy53/Echo-4o/blob/28f36d76558e5f53b9deceda78bf025ef0d0ea24/Eval.md#L27-L72)

## 下载与抽样

在仓库根目录、已安装 Pillow 的 Python 环境中运行下面的命令。它们仅下载公开文件、查看题号和运行离线测试，不会调用生成模型或评分模型。

```shell
python -c "from pathlib import Path; from benches.genevalpp import prepare; rows=prepare(Path.cwd()); print([(c['id'], c['category']) for c in rows])"
python -c "from pathlib import Path; from benches.genevalpp import prepare; print(len(prepare(Path.cwd(), 0)))"
python -m unittest discover -s tests -p "test_genevalpp.py" -v
```

首次运行会把下面三份官方文件按原名放入本地 `data/genevalpp/`。上游版本固定为 `yejy53/Echo-4o@28f36d76558e5f53b9deceda78bf025ef0d0ea24`。下载先走 GitHub Raw，失败后通过 GitHub Contents API 读取同一提交。每次均检查文件的 SHA-256 和两份题目文件的逐行对应关系。若手工下载，请保留原始字节和换行符。校验失败时先备份并移走损坏文件，再运行准备命令。

- [Geneval++.txt](https://github.com/yejy53/Echo-4o/blob/28f36d76558e5f53b9deceda78bf025ef0d0ea24/test_scripts/Geneval%2B%2B.txt) 提供生成指令，原文保持不变。
- [Geneval++.jsonl](https://github.com/yejy53/Echo-4o/blob/28f36d76558e5f53b9deceda78bf025ef0d0ea24/test_scripts/Geneval%2B%2B.jsonl) 提供类别、指令、对象和约束。评分清单仅用于判断最终成图。生成草图时应只传入该题可见的指令，以免泄漏评分条件。
- [Eval-gpt-4.1-geneval++.py](https://github.com/yejy53/Echo-4o/blob/28f36d76558e5f53b9deceda78bf025ef0d0ea24/test_scripts/Eval-gpt-4.1-geneval%2B%2B.py#L22-L136) 提供官方系统消息、图像编码、检查清单与请求参数。适配器用 Python 语法树提取系统消息常量，运行时不会导入或执行下载的脚本。

`prepare(root, per_category=k)` 按文件顺序保留每一类的前 k 题，k 为 1 到 40 的整数，0 也代表全量。ID 使用从 1 起算的原始行号，抽样后不重新编号。官方只发布全量题库。本项目的默认 7 题供检查流程，按行截取会受题目原始顺序影响，不能作为论文全量指标。

| 表 1 列 | 官方 tag | 原始行号 | 默认 ID |
|---|---|---|---|
| Count | counting | 241–280 | ge-241 |
| Color | color_attr | 1–40 | ge-001 |
| Color/Count | color_count_attr | 121–160 | ge-121 |
| Color/Pos | color_spatial_attr | 81–120 | ge-081 |
| Pos/Count | spatial_count_attr | 41–80 | ge-041 |
| Pos/Size | size_spatial_attr | 201–240 | ge-201 |
| Multi-Count | multi_object_count_attr | 161–200 | ge-161 |

## 评分与复核

每题提交一张最终成图。函数 `score(root, case, output, judge)` 使用原始指令，结合 `include` 和 `exclude` 生成检查清单。图像经 Pillow 转为 RGB 后以默认 JPEG 参数编码。判官收到官方系统消息、指令、检查清单和该张图。它看不到实验分组、草图、其他候选结果或模型自评。程序要求判官返回 JSON，字段 `correct` 为数字 0 或 1。返回字典保留 `score`、`correct`、`reason`、原始行号 `line` 和 `tag`。

判官模型由外层调用方指定。要与上游设置对齐，使用 `gpt-4.1`，适配器已传入 `temperature=0.0` 和 `max_tokens=200`。判官是远程接口，需要相应访问权限，可能产生费用。每次调用评分函数发出一次判官请求，底层客户端可能重试。换判官时应将结果单列，并记录实际模型标识。普通 GenEval 所需的检测器权重在这里用不到。

原始规则要求类别、计数、颜色、位置及尺寸等适用约束全部正确，且图像要像一张自然、连贯的照片。卡通、线稿、拼贴和多面板图无法通过。因此不宜用此分数评价中间 SVG 的结构正确率。可以另行检查 SVG，再记录结构正确但最终生图失败的比例。

全量评测应对每个实验分组单独统计。每类准确率为通过数除以 40，四舍五入到 4 位小数。总分为七类准确率的算术平均，再保留 4 位小数。分组样本数一致且都有效时，宏平均与所有样本正确率一致。[官方汇总代码](https://github.com/yejy53/Echo-4o/blob/28f36d76558e5f53b9deceda78bf025ef0d0ea24/test_scripts/Eval-gpt-4.1-geneval%2B%2B.py#L151-L199)

上游脚本按原始行号读取 `image/1.jpg` 至 `image/280.jpg`。缺图记 0，连续 3 次评分失败记 −1，两者均进入分母。本适配器直接接收图片路径，缺文件、请求失败或结果无法解析时抛出异常，避免把基础设施故障记为模型错误。请报告每组覆盖率，补齐缺项后再对比全量分数。原始 PNG 会在送评时统一转 JPEG，不要预先重复压缩。

对照实验应固定判官、同一批原始行号和每题候选数量。记录实际调用次数、重试与费用。表 1 报告了 GenClaw 的 0.878 和 Gemini 3.1 Flash Image 的 0.775。这是两套系统的论文结果，不能当成本地运行结果或等预算去除草图的消融结论。[GenClaw 表 1](https://arxiv.org/html/2605.30248v2#S3.T1)
