# 爆款知识库 — 参考、学习、持续更新

> 本地、可增长的爆款笔记库。「基于品牌和产品生成一个类似爆款」靠它驱动。
> 库位置：`knowledge-base/`（`index.tsv` + `notes/<note_id>.md`）。Schema 见 `knowledge-base/README.md`。

## 目录
- [库里有什么](#库里有什么)
- [A. 爆款参考创作流（核心）](#a-爆款参考创作流核心)
- [B. 持续学习：更新与扩库](#b-持续学习更新与扩库)
- [脚本速查](#脚本速查)

## 库里有什么

种子来自竞品 / 行业爆款导出表（如 `参考笔记.xlsx`，4 个合集：外教/教育 × 近30天/去年暑期）。
每条最少有：标题、累积互动数、广告主、内容形式、合集、链接。**正文按需用 `enrich_note.py` 抓取**（标题信号最强，可先不抓）。

`category` 自动归类：`foreign-teacher-english`（外教英语）/ `education`（K12教育）/ `other`。

## A. 爆款参考创作流（核心）

把「写一篇笔记」升级成「学着某条已验证的爆款写一篇 PandaEnglish 笔记」。

1. **选参考**：按这次主题 / 产品，查库挑 1-3 条高互动、同方向的爆款。
   ```bash
   python3 scripts/kb_query.py --category foreign-teacher-english --query "0元 试听 外教" --top 8
   ```
   优先同品类（外教）；教育大盘（高途/学而思/脑王）适合学**钩子和选题套路**，不照搬学科。

2. **看内容**：标题够用就直接学标题公式；想学结构 / 钩子 / CTA，先确保有正文：
   ```bash
   python3 scripts/kb_query.py --show <note_id>          # 已有正文直接看
   python3 scripts/enrich_note.py <note_id>              # 没正文先抓（需 cli 在线，见 B）
   ```

3. **拆解爆款要素**（Claude 做，写进该 note 的 `## 拆解` 段，沉淀复用）：
   - **标题公式**：如「终于找到‼️+ 痛点否定 + 利益点」「后悔没早点发现👉+ 平价省妈卖点」。
   - **开头钩子**：痛点 / 反差 / 求助 / 数字承诺。
   - **正文结构**：钩子 → 亲测 → N 个理由 → CTA → 标签。
   - **CTA 话术**与**话题标签**选择。

4. **迁移生成**：用拆出的公式 + [creation-playbook.md](creation-playbook.md) + [brand.md](brand.md) 写 PandaEnglish 版本。
   - 标题套公式但换成本品牌利益点；正文套结构但填 PandaEnglish 真实卖点（外教筛选 / 2+1双闭环 / 学习闭环 / 家长省心）。
   - ⚠️ **只学手感，不抄内容**：竞品品牌名、价格、专属话术一律剔除，主体换成 PandaEnglish；遵守 brand.md 合规红线。

5. 交付时**标注参考了哪条**（note_id + 标题 + 互动数），方便复盘。

> 一句话版：`kb_query` 找爆款 → 拆公式 → 用 playbook 把公式套到 PandaEnglish 上 → 出图 → 交付。

## B. 持续学习：更新与扩库

爆款会过期，定期喂新数据让库越用越准。

**扩库（加新爆款，零依赖）** —— 从蒲公英 / 灰豚 / 千瓜导出新 xlsx，直接入库（按 note_id 去重、保留更高互动数）：
```bash
python3 scripts/ingest_xlsx.py 新导出.xlsx [更多.xlsx ...]
```
列名按表头自动匹配（`笔记链接/标题/累积互动数/广告主名称/内容形式`），多张表 = 多个合集。

**抓正文（丰富高价值样本）** —— 两种 fetcher，`--via auto`（默认）自动择优：
- `jina`（**零依赖**）：用 Jina Reader 抓，图文笔记正文 + 标签提取良好；无文字正文的纯视频笔记会优雅失败。
- `cli`：驱动 xiaohongshu-cli（需 Chrome 登录 + 油猴 + `node server.js`），含互动数、视频笔记更全。
```bash
python3 scripts/enrich_note.py --from-kb --top 15 --category foreign-teacher-english   # auto：有 cli+bridge 用 cli，否则 Jina 兜底
python3 scripts/enrich_note.py --via jina --from-kb --top 15                            # 强制零依赖
```
默认每条间隔 3s 防风控。抓完 `has_body=1`，可被 `kb_query --has-body` 命中。

**沉淀模式（让经验复用）** —— Claude 抓完一批后，给每条补 `## 拆解`，并把反复出现的高频套路汇总进一个总览（可新建 `knowledge-base/_patterns.md`：标题公式表、钩子类型、结构模板、合规雷区）。下次创作先读它，命中率更高。

**节奏建议**：每月 / 每季更新一次导出 → ingest → enrich 头部 20-30 条 → 更新 `_patterns.md`。

## 脚本速查

| 脚本 | 作用 |
|---|---|
| `ingest_xlsx.py <xlsx...>` | 导出表入库（去重、建 note 桩） |
| `kb_query.py --stats` | 看库存（按类别 / 合集） |
| `kb_query.py --query/--category/--collection/--has-body --top N` | 查 + 排序选参考 |
| `kb_query.py --show <note_id>` | 看单条完整 md |
| `enrich_note.py <id\|link> / --from-kb --top N` | 抓正文回填（`--via auto/jina/cli`，默认零依赖 Jina 兜底） |
