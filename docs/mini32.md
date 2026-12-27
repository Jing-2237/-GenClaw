# GenClaw 小样本实验记录 · 16 道公开题，32 张成片

本轮想验证两件事。把任务画成可执行的布局，再交给图像模型，能否减少组合错误？给真实照片补充要改和要保留的对象，能否在完成编辑的同时少动其他区域？这两件事分别对应未来 Real2Code 的布局验收和局部编辑验收。现阶段还没有训练照片反演模型。

**本轮最可靠的观察是，在 6 道有保留分的编辑题上，加入保护说明后每题的 PSNR 和 SSIM 都上升了。** 九题编辑主评分两组持平。生成引导组少通过一道题，时钟题暴露了代码坐标与渲染坐标不一致的问题。每类只测第一题，模型与论文不同，不能据此判断完整 GenClaw 的效果。

[逐图提示、原始评语、分数和文件哈希](../study/results.json) · [时钟诊断记录](../study/diagnosis.json) · [论文及源码比对](paper.md) · [运行交接](handoff.md)

## 1　主结果

每行独立比较。胜、平、负均从引导组出发。差值先按每对的未显示精度求差，再取均值。

| 任务与计分口径 | 配对数 | 原指令 | 引导 | 引导减原指令 | 胜 / 平 / 负 |
|---|---:|---:|---:|---:|---:|
| GenEval++ 七类通过率 | 7 | 5/7 = 0.7143 | 4/7 = 0.5714 | −1/7 | 0 / 6 / 1 |
| ImgEdit Basic 九类主评，满分 5 | 9 | 4.2222 | 4.2222 | 0.0000 | 2 / 5 / 2 |
| ImgEdit 七类主评，排除提取与风格 | 7 | 4.1429 | 4.0471 | −0.0957 | 0 / 5 / 2 |
| CoCoEdit 保留区 PSNR，dB | 6 | 20.2802 | 22.0618 | +1.7816 | 6 / 0 / 0 |
| CoCoEdit 脚本 SSIM，全图 | 6 | 0.62395 | 0.65648 | +0.03253 | 6 / 0 / 0 |
| 附加诊断，完整位于保留区的窗口 SSIM | 6 | 0.66890 | 0.72792 | +0.05902 | 6 / 0 / 0 |

**对裁判的敏感性。** 第一轮预先指定为主结果，第二轮只做复核。两轮对 14 张生成图的通过与否完全一致。18 张编辑图中，13 张总分一致，54 个分项有 47 个一致。第二轮九类分别为 4.1489 和 4.2600，七类分别为 4.0486 和 4.1443。七类差值在两次评审之间变号，不能声称指令执行能力有稳定增益。两个裁判使用相同模型家族，意见一致也不能排除共同偏差。

**论文参照。** [GenClaw v2 表 1 和表 3](https://arxiv.org/html/2605.30248v2) 的 Gemini-3.1 Flash 到 GenClaw，GenEval++ 从 0.775 到 0.878，编辑 VLM 从 4.51 到 4.29，PSNR 从 20.19 到 27.87，SSIM 从 0.583 到 0.718。原论文的编辑收益也主要体现在保留指标上。本轮只比较本地两组，避免用不同子集、后端或裁判的绝对分数作排名。

## 2　模型和控制变量

| 环节 | 论文或公开基准 | 实际执行 |
|---|---|---|
| 代理与图像模型 | 论文主代理 Claude Opus 4.6，图像模型 Gemini 3.1 Flash Image | 本机无相应网关密钥。Codex 负责规划，所有成片经相同内置图像工具生成。工具未暴露固定模型快照、seed 或统一尺寸控制。无需本地 GPU |
| 直接组 direct | 对照图像模型 | 生成只给原始提示，编辑给原始提示和基准照片 |
| 生成引导组 guided | 公开版允许 SVG 草图、渲染、自审和 i2i | Codex 根据原提示写 7 段固定 SVG 和布局描述，替换草图模型的返回，实际调用固定提交的解析器、draft_scene 和 Chromium。关闭自动自审。图像工具收到原提示、布局补充及 PNG 草图 |
| 编辑引导组 guided | 论文介绍 SAM 3、图层及遮挡处理。固定提交的普通 i2i 没有单独的编辑 mask 参数 | Codex 看基准照片，列出目标、位置、保护对象与光照，再将原图和补充后的原指令交给内置图像工具。未做照片转代码、分层、补洞或像素回贴。评测掩码只用于事后打分 |
| 外部评审 | [GenEval++](https://github.com/yejy53/Echo-4o/blob/28f36d76558e5f53b9deceda78bf025ef0d0ea24/Eval.md) 用 GPT-4.1，[ImgEdit Basic](https://github.com/PKU-YuanGroup/ImgEdit/blob/b79848168744c8db8389086d01fe3def1758aa45/Benchmark/Basic/basic_bench.py) 默认 GPT-4o。GenClaw 未公开表 3 的精确裁判与子集 | 每个基准各开两个没有生成历史的 Codex 会话，按升序和降序分别读相同匿名包。没有提供分组、额外提示、草图、工具轨迹或对方评分。每个会话连续看多题，不能视为两种独立裁判模型 |

### 样本怎样冻结

- 按官方文件原顺序，GenEval++ 280 题每类第一条，ImgEdit Basic 737 题每类第一条。沿用 mini 的 16 个原始 case，原清单里的 direct/agent 在线任务保持独立，本轮替代路线存入 runs/field。此前 2 题预跑与本轮题号有重叠，两批成片的 SHA-256 没有交集。
- 每个题号每组保留首张有效成图。运行中断后沿用能恢复的首张，未落盘的请求按原条件补跑。32 个主输出哈希互不相同，32/32 均有两份判决。这里记录成功出图数，中断期间的底层请求次数无法核实。
- 主评与复核在打分前指定。每个基准单独随机打散，以 s01 等编号供评审。原始组别映射保存在逐题记录的 label 与 arm 字段。生成引导组全为 1448×1086，原指令组更宽，画幅可能泄漏组别。9 对编辑结果的同题输出尺寸一致。
- 两组共享工具，但生成引导同时引入了草图、文字改写、参考图模式和画幅变化，无法从该差值识别 SVG 的独立贡献。规划文字和 SVG 由本次会话写出，脚本可重绘草图，无法离线重现闭源模型采样。

### 评分怎样还原

1. **生成。** [Echo-4o 评测脚本](https://github.com/yejy53/Echo-4o/blob/28f36d76558e5f53b9deceda78bf025ef0d0ea24/test_scripts/Eval-gpt-4.1-geneval%2B%2B.py) 的原系统词、原提示、include/exclude 清单和 RGB 转 JPEG 均逐项核对。14 个 JPEG 与本地使用相同 Pillow 编码的结果逐字节匹配。盲评文件用两个换行合并系统词和用户词，和上游 API 分角色调用有差别。全部约束满足且画面为连贯自然的单幅照片才计 1。
2. **编辑。** [模板](https://github.com/PKU-YuanGroup/ImgEdit/blob/b79848168744c8db8389086d01fe3def1758aa45/Benchmark/Basic/prompts.json) 只填原题。看图顺序为原图、成片，提取和风格转换同样保持双图输入。18 个评分包的文本、原图、成片哈希均已核对。36 份回答均有规定次序的三个 1–5 整数，后两项不高于首项。按[官方第一步](https://github.com/PKU-YuanGroup/ImgEdit/blob/b79848168744c8db8389086d01fe3def1758aa45/Benchmark/Basic/step1_get_avgscore.py) 先逐图求均值并 round 到两位，再按类别等权。七类列只借用 [CoCoEdit 表 2](https://arxiv.org/html/2602.14068v1#S3.T2) 的类别范围。
3. **保留度。** 按 [CoCoEdit 脚本](https://huggingface.co/datasets/wyh6666/GEditBench_ImgEditBench_with_mask/blob/35434fda9af1db75f78901f7d2cbd028f7dad377/imgedit/run_psnr_score.py) 再排除添加类。结果双线性缩放到原始尺寸，灰度掩码大于 128，背景替换类反转。使用 CPU 在两个独立实现上计算。上游副本仅删未使用的 torch 和 torchvision 导入，并将 tqdm 换成原样遍历。12 张图的 PSNR 和 SSIM 共 24 个值与本仓库实现的最大绝对差为 **0.0**。
4. **SSIM 陷阱。** [scikit-image 0.25.2](https://github.com/scikit-image/scikit-image/blob/v0.25.2/skimage/metrics/_structural_similarity.py#L148-L254) 接受额外 mask 参数却不据此筛选均值。脚本的 SSIM 实际覆盖全图有效窗口。我们另对 11×11 均在保留区的窗口求均值，单列为诊断，不混入原指标。

## 3　逐题结果与定位

| 生成 ID | 任务 | 原指令 | 引导 | 两轮复核后的观察 |
|---|---|---:|---:|---|
| ge-001 | 棕色巴士、绿卡车、红滑板 | 1 | 1 | 三种颜色和对象均正确 |
| ge-041 | 左侧三只钟、右侧一只猫 | 1 | 0 | 引导图上方红钟的中心越过中线，详见下节 |
| ge-081 | 左蓝勺、右红沙发 | 0 | 0 | 直接组有拼贴感，引导组勺柄尖端无支撑地立在桌上 |
| ge-121 | 三条白船、一只绿色热狗 | 0 | 0 | 直接组出现绿色餐车，引导组远处多出一条白帆船 |
| ge-161 | 两把球拍、两棵西蓝花、三个球 | 1 | 1 | 两组计数均正确 |
| ge-201 | 大长椅在上，小勺在下 | 1 | 1 | 大小与位置同时通过 |
| ge-241 | 六只钟 | 1 | 1 | 两组均为六只 |

下表每格为原指令 → 引导。空栏表示按上游规则跳过。覆盖率为实际计入 PSNR 的像素占比。

| 编辑 ID | 要求 | 主评 | 复核 | PSNR，dB | 脚本 SSIM | 覆盖率 |
|---|---|---|---|---|---|---:|
| ie-97 | 添加中央吊灯 | 4.00 → 3.67 | 3.00 → 3.67 | — | — | — |
| ie-628 | 巨靴换咖啡杯 | 4.33 → 4.33 | 4.67 → 4.67 | 17.83 → 19.47 | .735 → .742 | 85.9% |
| ie-510 | 移除前景电车 | 4.00 → 4.00 | 4.00 → 4.00 | 18.21 → 19.72 | .492 → .566 | 62.6% |
| ie-1082 | 龟壳表面变光滑 | 4.00 → 4.00 | 4.00 → 4.00 | 21.72 → 22.96 | .398 → .402 | 5.4% |
| ie-281 | 海滩背景变雪山 | 4.00 → 4.00 | 4.00 → 4.00 | 15.56 → 19.70 | .496 → .539 | 10.4% |
| ie-1009 | 人物轻微抬头 | 4.67 → 4.33 | 4.67 → 4.67 | 29.58 → 30.42 | .796 → .826 | 60.7% |
| ie-1149 | 去掉空中礼盒并提亮 | 4.00 → 4.00 | 4.00 → 4.00 | 18.78 → 20.10 | .827 → .863 | 96.3% |
| ie-450 | 提取条纹上衣 | 4.33 → 4.67 | 4.33 → 4.33 | — | — | — |
| ie-673 | 浮世绘风格 | 4.67 → 5.00 | 4.67 → 5.00 | — | — | — |

**三个容易误判的例子。** 吊灯原图中央已有灯，换掉原灯与增加第二盏灯会得到不同理解，保留原题不剔除。龟壳题公开掩码只保留很小一部分背景，龟头、四肢的形变不能靠这项 PSNR 发现。雪山题保留区主要覆盖房子，PSNR 增益最大，约 +4.14 dB。事后去掉这题，剩余五题平均仍提高约 1.31 dB，严格保留区 SSIM 仍提高 0.0284。另要注意礼盒题要求全局提亮，仅用像素一致性会惩罚部分正确修改。

## 4　时钟题的额外实验，独立于 32 张主结果

这道题最值得团队复查。生成提示要求三只钟在左侧。画布宽 1,024，中线为 512。[草图源代码](../study/sketches.py) 中第二只钟的圆心 x=480，外沿已超过中线。[上游画布保护函数](https://github.com/yejy53/GenClaw/blob/beaf18ad6d9e01fbba91183bec2612e7da75e66f/src/cc_genclaw/tools/_code_scene_draft/generate.py#L101-L227) 用图元的局部坐标估计范围，未将父组 translate 应用到这些坐标，路径也只按数字对估计边界。因此局部圆心在 0 的圆会被当作越界，进而扩大 viewBox。本题实际从 0 0 1024 768 改成 −178 −178 1202 1013。

用 [geometry.py](../study/geometry.py) 通过 Chromium 的 getBoundingClientRect 读取最终屏幕坐标。重渲染的原上游草图与主实验用图 SHA-256 相同。下表“完整”包含钟框描边。

| SVG 版本 | 红钟中心 x | 圆心在左 | 完整钟面在左 |
|---|---:|---:|---:|
| 本次编写的输入，未经过上游调整 | 480.0 | 3/3 | 2/3 |
| 实际送给模型的解析后草图 | 555.2 | 2/3 | 1/3 |
| 只把平移和旋转展开成绝对坐标，再过上游 | 482.6 | 3/3 | 2/3 |
| 同时缩小钟面并预留中线边距，再过上游 | 393.4 | 3/3 | 3/3 |

**额外一次出图。** 将最后一行的草图送入相同工具，文字与主实验引导组逐字一致。两名未接触主实验的 Codex 评审按相同 JPEG 与量表都判 1。这是看过失败结果后的诊断，独立存放在 [diagnosis.json](../study/diagnosis.json)。无法固定随机种子，一次修正成功不足以归因。主分仍为 4/7。中线和完整钟面是我们的几何诊断规则，公开量表没有规定必须按这一条数学边界判分。

**可迁移到 Real2Code 的判断。** 将布局检查放在渲染之后。以乾清门为例，可以先测渲染出来的门洞数量、中心轴位置、匾额与屋檐的相对高度。只改一个门扇参数，再检查屏幕上门扇是否变动、其余门洞和匾额边界是否稳定。这样能区分程序修改无效、画布映射失真和写实化偏移。编辑完成度与保留度应分别记录，防止复制原图获得高分。本轮没有用乾清门训练或评测。

## 5　接手复算

### 从现有图片包复算，不调用模型

代码和评审记录在 Git，原始生成 PNG 另随 GenClaw-mini32.zip 交付。包根目录下有 direct、guided、geometry、results.json、diagnosis.json、scores.csv 和 index.html。为避免重发题库，压缩包不带 ImgEdit 原图和掩码。本机交付的已展开网页另含原图与掩码供研究者核对。若要在另一台机器恢复这些参考图，请用下方命令重建网页。

在仓库根目录，用 Python 3.12 虚拟环境执行。以下假设压缩包解至 runs/field 且没有多套一层目录。也可直接传入解压目录路径。首次 prepare 下载固定版本数据，后续可离线复算。保持 JPEG 编码环境一致，本次为 Pillow 13.0.0、NumPy 2.5.5、scikit-image 0.25.2、SciPy 1.18.1。环境详见 [Windows 快照](windows-tested.txt)。

~~~bash
python -m pip install -r requirements.txt
python bench.py prepare --name mini
python study/evaluate.py replay runs/field
python study/gallery.py runs/field --references
python -m unittest discover -s tests -v
~~~

先校验 32 张 PNG、7 张草图和评审输入哈希，再按记录重新解析 64 份回答，重新计算 12 张适用输出的像素指标。程序遇到换图、清单变更、缺失类别或不成对的记录会中止。回放没有重新询问模型。若出现 JPEG 哈希差异，应先核对 Pillow 与 libjpeg 版本，不应直接删除校验。仅需复核汇总时，在仓库根目录运行下行，不需要图片。

~~~bash
python -c "from study.evaluate import *; print(report(read(ARCHIVE)['rows']))"
~~~

### 使用上游脚本独立核对像素

运行第一个命令会将两组结果按数字 ID 复制到 runs/coco_check，生成仅包含 9 题、路径已对齐的元数据。单独下载并检查上文链接的 CoCoEdit 脚本，原文件 SHA-256 为 3eb65040b1514f478a6ff27620692d9e33ab837d1677c981993e64cbcd6b3abd。把已检查的本地副本放到 runs/coco_check/run_psnr_score.py。CPU 复核可删去三个未使用的 torch、torch.nn.functional、torchvision 导入，把 tqdm 导入行替换为 `tqdm = lambda it, **options: it`。其余代码不改。

~~~bash
python study/coco_check.py export runs/field
cd runs/coco_check
python run_psnr_score.py --results_dir direct
python run_psnr_score.py --results_dir guided
cd ../..
python study/coco_check.py compare runs/field
~~~

### 重绘草图、复现几何诊断

需要递归克隆 GenClaw 子模块和 Chromium。下面两个脚本各写入 runs/redraw/guided/sketch 和 runs/geometry，前者还会写出 7 个引导提示 JSON。草图由本仓库内的固定代码产生。诊断脚本只计算草图几何，不调用任何生图 API。

~~~bash
git submodule update --init --recursive
python -m playwright install chromium --only-shell
python study/sketches.py
python study/geometry.py
~~~

### 重做盲评或切换到基准裁判

人工或独立会话评分时，先运行下面前两行。只把 runs/review/ge 或 ie 中的题包交给评审，保留 runs/field/blind_ge.json 与 blind_ie.json 在评审视野之外。两轮各从头独立评分。若已看过含组别的报告，应另换评审会话。

~~~bash
python study/evaluate.py blind ge runs/review
python study/evaluate.py blind ie runs/review
~~~

把匿名样本名到判决的字典写成 UTF-8 的 ratings_ge1.json、ratings_ge2.json、ratings_ie1.json、ratings_ie2.json，均放在 runs/review。生成值为含 correct 和 reason 的对象，编辑值为按模板含三行整数字段的完整字符串。执行 `python study/evaluate.py collect runs/review` 重新计算并写入 runs/field/results.json。请使用新解压的副本保存新评审。Git 中 study/results.json 是本轮固定回放依据。

若已有可用网关，按[配置说明](handoff.md#配置)设置 JUDGE_BASE_URL、JUDGE_API_KEY 与模型别名。第一条仅检查文件。第二条向指定服务提交图片，最多 14 次生成题与 18 次编辑题裁判请求，会产生费用。编辑题还会发送基准原图。成功记录保存到独立目录，恢复时复用已完成项。这里不重新生成图片，不能同时验证论文的图像后端。

~~~bash
python study/rejudge.py runs/field
python study/rejudge.py runs/field --live --dest runs/judge32-api
~~~

### 更接近原论文的下一轮

在 [交接手册](handoff.md) 的真实模型环境运行原先的 mini 计划。先保留同后端 direct 与公开 Agent 的逐题轨迹。再用同文字 direct 与 draft 检查自动草图的作用。在新题上提前冻结“渲染后检查坐标、必要时只返修一次”的规则，并同时报告首张结果、修订后结果和额外调用成本。真实编辑仍须单列明确的分层实现和同图对照，才有依据讨论代码编辑能否优于看图改写提示。
