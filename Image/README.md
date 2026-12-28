# Image · 论文与实验目录

[打开全部看板](https://jing-2237.github.io/-GenClaw/image/) · [项目清单](catalog.json) · [复现记录模板](template/README.md)

| 论文 | 实验与资料 | 看板 |
| --- | --- | --- |
| [Pictor-27B](pictor-27b/) | [自训 SFT 与官方权重](pictor-27b/code/)、[四模型结果](pictor-27b/results/)、[复算工具](pictor-27b/analysis/)、[样图](pictor-27b/images/) | [GenEval2 与 DPG](https://jing-2237.github.io/-GenClaw/image/pictor-27b/) |
| [GenClaw](../README.md) | [论文原表与实现差异](../docs/paper.md)、[交接说明](../docs/handoff.md)、[原看板发布方法](../webdash/README.md) | [ImgEdit](https://jing-2237.github.io/-GenClaw/) · [GenEval++](https://jing-2237.github.io/-GenClaw/geneval/) · [Mind-Bench](https://jing-2237.github.io/-GenClaw/mindbench/) |

GenClaw 的代码和数据保留在原路径。新论文放在 `Image/<slug>/`，一篇论文使用一个稳定的英文短名。在同一篇论文下追加实验时，可按日期或实验编号区分各批次，保留旧结果和协议。

## 新增一篇论文

从仓库根目录运行，Python 3.8 及以上即可预览。请替换示例标题和链接。

```bash
python Image/new_paper.py example-2026 --name "Example" --title "Example Paper" --paper "https://example.org/paper" --tag "文生图" --tag "评测"
```

1. 确认短名和元信息，在同一条命令末尾添加 `--create`。脚本会写入模板和目录，并将项目登记到 [catalog.json](catalog.json)。已有短名不会被覆盖。
2. 在项目 README 记录来源、固定版本、实验协议、结果和复算命令。提交前检查数据和图像能否公开，去除凭据、内部地址与个人信息。模型权重及大体量原始文件可用下载说明、版本号与哈希记录。
3. 添加 `web/index.html` 后，更新清单中的 `summary`、`status` 和 `links`。例如 `[{"label":"实验看板","href":"example-2026/"}]`。链接基于线上 `image/` 目录解析。未发布的看板保留空列表，避免产生失效链接。
4. 在本页和[仓库首页](../README.md)的表格中补充论文入口。检查版本差异与数据出处，再分别更新主分支和 Pages 分支。

| 子目录 | 建议内容 |
| --- | --- |
| `code/` | 训练、推理、渲染与评测脚本，附依赖、配置和操作说明 |
| `analysis/` | 从逐题数据生成结果表、验证分数及检查缺失项的工具 |
| `data/` | 公开输入、逐题索引、字段定义、训练记录 |
| `results/` | 实测主表、分组结果、配对区间和异常样本 |
| `images/` | 可公开的同题图像，标明抽样和文件命名规则 |
| `web/` | 静态看板入口及自带资源。构建时整目录复制，内部引用使用相对路径 |

## 构建与发布

在 `main` 中维护代码、数据和清单，`gh-pages` 中存放构建后的站点。首次在本地准备发布目录时，可用以下命令。已有发布工作树时，直接使用该路径并检查远端更新。

```bash
git fetch origin gh-pages
git worktree add --track -b gh-pages ../pages origin/gh-pages
python Image/build.py --output ../pages/image
git -C ../pages status --short
python -m http.server 8000 --bind 127.0.0.1 --directory ../pages
```

在浏览器打开 [本地总览](http://127.0.0.1:8000/image/)，检查入口、图像、下载和旧看板链接。发布目录使用小写 `image/`，仓库源码目录使用大写 `Image/`。确认主分支的相应代码和数据已提交后，单独核对并发布站点变更。

```bash
git -C ../pages add -- image
git -C ../pages diff --cached --stat
git -C ../pages commit -m "Update image reproduction dashboards"
git -C ../pages push origin gh-pages
```

封面图均来自仓库中的已有实验。GenClaw 的三张封面为原看板 geneval/thumbs/B/ 下 ge-005、ge-006 和 ge-009 的缩略图。Pictor 的封面选自本批图片。看板代码和导出程序分开保存，构建只读取公开目录，不访问模型服务。
