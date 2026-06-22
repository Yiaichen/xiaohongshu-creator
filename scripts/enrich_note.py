#!/usr/bin/env python3
"""Enrich KB notes with their full body. Two fetchers:

  cli  — drive the `xiaohongshu-cli` skill (`node cli.js note ...`). Richest
         (returns stats), but needs Chrome logged in + Tampermonkey bridge +
         `node server.js` running.
  jina — read the note via Jina Reader (https://r.jina.ai/<link>). Zero setup,
         no xiaohongshu-cli needed; returns title + body + tags (no stats).
         Needs the note link to carry an xsec_token (the KB links do).

`--via auto` (default): try cli; if the bridge is down / cli unavailable, fall
back to jina automatically. So this works whether or not xiaohongshu-cli is
installed. Results write to knowledge-base/notes/<id>.md (preserving the
`## 拆解` section) and flip has_body=1 in the index.

Examples:
  enrich_note.py 667e9607000000001c025dd7                      # one note (auto)
  enrich_note.py --via jina --from-kb --top 15                 # no cli needed
  enrich_note.py --via cli  --from-kb --top 15 --category foreign-teacher-english
  enrich_note.py "https://www.xiaohongshu.com/discovery/item/xxx?xsec_token=yyy"
"""
from __future__ import annotations
import argparse
import json
import os
import re
import subprocess
import sys
import time
import urllib.request

import kb_common as kb

CLI_CANDIDATES = [
    os.environ.get("XHS_CLI_DIR", ""),
    os.path.expanduser("~/.codex/skills/xiaohongshu-cli"),
    os.path.join(os.getcwd(), ".agents/skills/xiaohongshu-cli"),
    os.path.expanduser("~/.claude/skills/xiaohongshu-cli"),
    os.path.expanduser("~/.agents/skills/xiaohongshu-cli"),
]


class BridgeDown(RuntimeError):
    """cli reachable but the Bridge Server isn't running — signals auto-fallback."""


def find_cli(explicit):
    for dpath in ([explicit] if explicit else []) + CLI_CANDIDATES:
        if dpath and os.path.exists(os.path.join(dpath, "cli.js")):
            return dpath
    return None


# ---------- fetcher: xiaohongshu-cli ----------

def fetch_via_cli(cli_dir, note_id, token, source, timeout):
    cmd = ["node", "cli.js", "note", note_id, "--source", source]
    if token:
        cmd += ["--token", token]
    proc = subprocess.run(cmd, cwd=cli_dir, capture_output=True, text=True, timeout=timeout)
    out = proc.stdout.strip()
    err = (proc.stderr or "")
    if not out:
        if "Bridge Server" in err or "ECONNREFUSED" in err or "19424" in err:
            raise BridgeDown(err.strip() or "Bridge Server 未启动")
        raise RuntimeError(err.strip() or "CLI 无输出")
    try:
        data = json.loads(out)
    except json.JSONDecodeError:
        m = re.search(r"\{.*\}", out, re.S)
        if not m:
            raise RuntimeError(f"无法解析 CLI 输出：{out[:160]}")
        data = json.loads(m.group(0))
    data["_via"] = "cli"
    return data


# ---------- fetcher: Jina Reader (no dependency) ----------

_JINA_NAV = {"关注", "创作中心", "业务合作", "更多", "关于我们", "发现", "RED",
             "直播", "发布", "通知", "登录", "00:00 00:00"}


# Footer / legal boilerplate keywords — XHS renders these *in the middle* of the
# page (before the note body), so filter them line-by-line, never by truncation.
_JINA_FOOTER = ("ICP备", "营业执照", "公网安备", "许可证", "举报", "行吟信息", "信息科技",
                "增值电信", "网络文化", "网信算备", "网械平台", "地址：", "电话：", "xhscdn", "beian",
                # login-wall modal (shows when the note body is gated, e.g. some video notes)
                "登录后", "我已阅读并同意", "用户协议", "隐私政策", "青少年个人信息", "新用户可直接登录")


def _jina_junk(ln):
    return (
        re.match(r"^!?Image\b", ln)
        or re.match(r"^\d{1,2}:\d{2}", ln)            # 00:00 timestamps
        or re.match(r"^\d+(\.\d+)?x$", ln)            # 2x / 1.5x speed toggles
        or ln.startswith("©") or ln.startswith("URL Source") or ln.startswith("Title:")
        or ln in _JINA_NAV
        or any(k in ln for k in _JINA_FOOTER)
    )


def fetch_via_jina(link, timeout):
    if not link:
        raise RuntimeError("jina 需要带 xsec_token 的完整笔记链接（仅有 note_id 无法抓）")
    req = urllib.request.Request(f"https://r.jina.ai/{link}", headers={"User-Agent": "Mozilla/5.0"})
    full = urllib.request.urlopen(req, timeout=timeout).read().decode("utf-8", "ignore")

    mt = re.search(r"^Title:\s*(.*?)\s*$", full, re.M)
    title = re.sub(r"\s*-\s*小红书\s*$", "", mt.group(1)).strip() if mt else ""

    # Drop only the Jina preamble (up to "Markdown Content:"); the body comes AFTER
    # the mid-page footer, so footer is removed line-by-line via _jina_junk, not by cut.
    i = full.find("Markdown Content:")
    md = full[i + len("Markdown Content:"):] if i != -1 else full
    md = re.sub(r"!?\[([^\]]*)\]\([^)]*\)", r"\1", md)  # [text](url) -> text

    def _norm(s):  # drop markdown heading marks + " - 小红书" so the title line is recognised
        return re.sub(r"\s*-\s*小红书\s*$", "", re.sub(r"^#+\s*", "", s)).strip()

    cand = [l.strip() for l in md.splitlines()
            if l.strip() and not _jina_junk(l.strip()) and _norm(l.strip()) != title]
    # The desc line carries the hashtags; otherwise take the longest CJK paragraphs.
    tag_lines = [l for l in cand if "#" in l]
    if tag_lines:
        desc = "\n".join(tag_lines)
    else:
        cjk = [l for l in cand if len(re.findall(r"[一-鿿]", l)) >= 12]
        desc = "\n".join(cjk[:6])
    desc = desc.strip()
    if not desc:
        raise RuntimeError("jina 未解析到正文（视频笔记常无文字正文，或被登录墙拦截）")
    return {"title": title, "desc": desc, "stats": {}, "_via": "jina"}


def update_note_file(notes_dir, note_id, detail):
    """Write fetched body + (optional) stats into the note md; keep 拆解."""
    p = kb.note_md_path(notes_dir, note_id)
    body = (detail.get("desc") or "").strip() or "（接口未返回正文，可能是视频笔记或受限）"
    title = (detail.get("title") or "").strip()
    stats = detail.get("stats") or {}
    stat_line = ""
    if stats:
        stat_line = (
            f"> 赞 {stats.get('likes', 0)} · 评 {stats.get('comments', 0)} · "
            f"藏 {stats.get('collects', 0)} · 转 {stats.get('shares', 0)}\n\n"
        )
    via = detail.get("_via", "")

    existing = open(p, encoding="utf-8").read() if os.path.exists(p) else ""
    m = re.search(r"(##\s*拆解.*)", existing, re.S)
    breakdown = m.group(1) if m else (
        "## 拆解（爆款要素）\n\n- 钩子：\n- 结构：\n- 卖点表达：\n- CTA：\n- 可复用公式：\n"
    )
    fm = re.search(r"^---\n.*?\n---", existing, re.S)
    front = fm.group(0) if fm else f"---\nnote_id: {note_id}\n---"
    front = re.sub(r"has_body:\s*\d", "has_body: 1", front)

    out = (
        f"{front}\n\n# {title or note_id}\n\n"
        f"{stat_line}{f'<!-- fetched via {via} -->' if via else ''}\n\n"
        f"## 正文\n\n{body}\n\n{breakdown.rstrip()}\n"
    )
    with open(p, "w", encoding="utf-8") as f:
        f.write(out)


def main():
    ap = argparse.ArgumentParser(description="Enrich KB notes with full body (cli or jina)")
    ap.add_argument("targets", nargs="*", help="note_id(s) or xhs link(s)")
    ap.add_argument("--kb-dir")
    ap.add_argument("--via", choices=["auto", "cli", "jina"], default="auto")
    ap.add_argument("--cli-dir", help="path to xiaohongshu-cli (auto-detected if omitted)")
    ap.add_argument("--source", default="pc_search")
    ap.add_argument("--from-kb", action="store_true", help="auto-pick unbodied notes from the KB")
    ap.add_argument("--top", type=int, default=10)
    ap.add_argument("--category")
    ap.add_argument("--collection")
    ap.add_argument("--interval", type=float, default=3.0, help="seconds between calls (anti-风控)")
    ap.add_argument("--timeout", type=int, default=60)
    args = ap.parse_args()

    _, index_path, notes_dir = kb.kb_paths(args.kb_dir)
    index = kb.read_index(index_path)

    cli_dir = None
    if args.via in ("auto", "cli"):
        cli_dir = find_cli(args.cli_dir)
        if args.via == "cli" and not cli_dir:
            sys.exit("找不到 xiaohongshu-cli。用 --cli-dir 指定、设 $XHS_CLI_DIR，或改 --via jina。")

    # worklist: (note_id, token, link)
    work = []
    if args.from_kb:
        def eng(r):
            try:
                return int(float(r.get("engagement") or 0))
            except ValueError:
                return 0
        cands = [
            r for r in index.values()
            if r.get("has_body") != "1"
            and (not args.category or args.category in (r.get("category") or ""))
            and (not args.collection or args.collection in (r.get("collection") or ""))
        ]
        cands.sort(key=eng, reverse=True)
        for r in cands[: args.top]:
            work.append((r["note_id"], kb.xsec_token_from_link(r.get("link", "")), r.get("link", "")))
    else:
        for t in args.targets:
            nid = kb.note_id_from_link(t) or t
            row = index.get(nid, {})
            link = t if t.startswith("http") else row.get("link", "")
            token = kb.xsec_token_from_link(link)
            work.append((nid, token, link))

    if not work:
        sys.exit("没有需要抓取的笔记。")

    cli_down = (args.via == "jina")  # in jina mode, never try cli
    print(f"抓取 {len(work)} 条（via={args.via}{', cli=' + cli_dir if cli_dir else ''}）…")
    ok = fail = 0
    for i, (nid, token, link) in enumerate(work, 1):
        try:
            if not cli_down and cli_dir:
                try:
                    detail = fetch_via_cli(cli_dir, nid, token, args.source, args.timeout)
                except BridgeDown:
                    if args.via == "cli":
                        raise
                    cli_down = True       # auto: switch the whole run to jina
                    print("  · Bridge 未启动，转用 Jina 兜底", file=sys.stderr)
                    detail = fetch_via_jina(link, args.timeout)
            else:
                detail = fetch_via_jina(link, args.timeout)
            update_note_file(notes_dir, nid, detail)
            if nid in index:
                index[nid]["has_body"] = "1"
            ok += 1
            print(f"  [{i}/{len(work)}] ✓ {detail.get('_via','?'):4} {nid}  {(detail.get('title') or '')[:28]}")
        except Exception as e:
            fail += 1
            print(f"  [{i}/{len(work)}] ✗ {nid}  {e}", file=sys.stderr)
        if i < len(work):
            time.sleep(args.interval)

    kb.write_index(index_path, index)
    print(f"\n完成：成功 {ok}，失败 {fail}。")


if __name__ == "__main__":
    main()
