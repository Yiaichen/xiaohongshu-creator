#!/usr/bin/env python3
"""Render a Xiaohongshu image via the apiyi (OpenAI-compatible) image API.

Two modes:
  --mode edit  (default)  图生图 / multi-image fusion via /images/edits.
                          Feeds the brand reference pack (target canvas + Logo +
                          mascot + 墩墩 IP refs) so the PandaEnglish IP stays
                          consistent. Best for brand & product notes.
  --mode text             plain text-to-image via /images/generations.

Credentials (first found wins):
  --api-key  |  $APIYI_IMAGE_API_KEY  |  key in --env-file
Base URL / model:
  --base-url |  $APIYI_BASE_URL  (default https://api.apiyi.com/v1)
  --model    |  $APIYI_IMAGE_MODEL (default gpt-image-2-all)

Examples:
  # brand content image (img2img), prompt from a file produced by Claude
  gen_image.py --mode edit --ratio 3:4 --prompt-file p1.txt --out out/img1.png

  # plain text-to-image, no brand refs
  gen_image.py --mode text --ratio 3:4 --prompt "..." --no-brand-refs --out bg.png

  # reuse the lingo-ace keys without exporting env
  gen_image.py --env-file /Users/vayi/develop/workspace/vayi/xhs-lingo-ace/.env.local ...
"""
from __future__ import annotations
import argparse
import base64
import io
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
BRAND_DIR = os.path.normpath(os.path.join(HERE, "..", "assets", "brand", "pandaenglish"))

SIZE = {  # ratio -> [preferred, fallback]
    "1:1": ["1024x1024", "1024x1024"],
    "3:4": ["1024x1536", "1080x1440"],
    "4:3": ["1536x1024", "1440x1080"],
}
CANVAS_PX = {"1:1": (1024, 1024), "3:4": (1024, 1536), "4:3": (1536, 1024)}

# Brand color refs used for the synthetic target canvas (PandaEnglish VIS).
CREAM = (255, 245, 223)
ORANGE = (246, 106, 5)

DEFAULT_BRAND_REFS = [
    os.path.join(BRAND_DIR, "logo-full.png"),
    os.path.join(BRAND_DIR, "mascot-head.png"),
    os.path.join(BRAND_DIR, "mascot-bubble.png"),
    os.path.join(BRAND_DIR, "ip-refs", "10_IP_main.png"),
    os.path.join(BRAND_DIR, "ip-refs", "11_IP_poses.png"),
]


def load_env_file(path: str) -> dict:
    env = {}
    if path and os.path.exists(path):
        for line in open(path, encoding="utf-8"):
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, v = line.split("=", 1)
                env[k.strip()] = v.strip().strip('"').strip("'")
    return env


def make_target_canvas(ratio: str) -> bytes:
    """A blank cream canvas with an orange border, used as image-1 so the model
    keeps the target aspect ratio and PandaEnglish color mood (ports
    brandImageEdit.createTargetCanvasPng)."""
    from PIL import Image, ImageDraw
    w, h = CANVAS_PX[ratio]
    img = Image.new("RGB", (w, h), CREAM)
    d = ImageDraw.Draw(img)
    bw = max(8, w // 64)
    d.rectangle([0, 0, w - 1, h - 1], outline=ORANGE, width=bw)
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def save_b64(b64: str, out: str) -> None:
    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
    with open(out, "wb") as f:
        f.write(base64.b64decode(b64))


def call_generations(base_url, key, model, prompt, size, timeout):
    import requests
    r = requests.post(
        f"{base_url}/images/generations",
        headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"},
        json={"model": model, "prompt": prompt, "size": size, "n": 1},
        timeout=timeout,
    )
    data = r.json()
    if not r.ok:
        raise RuntimeError(data.get("error", {}).get("message") or f"HTTP {r.status_code}: {data}")
    return data["data"][0]["b64_json"]


def call_edits(base_url, key, model, prompt, size, refs, timeout):
    import requests
    files = []
    opened = []
    # image-1 is the synthetic target canvas; the rest are brand assets.
    files.append(("image", ("target-canvas.png", io.BytesIO(refs[0]), "image/png")))
    for path in refs[1:]:
        fh = open(path, "rb")
        opened.append(fh)
        files.append(("image", (os.path.basename(path), fh, "image/png")))
    try:
        r = requests.post(
            f"{base_url}/images/edits",
            headers={"Authorization": f"Bearer {key}"},
            data={"model": model, "prompt": prompt, "response_format": "b64_json", "size": size},
            files=files,
            timeout=timeout,
        )
    finally:
        for fh in opened:
            fh.close()
    data = r.json()
    if not r.ok:
        raise RuntimeError(data.get("error", {}).get("message") or f"HTTP {r.status_code}: {data}")
    return data["data"][0]["b64_json"]


def main():
    ap = argparse.ArgumentParser(description="Render an XHS image via apiyi image API")
    ap.add_argument("--mode", choices=["edit", "text"], default="edit")
    ap.add_argument("--ratio", choices=["1:1", "3:4", "4:3"], default="3:4")
    ap.add_argument("--prompt", help="prompt text")
    ap.add_argument("--prompt-file", help="read prompt from a file")
    ap.add_argument("--out", required=True, help="output PNG path")
    ap.add_argument("--ref", action="append", default=[], help="extra reference image (repeatable)")
    ap.add_argument("--no-brand-refs", action="store_true", help="don't add the default brand IP refs (edit mode)")
    ap.add_argument("--api-key")
    ap.add_argument("--base-url")
    ap.add_argument("--model")
    ap.add_argument("--env-file", help="read APIYI_* keys from a .env file")
    ap.add_argument("--timeout", type=int, default=180)
    ap.add_argument("--dry-run", action="store_true", help="print the request plan, don't call the API")
    args = ap.parse_args()

    prompt = args.prompt
    if args.prompt_file:
        prompt = open(args.prompt_file, encoding="utf-8").read().strip()
    if not prompt:
        ap.error("need --prompt or --prompt-file")

    env = load_env_file(args.env_file) if args.env_file else {}
    key = args.api_key or os.environ.get("APIYI_IMAGE_API_KEY") or env.get("APIYI_IMAGE_API_KEY")
    base_url = (args.base_url or os.environ.get("APIYI_BASE_URL") or env.get("APIYI_BASE_URL")
                or "https://api.apiyi.com/v1").rstrip("/")
    model = args.model or os.environ.get("APIYI_IMAGE_MODEL") or env.get("APIYI_IMAGE_MODEL") or "gpt-image-2-all"

    refs = []
    if args.mode == "edit":
        refs = [make_target_canvas(args.ratio)]
        if not args.no_brand_refs:
            refs += [p for p in DEFAULT_BRAND_REFS if os.path.exists(p)]
        refs += [p for p in args.ref if os.path.exists(p)]

    if args.dry_run:
        print(f"mode={args.mode} ratio={args.ratio} model={model} base={base_url}")
        print(f"key={'set' if key else 'MISSING'} out={args.out}")
        if args.mode == "edit":
            names = ["target-canvas(synthetic)"] + [os.path.basename(p) for p in refs[1:]]
            print(f"refs ({len(refs)}): {', '.join(names)}")
        print("---- prompt ----")
        print(prompt[:1200])
        return

    if not key:
        print("缺少图像 API key：用 --api-key / $APIYI_IMAGE_API_KEY / --env-file 提供", file=sys.stderr)
        sys.exit(2)

    last = None
    for size in SIZE[args.ratio]:
        try:
            if args.mode == "edit":
                b64 = call_edits(base_url, key, model, prompt, size, refs, args.timeout)
            else:
                b64 = call_generations(base_url, key, model, prompt, size, args.timeout)
            save_b64(b64, args.out)
            print(f"✅ 已生成 {args.out}  ({args.mode}, {size})")
            return
        except Exception as e:  # try the fallback size before giving up
            last = e
            print(f"  · size {size} 失败：{e}", file=sys.stderr)
    print(f"❌ 生成失败：{last}", file=sys.stderr)
    sys.exit(1)


if __name__ == "__main__":
    main()
