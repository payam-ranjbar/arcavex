#!/usr/bin/env python3
"""feedback_page.py - build one self-contained feedback page for a visual round.

  feedback_page.py --spec round.json --out setup/rounds/m8-round-1.html [--open]

The spec is a JSON object:

  {
    "org": "Acme Society",
    "item": "m8",                 # tracker item id
    "round": 1,
    "topic": "Colour roles",
    "intro": "One or two sentences on what is being decided.",
    "options": [
      {"id": "A", "title": "Deep and calm", "note": "why this option exists",
       "image": "renders/a.png",                           # optional: an Arcavex render
       "swatches": [{"hex": "#0D3B25", "role": "dark field"}],   # optional
       "specimens": [{"family": "Inter", "text": "Headline", "size": 36,
                      "weight": 800, "role": "display"}],        # optional
       "html": "<p>trusted, agent-written snippet</p>"}          # optional
    ],
    "questions": ["Should the red stay as an accent?"]
  }

Images are embedded as data URIs, so the page is one portable file with no
network or sibling-file dependency. The user reacts in the page and presses
"Copy feedback"; the copied block is plain text any agent can read.

Standard library only.
"""
from __future__ import annotations

import argparse
import base64
import json
import mimetypes
import sys
import webbrowser
from pathlib import Path

TEMPLATE = Path(__file__).resolve().parent.parent / "assets" / "feedback-page.html"
MAX_OPTIONS = 4


def embed(image: str, base: Path) -> str:
    if image.startswith("data:"):
        return image
    path = Path(image)
    if not path.is_absolute():
        path = base / path
    if not path.is_file():
        sys.exit(f"Option image not found: {path}")
    mime = mimetypes.guess_type(path.name)[0] or "image/png"
    return f"data:{mime};base64,{base64.b64encode(path.read_bytes()).decode('ascii')}"


def validate(spec: dict) -> None:
    for field in ("org", "item", "round", "topic", "options"):
        if field not in spec:
            sys.exit(f"Spec is missing '{field}'.")
    options = spec["options"]
    if not 2 <= len(options) <= MAX_OPTIONS:
        sys.exit(f"A round shows 2 to {MAX_OPTIONS} options; got {len(options)}. "
                 "More than that and people stop comparing.")
    ids = [o.get("id") for o in options]
    if len(set(ids)) != len(ids) or not all(ids):
        sys.exit("Every option needs a unique 'id' (A, B, C ...).")
    for o in options:
        if not any(o.get(k) for k in ("image", "swatches", "specimens", "html")):
            sys.exit(f"Option {o['id']} has nothing to look at. Add image, swatches, specimens or html.")


def build(spec: dict, base: Path) -> str:
    validate(spec)
    for option in spec["options"]:
        if option.get("image"):
            option["image"] = embed(option["image"], base)
    payload = json.dumps(spec, ensure_ascii=False).replace("</", "<\\/")
    title = f"{spec['org']} - {spec['topic']} (round {spec['round']})"
    html = TEMPLATE.read_text(encoding="utf-8")
    return html.replace("__TITLE__", title.replace("<", "&lt;")).replace("__SPEC_JSON__", payload)


def main() -> None:
    # A stock Windows console is cp1252, which cannot print a Persian or Arabic name.
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--spec", required=True, help="round spec JSON file")
    ap.add_argument("--out", required=True, help="HTML file to write")
    ap.add_argument("--open", action="store_true", help="open the page in the default browser")
    args = ap.parse_args()

    spec_path = Path(args.spec)
    spec = json.loads(spec_path.read_text(encoding="utf-8"))
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(build(spec, spec_path.resolve().parent), encoding="utf-8")
    print(f"Wrote {out.resolve()} ({out.stat().st_size // 1024} KB, {len(spec['options'])} options)")
    if args.open:
        webbrowser.open(out.resolve().as_uri())


if __name__ == "__main__":
    main()
