#!/usr/bin/env python3
"""engine_pin.py - fetch the Arcavex engine source for an org and pin it.

  engine_pin.py pin    --dir DIR [--repo URL] [--ref TAG_OR_COMMIT]
  engine_pin.py check  --dir DIR [--repo URL]
  engine_pin.py update --dir DIR [--repo URL] [--yes]

`pin` resolves the newest release tag (engine-vX.Y.Z) in the original repo, or
the default branch head when no release tag exists, and places that source at
<DIR>/engine/arcavex: as a git submodule when DIR is a git repository (so the
pin travels with the shared repo), otherwise as a shallow clone. It then writes
engine/engine-lock.json and engine/ENGINE.lock.

`check` compares three things that drift apart in practice: the pin, the newest
upstream ref, and the engine binary actually on this machine.

`update` shows the move it would make and only makes it with --yes, because an
engine bump invalidates every template's verification record.

Standard library only; needs git on PATH.
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

DEFAULT_REPO = "https://github.com/payam-ranjbar/arcavex"
TAG_PATTERN = re.compile(r"^(?:engine-)?v(\d+)\.(\d+)\.(\d+)$")


def git(*args: str, cwd: Path | None = None) -> str:
    try:
        done = subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True,
                              encoding="utf-8", errors="replace")
    except FileNotFoundError:
        sys.exit("git is not on PATH. Install git, then rerun.")
    except subprocess.CalledProcessError as exc:
        sys.exit(f"git {' '.join(args)} failed:\n{exc.stderr.strip()}")
    return done.stdout.strip()


def pick_latest_tag(ls_remote_output: str) -> tuple[str, str] | None:
    """Return (tag, commit) for the highest engine-vX.Y.Z / vX.Y.Z tag, or None.

    An annotated tag lists twice; the peeled `^{}` line holds the commit.
    """
    best: dict[str, dict] = {}
    for line in ls_remote_output.splitlines():
        parts = line.split()
        if len(parts) != 2 or not parts[1].startswith("refs/tags/"):
            continue
        sha, ref = parts
        peeled = ref.endswith("^{}")
        tag = ref[len("refs/tags/"):].removesuffix("^{}")
        match = TAG_PATTERN.match(tag)
        if not match:
            continue
        entry = best.setdefault(tag, {"version": tuple(int(n) for n in match.groups()), "sha": sha})
        if peeled:
            entry["sha"] = sha
    if not best:
        return None
    tag = max(best, key=lambda t: best[t]["version"])
    return tag, best[tag]["sha"]


def resolve_upstream(repo: str, ref: str | None) -> dict:
    if ref:
        out = git("ls-remote", repo, ref, f"refs/tags/{ref}^{{}}")
        shas = [line.split()[0] for line in out.splitlines() if line.strip()]
        return {"kind": "explicit", "ref": ref, "commit": shas[-1] if shas else ref}
    latest = pick_latest_tag(git("ls-remote", "--tags", repo))
    if latest:
        return {"kind": "release", "ref": latest[0], "commit": latest[1]}
    head = git("ls-remote", repo, "HEAD").split()
    if not head:
        sys.exit(f"Could not read HEAD of {repo}.")
    return {"kind": "head", "ref": "HEAD", "commit": head[0]}


def find_binary() -> str | None:
    found = shutil.which("arcavex")
    if found:
        return found
    local = os.environ.get("LOCALAPPDATA")
    if local:
        candidate = Path(local) / "Programs" / "Arcavex" / "arcavex.exe"
        if candidate.is_file():
            return str(candidate)
    return None


def binary_info() -> dict:
    path = find_binary()
    if not path:
        return {"found": False}
    info = {"found": True, "path": path}
    try:
        # The help text uses box-drawing characters; decode leniently or Windows returns nothing.
        opts = {"capture_output": True, "encoding": "utf-8", "errors": "replace", "timeout": 60}
        done = subprocess.run([path, "--version"], **opts)
        info["version"] = (done.stdout or done.stderr or "").strip()
        helped = subprocess.run([path, "--help"], **opts).stdout or ""
        info["commands"] = sorted(set(re.findall(r"^\W*([a-z][a-z-]+)\s{2,}\S", helped, re.M)))
    except (OSError, subprocess.SubprocessError) as exc:
        info["error"] = str(exc)
    info["sha256"] = hashlib.sha256(Path(path).read_bytes()).hexdigest()
    return info


def source_commands(engine_dir: Path) -> list[str]:
    """Top-level command groups the pinned source defines, read from its CLI module."""
    cli = engine_dir / "src" / "arcavex" / "clients" / "cli.py"
    if not cli.is_file():
        return []
    text = cli.read_text(encoding="utf-8", errors="replace")
    return sorted(set(re.findall(r'add_typer\([a-z_]+,\s*name="([a-z-]+)"', text)))


def is_git_repo(path: Path) -> bool:
    return (path / ".git").exists()


def place_source(org_dir: Path, repo: str, upstream: dict) -> str:
    engine_dir = org_dir / "engine" / "arcavex"
    engine_dir.parent.mkdir(parents=True, exist_ok=True)
    commit = upstream["commit"]
    if engine_dir.exists() and any(engine_dir.iterdir()):
        git("fetch", "--depth", "1", "origin", commit, cwd=engine_dir)
        git("checkout", "--detach", "FETCH_HEAD", cwd=engine_dir)
        return "updated existing checkout"
    if is_git_repo(org_dir):
        git("submodule", "add", "--force", repo, "engine/arcavex", cwd=org_dir)
        git("fetch", "--depth", "1", "origin", commit, cwd=engine_dir)
        git("checkout", "--detach", "FETCH_HEAD", cwd=engine_dir)
        return "added as git submodule"
    git("init", "-q", str(engine_dir))
    git("remote", "add", "origin", repo, cwd=engine_dir)
    git("fetch", "--depth", "1", "origin", commit, cwd=engine_dir)
    git("checkout", "--detach", "FETCH_HEAD", cwd=engine_dir)
    return "shallow clone"


def read_lock(org_dir: Path) -> dict | None:
    path = org_dir / "engine" / "engine-lock.json"
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else None


def write_lock(org_dir: Path, repo: str, upstream: dict, how: str) -> dict:
    engine_dir = org_dir / "engine" / "arcavex"
    binary = binary_info()
    src_cmds = source_commands(engine_dir)
    missing = sorted(set(src_cmds) - set(binary.get("commands", []))) if binary.get("found") else []
    lock = {
        "repo": repo,
        "ref": upstream["ref"],
        "ref_kind": upstream["kind"],
        "commit": git("rev-parse", "HEAD", cwd=engine_dir),
        "placed": how,
        "pinned_on": dt.date.today().isoformat(),
        "source_commands": src_cmds,
        "binary": binary,
        "binary_missing_commands": missing,
    }
    (org_dir / "engine" / "engine-lock.json").write_text(json.dumps(lock, indent=2) + "\n", encoding="utf-8")
    (org_dir / "engine" / "ENGINE.lock").write_text(render_lock(lock), encoding="utf-8")
    return lock


def render_lock(lock: dict) -> str:
    binary = lock["binary"]
    rows = [("Source repo", lock["repo"]),
            ("Pinned ref", f"{lock['ref']} ({lock['ref_kind']})"),
            ("Commit", f"`{lock['commit']}`"),
            ("Source location", f"`engine/arcavex` ({lock['placed']})"),
            ("Pinned on", lock["pinned_on"]),
            ("Local binary", binary.get("path", "not found on this machine")),
            ("Binary reports", binary.get("version", "-")),
            ("Binary sha256", f"`{binary['sha256']}`" if binary.get("sha256") else "-")]
    out = ["# ENGINE.lock - pinned Arcavex engine", "",
           "Generated by `engine_pin.py`; the machine-readable copy is `engine-lock.json`.",
           "One pin at a time: every template's verification record is valid only for the",
           "engine it was produced under.", "", "| Field | Value |", "|---|---|"]
    out += [f"| {k} | {v} |" for k, v in rows]
    out.append("")
    if lock["ref_kind"] == "head":
        out += ["**No release tag was found upstream**, so this pins a commit on the default branch.",
                "Re-run `engine_pin.py update` once a release is published.", ""]
    if lock["binary_missing_commands"]:
        out += ["## Binary is behind the pinned source", "",
                "The local binary lacks these command groups that the pinned source defines: "
                + ", ".join(f"`{c}`" for c in lock["binary_missing_commands"]) + ".",
                "Instructions written for the source (including its bundled skill) will fail on",
                "this binary. Install a build made from the pinned commit, or treat `--help` on the",
                "binary as the authority and skip those commands.", ""]
    out += ["## Before each job", "",
            "1. `arcavex doctor` - environment sane, fonts present.",
            "2. `engine_pin.py check --dir .` - pin, upstream and local binary agree.",
            "", "## Updating", "",
            "1. `engine_pin.py update --dir .` shows the move; add `--yes` to make it.",
            "2. Read the engine `CHANGELOG.md` for breaking changes.",
            "3. Re-render one cell of every registered template and re-verify what changed.", ""]
    return "\n".join(out)


def cmd_pin(args) -> None:
    org_dir = Path(args.dir)
    upstream = resolve_upstream(args.repo, args.ref)
    how = place_source(org_dir, args.repo, upstream)
    lock = write_lock(org_dir, args.repo, upstream, how)
    print(f"Pinned {lock['ref']} ({lock['ref_kind']}) at {lock['commit'][:12]} - {how}.")
    report_binary(lock)


def report_binary(lock: dict) -> None:
    binary = lock["binary"]
    if not binary.get("found"):
        print("Local binary: not found. Rendering needs an installed engine.")
    else:
        print(f"Local binary: {binary.get('version', '?')} at {binary['path']}")
    if lock["binary_missing_commands"]:
        print("WARNING: binary lacks commands the pinned source has: "
              + ", ".join(lock["binary_missing_commands"]))


def cmd_check(args) -> None:
    org_dir = Path(args.dir)
    lock = read_lock(org_dir)
    if not lock:
        sys.exit("No engine pin yet. Run: engine_pin.py pin --dir " + str(org_dir))
    upstream = resolve_upstream(args.repo or lock["repo"], None)
    print(f"Pin:      {lock['ref']} {lock['commit'][:12]} ({lock['pinned_on']})")
    print(f"Upstream: {upstream['ref']} {upstream['commit'][:12]} ({upstream['kind']})")
    print("Status:   " + ("up to date" if upstream["commit"] == lock["commit"] else "upstream has moved"))
    current = binary_info()
    if current.get("sha256") != lock["binary"].get("sha256"):
        print("Binary:   CHANGED since the pin was written (or differs on this machine)")
    lock = {**lock, "binary": current,
            "binary_missing_commands": sorted(set(lock["source_commands"]) - set(current.get("commands", [])))
            if current.get("found") else []}
    report_binary(lock)


def cmd_update(args) -> None:
    org_dir = Path(args.dir)
    lock = read_lock(org_dir)
    if not lock:
        sys.exit("No engine pin yet. Run `pin` first.")
    repo = args.repo or lock["repo"]
    upstream = resolve_upstream(repo, None)
    if upstream["commit"] == lock["commit"]:
        print("Already at the newest upstream ref.")
        return
    print(f"Would move {lock['ref']} {lock['commit'][:12]} -> {upstream['ref']} {upstream['commit'][:12]}")
    if not args.yes:
        print("Nothing changed. Re-run with --yes after the user agrees; templates must be re-verified.")
        return
    how = place_source(org_dir, repo, upstream)
    new = write_lock(org_dir, repo, upstream, how)
    print(f"Pinned {new['ref']} at {new['commit'][:12]}. Re-verify every registered template.")
    report_binary(new)


def main() -> None:
    # A stock Windows console is cp1252, which cannot print a Persian or Arabic name.
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name, fn in (("pin", cmd_pin), ("check", cmd_check), ("update", cmd_update)):
        p = sub.add_parser(name)
        p.add_argument("--dir", required=True)
        p.add_argument("--repo", default=DEFAULT_REPO if name == "pin" else None)
        if name == "pin":
            p.add_argument("--ref", help="pin this tag or commit instead of the newest")
        if name == "update":
            p.add_argument("--yes", action="store_true")
        p.set_defaults(fn=fn)
    args = ap.parse_args()
    args.fn(args)


if __name__ == "__main__":
    main()
