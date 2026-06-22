# 爆款知识库 schema

可增长的本地爆款笔记库。用法见 [`../references/viral-kb.md`](../references/viral-kb.md)。

```
knowledge-base/
├── index.tsv          # 一行一条笔记，按互动数降序，note_id 去重
├── notes/<note_id>.md # 每条一个文件：YAML frontmatter + 正文 + 拆解
└── _patterns.md       # （可选）Claude 沉淀的爆款套路总览
```

## index.tsv 列

`note_id` · `title` · `engagement`（累积互动数，整数）· `advertiser`（广告主/作者）·
`content_form`（图文笔记/视频笔记）· `category`（foreign-teacher-english / education / other）·
`collection`（来源合集 = 导出表的工作表名）· `has_body`（0/1，是否已抓正文）· `link` · `captured_at`。

## notes/<note_id>.md 结构

- frontmatter：上述字段
- `## 正文`：`enrich_note.py` 抓回的笔记正文（未抓时是占位符）
- `## 拆解（爆款要素）`：Claude 手填 —— 钩子 / 结构 / 卖点表达 / CTA / 可复用公式。`enrich_note.py` 重抓时**会保留**这段。

> 这些文件由 `scripts/ingest_xlsx.py` 与 `scripts/enrich_note.py` 维护，可直接 grep / 手改。
