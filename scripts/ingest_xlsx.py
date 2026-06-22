#!/usr/bin/env python3
"""Ingest a viral-note export (.xlsx) into the local knowledge base.

Built for 蒲公英 / 灰豚 / 千瓜 style competitor exports whose first row is a
header. Columns are matched by header name (order-independent). Recognised
headers (Chinese):

    笔记链接 / 链接        -> link
    笔记标题 / 标题        -> title
    笔记累积互动数 / 互动   -> engagement
    作者昵称 / 作者        -> advertiser  (falls back to 广告主名称)
    广告主名称            -> advertiser
    内容形式 / 笔记类型     -> content_form

Each worksheet becomes a "collection" (the sheet name, e.g. "外教近 30 天").
Dependency-free: parses xlsx via zipfile + ElementTree (no openpyxl needed).

Usage:
    ingest_xlsx.py 参考笔记.xlsx [more.xlsx ...] [--kb-dir DIR] [--collection NAME]
"""
from __future__ import annotations
import argparse
import re
import sys
import zipfile
from datetime import date
from xml.etree import ElementTree as ET

import kb_common as kb

NS = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"

HEADER_MAP = {
    "link": ["笔记链接", "链接", "note link", "url"],
    "title": ["笔记标题", "标题", "title"],
    "engagement": ["笔记累积互动数", "累积互动", "互动数", "互动量", "interactions"],
    "advertiser": ["广告主名称", "作者昵称", "作者", "advertiser", "author"],
    "content_form": ["内容形式", "笔记类型", "content form"],
}


def _read_xlsx(path: str):
    """Return [(sheet_name, [row_dict, ...]), ...]. Each row_dict maps column
    letter -> cell text."""
    z = zipfile.ZipFile(path)
    shared = []
    if "xl/sharedStrings.xml" in z.namelist():
        root = ET.fromstring(z.read("xl/sharedStrings.xml"))
        for si in root.findall(f"{NS}si"):
            shared.append("".join(t.text or "" for t in si.iter(f"{NS}t")))

    wb = ET.fromstring(z.read("xl/workbook.xml"))
    rels = ET.fromstring(z.read("xl/_rels/workbook.xml.rels"))
    rel_target = {
        r.get("Id"): r.get("Target")
        for r in rels.iter("{http://schemas.openxmlformats.org/package/2006/relationships}Relationship")
    }
    R = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id"
    sheets = []
    for s in wb.iter(f"{NS}sheet"):
        target = rel_target.get(s.get(R), "")
        fn = "xl/" + target.lstrip("/") if not target.startswith("xl/") else target
        sheets.append((s.get("name"), fn))

    def col_letter(ref):
        return re.match(r"[A-Z]+", ref).group()

    out = []
    for name, fn in sheets:
        root = ET.fromstring(z.read(fn))
        rows = []
        for row in root.iter(f"{NS}row"):
            cells = {}
            for c in row.findall(f"{NS}c"):
                ref = c.get("r")
                t = c.get("t")
                v = c.find(f"{NS}v")
                isn = c.find(f"{NS}is")
                if t == "s" and v is not None:
                    val = shared[int(v.text)]
                elif isn is not None:
                    val = "".join(x.text or "" for x in isn.iter(f"{NS}t"))
                elif v is not None:
                    val = v.text
                else:
                    val = ""
                cells[col_letter(ref)] = val
            rows.append(cells)
        out.append((name, rows))
    return out


def _match_columns(header_row: dict) -> dict:
    """Map our field names -> column letter using the header text."""
    field_for_col = {}
    for col, text in header_row.items():
        text = (text or "").strip()
        for field, aliases in HEADER_MAP.items():
            if any(a in text for a in aliases):
                field_for_col[field] = col
                break
    return field_for_col


def _engagement_to_int(s: str) -> int:
    s = (s or "").strip().replace(",", "")
    m = re.match(r"([\d.]+)\s*(万|w|k)?", s, re.I)
    if not m:
        return 0
    n = float(m.group(1))
    unit = (m.group(2) or "").lower()
    if unit in ("万", "w"):
        n *= 10000
    elif unit == "k":
        n *= 1000
    return int(n)


def main():
    ap = argparse.ArgumentParser(description="Ingest viral-note xlsx into the KB")
    ap.add_argument("xlsx", nargs="+", help="one or more .xlsx exports")
    ap.add_argument("--kb-dir", help="knowledge-base dir (default: bundled)")
    ap.add_argument("--collection", help="override collection name for all sheets")
    args = ap.parse_args()

    _, index_path, notes_dir = kb.kb_paths(args.kb_dir)
    index = kb.read_index(index_path)
    added = updated = skipped = 0
    today = date.today().isoformat()

    for path in args.xlsx:
        for sheet_name, rows in _read_xlsx(path):
            if not rows:
                continue
            cols = _match_columns(rows[0])
            if "title" not in cols:
                print(f"  ! 跳过工作表「{sheet_name}」：找不到标题列", file=sys.stderr)
                continue
            collection = args.collection or sheet_name
            category = kb.guess_category(collection)
            for row in rows[1:]:
                title = (row.get(cols["title"], "") or "").strip()
                link = (row.get(cols.get("link", ""), "") or "").strip()
                if not title:
                    continue
                nid = kb.note_id_from_link(link) or re.sub(r"\W+", "", title)[:24]
                eng = _engagement_to_int(row.get(cols.get("engagement", ""), ""))
                rec = {
                    "note_id": nid,
                    "title": title,
                    "engagement": eng,
                    "advertiser": (row.get(cols.get("advertiser", ""), "") or "").strip(),
                    "content_form": (row.get(cols.get("content_form", ""), "") or "").strip(),
                    "category": category,
                    "collection": collection,
                    "has_body": "1" if kb.has_body(notes_dir, nid) else "0",
                    "link": link,
                    "captured_at": today,
                }
                if nid in index:
                    prev = index[nid]
                    # keep the higher engagement number; refresh metadata
                    try:
                        rec["engagement"] = max(eng, int(float(prev.get("engagement") or 0)))
                    except ValueError:
                        pass
                    rec["captured_at"] = prev.get("captured_at") or today
                    index[nid] = rec
                    updated += 1
                else:
                    index[nid] = rec
                    added += 1
                kb.write_note_stub(notes_dir, rec)

    kb.write_index(index_path, index)
    print(f"✅ 入库完成：新增 {added} 条，更新 {updated} 条，库内共 {len(index)} 条")
    print(f"   index: {index_path}")
    print(f"   notes: {notes_dir}/")


if __name__ == "__main__":
    main()
