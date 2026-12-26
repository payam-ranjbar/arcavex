#!/usr/bin/env python3
"""checklist.py - the setup tracker for an organization workspace.

State lives in <org-dir>/setup/state.json; a readable copy is written to
<org-dir>/SETUP.md after every change. Run `status` at the start of every turn:
it is the one place that says which phase is active and what is still open.

  checklist.py init    --dir DIR --name "Org Name" [--slug org-name]
  checklist.py status  --dir DIR
  checklist.py set     --dir DIR ID --status STATUS [--value V] [--note N]
                       [--source supplied|observed|decided] [--file PATH ...]
  checklist.py profile --dir DIR key=value [...] [--confirm]
  checklist.py mode    --dir DIR key=value [...]
  checklist.py phase   --dir DIR PHASE --start|--done|--skip [--note N]
  checklist.py round   --dir DIR open ID --topic T --page PATH
  checklist.py round   --dir DIR close ID --feedback TEXT --outcome decided|another|deferred
  checklist.py brand   --dir DIR [--force]
  checklist.py render  --dir DIR

Standard library only, so any harness with Python 3.9+ can run it.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import re
import sys
from pathlib import Path

ITEMS_FILE = Path(__file__).resolve().parent.parent / "assets" / "items.json"

STATUSES = ("pending", "supplied", "described", "unsure", "exploring",
            "decided", "skipped", "na", "deferred")
OPEN = ("pending", "unsure", "exploring")
MARK = {"pending": "[ ]", "unsure": "[?]", "exploring": "[~]", "supplied": "[x]",
        "described": "[x]", "decided": "[x]", "skipped": "[-]", "na": "[-]",
        "deferred": "[!]"}
PROFILE_KEYS = ("type", "purpose", "audience", "first_jobs", "cadence", "summary")
MAX_ROUNDS = 3


def now() -> str:
    return dt.datetime.now().astimezone().isoformat(timespec="seconds")


def slugify(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-") or "org"


def catalog() -> dict:
    return json.loads(ITEMS_FILE.read_text(encoding="utf-8"))


def state_path(org_dir: Path) -> Path:
    return org_dir / "setup" / "state.json"


def load(org_dir: Path) -> dict:
    path = state_path(org_dir)
    if not path.exists():
        sys.exit(f"No setup state at {path}. Run: checklist.py init --dir {org_dir} --name \"...\"")
    return json.loads(path.read_text(encoding="utf-8"))


def save(org_dir: Path, state: dict) -> None:
    state["updated"] = now()
    path = state_path(org_dir)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(state, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    (org_dir / "SETUP.md").write_text(render(state), encoding="utf-8")


def log(state: dict, text: str) -> None:
    state.setdefault("log", []).append({"at": now(), "text": text})


def parse_pairs(pairs: list[str]) -> dict:
    out = {}
    for pair in pairs:
        if "=" not in pair:
            sys.exit(f"Expected key=value, got: {pair}")
        key, value = pair.split("=", 1)
        out[key.strip()] = value.strip()
    return out


def next_open(state: dict) -> dict | None:
    """First open item in interview order, context stage before materials."""
    for item in catalog()["items"]:
        entry = state["items"][item["id"]]
        if entry["status"] in OPEN:
            return {**item, **entry}
    return None


def current_phase(state: dict) -> str | None:
    for phase in catalog()["phases"]:
        if state["phases"][phase["id"]]["status"] in ("pending", "active"):
            return phase["id"]
    return None


# --- commands -----------------------------------------------------------------

def cmd_init(args) -> None:
    org_dir = Path(args.dir)
    if state_path(org_dir).exists() and not args.force:
        sys.exit(f"Setup already started in {org_dir}. Use `status` to resume, or --force to restart.")
    cat = catalog()
    state = {
        "version": 1,
        "org": {"name": args.name, "slug": args.slug or slugify(args.name)},
        "created": now(),
        "phases": {p["id"]: {"status": "pending", "note": ""} for p in cat["phases"]},
        "mode": {},
        "profile": {"confirmed": False},
        "items": {i["id"]: {"status": "pending", "value": "", "note": "", "source": "",
                            "files": [], "rounds": 0} for i in cat["items"]},
        "rounds": [],
        "log": [],
    }
    for sub in ("setup/intake", "setup/rounds"):
        (org_dir / sub).mkdir(parents=True, exist_ok=True)
    log(state, f"setup started for {args.name}")
    save(org_dir, state)
    print(f"Initialised {org_dir} (slug: {state['org']['slug']}). Tracker: {org_dir / 'SETUP.md'}")


def cmd_status(args) -> None:
    state = load(Path(args.dir))
    items = state["items"]
    counts = {s: sum(1 for e in items.values() if e["status"] == s) for s in STATUSES}
    print(f"Org: {state['org']['name']} ({state['org']['slug']})")
    print(f"Phase: {current_phase(state) or 'all phases closed'}")
    if state["mode"]:
        print("Mode: " + ", ".join(f"{k}={v}" for k, v in state["mode"].items()))
    profile = state["profile"]
    print("Profile: " + ("confirmed" if profile.get("confirmed") else "NOT confirmed")
          + (f" - {profile['summary']}" if profile.get("summary") else ""))
    print("Items: " + ", ".join(f"{n} {s}" for s, n in counts.items() if n))
    open_rounds = [r for r in state["rounds"] if not r.get("closed")]
    for r in open_rounds:
        print(f"Open round: {r['item']} round {r['n']} ({r['topic']}) -> waiting for feedback on {r['page']}")
    nxt = next_open(state)
    if nxt:
        print(f"Next: {nxt['id']} {nxt['title']} [{nxt['status']}] - {nxt['question']}")
    else:
        print("Next: no open items. Move to the next pending phase.")
    deferred = [i for i, e in items.items() if e["status"] == "deferred"]
    if deferred:
        print("Deferred (must appear in the handover): " + ", ".join(deferred))


def cmd_set(args) -> None:
    org_dir = Path(args.dir)
    state = load(org_dir)
    if args.id not in state["items"]:
        sys.exit(f"Unknown item {args.id}. Items: {', '.join(state['items'])}")
    entry = state["items"][args.id]
    if args.status in ("skipped", "na", "deferred") and not (args.note or entry["note"]):
        sys.exit(f"Status '{args.status}' needs --note with the reason, so a later session can reopen it.")
    entry["status"] = args.status
    if args.value is not None:
        entry["value"] = args.value
    if args.note is not None:
        entry["note"] = args.note
    if args.source:
        entry["source"] = args.source
    for f in args.file or []:
        if f not in entry["files"]:
            entry["files"].append(f)
    log(state, f"{args.id} -> {args.status}")
    save(org_dir, state)
    print(f"{args.id} set to {args.status}.")


def cmd_profile(args) -> None:
    org_dir = Path(args.dir)
    state = load(org_dir)
    pairs = parse_pairs(args.pairs)
    unknown = [k for k in pairs if k not in PROFILE_KEYS]
    if unknown:
        sys.exit(f"Unknown profile key(s): {', '.join(unknown)}. Use: {', '.join(PROFILE_KEYS)}")
    if pairs:
        state["profile"].update(pairs)
        state["profile"]["confirmed"] = False  # any change must be read back again
    if args.confirm:
        state["profile"]["confirmed"] = True
    log(state, "profile " + ("confirmed" if args.confirm else "updated"))
    save(org_dir, state)
    print("Profile " + ("confirmed." if state["profile"]["confirmed"] else "updated; read it back to the user, then --confirm."))


def cmd_mode(args) -> None:
    org_dir = Path(args.dir)
    state = load(org_dir)
    state["mode"].update(parse_pairs(args.pairs))
    save(org_dir, state)
    print("Mode: " + ", ".join(f"{k}={v}" for k, v in state["mode"].items()))


def cmd_phase(args) -> None:
    org_dir = Path(args.dir)
    state = load(org_dir)
    if args.phase not in state["phases"]:
        sys.exit(f"Unknown phase {args.phase}. Phases: {', '.join(state['phases'])}")
    status = "active" if args.start else "done" if args.done else "skipped"
    if status == "skipped" and not args.note:
        sys.exit("Skipping a phase needs --note with the reason.")
    state["phases"][args.phase] = {"status": status, "note": args.note or ""}
    log(state, f"phase {args.phase} -> {status}")
    save(org_dir, state)
    print(f"Phase {args.phase}: {status}. Now on: {current_phase(state) or 'none'}")


def cmd_round(args) -> None:
    org_dir = Path(args.dir)
    state = load(org_dir)
    if args.id not in state["items"]:
        sys.exit(f"Unknown item {args.id}.")
    entry = state["items"][args.id]
    if args.action == "open":
        if not args.topic or not args.page:
            sys.exit("round open needs --topic and --page.")
        if any(r["item"] == args.id and not r.get("closed") for r in state["rounds"]):
            sys.exit(f"{args.id} already has an open round. Close it with the user's feedback first.")
        if entry["rounds"] >= MAX_ROUNDS:
            sys.exit(f"{args.id} has had {MAX_ROUNDS} rounds. Record a decision or set it to deferred "
                     "with the open question; more rounds rarely converge.")
        entry["rounds"] += 1
        entry["status"] = "exploring"
        state["rounds"].append({"item": args.id, "n": entry["rounds"], "topic": args.topic,
                                "page": args.page, "opened": now()})
        log(state, f"{args.id} round {entry['rounds']} opened")
        save(org_dir, state)
        print(f"Round {entry['rounds']} of {MAX_ROUNDS} open for {args.id}.")
        return
    open_rounds = [r for r in state["rounds"] if r["item"] == args.id and not r.get("closed")]
    if not open_rounds:
        sys.exit(f"No open round for {args.id}.")
    if not args.feedback or not args.outcome:
        sys.exit("round close needs --feedback and --outcome.")
    rnd = open_rounds[-1]
    rnd.update({"closed": now(), "feedback": args.feedback, "outcome": args.outcome})
    entry["status"] = {"decided": "decided", "another": "unsure", "deferred": "deferred"}[args.outcome]
    if args.outcome == "decided":
        entry["source"] = "decided"
    if args.outcome == "deferred" and not entry["note"]:
        entry["note"] = "left open after visual rounds"
    log(state, f"{args.id} round {rnd['n']} closed: {args.outcome}")
    save(org_dir, state)
    print(f"Round closed ({args.outcome}). {args.id} is now {entry['status']}.")


def cmd_brand(args) -> None:
    org_dir = Path(args.dir)
    state = load(org_dir)
    target = org_dir / "brand" / "BRAND.md"
    if target.exists() and not args.force:
        sys.exit(f"{target} exists. Edit it directly, or pass --force to regenerate from the tracker.")
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(render_brand(state), encoding="utf-8")
    print(f"Wrote {target}. Rewrite the notes into rules; keep every source label.")


def cmd_render(args) -> None:
    org_dir = Path(args.dir)
    save(org_dir, load(org_dir))
    print(f"Wrote {org_dir / 'SETUP.md'}")


# --- rendering ----------------------------------------------------------------

def render(state: dict) -> str:
    cat = catalog()
    org = state["org"]
    out = [f"# Setup tracker - {org['name']}", "",
           "Generated by `checklist.py`; do not edit by hand. Read this file, or run",
           "`checklist.py status`, at the start of every turn.", "",
           f"Updated: {state.get('updated', state['created'])}", "", "## Phases", ""]
    marks = {"pending": "[ ]", "active": "[~]", "done": "[x]", "skipped": "[-]"}
    for phase in cat["phases"]:
        entry = state["phases"][phase["id"]]
        note = f" - {entry['note']}" if entry["note"] else ""
        out.append(f"- {marks[entry['status']]} `{phase['id']}` {phase['title']}{note}")
    if state["mode"]:
        out += ["", "## Mode", ""] + [f"- {k}: {v}" for k, v in state["mode"].items()]
    profile = state["profile"]
    out += ["", "## Org profile", "",
            f"Confirmed by the user: {'yes' if profile.get('confirmed') else 'NO - read it back first'}", ""]
    out += [f"- {k}: {profile[k]}" for k in PROFILE_KEYS if profile.get(k)] or ["- (empty)"]
    for stage, heading in (("context", "Context"), ("materials", "Materials")):
        out += ["", f"## {heading}", "",
                "Legend: `[ ]` pending, `[?]` unsure, `[~]` exploring, `[x]` settled, "
                "`[-]` skipped or not applicable, `[!]` deferred.", ""]
        for item in (i for i in cat["items"] if i["stage"] == stage):
            entry = state["items"][item["id"]]
            line = f"- {MARK[entry['status']]} `{item['id']}` **{item['title']}** ({entry['status']}"
            line += f", {entry['source']})" if entry["source"] else ")"
            if entry["rounds"]:
                line += f" rounds: {entry['rounds']}"
            out.append(line)
            for label, value in (("value", entry["value"]), ("note", entry["note"])):
                if value:
                    out.append(f"    - {label}: {value}")
            if entry["files"]:
                out.append(f"    - files: {', '.join(entry['files'])}")
    if state["rounds"]:
        out += ["", "## Visual rounds", ""]
        for r in state["rounds"]:
            status = f"closed, {r['outcome']}" if r.get("closed") else "OPEN - waiting for feedback"
            out.append(f"- `{r['item']}` round {r['n']}: {r['topic']} ({status}) - `{r['page']}`")
            if r.get("feedback"):
                out.append(f"    - feedback: {r['feedback']}")
    out += ["", "## Log", ""] + [f"- {e['at']} {e['text']}" for e in state.get("log", [])[-25:]]
    return "\n".join(out) + "\n"


def render_brand(state: dict) -> str:
    cat = catalog()
    org = state["org"]
    profile = state["profile"]
    out = [f"# {org['name']} brand kit", "",
           f"> Status: DRAFT, generated {now()[:10]} from the setup tracker. Each entry carries its",
           "> source: `supplied` (the organization gave it), `observed` (read off existing work),",
           "> or `decided` (chosen during setup). Treat `observed` and `decided` as provisional",
           "> until the organization confirms them.", "", "## Profile", ""]
    out += [f"- {k.replace('_', ' ').capitalize()}: {profile[k]}" for k in PROFILE_KEYS if profile.get(k)]
    out += ["", "## Brand", ""]
    open_questions = []
    for item in (i for i in cat["items"] if i["stage"] == "materials"):
        entry = state["items"][item["id"]]
        if entry["status"] in ("na", "skipped"):
            continue
        if entry["status"] in OPEN or entry["status"] == "deferred":
            open_questions.append(f"- {item['title']}: {entry['note'] or item['question']}")
            continue
        out += [f"### {item['title']}", "",
                f"Source: {entry['source'] or entry['status']}", "",
                entry["value"] or "(recorded without a value - fill in)"]
        if entry["files"]:
            out += [""] + [f"- `{f}`" for f in entry["files"]]
        if entry["note"]:
            out += ["", f"Note: {entry['note']}"]
        out.append("")
    out += ["## Open questions", ""] + (open_questions or ["- none"])
    out += ["", "## Non-negotiables", "",
            "- Never publish invented facts (dates, names, venues, prices) as real.",
            "- No provenance, no use: every asset needs an entry in `assets/provenance.yaml`.",
            "- Identity marks keep their proportions and colours unless this file says otherwise.", ""]
    return "\n".join(out)


def main() -> None:
    # A stock Windows console is cp1252, which cannot print a Persian or Arabic name.
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)

    def add(name, fn):
        p = sub.add_parser(name)
        p.add_argument("--dir", required=True, help="organization directory")
        p.set_defaults(fn=fn)
        return p

    p = add("init", cmd_init)
    p.add_argument("--name", required=True)
    p.add_argument("--slug")
    p.add_argument("--force", action="store_true")
    add("status", cmd_status)
    p = add("set", cmd_set)
    p.add_argument("id")
    p.add_argument("--status", required=True, choices=STATUSES)
    p.add_argument("--value")
    p.add_argument("--note")
    p.add_argument("--source", choices=("supplied", "observed", "decided"))
    p.add_argument("--file", action="append")
    p = add("profile", cmd_profile)
    p.add_argument("pairs", nargs="*")
    p.add_argument("--confirm", action="store_true")
    p = add("mode", cmd_mode)
    p.add_argument("pairs", nargs="+")
    p = add("phase", cmd_phase)
    p.add_argument("phase")
    g = p.add_mutually_exclusive_group(required=True)
    g.add_argument("--start", action="store_true")
    g.add_argument("--done", action="store_true")
    g.add_argument("--skip", action="store_true")
    p.add_argument("--note")
    p = add("round", cmd_round)
    p.add_argument("action", choices=("open", "close"))
    p.add_argument("id")
    p.add_argument("--topic")
    p.add_argument("--page")
    p.add_argument("--feedback")
    p.add_argument("--outcome", choices=("decided", "another", "deferred"))
    p = add("brand", cmd_brand)
    p.add_argument("--force", action="store_true")
    add("render", cmd_render)

    args = ap.parse_args()
    args.fn(args)


if __name__ == "__main__":
    main()
