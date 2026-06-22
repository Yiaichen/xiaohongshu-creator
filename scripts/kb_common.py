#!/usr/bin/env python3
"""Shared helpers for the viral-note knowledge base (index + per-note files).

The KB lives next to this script under ../knowledge-base by default:

    knowledge-base/
    ├── index.tsv          # one row per note, append/upsert, deduped by note_id
    └── notes/<note_id>.md # per-note file: YAML frontmatter + (optional) body + pattern

index.tsv columns (tab separated, header on line 1):
    note_id  title  engagement  advertiser  content_form  category  collection  has_body  link  captured_at
"""
from __future__ import annotations
import csv
import os
import re
import sys
from datetime import date

HERE = os.path.dirname(os.path.abspath(__file__))
DEFAULT_KB = os.path.normpath(os.path.join(HERE, "..", "knowledge-base"))

INDEX_FIELDS = [
    "note_id", "title", "engagement", "advertiser", "content_form",
    "category", "collection", "has_body", "link", "captured_at",
]


def kb_paths(kb_dir: str | None):
    kb = os.path.abspath(kb_dir) if kb_dir else DEFAULT_KB
    notes = os.path.join(kb, "notes")
    os.makedirs(notes, exist_ok=True)
    return kb, os.path.join(kb, "index.tsv"), notes


def note_id_from_link(link: str) -> str:
    """Pull the 24-hex note id out of an xhs link or raw id string."""
    if not link:
        return ""
    m = re.search(r"(?:item|explore|discovery/item)/([0-9a-fA-F]{16,32})", link)
    if m:
        return m.group(1)
    m = re.search(r"\b([0-9a-f]{24})\b", link)
    return m.group(1) if m else ""


def xsec_token_from_link(link: str) -> str:
    m = re.search(r"xsec_token=([^&\s]+)", link or "")
    return m.group(1) if m else ""


def guess_category(text: str) -> str:
    """Map a collection / sheet name to a coarse category tag."""
    t = text or ""
    if any(k in t for k in ("外教", "口语", "英语", "english")):
        return "foreign-teacher-english"
    if "教育" in t or "k12" in t.lower():
        return "education"
    return "other"


def read_index(index_path: str) -> dict[str, dict]:
    """Return {note_id: row dict}. Empty if the index does not exist yet."""
    rows: dict[str, dict] = {}
    if not os.path.exists(index_path):
        return rows
    with open(index_path, newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f, delimiter="\t"):
            nid = (r.get("note_id") or "").strip()
            if nid:
                rows[nid] = r
    return rows


def write_index(index_path: str, rows: dict[str, dict]) -> None:
    """Write the whole index back, sorted by engagement desc."""
    def eng(r):
        try:
            return int(float(r.get("engagement") or 0))
        except ValueError:
            return 0
    ordered = sorted(rows.values(), key=eng, reverse=True)
    os.makedirs(os.path.dirname(index_path), exist_ok=True)
    with open(index_path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=INDEX_FIELDS, delimiter="\t", extrasaction="ignore")
        w.writeheader()
        w.writerows(ordered)


def note_md_path(notes_dir: str, note_id: str) -> str:
    return os.path.join(notes_dir, f"{note_id}.md")


def has_body(notes_dir: str, note_id: str) -> bool:
    """A note has a body once its file contains a non-empty `## 正文` section."""
    p = note_md_path(notes_dir, note_id)
    if not os.path.exists(p):
        return False
    txt = open(p, encoding="utf-8").read()
    m = re.search(r"##\s*正文\s*\n(.*?)(?:\n##\s|\Z)", txt, re.S)
    return bool(m and m.group(1).strip() and "（未抓取" not in m.group(1))


def write_note_stub(notes_dir: str, row: dict) -> None:
    """Create a per-note markdown stub (metadata only). Never clobbers an
    existing file that already has a body."""
    nid = row["note_id"]
    p = note_md_path(notes_dir, nid)
    if has_body(notes_dir, nid):
        return
    fm = [
        "---",
        f"note_id: {nid}",
        f"title: {_yaml(row.get('title'))}",
        f"engagement: {row.get('engagement') or 0}",
        f"advertiser: {_yaml(row.get('advertiser'))}",
        f"content_form: {_yaml(row.get('content_form'))}",
        f"category: {_yaml(row.get('category'))}",
        f"collection: {_yaml(row.get('collection'))}",
        f"link: {row.get('link') or ''}",
        f"captured_at: {row.get('captured_at') or date.today().isoformat()}",
        "---",
        "",
        f"# {row.get('title') or '(无标题)'}",
        "",
        "## 正文",
        "",
        "（未抓取，运行 enrich_note.py 补全正文）",
        "",
        "## 拆解（爆款要素）",
        "",
        "- 钩子：",
        "- 结构：",
        "- 卖点表达：",
        "- CTA：",
        "- 可复用公式：",
        "",
    ]
    with open(p, "w", encoding="utf-8") as f:
        f.write("\n".join(fm))


def _yaml(v) -> str:
    """Quote a YAML scalar if it contains characters that would break parsing."""
    s = "" if v is None else str(v).replace("\n", " ").strip()
    if s and re.search(r'[:#\[\]{}",&*!|>%@`]', s):
        return '"' + s.replace('"', '\\"') + '"'
    return s
