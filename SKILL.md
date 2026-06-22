---
name: xiaohongshu-creator
description: 小红书少儿英语外教笔记自动创作（PandaEnglish / LingoAce 品牌）。创作前先确认类型——品牌笔记（认知）或投放笔记（引流留资，含引导点击 / 对比测评 / 上课实景 / 回搜四子类，可结合价格突出性价比）。基于本地爆款知识库参考一条已验证爆款，迁移生成同款风格笔记：产出标题、正文、话题标签，并调用图像 API 生成内容图与封面。配套可增长的爆款知识库（从蒲公英/灰豚/千瓜导出的 xlsx 入库、用 xiaohongshu-cli 抓正文、持续学习更新）。当用户想「写小红书笔记 / 做小红书图文 / 基于爆款生成一篇 / 学某个爆款写一篇 / PandaEnglish 或 LingoAce 外教课种草引流 / 品牌笔记 / 投放笔记 / 对比测评 / 上课实景 / 回搜笔记 / 更新爆款库 / 爆款参考」时使用。是 xiaohongshu-cli（评论运营 / 抓取）技能的创作侧补充。
---

# 小红书自动创作（PandaEnglish / LingoAce）

把「写一篇笔记」做成「**学一条已验证爆款 → 迁移成 PandaEnglish 笔记 → 真出图 → 交付**」的闭环。
**Claude 自己写标题和正文**（你就是写手，不调任何文本 API）；脚本只负责爆款库与图像生成。

## 与 xiaohongshu-cli 的关系

`xiaohongshu-cli` 管运营侧（搜索 / 笔记详情 / 评论 / 点赞）；本技能管创作侧。两者协作：本技能的
`enrich_note.py` 调 `xiaohongshu-cli` 抓爆款正文来丰富知识库。

## 准备

- **图像 API key**（出图必需，与文本 key 不同）：`export APIYI_IMAGE_API_KEY=...`（base 默认 apiyi，模型 gpt-image-2-all）。也可 `gen_image.py --env-file <你自己的 .env>` 复用已有 key。
- **抓爆款正文（可选增强）**：默认**零依赖**——`enrich_note.py` 用 Jina Reader 兜底抓正文（图文笔记效果好）。若装了 `xiaohongshu-cli` 并起了 bridge（Chrome 登录 + 油猴 + `node server.js`），`--via auto` 会优先用它（含互动数、视频笔记更全）。不抓也能只基于标题创作。
- 依赖：Python `requests` + `Pillow`（出图用）；其余脚本仅标准库。

## 创作工作流

> 不必每步都问。先读 [brand.md](references/brand.md) 与 [creation-playbook.md](references/creation-playbook.md)，能从需求推断的就定好默认值往下走，关键分叉（产品 vs 品牌、参考哪条爆款、几张图）再确认。

**0. 先确认创作类型（必做，不可跳过）**：用户没明说就用 `AskUserQuestion` 先问清，再往下走：
- 顶层：**品牌笔记**（认知，不绑产品）还是**投放笔记**（引流留资）？
- 若投放笔记，选 1 个子类：① 引导点击 ② 对比测评 ③ 上课实景 ④ 回搜 —— 各子类的标题公式 / 正文结构 / 配图见 [paid-note-types.md](references/paid-note-types.md)。
- 是否**结合价格突出性价比**（叠加价格模块）。
- 选型见 playbook「创作类型」；投放笔记 CTA 一律是「留电话 / 私信咨询」而非强成交。

**1. 选爆款参考**（本技能的核心）：按主题查库挑 1-3 条同方向高互动爆款 —— 见 [viral-kb.md](references/viral-kb.md) A 节。
```bash
python3 scripts/kb_query.py --category foreign-teacher-english --query "0元 试听 外教" --top 8
```
想学结构 / 钩子且该条没正文，先 `enrich_note.py <note_id>` 抓回（需 cli 在线）。

**2. 拆解爆款要素**：提炼标题公式、开头钩子、正文结构、CTA、标签套路，写进该 note 的 `## 拆解` 段沉淀。

**3. 写标题**：套爆款公式但换成 PandaEnglish 利益点，产出 5 条候选给用户挑（playbook「标题」）。

**4. 写正文**：套爆款结构 + playbook 硬性要求 + brand.md 合规红线；填 PandaEnglish 真实卖点；结尾 3-6 个 `#` 标签。
⚠️ 只学手感不抄内容：竞品品牌名 / 价格 / 专属话术一律剔除，主体换成 PandaEnglish。

**5. 封面**：直接用 apiyi 出**整张图（含标题/亮点/价格/CTA 文字，AI 渲染）**。版式照真实账号：Logo左上 → 大橙标题+副标题 → 真实感 HERO（孩子戴耳机对平板外教窗口开口+墩墩）→ ✅亮点卡 → 价格条 → CTA按钮。**写清 prompt 是关键**——文字逐条引号列出、每条短、要求"清晰准确无错字乱码"，详见 [image-pipeline.md](references/image-pipeline.md)。
> 用 [cover-templates.md](references/cover-templates.md) 的骨架起手，但**锁品牌、变创意**：每篇必换 HERO / 构图 / 标题与CTA措辞 / 亮点 / 场景，避免同质化（严禁照抄上一篇文字）。
```bash
python3 scripts/gen_image.py --mode edit --ratio 3:4 --prompt-file out/run1/cover.txt --out out/run1/cover.png --env-file <.env.local>
```

**6. 内容图**：正文按段拆 → 逐张写 prompt（信息卡的短标签 / 短句也让 AI 渲染）→ 出图（带品牌IP参考保证墩墩一致）。见 image-pipeline.md。
```bash
python3 scripts/gen_image.py --mode edit --ratio 3:4 --prompt-file out/run1/img1.txt --out out/run1/images/img1.png --env-file <.env.local>
```

**7. 交付**：把成品落到当前项目下 `xhs-output/<日期>-<slug>/`：`title.txt`（选定标题）、`copy.md`（正文 + 标签）、`cover.png`、`images/`，并附「参考了哪条爆款（note_id + 标题 + 互动数）」。

## 持续学习爆款库

爆款会过期，定期喂新数据。详见 [viral-kb.md](references/viral-kb.md) B 节。
```bash
python3 scripts/ingest_xlsx.py 新导出.xlsx          # 扩库（去重、保留更高互动数）
python3 scripts/enrich_note.py --from-kb --top 20    # 抓头部正文（需 cli 在线）
python3 scripts/kb_query.py --stats                  # 查库存
```
抓完给每条补 `## 拆解`，把高频套路汇总进 `knowledge-base/_patterns.md`，下次先读它。

## 导航

| 需求 | 读 |
|---|---|
| 品牌事实 / 合规红线 / IP「墩墩」 / 视觉规范 | [references/brand.md](references/brand.md) |
| 产品库（4 个产品 + 自定义） | [references/products.md](references/products.md) |
| 创作类型选择 + 标题 / 正文 / 调性 / emoji / 标签 写法 | [references/creation-playbook.md](references/creation-playbook.md) |
| 投放笔记四子类（引导点击 / 对比测评 / 上课实景 / 回搜）+ 价格模块 + 关键词池 | [references/paid-note-types.md](references/paid-note-types.md) |
| 内容图 + 封面 prompt 模板与出图命令 | [references/image-pipeline.md](references/image-pipeline.md) |
| 封面/首图/卖点卡/CTA 标准骨架 + 防同质化变化池 | [references/cover-templates.md](references/cover-templates.md) |
| 爆款参考流 + 扩库 / 抓正文 / 沉淀 | [references/viral-kb.md](references/viral-kb.md) |
| 知识库字段结构 | [knowledge-base/README.md](knowledge-base/README.md) |

## 脚本

| 脚本 | 作用 |
|---|---|
| `scripts/ingest_xlsx.py` | 导出表 xlsx 入库（零依赖解析） |
| `scripts/kb_query.py` | 查 / 排序 / 看单条 / 库存统计 |
| `scripts/enrich_note.py` | 抓爆款正文回填（`--via` 默认 Jina 零依赖兜底，xiaohongshu-cli 可选） |
| `scripts/gen_image.py` | 调 apiyi 出**整图含文字**（图生图 edit / 文生图 text），文字由 AI 渲染，prompt 写清即可 |
| `scripts/kb_common.py` | 知识库共用函数（被其它脚本 import） |
