#!/usr/bin/env python3
"""scaffold.py - create an organization's Arcavex workspace from the bundled kit.

  scaffold.py --dir DIR [--name "Org Name"] [--slug org] [--locales en,fa]
              [--formats square:1080x1080,portrait:1080x1350]
              [--harness agents,pi,claude] [--git] [--force]

Name, slug, locales and formats default to what the setup tracker recorded
(<DIR>/setup/state.json), so after the interview `scaffold.py --dir DIR` is enough.

What it writes:
  org.yaml                 the one file the workflow skills read for org facts
  AGENTS.md, CLAUDE.md     entry notes every harness reads on its own
  skills/                  the three workflow skills (source of truth)
  .agents/skills, .pi/skills, .claude/skills   copies for harness discovery
  brand/ templates/ projects/ assets/ engine/ tools/ registry.json

Existing files are never overwritten unless --force is given; skipped files are
listed so nothing is lost silently. Standard library only.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

KIT = Path(__file__).resolve().parent.parent / "assets" / "kit"
HARNESS_DIRS = {"agents": ".agents/skills", "pi": ".pi/skills", "claude": ".claude/skills"}
TEXT_SUFFIXES = {".md", ".json", ".yaml", ".yml", ".py", ".txt", ""}
DEFAULT_FORMATS = "square:1080x1080"
KIT_SKILL_NAME = "SKILL.kit.md"

GITIGNORE = """\
# Renders are reproducible from templates + data; keep finals elsewhere if needed.
**/outputs/
**/review/
# Task-local engine homes: keep installed fonts, drop caches and extension state.
**/.arcavex-home/*
!**/.arcavex-home/fonts/
# Setup intake may hold unlicensed reference material.
setup/intake/
.font-cache.json
__pycache__/
"""

GITATTRIBUTES = """\
*.png binary
*.jpg binary
*.jpeg binary
*.webp binary
*.ttf binary
*.otf binary
*.yaml text eol=lf
*.md text eol=lf
"""


def slugify(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-") or "org"


def tracker(org_dir: Path) -> dict:
    path = org_dir / "setup" / "state.json"
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}


def parse_formats(text: str) -> list[dict]:
    formats = []
    for part in filter(None, (p.strip() for p in text.split(","))):
        match = re.fullmatch(r"([a-z0-9_-]+):(\d+)x(\d+)", part)
        if not match:
            sys.exit(f"Bad format '{part}'. Use name:WIDTHxHEIGHT, e.g. square:1080x1080")
        formats.append({"name": match[1], "width": int(match[2]), "height": int(match[3])})
    return formats


def org_yaml(name: str, slug: str, locales: list[str], formats: list[dict], profile: dict) -> str:
    def q(value: str) -> str:
        return json.dumps(value, ensure_ascii=False)

    lines = ["# Organization facts read by the workflow skills. Edit here, not in the skills.",
             f"name: {q(name)}", f"slug: {q(slug)}", "locales:"]
    lines += [f"  - {q(locale)}" for locale in locales]
    lines.append("formats:")
    lines += [f"  - {{name: {q(f['name'])}, width: {f['width']}, height: {f['height']}}}" for f in formats]
    lines += ["brand:", "  kit: brand/BRAND.md", "  style_guides: []", "profile:"]
    for key in ("type", "purpose", "audience", "first_jobs", "cadence"):
        lines.append(f"  {key}: {q(profile.get(key, ''))}")
    return "\n".join(lines) + "\n"


def copy_tree(src: Path, dst: Path, subs: dict, force: bool, report: dict) -> None:
    for path in sorted(src.rglob("*")):
        if path.is_dir() or "__pycache__" in path.parts:
            continue
        target = dst / path.relative_to(src)
        if target.name == KIT_SKILL_NAME:  # stored under another name so harnesses do not
            target = target.with_name("SKILL.md")  # discover kit skills inside this installer
        if target.exists() and not force:
            report["skipped"].append(str(target))
            continue
        target.parent.mkdir(parents=True, exist_ok=True)
        if path.suffix.lower() in TEXT_SUFFIXES:
            text = path.read_text(encoding="utf-8")
            for key, value in subs.items():
                text = text.replace("{{" + key + "}}", value)
            target.write_text(text, encoding="utf-8")
        else:
            shutil.copy2(path, target)
        report["written"].append(str(target))


def write_if_absent(path: Path, text: str, force: bool, report: dict) -> None:
    if path.exists() and not force:
        report["skipped"].append(str(path))
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    report["written"].append(str(path))


def git_init(org_dir: Path, force: bool, report: dict) -> None:
    write_if_absent(org_dir / ".gitignore", GITIGNORE, force, report)
    write_if_absent(org_dir / ".gitattributes", GITATTRIBUTES, force, report)
    if (org_dir / ".git").exists():
        print("git: repository already exists")
        return
    try:
        subprocess.run(["git", "init", "-b", "main"], cwd=org_dir, check=True, capture_output=True)
        print("git: initialised on branch main (nothing committed yet)")
    except (OSError, subprocess.CalledProcessError) as exc:
        print(f"git: could not initialise ({exc}). Install git or run `git init` yourself.")


def main() -> None:
    # A stock Windows console is cp1252, which cannot print a Persian or Arabic name.
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dir", required=True)
    ap.add_argument("--name")
    ap.add_argument("--slug")
    ap.add_argument("--locales", help="comma-separated, e.g. en,fa")
    ap.add_argument("--formats", help="comma-separated name:WxH")
    ap.add_argument("--harness", default="agents,pi,claude",
                    help="where to copy the workflow skills for discovery; 'none' to skip")
    ap.add_argument("--git", action="store_true", help="also git init with ignore rules")
    ap.add_argument("--force", action="store_true", help="overwrite existing files")
    args = ap.parse_args()

    org_dir = Path(args.dir)
    state = tracker(org_dir)
    name = args.name or state.get("org", {}).get("name")
    if not name:
        sys.exit("No org name: pass --name, or run checklist.py init first.")
    slug = args.slug or state.get("org", {}).get("slug") or slugify(name)
    locales = [l.strip() for l in (args.locales or "en").split(",") if l.strip()]
    formats = parse_formats(args.formats or DEFAULT_FORMATS)
    harnesses = [] if args.harness == "none" else [h.strip() for h in args.harness.split(",") if h.strip()]
    unknown = [h for h in harnesses if h not in HARNESS_DIRS]
    if unknown:
        sys.exit(f"Unknown harness: {', '.join(unknown)}. Choose from {', '.join(HARNESS_DIRS)} or 'none'.")

    subs = {"ORG_NAME": name, "ORG_SLUG": slug, "DATE": dt.date.today().isoformat()}
    report = {"written": [], "skipped": []}
    org_dir.mkdir(parents=True, exist_ok=True)

    copy_tree(KIT, org_dir, subs, args.force, report)
    write_if_absent(org_dir / "org.yaml",
                    org_yaml(name, slug, locales, formats, state.get("profile", {})), args.force, report)
    for harness in harnesses:
        copy_tree(KIT / "skills", org_dir / HARNESS_DIRS[harness], subs, args.force, report)
    for sub in ("assets/logos", "assets/images", "assets/motifs", "assets/fonts"):
        (org_dir / sub).mkdir(parents=True, exist_ok=True)
    if args.git:
        git_init(org_dir, args.force, report)

    print(f"Workspace: {org_dir.resolve()}")
    print(f"Written: {len(report['written'])} file(s)")
    if report["skipped"]:
        print(f"Kept existing ({len(report['skipped'])}), pass --force to overwrite:")
        for path in report["skipped"]:
            print(f"  {path}")


if __name__ == "__main__":
    main()
