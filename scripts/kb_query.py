#!/usr/bin/env python3
"""Search & rank the viral-note knowledge base to pick reference notes.

Examples:
    # top 10 外教 notes by engagement
    kb_query.py --category foreign-teacher-english --top 10

    # notes whose title matches keywords, recent collection only
    kb_query.py --query "0元 试听 外教" --collection "外教近 30 天" --top 8

    # only notes that already have a fetched body (richer reference)
    kb_query.py --query "固定外教" --has-body --top 5

    # print one note's full markdown (title + body + 拆解)
    kb_query.py --show 667e9607000000001c025dd7

    # quick stats of what's in the KB
    kb_query.py --stats
"""
from __future__ import annotations
import argparse
import os
import sys

import kb_common as kb


def _eng(r) -> int:
    try:
        return int(float(r.get("engagement") or 0))
    except ValueError:
        return 0


def _score(r, terms) -> tuple:
    """Rank key: (#title term hits, engagement). Pure engagement when no query."""
    title = r.get("title", "")
    hits = sum(1 for t in terms if t and t in title)
    return (hits, _eng(r))


def main():
    ap = argparse.ArgumentParser(description="Query the viral-note KB")
    ap.add_argument("--kb-dir")
    ap.add_argument("--query", help="space-separated keywords matched against title")
    ap.add_argument("--category", help="e.g. foreign-teacher-english | education")
    ap.add_argument("--collection", help="exact collection / sheet name substring")
    ap.add_argument("--advertiser", help="advertiser substring")
    ap.add_argument("--form", help="content_form substring, e.g. 图文 / 视频")
    ap.add_argument("--min-engagement", type=int, default=0)
    ap.add_argument("--has-body", action="store_true", help="only notes with a fetched body")
    ap.add_argument("--top", type=int, default=10)
    ap.add_argument("--show", metavar="NOTE_ID", help="print one note's full markdown")
    ap.add_argument("--stats", action="store_true", help="print KB summary and exit")
    args = ap.parse_args()

    _, index_path, notes_dir = kb.kb_paths(args.kb_dir)
    index = kb.read_index(index_path)

    if not index:
        print("知识库为空。先运行 ingest_xlsx.py 入库。", file=sys.stderr)
        sys.exit(1)

    if args.show:
        p = kb.note_md_path(notes_dir, args.show)
        if not os.path.exists(p):
            print(f"找不到笔记 {args.show}", file=sys.stderr)
            sys.exit(1)
        print(open(p, encoding="utf-8").read())
        return

    if args.stats:
        cats, cols = {}, {}
        bodied = 0
        for r in index.values():
            cats[r.get("category", "?")] = cats.get(r.get("category", "?"), 0) + 1
            cols[r.get("collection", "?")] = cols.get(r.get("collection", "?"), 0) + 1
            if r.get("has_body") == "1":
                bodied += 1
        print(f"总计 {len(index)} 条，已抓正文 {bodied} 条\n")
        print("按类别：")
        for k, v in sorted(cats.items(), key=lambda x: -x[1]):
            print(f"  {k}: {v}")
        print("\n按合集：")
        for k, v in sorted(cols.items(), key=lambda x: -x[1]):
            print(f"  {k}: {v}")
        return

    terms = (args.query or "").split()
    rows = list(index.values())

    def keep(r) -> bool:
        if args.category and args.category not in (r.get("category") or ""):
            return False
        if args.collection and args.collection not in (r.get("collection") or ""):
            return False
        if args.advertiser and args.advertiser not in (r.get("advertiser") or ""):
            return False
        if args.form and args.form not in (r.get("content_form") or ""):
            return False
        if args.has_body and r.get("has_body") != "1":
            return False
        if _eng(r) < args.min_engagement:
            return False
        if terms and not any(t in (r.get("title") or "") for t in terms):
            return False
        return True

    rows = [r for r in rows if keep(r)]
    rows.sort(key=lambda r: _score(r, terms), reverse=True)
    rows = rows[: args.top]

    if not rows:
        print("无匹配结果。放宽筛选条件再试。", file=sys.stderr)
        return

    print(f"# 命中 {len(rows)} 条（按相关度+互动数排序）\n")
    for i, r in enumerate(rows, 1):
        body = "✓正文" if r.get("has_body") == "1" else "  标题"
        print(f"{i:>2}. [{_eng(r):>7}] {body}  {r.get('title')}")
        print(f"     {r.get('advertiser')} · {r.get('content_form')} · {r.get('collection')} · id={r.get('note_id')}")


if __name__ == "__main__":
    main()
