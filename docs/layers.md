# 直接编辑和代码分层编辑 · 12 道新题

上轮 [mini32](mini32.md) 的编辑组只做看图和改写提示。要验证 Real2Code 最关心的“程序能否限制修改范围”，还需要将计划真正执行到图像上。本轮以 12 张不同的 ImgEdit 输入做配对，另用 3 道风格转换题展示题库的视觉跨度。

**结果有明显的取舍。** 代码组在每一对上都有更高的保留区 PSNR，但两轮匿名评审给直接编辑的平均分都更高。最值得继续研究的是能准确圈定区域的编辑，例如教堂多个穹顶一起改色。对树枝、车窗、毛发和脚下阴影，分割边界和光照错误会抵消保留原图的好处。

[逐图评语与数值](../layers/results.json) · [实际执行的 12 个 JSONL 程序](../layers/plans.jsonl) · [生成素材提示](../layers/plate_prompts.json) · [渲染器](../layers/compose.js) · [输入摘要](../layers/assets.json)

## 论文怎么做，开源到哪一步

[GenClaw v2 §3.2–3.4](https://arxiv.org/html/2605.30248v2#S3.SS3) 把编辑中的代码定位为对画布状态的操作。其方法可按数据流理解。

1. 视觉语言模型看图，结合指令确定对象、位置、前后关系和需要保护的内容。
2. 把对象分到不同图层，用 SAM 3 分割。移开前景会露出原本不可见的区域，因此用图像模型补全。论文没有公布每种任务的具体补洞顺序。
3. 用 JSONL 管理图层、透明度和渲染顺序。移动杯子涉及旧位置的补洞、杯子图层位置变化以及新位置的遮挡关系。改色则可仅更新目标层的属性。
4. 在选定的层或局部掩码内让图像模型完成视觉更新，结合中间记录复核成片。出错后可追踪到理解、布局或合成环节。

论文没有要求先把每一张真实照片完整转写成 SVG、材质或三维几何。原有像素可以作为可编辑层的内容。这一点直接关系到 Real2Code 的起步成本。

核对时[上游公开仓库](https://github.com/yejy53/GenClaw/tree/beaf18ad6d9e01fbba91183bec2612e7da75e66f) 的 HEAD 仍为 beaf18a。[工具注册表](https://github.com/yejy53/GenClaw/blob/beaf18ad6d9e01fbba91183bec2612e7da75e66f/src/cc_genclaw/tools/__init__.py) 有场景和文字草图、i2i 等入口。[i2i 参数](https://github.com/yejy53/GenClaw/blob/beaf18ad6d9e01fbba91183bec2612e7da75e66f/src/cc_genclaw/tools/i2i.py) 没有独立编辑掩码接口。未找到论文这套照片分层编辑的完整入口、JSONL 字段定义或表 3 的逐题轨迹。文字工具中的分层排版也不能直接执行这套照片编辑。

[论文表 3 及 §4.2.4](https://arxiv.org/html/2605.30248v2#S4.T3) 中，Gemini-3.1 Flash 和 GenClaw 的 VLM 分分别为 4.51 和 4.29，PSNR 为 20.19 和 27.87 dB，SSIM 为 0.583 和 0.718。论文强调未编辑区域的一致性，并承认分层仍较初步。本轮只核对趋势，不能跨模型和子集比较绝对分数。

## 我们实际执行了什么

| 环节 | 本轮做法与限制 |
|---|---|
| 样本 | 先看题库缩略图，再按视觉风格和可分层性有目的地选题。移除、替换、背景、改色各 3 题，12 道新题的源图与上轮 9 道编辑题不重复。每题每组保留第一张有效结果。没有在评分后选优 |
| 直接组 | 只有原照片和官方英文指令。12 次内置图像工具编辑，原生输出均为 1254×1254 |
| 代码组 | Codex 根据原图编写每题对象框、局部坐标、图层程序和补绘提示。CPU 运行 [SlimSAM 的 ONNX 框提示版本](https://huggingface.co/Xenova/slimsam-77-uniform/tree/9e3d7e880b079ad052bde5672938fc012177b380/onnx)，替代 SAM 3。图像素材由同一个内置工具独立生成，最终合成使用 JavaScript Canvas 和 Chromium，输出保持原图的 1024×1024 |
| 模型和预算 | 未接入论文的 Claude Opus 4.6、Gemini 3.1 Flash Image、SAM 3 和基准 API 裁判。代码组 9 道题每题一次补绘，3 道改色零生图请求。两组的提示、输入范围、采样和后处理不同，比较的是两条工作流。还做了同素材的掩码开关实验 |
| 辅助程度 | 逐题规划、对象框与修边是本轮 Codex 看图后写的固定参数。蝴蝶分割误收大片草地，改用手写路径。衣裙分割选中了背景，执行反转。小狗、鹿角、车窗与车轮有定制颜色或几何规则。未训练自动反演器。没有用评测掩码生成或挑选结果 |
| 裁判 | 两个未参与生成的独立 Codex 会话。24 张图打散为匿名编号，两轮顺序相反。只提供当前题原图、成片和 [ImgEdit 的任务专用评分模板](https://github.com/PKU-YuanGroup/ImgEdit/blob/b79848168744c8db8389086d01fe3def1758aa45/Benchmark/Basic/prompts.json)。模型家族相同，输出尺寸可暴露分组。第一轮作为主评，第二轮用于复核。两轮 24 张中总分一致 12 张，平均绝对差 0.320 |
| 像素评分 | 官方 [CoCoEdit 掩码与脚本](https://huggingface.co/datasets/wyh6666/GEditBench_ImgEditBench_with_mask/blob/35434fda9af1db75f78901f7d2cbd028f7dad377/imgedit/run_psnr_score.py) 只用在评估阶段。编程组直接复用原图像素，天然更容易保留相同 RGB。直接组还要双线性缩放到原图尺寸。不能仅以像素分判断是否完成任务 |

### 以移除水彩门楼 ie-519 为例

两个框分别选门楼和旗杆，合并分割结果，程序按原图宽高千分比取局部窗口 [130,0,830,932]。图像模型只收到该裁片和补绘提示，生成一个没有门楼的公园入口。JavaScript 把结果缩回原窗口，扩张对象掩码 16 像素，按 5 像素参数柔化边缘，执行下列两层。最底层是原图，上层只有掩码允许的部分可见。

~~~json
[
  {"z":0,"opacity":1,"dx":0,"dy":0,"src":"source"},
  {"z":1,"opacity":1,"dx":0,"dy":0,"src":"plate","mask":"matte"}
]
~~~

这段是本项目实际 JSONL 记录中的 stack 字段。字段名由本项目定义。最上层透明度为 α 时，输出像素按 α × 补绘层 + (1−α) × 原层混合。保留了路灯和花坛，但天空色差暴露了接缝。主评两组都只有 3 分。

| 操作 | 实际图层和模型分工 |
|---|---|
| 移除 | 预测目标掩码，模型补全裁片，程序只覆盖原目标周围 |
| 替换 | 模型在裁片里替换目标，再对新对象分割。将新旧掩码对齐后取并集，避免把长出来的鹿头、枝叶或鸭嘴截断 |
| 换背景 | 模型合成无前景的背景层。代码放入椭圆渐变接触阴影，再按掩码把原主体置顶。没有物理光照模拟 |
| 改色 | 在预测掩码内对原 RGB 执行颜色函数。穹顶使用 7 个框和纵向蓝色渐变。裙子以平滑后的亮度近似保留褶皱。无需调用图像生成模型 |

## 结果

每道题都用三项整数的均值四舍五入到两位，按 [ImgEdit 脚本](https://github.com/PKU-YuanGroup/ImgEdit/blob/b79848168744c8db8389086d01fe3def1758aa45/Benchmark/Basic/step1_get_avgscore.py) 解析。每类 3 题，按题和按类等权在这里一致。主评同时包含指令执行、自然度、物理一致性等维度，不能当作单独的语义正确率。

| 12 对，每项越高越好 | 直接编辑 | 代码分层 | 代码减直接 | 代码胜 / 平 / 负 |
|---|---:|---:|---:|---:|
| 主评，满分 5 | 3.4725 | 3.1658 | −0.3067 | 4 / 3 / 5 |
| 复核，满分 5 | 3.6675 | 3.1100 | −0.5575 | 2 / 1 / 9 |
| PSNR，dB | 17.9226 | 26.5064 | +8.5838 | 12 / 0 / 0 |
| 脚本 SSIM | 0.4700 | 0.6916 | +0.2216 | 12 / 0 / 0 |
| 保留区窗口 SSIM，附加 | 0.5649 | 0.8256 | +0.2607 | 12 / 0 / 0 |
| 保留区 RGB 完全相同比例，附加 | 0.029% | 73.920% | +73.89 个百分点 | 12 / 0 / 0 |

脚本在 scikit-image 0.25.2 下实际返回全图 SSIM，传入的 mask 不参与最终均值。附加保留区指标只统计 11×11 窗口完整落在保留区的中心。[实现细节](imgedit.md)。两组共 24 图，与上游脚本逐图比较 PSNR 和 SSIM 共 48 项，最大绝对误差为 0。float32 和 Python 统计均值有约百万分之一 dB 的差别。

| 类别，组内顺序为直接 → 代码 | 主评 | 复核 | PSNR，dB | 脚本 SSIM |
|---|---|---|---|---|
| 移除 | 3.67 → 3.22 | 3.56 → 3.11 | 18.21 → 24.89 | .518 → .776 |
| 替换 | 3.89 → 4.22 | 4.45 → 4.33 | 19.24 → 23.89 | .543 → .758 |
| 换背景 | 3.00 → 2.33 | 3.67 → 2.22 | 15.19 → 22.96 | .286 → .499 |
| 改色 | 3.33 → 2.89 | 3.00 → 2.78 | 19.05 → 34.28 | .534 → .734 |

| 原题 | 指令简述 | 主评直接 → 代码 | 观察 |
|---|---|---|---|
| ie-480 | 移除手绘蝴蝶 | 4.00 → 4.00 | 天空和花丛接续基本自然 |
| ie-519 | 移除水彩门楼 | 3.00 → 3.00 | 直接组改变行人，代码组天空有矩形色差 |
| ie-504 | 移除秋林房车 | 4.00 → 2.67 | 遮阳棚支架残留，补入的树木过锐 |
| ie-570 | 田园画绵羊换鹿 | 3.67 → 4.33 | 保留了远处田野的笔触，鹿的比例合适 |
| ie-624 | 旧皮箱换盆栽 | 4.00 → 4.33 | 原墙面与砂石较稳定，新叶子略锐 |
| ie-565 | 鳟鱼换橡皮鸭 | 4.00 → 4.00 | 鸭嘴轻微蓝边 |
| ie-243 | 手绘小狗换海滩背景 | 2.00 → 2.33 | 原草地残边和爪子缺口都很明显 |
| ie-241 | 林中鹿换春景 | 4.00 → 2.00 | 鹿角附近残留旧色，蹄子有悬浮感 |
| ie-257 | 沙地越野车换丛林 | 3.00 → 2.67 | 车架空洞仍能看见旧背景 |
| ie-1122 | 红电话亭改蓝 | 4.00 → 2.33 | 首版未启用红漆筛选，玻璃也被染蓝 |
| ie-1107 | 教堂穹顶改蓝色渐变 | 2.00 → 4.00 | 直接组漏掉最高的金顶，代码组改到七处 |
| ie-1140 | 印花连衣裙变纯蓝 | 4.00 → 2.33 | 代码组褶皱和领口不自然 |

### 两处标注问题

在冻结图片后检查公开评分掩码，发现 ie-1140 的白色保留区主要落在应改色的裙身上。ie-243 的掩码与小狗轮廓也明显错位。主表不删题。事后去掉这两题，余下 10 对主评为 3.57 → 3.33，PSNR 20.05 → 30.10 dB，严格保留区 SSIM 0.657 → 0.957。方向没有改变。这是对两个案例的敏感性检查，不能保证其余标注都准确。

### 固定补绘结果，只开关对象掩码

[额外控制实验](../layers/ablation.json) 选择 3 道移除和 3 道替换。每题使用**完全相同的模型返回 PNG、裁片坐标、缩放和底图**。关掉顶层 mask 时，贴回完整矩形。开启时，只按柔化后的对象区域贴回。没有重新请求模型。

| 6 对 | 矩形贴回 | 按掩码贴回 | 差值 |
|---|---:|---:|---:|
| PSNR，dB | 20.304 | 24.392 | +4.089 |
| 全图 SSIM | 0.6045 | 0.7668 | +0.1623 |
| 保留区 SSIM | 0.7061 | 0.9298 | +0.2236 |

三个指标均为 6/6 提升。这个控制能更直接说明限制写入区域对像素保留的帮助。没有给新增矩形方案做语义评分，无法由此推断自然度。背景题去掉前景层会整只移除主体，改色题没有模型裁片，两类未混入这个控制。

**电话亭的程序差错。** 首版把颜色策略写进 stack 内的 tint 字段，筛选分支却从顶层读取，导致红色筛选未执行。已改成明确的可选 red-only 规则。默认 [plans.jsonl](../layers/plans.jsonl) 仍精确重放首版，[booth_fix.jsonl](../layers/booth_fix.jsonl) 才开启红色筛选。修正图恢复了大部分透明玻璃，未重新评分，不替换主成绩。

## 为什么有些图片反复出现

核对[ImgEdit Basic 文件](https://github.com/PKU-YuanGroup/ImgEdit/blob/b79848168744c8db8389086d01fe3def1758aa45/Benchmark/Basic/basic_edit.json) 和固定版本原图，737 道题指向 171 个路径，按文件 SHA-256 去重后有 167 份。照片、插画、手绘风景和渲染图混合，风格标签由本次观察概括，不能保证图像来源或相机真实性。上轮按每类首题抽样，覆盖了任务类型，视觉风格容易集中。

风格迁移的 100 道题来自 5 张底图和 20 种目标风格。另选的 ie-636 水彩人物、ie-710 青蓝技术图、ie-728 半调波普漫画均用官方原指令和一张原图，每题生成一张。三张都放在对照页的“其他风格”，不计入局部编辑均分。技术图中生成的树龄、尺寸等标注完全没有测量依据。若想测非摄影风格的局部编辑，可看主表里的门楼、鱼、羊、小狗、蝴蝶和越野车。

## 从交接包复算

本轮图片存放在 GenClaw-Layers.zip，仓库保存程序、固定输入摘要、评分原文和结果，没有提交模型权重或原始题库照片。以下以仓库根目录为起点，假设图片包解在 runs/layer，一级目录下能看到 direct、code、plates、masks、matte、style、ablation。用 Python 3.12。若用压缩包里的 repo 源码快照，可参考包内 README 的相对路径。

### 1　还原数据、重放判决与图片

~~~bash
python -m pip install -r requirements.txt
python -m playwright install chromium --only-shell
python bench.py prepare --name mini
python layers/score.py replay runs/layer
python layers/prepare.py crops
python layers/audit.py runs/layer
python layers/gallery.py runs/layer --references
~~~

prepare 下载校验过的文件，replay 从本地完整题库归档中取出本轮 12 个源图和评测掩码，重放 48 份匿名回答并重算像素分。首次需要网络取数据，此后可离线。crops 根据本轮程序重建 6 个裁片。audit 校验模型请求、分割图、补绘输入及输出，并核对风格题数、底图数和事后子集。gallery 把本机的原图和评测掩码装入 index.html，双击查看。现场环境为 Chromium 161.0.8219.4、Pillow 13.0.0、NumPy 2.5.5、scikit-image 0.25.2。跨版本 JPEG 解码和 Canvas 输出字节可能不同，应记录差异，勿移除哈希保护。

### 2　执行代码而不重新调用图像模型

~~~bash
python layers/render.py --base runs/layer --out runs/render-check
python layers/ablate.py --base runs/layer --out runs/layer-ablation
python layers/render.py --base runs/layer --program layers/booth_fix.jsonl --out runs/booth-fix
~~~

第一条使用现有掩码和已冻结的补绘素材。当前环境再次渲染后，12 张输出 PNG 与评分图片的哈希逐个一致。第二条移除 6 条程序顶层的 mask，再跑实际合成器和保留度评分。第三条只渲染修正后的电话亭。不要覆盖原保存目录。若想自己改代码，可复制 plans.jsonl 到新文件，例如将 ie-1107 的 blue-gradient 改成 jade-gradient，或改变顶层 opacity，然后用 --program 和 --only ie-1107 指定该文件与题目。对照页的“改代码”页签直接运行同一段 compose.js，无远端调用。

### 3　重新分割或准备一轮新素材

重新分割会写 runs/layer 里的 masks 和 inputs，请先在独立工作副本使用。只有重跑分割才需要额外依赖。下载的两个浮点 ONNX 文件合计约 40 MB，首次按固定版本和 SHA-256 校验，缓存到 runs/sam-cache，使用 CPUExecutionProvider。

~~~bash
python -m pip install -r layers/requirements.txt
python layers/prepare.py sources
python layers/prepare.py targets
~~~

sources 只给 SlimSAM 原图与原图坐标框。targets 使用 [新对象框](../layers/new_objects.json) 分割三张替换结果。两个坐标系均为各自图像边长的千分比，不能互换。原始推理掩码在 masks，经过合并、修边、扩张和羽化的实际图层掩码在 matte。CoCoEdit 的评估文件在 data/imgedit/mask，生成器不读取它们来决定图层。

本次内置图像工具通过会话调用，仓库可以重算和重新合成。若使用另一台图像服务重采样，直接组接收原图和原题，代码组 6 道移除与替换使用 inputs 下的裁片，3 道换背景使用原图，分别使用 [补绘提示](../layers/plate_prompts.json) 记录的文字。保存到 plates/ie-编号.png。新采样不能套用本轮判决或哈希。先核对替换物的位置，按新素材更新 new_objects.json，再重新分割和盲评。

### 4　重新盲评与独立检查

在干净工作副本运行 `python layers/score.py blind runs/review12`。匿名包只有 before.jpg、after.png 和 rubric.txt，真实映射放在 runs/layer/blind.json。请勿向裁判提供映射、编辑参数、评分掩码或他人的分数。两轮原文分别存为 runs/review12/ratings1.json、ratings2.json，键为 s01 到 s24，值为模板要求的英文回答字符串。执行 `python layers/score.py collect runs/review12` 写出本轮新报告。Git 中的 layers/results.json 永远对应原始图片。

交叉核验先执行 `python layers/cross.py export`。在 runs/layer-coco 内单独运行已审阅的 [CoCoEdit 脚本](https://huggingface.co/datasets/wyh6666/GEditBench_ImgEditBench_with_mask/blob/35434fda9af1db75f78901f7d2cbd028f7dad377/imgedit/run_psnr_score.py)，两个参数分别为 --results_dir direct 和 --results_dir code。CPU 版本只删除三个未使用的 Torch 导入和取消进度条，见 [mini32 说明](mini32.md)。同尺寸结果返回 NumPy float32，原 JSON 写出可能失败。本轮只在序列化时为 json.dump 传入 default=float，数值计算未改动。回到项目根目录执行 `python layers/cross.py compare`。

## 对后续 Real2Code 的建议

把同一个程序的不同运行结果放在一起验收。乾清门若只改屋顶颜色，应先检查所有指定屋面是否都完成改色，再检查匾额、斗拱和屋脊有没有被连带改色。若改动会暴露新区域，应把接缝、光照和遮挡单列为验收项。保留分无法替代这些检查，复制原图也能得到极高的 PSNR。后续可把验收分成指令完成、非目标保护、接缝质量与程序可再次修改四项。本轮验证了图层可以执行，并没有证明能自动把任意单张照片逆向转成通用程序。
