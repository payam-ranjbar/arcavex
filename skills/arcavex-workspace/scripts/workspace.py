#!/usr/bin/env python3
"""workspace.py - create a workspace in one step, and find the ones that exist.

A workspace is one organization, client or project that uses the engine: its brand,
templates, assets and jobs. Workspaces live together in one folder, apart from the engine.

  workspace.py new  --name "Riverside Makers" [--dir DIR] [--about "what it is"]
                    [--audience "who sees it"] [--job "first thing to make"]
                    [--locales en,fa] [--formats square:1080x1080,...]
                    [--color "#0D3B25=dark field" ...] [--font "Archivo Black=headlines" ...]
                    [--logo FILE ...] [--image FILE ...] [--style "plain, bold"] [--git]
  workspace.py list [--root DIR] [--json]
  workspace.py root [--set DIR]

`new` is the quick start: it records what the user already said, marks everything nobody
was asked as an open question, and leaves the workspace ready for its first render. The
full interview can be run later on the same workspace.

The workspaces folder is the first of: --root, $ARCAVEX_WORKSPACES, the folder saved by
`root --set`, ~/Arcavex-Workspaces. Standard library only.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import checklist  # noqa: E402

SCRIPTS = Path(__file__).resolve().parent
SETTINGS = Path.home() / ".arcavex" / "workspaces.json"
DEFAULT_FORMATS = "square:1080x1080,portrait:1080x1350,story:1080x1920"
NOT_ASKED = "quick start: not asked yet"


def workspaces_root(explicit: str | None = None) -> Path:
    if explicit:
        return Path(explicit).expanduser()
    if os.environ.get("ARCAVEX_WORKSPACES"):
        return Path(os.environ["ARCAVEX_WORKSPACES"]).expanduser()
    if SETTINGS.is_file():
        return Path(json.loads(SETTINGS.read_text(encoding="utf-8"))["root"])
    return Path.home() / "Arcavex-Workspaces"


def folder_name(name: str) -> str:
    """A folder name that keeps the user's spelling, in any script, and is legal on Windows."""
    cleaned = re.sub(r'[<>:"/\\|?*\x00-\x1f]+', " ", name).strip(" .")
    return re.sub(r"\s+", "-", cleaned) or "workspace"


def role_pairs(values: list[str], kind: str) -> list[tuple[str, str]]:
    pairs = []
    for value in values:
        what, _, role = value.partition("=")
        what = what.strip()
        if kind == "color" and not re.fullmatch(r"#[0-9A-Fa-f]{6}", what):
            sys.exit(f"Bad colour '{value}'. Use \"#RRGGBB\" or \"#RRGGBB=role\".")
        pairs.append((what, role.strip()))
    return pairs


def describe(pairs: list[tuple[str, str]]) -> str:
    return "; ".join(f"{what} ({role})" if role else what for what, role in pairs)


def copy_in(files: list[str], org_dir: Path, sub: str) -> list[str]:
    """Copy supplied files into the shared library unmodified and record their provenance."""
    copied = []
    for item in files:
        source = Path(item).expanduser()
        target = org_dir / "assets" / sub / source.name
        if target.exists():
            sys.exit(f"Two supplied files are both called {source.name}; rename one.")
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, target)
        copied.append(target.relative_to(org_dir).as_posix())
    return copied


def record_provenance(org_dir: Path, paths: list[str]) -> None:
    ledger = org_dir / "assets" / "provenance.yaml"
    text = ledger.read_text(encoding="utf-8")
    today = dt.date.today().isoformat()
    entries = "".join(
        f"  - path: {json.dumps(path.removeprefix('assets/'), ensure_ascii=False)}\n"
        "    source: supplied by the user\n"
        "    rights: PUBLICATION RIGHTS UNVERIFIED - review use only\n"
        "    transformation: none\n"
        f"    added: {today}\n"
        for path in paths
    )
    ledger.write_text(text.replace("entries: []\n", "entries:\n" + entries, 1), encoding="utf-8")


def cmd_new(args) -> None:
    org_dir = (Path(args.dir).expanduser() if args.dir
               else workspaces_root(args.root) / folder_name(args.name)).resolve()
    if org_dir.exists() and any(org_dir.iterdir()):
        sys.exit(f"{org_dir} already exists and is not empty. Open it, or choose another --dir.")
    # Everything that can be refused is refused before the first file is written.
    colors, fonts = role_pairs(args.color, "color"), role_pairs(args.font, "font")
    for item in args.logo + args.image:
        if not Path(item).expanduser().is_file():
            sys.exit(f"File not found: {item}")
    for name in ([Path(p).name for p in args.logo], [Path(p).name for p in args.image]):
        if len(set(name)) != len(name):
            sys.exit("Two supplied files share a name; rename one.")
    import scaffold
    scaffold.parse_formats(args.formats)

    quiet = {"check": True, "stdout": subprocess.DEVNULL}
    subprocess.run([sys.executable, str(SCRIPTS / "checklist.py"), "init", "--dir", str(org_dir),
                    "--name", args.name], **quiet)
    state = checklist.load(org_dir)
    state["profile"].update({key: value for key, value in (
        ("type", args.about), ("audience", args.audience), ("first_jobs", args.job),
        ("summary", args.about)) if value})
    checklist.save(org_dir, state)
    command = [sys.executable, str(SCRIPTS / "scaffold.py"), "--dir", str(org_dir),
               "--locales", args.locales, "--formats", args.formats]
    subprocess.run(command + (["--git"] if args.git else []), **quiet)
    logos, images = copy_in(args.logo, org_dir, "logos"), copy_in(args.image, org_dir, "images")
    if logos or images:
        record_provenance(org_dir, logos + images)

    known = {
        "c1": (args.about, []), "c3": (args.audience, []), "c4": (args.job, []),
        "m1": (f"Written as: {args.name}", []), "m3": (args.locales, []),
        "m4": ("Supplied files; use unmodified" if logos else "", logos),
        "m6": (args.formats, []), "m8": (describe(colors), []), "m10": (describe(fonts), []),
        "m11": ("Supplied images" if images else "", images), "m14": (args.style, []),
    }
    defaulted = {"m3": args.locales == "en", "m6": args.formats == DEFAULT_FORMATS}
    for item, entry in state["items"].items():
        value, files = known.get(item, ("", []))
        if value:
            source = "decided" if defaulted.get(item) else "supplied"
            entry.update(status=source, source=source, value=value, files=files)
        else:
            entry.update(status="deferred", note=NOT_ASKED)
    for phase in ("orient", "scaffold", "brand"):
        state["phases"][phase] = {"status": "done", "note": "quick start"}
    for phase in ("context", "collect", "interview", "visual-rounds"):
        state["phases"][phase] = {"status": "skipped", "note": NOT_ASKED}
    state["phases"]["git"] = ({"status": "done", "note": "repository initialised, nothing committed"}
                              if args.git else {"status": "skipped", "note": "local only"})
    checklist.log(state, "quick start")
    checklist.save(org_dir, state)
    (org_dir / "brand" / "BRAND.md").write_text(checklist.render_brand(state), encoding="utf-8")

    print(f"Workspace: {org_dir}")
    print(f"Known: {describe_known(state)}")
    print("Next: make the first piece (phase `starter`), then hand over. "
          "Open questions are listed in brand/BRAND.md.")


def describe_known(state: dict) -> str:
    titles = {i["id"]: i["title"] for i in checklist.catalog()["items"]}
    return ", ".join(titles[k] for k, e in state["items"].items() if e["status"] != "deferred")


def summarize(path: Path) -> dict:
    """What a workspace holds, read leniently: one damaged file must not hide the others."""
    info = {"name": path.name, "path": str(path), "templates": [], "jobs": 0, "setup": ""}
    org = path / "org.yaml"
    if org.is_file():
        match = re.search(r'^name:\s*"?(.*?)"?\s*$', org.read_text(encoding="utf-8"), re.M)
        if match:
            info["name"] = match[1]
    try:
        registry = json.loads((path / "registry.json").read_text(encoding="utf-8"))
        info["templates"] = [t.get("id", "?") for t in registry.get("templates", [])]
    except (OSError, ValueError, AttributeError):
        info["templates"] = []
    projects = path / "projects"
    if projects.is_dir():
        info["jobs"] = sum(1 for p in projects.iterdir() if p.is_dir() and not p.name.startswith("."))
    if (path / "setup" / "state.json").is_file():
        try:
            info["setup"] = checklist.current_phase(checklist.load(path)) or ""
        except (ValueError, KeyError):
            info["setup"] = "unreadable tracker"
    return info


def find_workspaces(root: Path) -> list[dict]:
    if not root.is_dir():
        return []
    return [summarize(p) for p in sorted(root.iterdir())
            if p.is_dir() and ((p / "org.yaml").is_file() or (p / "registry.json").is_file())]


def cmd_list(args) -> None:
    root = workspaces_root(args.root)
    found = find_workspaces(root)
    if args.json:
        print(json.dumps({"root": str(root), "workspaces": found}, indent=2, ensure_ascii=False))
        return
    print(f"Workspaces folder: {root}")
    for item in found:
        print(f"\n{item['name']}\n  {item['path']}")
        print(f"  templates: {', '.join(item['templates']) or 'none yet'}")
        print(f"  jobs: {item['jobs']}" + (f"; setup paused at: {item['setup']}" if item["setup"] else ""))
    if not found:
        print("No workspaces yet.")


def cmd_root(args) -> None:
    if args.set:
        root = Path(args.set).expanduser().resolve()
        root.mkdir(parents=True, exist_ok=True)
        SETTINGS.parent.mkdir(parents=True, exist_ok=True)
        SETTINGS.write_text(json.dumps({"root": str(root)}, indent=2, ensure_ascii=False) + "\n",
                            encoding="utf-8")
    print(workspaces_root())


def main() -> None:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("new")
    p.add_argument("--name", required=True)
    p.add_argument("--dir", help="exact folder to create, instead of one in the workspaces folder")
    p.add_argument("--root", help="workspaces folder to use this time")
    for flag in ("--about", "--audience", "--job", "--style"):
        p.add_argument(flag, default="")
    p.add_argument("--locales", default="en")
    p.add_argument("--formats", default=DEFAULT_FORMATS)
    for flag in ("--color", "--font", "--logo", "--image"):
        p.add_argument(flag, action="append", default=[])
    p.add_argument("--git", action="store_true")
    p.set_defaults(fn=cmd_new)
    p = sub.add_parser("list")
    p.add_argument("--root")
    p.add_argument("--json", action="store_true")
    p.set_defaults(fn=cmd_list)
    p = sub.add_parser("root")
    p.add_argument("--set", metavar="DIR")
    p.set_defaults(fn=cmd_root)
    args = ap.parse_args()
    args.fn(args)


if __name__ == "__main__":
    main()
