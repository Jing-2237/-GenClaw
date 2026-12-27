# 评测看板的发布与核验

[照片编辑 60 对](https://jing-2237.github.io/-GenClaw/) · [四组文生图 70 题](https://jing-2237.github.io/-GenClaw/geneval/) · [地图生图 10 题](https://jing-2237.github.io/-GenClaw/mindbench/)

## 在线与离线查看

- 直接分享题号即可打开指定对照，例如 [ge-044](https://jing-2237.github.io/-GenClaw/geneval/#ge-044) 和 [M24](https://jing-2237.github.io/-GenClaw/mindbench/#m24)。[日常题](https://jing-2237.github.io/-GenClaw/geneval/#daily)是人工标注的 14 题浏览子集。
- [下载 gh-pages 全站 ZIP](https://github.com/Jing-2237/-GenClaw/archive/refs/heads/gh-pages.zip)，完整解压后打开根目录的 `index.html`。约需 671 MB 解压空间。外部论文及照片来源链接仍需联网。
- 看板沿用各实验的评分与评语，不重新调用模型。文生图按题、按组判断，地图生图同时展示整题与单项通过率，照片编辑按三项平均分比较。评分尺度不同，不能合并计算一个总分。

## 文件与溯源

`main` 保存代码、协议与评分记录，`gh-pages` 保存静态站点。构建器读取已经导出的两套实验包，修改原照片编辑页的顶部导航，在两个子目录内写入新看板。既有照片和编辑评分保持原样。地图页保留输入地图、参考 JPEG、生成 PNG 与逐图署名。参考照片的来源和使用许可见[来源表](../mind10/refs.json)。

文生图原始 PNG 保存在完整实验包中。网页大图用 Pillow 按原像素尺寸编码为 WebP，质量 90，方法 4。缩略图和两组 SVG、PNG 草图按原文件复制。网页 CSV 的“结果”指向 WebP，另列评分原图和展示文件各自的 SHA-256。需要精确像素、重评或验证原图时请使用实验包中的 PNG。完整实验包交接见 [GenEval++](../docs/gen70.md) 和 [Mind-Bench](../docs/mind10.md)。两个看板均不分发工具请求回执。

## 从本地实验包更新

在主分支根目录运行。示例假设已将两个完整实验包解压为 `../outputs/GenClaw-70/` 和 `../outputs/MindBench-10/`，其中各有 `index.html` 及同级图片和明细文件。路径可按实际位置调整。用已有的照片编辑看板作为根站点，首次准备发布目录时执行以下命令。

```bash
git fetch origin gh-pages
git worktree add --track -b gh-pages ../pages origin/gh-pages
python -m pip install -r webdash/requirements.txt
python -m playwright install chromium
```

已有发布工作树时直接使用该目录并先检查分支、远端最新提交及本地改动。构建与核验使用 Python 3.12。命令会更新网页文件，发布前可在本地查看。

```bash
python -m webdash.build ../outputs ../pages
python -m webdash.verify ../outputs ../pages
python -m webdash.smoke ../pages
git -C ../pages status --short
```

- `build` 对照原始 PNG 摘要，生成网页大图及 CSV，内嵌原看板数据，渲染结果分析和协议。仅在确认同一批 PNG 已完成转换时可传 `--reuse-webp`。构建器仅复制列出的数据和页面所用图片，不清理旧文件。
- `verify` 逐题比对两个版本的内嵌数据、评分、提示词和明细，对 840 份文生图资源及 30 份地图实验图片做解码、尺寸或字节核对，同时检查内部链接和常见本机路径。预期输出为 A/B/C/D 通过 55/69/45/45，地图 2 题全对、19 项通过。
- `smoke` 使用 Chromium 在电脑和手机尺寸检查导航、题目链接、日常题筛选、图集放大和返回原看板。可用 `--screenshots` 指定已有截图目录。

检查暂存内容后发布。部署完成后对公网地址运行同一套浏览器测试。

```bash
git -C ../pages add -- index.html geneval mindbench
git -C ../pages diff --cached --stat
git -C ../pages commit -m "Update generation dashboards"
git -C ../pages push origin gh-pages
python -m webdash.smoke https://jing-2237.github.io/-GenClaw/
```
